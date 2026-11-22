"""Gateway video API endpoints for faceless screen recording ingestion,
interactive timeline cues, and video streaming.
"""

import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from services.svc_video.compositor import composite_video_with_overlays
from services.svc_video.transcribe_aligner import process_screen_recording_ingestion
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
    layout_archetype: str = "fullscreen_focus"
    position_x: float = 50.0
    position_y: float = 50.0
    scale: float = 1.0
    transition: str = "fade_in_scale"
    dim_background: float = 0.5
    blur_background: int = 0
    custom_props: Optional[Dict[str, Any]] = None


class TimelineUpdateRequest(BaseModel):
    overlays: List[OverlayCueModel]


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
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to process recording: {exc}")


@router.get("/timeline")
async def get_video_timeline(job_id: str):
    """Retrieve screen recording metadata and timed infographic overlay cues."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    recording = get_video_recording(job_id)
    overlays = list_video_overlays(job_id)

    return {
        "job_id": job_id,
        "has_recording": bool(recording),
        "recording": recording,
        "overlays": overlays,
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
async def export_video_with_overlays(job_id: str, aspect_ratio: str = Query("16:9")):
    """Composite timed infographic overlays onto recording using FFmpeg and return download URL."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    recording = get_video_recording(job_id)
    if not recording:
        raise HTTPException(status_code=400, detail="Cannot export video: No screen recording uploaded yet")

    try:
        output_file = composite_video_with_overlays(job_id, aspect_ratio=aspect_ratio)
        ts = int(datetime.now(timezone.utc).timestamp())
        return {
            "status": "success",
            "job_id": job_id,
            "aspect_ratio": aspect_ratio,
            "filename": output_file.name,
            "download_url": f"/api/jobs/{job_id}/video/download?aspect_ratio={aspect_ratio}&t={ts}",
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Video composition failed: {exc}")


@router.get("/download")
async def download_composited_video(
    job_id: str,
    aspect_ratio: str = Query("16:9"),
    force_render: bool = Query(False),
):
    """Download finalized MP4 with baked-in infographic overlays."""
    root_dir = Path(__file__).resolve().parent.parent.parent
    safe_ratio = "16x9" if aspect_ratio == "16:9" else "9x16"
    expected_file = root_dir / "data" / "rendered_videos" / f"autumn_{job_id[:8]}_{safe_ratio}.mp4"

    if force_render or not expected_file.exists():
        # Render on-demand if not already generated
        try:
            expected_file = composite_video_with_overlays(job_id, aspect_ratio=aspect_ratio)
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

