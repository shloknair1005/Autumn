"""Images service entrypoint and rendering endpoints."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from shared.config import DATA_DIR
from shared.queries_content import append_content_files, get_content
from services.svc_images.ai import render_deck_ai
from services.svc_images.infographics import render_infographic
from services.svc_images.render import render_deck_code, render_video_frame

app = FastAPI(title="svc-images")


class ImageRenderRequest(BaseModel):
    job_id: str
    content_id: Optional[str] = None
    method: str = Field(default="code_rendered", description="code_rendered | ai")


class FrameRequest(BaseModel):
    job_id: str
    n: int
    title: str
    narration: str


class InfographicRequest(BaseModel):
    job_id: str
    index: int = 1
    type: str = Field(default="takeaway", description="stats | process | comparison | takeaway")
    title: str
    caption: Optional[str] = ""
    items: Optional[List[Dict[str, Any]]] = None
    template: Optional[str] = "classic"
    method: Optional[str] = "code_rendered"


@app.get("/health")
def health():
    return {"service": "svc-images", "ok": True}


@app.post("/frame")
def frame_endpoint(req: FrameRequest):
    frame_path = render_video_frame(
        job_id=req.job_id,
        n=req.n,
        title=req.title,
        narration=req.narration,
    )
    return {"frame_path": frame_path}


@app.post("/infographic")
def infographic_endpoint(req: InfographicRequest):
    req_type = (req.type or "takeaway").lower().strip()
    if req_type not in ["stats", "process", "comparison", "takeaway"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid infographic type '{req.type}'. Must be one of: stats, process, comparison, takeaway.",
        )

    try:
        path = render_infographic(
            job_id=req.job_id,
            index=req.index,
            infog_type=req_type,
            title=req.title,
            caption=req.caption or "",
            items=req.items,
            template=req.template or "classic",
            method=req.method or "code_rendered",
        )
        return {
            "infographic_path": path,
            "type": req_type,
            "index": req.index,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Infographic rendering failed: {str(e)}",
        )


@app.post("/render")
def render(req: ImageRenderRequest):
    method = (req.method or "code_rendered").lower().strip()
    if method not in ["code_rendered", "ai"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid image rendering method '{req.method}'. Must be 'code_rendered' or 'ai'.",
        )

    deck_path = DATA_DIR / "jobs" / req.job_id / "carousel.json"
    if not deck_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Carousel deck file not found for job {req.job_id}",
        )

    with open(deck_path, "r", encoding="utf-8") as f:
        deck_data = json.load(f)

    template = deck_data.get("template", "classic")

    try:
        if method == "ai":
            png_paths = render_deck_ai(req.job_id, deck_data, template)
        else:
            png_paths = render_deck_code(req.job_id, deck_data, template)

        if req.content_id:
            append_content_files(req.content_id, png_paths)

        return {
            "job_id": req.job_id,
            "content_id": req.content_id,
            "method": method,
            "files": png_paths,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Slide rendering failed: {str(e)}",
        )
