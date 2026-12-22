"""Gateway video API endpoints for faceless screen recording ingestion,
interactive timeline cues, and video streaming.
"""

import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from services.svc_video.compositor import composite_video_with_overlays
from services.svc_video.transcribe_aligner import (
    align_infographics_to_transcript,
    align_infographics_with_ai,
    get_job_infographics,
    get_job_transcript_and_waveform,
    process_screen_recording_ingestion,
)
from shared.queries_jobs import get_job
from shared.queries_video import (
    delete_video_overlay,
    get_video_recording,
    list_video_overlays,
    save_video_overlays_batch,
)

router = APIRouter(prefix="/api/jobs/{job_id}/video", tags=["video"])

RECORDINGS_DIR = Path("data/recordings")
RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)


class OverlayCueModel(BaseModel):
    id: Optional[str] = None
    infographic_index: int = 0
    title: str = ""
    archetype: str = "flowchart"
    svg_code: str = ""
    image_path: str = ""
    start_time: float = 0.0
    duration: float = 5.0
    layout_archetype: str = "spotlight_pip_left"
    position_x: float = 50.0
    position_y: float = 50.0
    scale: float = 1.0
    transition: str = "fade_in_scale"
    dim_background: float = 0.5
    blur_background: int = 0
    custom_props: Optional[Dict[str, Any]] = None


class TimelineUpdateRequest(BaseModel):
    overlays: List[OverlayCueModel]


class AutoAlignRequest(BaseModel):
    use_ai: bool = False


class CleanupRequest(BaseModel):
    enabled: bool = True
    silence_threshold_sec: float = 0.7
    include_soft: bool = False


class ProReelsConfigRequest(BaseModel):
    caption_style: str = "karaoke"
    accent_color: str = "#EA4300"
    hook_enabled: bool = False
    hook_top: str = "The $0 video editor"
    hook_bottom: str = "Autumn Studio"
    hook_duration_sec: float = 2.5
    studio_sound: bool = False
    dynamic_split_50_50: bool = False
    smart_zoom: bool = False


class SectionInfographicRequest(BaseModel):
    start_time: float
    end_time: float
    archetype: str = "auto"
    layout_archetype: str = "spotlight_pip_left"
    title: str = ""


class CropRectModel(BaseModel):
    x: int = 0
    y: int = 0
    width: int = 1920
    height: int = 1080
    frame_width: Optional[int] = None
    frame_height: Optional[int] = None
    is_cropped: Optional[bool] = None
    confidence: Optional[float] = 1.0
    detected_regions: Optional[List[str]] = None


