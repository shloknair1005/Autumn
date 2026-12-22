"""Video generation service entrypoint and routes."""

import shutil
from pathlib import Path
from typing import Any, Dict, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from services.svc_video.compositor import composite_video_with_overlays
from services.svc_video.pipeline import run_video_pipeline
from services.svc_video.transcribe_aligner import process_screen_recording_ingestion
from shared.queries_video import get_video_recording

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
UPLOADS_DIR = ROOT_DIR / "data" / "uploads"
RECORDINGS_DIR = ROOT_DIR / "data" / "recordings"
JOBS_DIR = ROOT_DIR / "data" / "jobs"
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv"}

app = FastAPI(title="svc-video")


def _find_uploaded_recording(job_id: str) -> Optional[Path]:
    job_upload_dir = UPLOADS_DIR / job_id
    if not job_upload_dir.exists():
        return None
    for candidate in sorted(job_upload_dir.iterdir()):
        if candidate.is_file() and candidate.suffix.lower() in VIDEO_EXTS:
            return candidate
    return None


class VideoRenderRequest(BaseModel):
    job_id: str
    transcript: str
    template_id: Optional[str] = Field(default="explainer")
    options: Optional[Dict[str, Any]] = None


@app.get("/health")
def health():
    return {"service": "svc-video", "ok": True}


@app.post("/render")
def render(req: VideoRenderRequest):
    try:
        existing_rec = get_video_recording(req.job_id)
        uploaded_rec = _find_uploaded_recording(req.job_id)

        if existing_rec or uploaded_rec:
            if not existing_rec and uploaded_rec is not None:
                RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
                dest_path = RECORDINGS_DIR / f"{req.job_id}_{uploaded_rec.name}"
                if not dest_path.exists():
                    shutil.copy2(uploaded_rec, dest_path)
                process_screen_recording_ingestion(
                    job_id=req.job_id,
                    uploaded_video_path=dest_path,
                    original_filename=uploaded_rec.name,
                )

            opts = req.options or {}
            aspect_ratio = opts.get("aspect_ratio") or "16:9"
            output_mp4 = composite_video_with_overlays(
                req.job_id,
                aspect_ratio=aspect_ratio,
                burn_subtitles=bool(opts.get("burn_subtitles", True)),
                enable_sfx=bool(opts.get("enable_sfx", True)),
            )

            job_dir = JOBS_DIR / req.job_id
            job_dir.mkdir(parents=True, exist_ok=True)
            job_video_path = job_dir / "video.mp4"
            shutil.copy2(output_mp4, job_video_path)

            return {
                "status": "complete",
                "mode": "studio_recording",
                "video_path": str(job_video_path),
                "reflection_summary": "Composited uploaded evidence recording with Video Studio overlays.",
            }

        result = run_video_pipeline(
            job_id=req.job_id,
            transcript=req.transcript,
            template_id=req.template_id or "explainer",
            opts=req.options or {},
        )
        return result
    except ValueError as ve:
        if "Unknown video template" in str(ve):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(ve),
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(ve),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Video generation error: {str(e)}",
        )
