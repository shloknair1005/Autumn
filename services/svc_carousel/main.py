"""Carousel generation service entrypoint and routes."""

from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from services.svc_carousel.pipeline import (
    run_carousel_pipeline,
    update_carousel_content,
    revert_carousel_content,
    trim_text_ai,
)

app = FastAPI(title="svc-carousel")


class RenderRequest(BaseModel):
    job_id: str
    transcript: str
    template_id: Optional[str] = Field(default="classic")
    target_channels: Optional[List[str]] = Field(default=None)
    options: Optional[Dict[str, Any]] = None


class CarouselUpdateRequest(BaseModel):
    channel: Optional[str] = Field(default="instagram")
    sync_all: Optional[bool] = Field(default=False)
    deck: Optional[Dict[str, Any]] = None
    title: Optional[str] = None
    slides: Optional[List[Dict[str, Any]]] = None
    html: Optional[str] = None


class TrimRequest(BaseModel):
    text: str
    target_reduction_pct: Optional[int] = Field(default=20)
    context: Optional[str] = Field(default="carousel_slide")


class ExportVideoRequest(BaseModel):
    channel: Optional[str] = Field(default="instagram")
    duration: Optional[float] = Field(default=6.0)
    fps: Optional[int] = Field(default=30)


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


class BatchCarouselRenderRequest(BaseModel):
    job_id: str
    transcript: str
    template_ids: Optional[List[str]] = Field(default=None)
    channel: Optional[str] = Field(default="linkedin")
    options: Optional[Dict[str, Any]] = None


@app.post("/render-draft")
def render_draft(req: RenderRequest):
    """Render a single candidate carousel draft with preview HTML."""
    from services.svc_carousel.pipeline import synthesize_carousel_draft

    try:
        channel = "linkedin"
        if req.target_channels:
            channel = req.target_channels[0]
        return synthesize_carousel_draft(
            job_id=req.job_id,
            transcript=req.transcript,
            template_id=req.template_id or "classic",
            channel=channel,
            opts=req.options or {},
        )
    except ValueError as ve:
        raise HTTPException(status_code=422, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Carousel draft generation failed: {e}")


@app.post("/generate-all-templates")
def generate_all_templates(req: BatchCarouselRenderRequest):
    """Pre-compute candidate drafts for all specified carousel templates."""
    from services.svc_carousel.pipeline import synthesize_all_carousel_drafts

    try:
        drafts = synthesize_all_carousel_drafts(
            job_id=req.job_id,
            transcript=req.transcript,
            template_ids=req.template_ids,
            channel=req.channel or "linkedin",
            opts=req.options or {},
        )
        return {"job_id": req.job_id, "format": "carousel", "drafts": drafts}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Batch carousel synthesis failed: {e}")


@app.patch("/carousel/content/{job_id}")
def update_content(job_id: str, req: CarouselUpdateRequest):
    try:
        payload = req.model_dump(exclude_unset=True)
        # If slides or title passed at top-level without explicit 'deck' wrapper
        if not payload.get("deck"):
            deck = {}
            if payload.get("title"):
                deck["title"] = payload["title"]
            if payload.get("slides"):
                deck["slides"] = payload["slides"]
            if deck:
                payload["deck"] = deck
        return update_carousel_content(job_id=job_id, payload=payload)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND if "not found" in str(ve).lower() else status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(ve),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update carousel content: {str(e)}",
        )


@app.post("/carousel/content/{job_id}/revert")
def revert_content(job_id: str):
    try:
        return revert_carousel_content(job_id=job_id)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(ve),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to revert carousel content: {str(e)}",
        )


@app.post("/carousel/trim-ai")
def trim_ai(req: TrimRequest):
    try:
        return trim_text_ai(
            text=req.text,
            target_reduction_pct=req.target_reduction_pct or 20,
            context=req.context or "carousel_slide",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to condense text with AI: {str(e)}",
        )


@app.post("/carousel/export-video/{job_id}")
def export_video(job_id: str, req: Optional[ExportVideoRequest] = None):
    try:
        from services.svc_carousel.export_video import export_one_pager_video_loop
        ch = req.channel if req and req.channel else "instagram"
        dur = req.duration if req and req.duration else 6.0
        fps = req.fps if req and req.fps else 30
        return export_one_pager_video_loop(job_id=job_id, channel=ch, duration=dur, fps=fps)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(ve),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Video export failed: {str(e)}",
        )