@router.post("/upload-recording")
async def upload_screen_recording(job_id: str, file: UploadFile = File(...)):
    """Upload creator screen recording file (.mp4, .mov, .webm),
    extract audio, generate Whisper word timestamps, and align infographic cues.
    """
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    ext = Path(file.filename).suffix.lower()
    if ext not in [".mp4", ".mov", ".webm", ".mkv"]:
        raise HTTPException(status_code=400, detail="Unsupported video format. Please upload .mp4, .mov, or .webm")

    safe_filename = f"{job_id}_{Path(file.filename).name}"
    dest_path = RECORDINGS_DIR / safe_filename

    with open(dest_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        result = process_screen_recording_ingestion(
            job_id=job_id,
            uploaded_video_path=dest_path,
            original_filename=file.filename,
        )
        return {
            "status": "success",
            "recording": result["recording"],
            "transcript": result["transcript"],
            "overlays": result["overlays"],
            "crop": result.get("crop"),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to process recording: {exc}")


@router.get("/timeline")
async def get_video_timeline(job_id: str):
    """Retrieve screen recording metadata, waveform peaks, Whisper transcript, and timed infographic overlay cues."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    recording = get_video_recording(job_id)
    overlays = list_video_overlays(job_id)
    aux = get_job_transcript_and_waveform(job_id)
    transcript = aux.get("transcript", [])

    # Attach matched transcript voice_cue snippet to overlays for Studio display
    for ov in overlays:
        if not ov.get("custom_props") and transcript:
            st = float(ov.get("start_time", 0.0))
            en = st + float(ov.get("duration", 5.0))
            overlapping = [
                (seg.get("text") or "").strip()
                for seg in transcript
                if float(seg.get("end", 0.0)) >= st and float(seg.get("start", 0.0)) <= en
            ]
            if overlapping:
                ov["custom_props"] = {"voice_cue": " ".join(overlapping)[:200]}

    from services.svc_video.crop_detector import get_job_crop
    from services.svc_video.pro_reels import get_job_pro_config
    from services.svc_video.silence_cleaner import get_job_cleanup
    rec_w = int((recording or {}).get("width") or 1920)
    rec_h = int((recording or {}).get("height") or 1080)
    crop_box = get_job_crop(job_id, default_w=rec_w, default_h=rec_h)
    cleanup_data = get_job_cleanup(job_id)
    pro_config = get_job_pro_config(job_id)

    return {
        "job_id": job_id,
        "has_recording": bool(recording),
        "recording": recording,
        "overlays": overlays,
        "transcript": transcript,
        "waveform": aux.get("waveform", []),
        "crop": crop_box,
        "cleanup_config": cleanup_data.get("cleanup_config", {}),
        "cleanup_plan": cleanup_data.get("cleanup_plan", {}),
        "cleaned_transcript": cleanup_data.get("cleaned_transcript", {}),
        "pro_config": pro_config,
    }


@router.post("/auto-crop")
async def auto_crop_video_recording(job_id: str):
    """Run deterministic computer-vision taskbar/icon crop detection on the job's recording."""
    from services.svc_video.crop_detector import detect_content_crop, full_frame_crop, save_job_crop

    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    recording = get_video_recording(job_id)
    if not recording or not recording.get("video_path"):
        raise HTTPException(status_code=404, detail="No video recording found for this job")

    root_dir = Path(__file__).resolve().parent.parent.parent
    vid_path = Path(recording["video_path"])
    if not vid_path.is_absolute():
        vid_path = root_dir / vid_path

    rec_w = int(recording.get("width") or 1920)
    rec_h = int(recording.get("height") or 1080)
    rec_dur = float(recording.get("duration") or 10.0)

    crop_box = detect_content_crop(vid_path, width=rec_w, height=rec_h, duration=rec_dur) if vid_path.exists() else full_frame_crop(rec_w, rec_h)
    save_job_crop(job_id, crop_box)
    return {"status": "success", "job_id": job_id, "crop": crop_box}


@router.put("/crop")
async def update_video_crop(job_id: str, req: CropRectModel):
    """Save user-adjusted content crop box for the job's recording."""
    from services.svc_video.crop_detector import normalize_crop_box, save_job_crop

    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    recording = get_video_recording(job_id)
    rec_w = int(req.frame_width or (recording or {}).get("width") or 1920)
    rec_h = int(req.frame_height or (recording or {}).get("height") or 1080)

    crop_box = normalize_crop_box(req.model_dump(), frame_w=rec_w, frame_h=rec_h)
    save_job_crop(job_id, crop_box)
    return {"status": "success", "job_id": job_id, "crop": crop_box}


@router.post("/auto-align")
async def auto_align_video_overlays(job_id: str, req: AutoAlignRequest = AutoAlignRequest()):
    """Automatically source infographics from job input/IR/transcript and align non-overlapping cues."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    recording = get_video_recording(job_id)
    recording_id = recording["id"] if recording else ""
    total_duration = float((recording or {}).get("duration") or 30.0)
    aux = get_job_transcript_and_waveform(job_id)
    transcript = aux.get("transcript", [])

    infographics = get_job_infographics(job_id, transcript_segments=transcript)
    if req.use_ai:
        cues = align_infographics_with_ai(transcript, infographics, total_duration)
    else:
        cues = align_infographics_to_transcript(transcript, infographics, total_duration)

    saved = save_video_overlays_batch(
        job_id=job_id,
        recording_id=recording_id,
        overlays=cues,
        replace_all=True,
    )
    for ov, orig in zip(saved, cues):
        if orig.get("custom_props"):
            ov["custom_props"] = orig["custom_props"]

    return {
        "status": "success",
        "job_id": job_id,
        "used_ai": req.use_ai,
        "overlays": saved,
    }


@router.put("/timeline")
async def update_video_timeline(job_id: str, req: TimelineUpdateRequest):
    """Save user modifications to infographic overlay cue timing, placement, and transitions."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    recording = get_video_recording(job_id)
    recording_id = recording["id"] if recording else ""

    overlay_dicts = [cue.model_dump() for cue in req.overlays]
    saved = save_video_overlays_batch(
        job_id=job_id,
        recording_id=recording_id,
        overlays=overlay_dicts,
        replace_all=True,
    )

    return {
        "status": "success",
        "job_id": job_id,
        "overlays": saved,
    }


@router.post("/cleanup")
async def update_video_cleanup(job_id: str, req: CleanupRequest):
    """Non-destructively compute/update silence & filler removal plan for the job's recording."""
    from services.svc_video.silence_cleaner import (
        build_cleaned_transcript,
        build_cleanup_plan,
        save_job_cleanup,
    )

    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    recording = get_video_recording(job_id)
    if not recording or not recording.get("video_path"):
        raise HTTPException(status_code=400, detail="No video recording found for this job")

    root_dir = Path(__file__).resolve().parent.parent.parent
    media_candidate = Path(recording.get("audio_path") or recording["video_path"])
    if not media_candidate.is_absolute():
        media_candidate = root_dir / media_candidate
    if not media_candidate.exists():
        vid_candidate = Path(recording["video_path"])
        media_candidate = vid_candidate if vid_candidate.is_absolute() else (root_dir / vid_candidate)

    aux = get_job_transcript_and_waveform(job_id)
    transcript = aux.get("transcript", [])
    dur = float(recording.get("duration") or 0.0)

    cleanup_config = {
        "enabled": bool(req.enabled),
        "silence_threshold_sec": max(0.1, float(req.silence_threshold_sec)),
        "include_soft": bool(req.include_soft),
    }
    cleanup_plan = build_cleanup_plan(
        duration_sec=dur,
        segments=transcript,
        media_path=media_candidate if media_candidate.exists() else None,
        silence_threshold_sec=cleanup_config["silence_threshold_sec"],
        include_soft=cleanup_config["include_soft"],
    )
    cleaned_transcript = build_cleaned_transcript(
        segments=transcript,
        keep_segments=cleanup_plan["keep_segments"],
        cut_segments=cleanup_plan["cut_segments"],
    )

    payload = {
        "cleanup_config": cleanup_config,
        "cleanup_plan": cleanup_plan,
        "cleaned_transcript": cleaned_transcript,
    }
    save_job_cleanup(job_id, payload)

    return {
        "status": "success",
        "job_id": job_id,
        **payload,
    }


@router.post("/pro-config")
async def update_video_pro_config(job_id: str, req: ProReelsConfigRequest):
    """Persist Pro Reels visual grammar, dynamic 50/50 split, hook, and Studio Sound settings."""
    from services.svc_video.pro_reels import save_job_pro_config

    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    saved = save_job_pro_config(job_id, req.model_dump())
    return {
        "status": "success",
        "job_id": job_id,
        "pro_config": saved,
    }


@router.post("/section-infographic")
async def create_section_infographic(job_id: str, req: SectionInfographicRequest):
    """Slice transcript for [start_time, end_time], generate an infographic via svc_images, and add it to V2."""
    import httpx
    from services.svc_video.transcribe_aligner import (
        extract_transcript_for_range,
        infer_archetype_from_text,
    )
    from shared.config import PORTS

    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    if float(req.end_time) <= float(req.start_time):
        raise HTTPException(status_code=400, detail="end_time must be greater than start_time")

    recording = get_video_recording(job_id)
    if not recording:
        raise HTTPException(status_code=400, detail="No video recording found for this job")

    aux = get_job_transcript_and_waveform(job_id)
    transcript = aux.get("transcript", [])
    section_text = extract_transcript_for_range(transcript, req.start_time, req.end_time)
    if not section_text and transcript:
        section_text = extract_transcript_for_range(
            transcript,
            max(0.0, float(req.start_time) - 2.0),
            float(req.end_time) + 2.0,
        )
    if not section_text:
        section_text = str(job.get("transcript") or job.get("source_value") or "").strip()[:600]
    if not section_text:
        raise HTTPException(status_code=400, detail="No transcript speech found in the selected time range")

    chosen_archetype = (req.archetype or "auto").strip().lower()
    if chosen_archetype == "auto":
        chosen_archetype = infer_archetype_from_text(section_text)

    img_url = f"http://127.0.0.1:{PORTS['svc_images']}/infographics/generate-standalone"
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                img_url,
                json={
                    "topic": section_text[:600],
                    "archetype": chosen_archetype,
                    "title": (req.title or "").strip() or section_text[:60],
                    "caption": section_text[:140],
                },
            )
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail=f"svc_images error: {resp.text}")
        img_data = resp.json()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to generate section infographic: {exc}")

    existing_overlays = list_video_overlays(job_id)
    new_cue = {
        "infographic_index": len(existing_overlays),
        "title": img_data.get("title") or section_text[:50],
        "archetype": img_data.get("archetype") or chosen_archetype,
        "svg_code": "",
        "image_path": img_data.get("image_path") or "",
        "start_time": round(float(req.start_time), 2),
        "duration": round(max(1.0, float(req.end_time) - float(req.start_time)), 2),
        "layout_archetype": req.layout_archetype or "spotlight_pip_left",
        "position_x": 50.0,
        "position_y": 50.0,
        "scale": 1.0,
        "transition": "fade_in_scale",
        "dim_background": 0.5,
        "blur_background": 0,
        "custom_props": {"voice_cue": section_text[:200]},
    }
    saved_overlays = save_video_overlays_batch(
        job_id=job_id,
        recording_id=recording["id"],
        overlays=[*existing_overlays, new_cue],
        replace_all=True,
    )

    return {
        "status": "success",
        "job_id": job_id,
        "section_text": section_text,
        "overlay": saved_overlays[-1] if saved_overlays else new_cue,
        "overlays": saved_overlays,
    }


