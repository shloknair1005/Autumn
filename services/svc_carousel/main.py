"""Carousel generation service entrypoint and routes."""

from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from services.svc_carousel.pipeline import run_carousel_pipeline

app = FastAPI(title="svc-carousel")


class RenderRequest(BaseModel):
    job_id: str
    transcript: str
    template_id: Optional[str] = Field(default="classic")
    target_channels: Optional[List[str]] = Field(default=None)
    options: Optional[Dict[str, Any]] = None


@app.get("/health")
def health():
    return {"service": "svc-carousel", "ok": True}


@app.post("/render")
def render(req: RenderRequest):
    try:
        opts = req.options or {}
        if req.target_channels:
            opts["target_channels"] = req.target_channels

        result = run_carousel_pipeline(
            job_id=req.job_id,
            transcript=req.transcript,
            template_id=req.template_id or "classic",
            opts=opts,
        )
        return result
    except ValueError as ve:
        if "Unknown carousel template" in str(ve):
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
            detail=f"Carousel generation error: {str(e)}",
        )
