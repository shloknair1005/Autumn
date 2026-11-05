"""Video generation service entrypoint and routes."""

from typing import Any, Dict, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from services.svc_video.pipeline import run_video_pipeline

app = FastAPI(title="svc-video")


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