@router.get("/stream")
async def stream_recording_video(job_id: str):
    """Stream uploaded recording video for HTML5 video player."""
    recording = get_video_recording(job_id)
    if not recording or not recording.get("video_path"):
        raise HTTPException(status_code=404, detail="No video recording found for this job")

    root_dir = Path(__file__).resolve().parent.parent.parent
    video_path = Path(recording["video_path"])
    if not video_path.is_absolute():
        video_path = root_dir / video_path

    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Video file does not exist on disk")

    media_type = "video/mp4"
    if video_path.suffix.lower() == ".webm":
        media_type = "video/webm"
    elif video_path.suffix.lower() == ".mov":
        media_type = "video/quicktime"

    return FileResponse(path=str(video_path), media_type=media_type)


@router.post("/export")
async def export_video_with_overlays(
    job_id: str,
    aspect_ratio: str = Query("16:9"),
    burn_subtitles: bool = Query(True),
    enable_sfx: bool = Query(True),
):
    """Composite timed infographic overlays onto recording using FFmpeg and return download URL."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    recording = get_video_recording(job_id)
    if not recording:
        raise HTTPException(status_code=400, detail="Cannot export video: No screen recording uploaded yet")

    try:
        output_file = composite_video_with_overlays(
            job_id,
            aspect_ratio=aspect_ratio,
            burn_subtitles=burn_subtitles,
            enable_sfx=enable_sfx,
        )
        root_dir = Path(__file__).resolve().parent.parent.parent
        job_dir = root_dir / "data" / "jobs" / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(output_file, job_dir / "video.mp4")

        ts = int(datetime.now(timezone.utc).timestamp())
        return {
            "status": "success",
            "job_id": job_id,
            "aspect_ratio": aspect_ratio,
            "burn_subtitles": burn_subtitles,
            "enable_sfx": enable_sfx,
            "filename": output_file.name,
            "download_url": f"/api/jobs/{job_id}/video/download?aspect_ratio={aspect_ratio}&burn_subtitles={str(burn_subtitles).lower()}&enable_sfx={str(enable_sfx).lower()}&t={ts}",
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Video composition failed: {exc}")


@router.get("/download")
async def download_composited_video(
    job_id: str,
    aspect_ratio: str = Query("16:9"),
    burn_subtitles: bool = Query(True),
    enable_sfx: bool = Query(True),
    force_render: bool = Query(False),
):
    """Download finalized MP4 with baked-in infographic overlays."""
    root_dir = Path(__file__).resolve().parent.parent.parent
    safe_ratio = "16x9" if aspect_ratio == "16:9" else "9x16"
    expected_file = root_dir / "data" / "rendered_videos" / f"autumn_{job_id[:8]}_{safe_ratio}.mp4"

    if force_render or not expected_file.exists():
        # Render on-demand if not already generated
        try:
            expected_file = composite_video_with_overlays(
                job_id,
                aspect_ratio=aspect_ratio,
                burn_subtitles=burn_subtitles,
                enable_sfx=enable_sfx,
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Failed to generate video: {exc}")

    download_name = f"autumn_video_{aspect_ratio.replace(':', 'x')}.mp4"
    return FileResponse(
        path=str(expected_file),
        media_type="video/mp4",
        filename=download_name,
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@router.get("/available-assets")
async def get_available_diagram_assets(job_id: str):
    """Scan and list all infographic and carousel diagram assets generated for this job."""
    root_dir = Path(__file__).resolve().parent.parent.parent
    job_dir = root_dir / "data" / "jobs" / job_id
    assets = []

    try:
        if job_dir.exists():
            # Infographics
            for p in sorted(job_dir.glob("infographic_*.png")):
                idx_match = re.search(r"infographic_(\d+)\.png", p.name)
                idx = int(idx_match.group(1)) if idx_match else len(assets) + 1
                rel_posix = p.relative_to(root_dir).as_posix()
                assets.append({
                    "id": f"infog_{p.stem}",
                    "title": f"Infographic Diagram #{idx}",
                    "archetype": "architecture",
                    "file_path": rel_posix,
                    "preview_url": f"/api/jobs/{job_id}/video/asset-preview?path={rel_posix}",
                    "source": "infographics",
                })

            # Carousel slides
            for folder in ["carousel_linkedin", "carousel_instagram", "carousel_x"]:
                c_dir = job_dir / folder
                if c_dir.exists():
                    for s in sorted(c_dir.glob("slide_*.png")):
                        s_rel_posix = s.relative_to(root_dir).as_posix()
                        assets.append({
                            "id": f"{folder}_{s.stem}",
                            "title": f"{folder.replace('_', ' ').title()} - {s.stem.replace('_', ' ').title()}",
                            "archetype": "carousel_slide",
                            "file_path": s_rel_posix,
                            "preview_url": f"/api/jobs/{job_id}/video/asset-preview?path={s_rel_posix}",
                            "source": folder,
                        })
    except Exception as e:
        # Log and fall back to presets gracefully
        pass

    # Built-in archetype cards when standalone job
    presets = [
        ("sample_topo", "Decoupled Knowledge Graph Architecture", "topology"),
        ("sample_flow", "Event-Driven Worker Topology", "flowchart"),
        ("sample_pipe", "High-Throughput Ingestion Pipeline", "pipeline"),
        ("sample_matrix", "Consensus Decision Matrix", "decision_matrix"),
        ("sample_metrics", "P99 Latency & Performance Breakdown", "metrics_callout"),
    ]
    for s_id, s_title, s_arch in presets:
        assets.append({
            "id": s_id,
            "title": s_title,
            "archetype": s_arch,
            "file_path": "",
            "preview_url": "",
            "source": "template_presets",
        })

    return {
        "job_id": job_id,
        "assets": assets,
    }


@router.get("/asset-preview")
async def get_diagram_asset_preview(path: str = Query(...)):
    """Serve image preview of a diagram asset."""
    root_dir = Path(__file__).resolve().parent.parent.parent
    safe_path = (root_dir / path).resolve()
    if not safe_path.exists() or not str(safe_path).startswith(str(root_dir)):
        raise HTTPException(status_code=404, detail="Asset not found")
    return FileResponse(str(safe_path), media_type="image/png")


