"""Images service entrypoint and rendering endpoints."""

import base64
import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from shared.config import DATA_DIR
from shared.queries_content import append_content_files, get_content
from services.svc_images.ai import render_deck_ai
from services.svc_images.infographics import render_infographic
from services.svc_images.render import render_deck_code, render_video_frame, rerender_carousel_slides
from services.svc_images.showcase_catalog import get_or_render_showcase_items, get_showcase_image_path
from services.svc_images.standalone_synthesizer import synthesize_diagram_spec

app = FastAPI(title="svc-images")


class StandaloneGenerateRequest(BaseModel):
    topic: str
    archetype: str = "flowchart"
    title: Optional[str] = None
    caption: Optional[str] = None
    spec: Optional[Dict[str, Any]] = None


class ImageRenderRequest(BaseModel):
    job_id: str
    content_id: Optional[str] = None
    channel: Optional[str] = None
    method: str = Field(default="code_rendered", description="code_rendered | ai")


class FrameRequest(BaseModel):
    job_id: str
    n: int
    title: str
    narration: str


class InfographicRequest(BaseModel):
    job_id: str
    index: int = 1
    type: str = Field(
        default="takeaway",
        description="pipeline | anti_pattern_vs_solution | decision_matrix | metrics_callout | layered_architecture | flywheel_loop | primitives_grid | hub_and_spoke | evolution_roadmap | quadrant_matrix | flowchart | narrative_story | stats | process | comparison | takeaway",
    )
    title: str
    caption: Optional[str] = ""
    items: Optional[List[Dict[str, Any]]] = None
    template: Optional[str] = "classic"
    method: Optional[str] = "code_rendered"
    layers: Optional[List[Dict[str, Any]]] = None
    anti_pattern: Optional[Dict[str, Any]] = None
    solution: Optional[Dict[str, Any]] = None
    nodes: Optional[List[Dict[str, Any]]] = None
    metrics: Optional[List[Dict[str, Any]]] = None
    tiers: Optional[List[Dict[str, Any]]] = None
    pillars: Optional[List[Dict[str, Any]]] = None
    inputs: Optional[List[Dict[str, Any]]] = None
    hub: Optional[Dict[str, Any]] = None
    outputs: Optional[List[Dict[str, Any]]] = None
    stages: Optional[List[Dict[str, Any]]] = None
    steps: Optional[List[Dict[str, Any]]] = None
    decision_gate: Optional[Dict[str, Any]] = None
    paths: Optional[Dict[str, Any]] = None
    chapters: Optional[List[Dict[str, Any]]] = None
    milestones: Optional[List[Dict[str, Any]]] = None
    quote: Optional[str] = None
    quadrants: Optional[Dict[str, Any]] = None
    x_axis: Optional[Dict[str, str]] = None
    y_axis: Optional[Dict[str, str]] = None
    center_label: Optional[str] = None
    foundation_label: Optional[str] = None


@app.get("/health")
def health():
    return {"service": "svc-images", "ok": True}


@app.get("/infographics/showcase")
def get_showcase_endpoint(include_base64: bool = True):
    """Return the curated showcase catalog of high-resolution diagrams across all archetypes."""
    try:
        items = get_or_render_showcase_items(include_base64=include_base64)
        return {"items": items, "total": len(items)}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load showcase gallery: {str(e)}",
        )


@app.get("/infographics/showcase/image/{item_id}")
def get_showcase_image_endpoint(item_id: str):
    """Serve a showcase diagram PNG image file directly."""
    img_path = get_showcase_image_path(item_id)
    if not img_path or not img_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Showcase image '{item_id}' not found.",
        )
    return FileResponse(str(img_path), media_type="image/png")


@app.post("/infographics/generate-standalone")
def generate_standalone_infographic_endpoint(req: StandaloneGenerateRequest):
    """Generate a standalone publication-grade diagram from a topic and archetype in seconds."""
    req_archetype = (req.archetype or "flowchart").lower().strip()
    valid_types = {
        "stats", "process", "comparison", "takeaway",
        "pipeline", "anti_pattern_vs_solution", "decision_matrix", "metrics_callout",
        "layered_architecture", "flywheel_loop", "primitives_grid", "hub_and_spoke",
        "evolution_roadmap", "quadrant_matrix",
        "flowchart", "narrative_story",
    }
    if req_archetype not in valid_types:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid archetype '{req.archetype}'. Must be one of: {', '.join(sorted(list(valid_types)))}.",
        )

    # Use supplied spec or synthesize one
    spec = req.spec or synthesize_diagram_spec(
        topic=req.topic,
        archetype=req_archetype,
        title=req.title,
        caption=req.caption,
    )

    standalone_id = f"standalone_{uuid.uuid4().hex[:10]}"
    try:
        out_path = render_infographic(
            job_id=standalone_id,
            index=1,
            **spec,
        )

        with open(out_path, "rb") as f:
            b64_data = base64.b64encode(f.read()).decode("utf-8")

        return {
            "ok": True,
            "id": standalone_id,
            "archetype": req_archetype,
            "title": spec.get("title", req.topic),
            "caption": spec.get("caption", ""),
            "spec": spec,
            "image_path": out_path,
            "data_uri": f"data:image/png;base64,{b64_data}",
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Standalone infographic generation failed: {str(e)}",
        )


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
    valid_types = {
        "stats", "process", "comparison", "takeaway",
        "pipeline", "anti_pattern_vs_solution", "decision_matrix", "metrics_callout",
        "layered_architecture", "flywheel_loop", "primitives_grid", "hub_and_spoke",
        "evolution_roadmap", "quadrant_matrix",
        "flowchart", "narrative_story",
    }
    if req_type not in valid_types:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid infographic type '{req.type}'. Must be one of: {', '.join(sorted(list(valid_types)))}.",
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
            layers=req.layers,
            anti_pattern=req.anti_pattern,
            solution=req.solution,
            nodes=req.nodes,
            metrics=req.metrics,
            tiers=req.tiers,
            pillars=req.pillars,
            inputs=req.inputs,
            hub=req.hub,
            outputs=req.outputs,
            stages=req.stages,
            steps=req.steps,
            decision_gate=req.decision_gate,
            paths=req.paths,
            chapters=req.chapters,
            milestones=req.milestones,
            quote=req.quote,
            quadrants=req.quadrants,
            x_axis=req.x_axis,
            y_axis=req.y_axis,
            center_label=req.center_label,
            foundation_label=req.foundation_label,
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

    job_dir = DATA_DIR / "jobs" / req.job_id
    if not job_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job directory not found for job {req.job_id}",
        )

    # Check for channel-specific folders
    channel_folders = [d for d in job_dir.iterdir() if d.is_dir() and d.name.startswith("carousel_")]
    all_png_paths: List[str] = []

    try:
        # If specific channel requested
        if req.channel:
            ch = req.channel.lower().strip()
            ch_dir = job_dir / f"carousel_{ch}"
            ch_json = (ch_dir / "carousel.json") if ch_dir.exists() else (job_dir / "carousel.json")
            if not ch_json.exists():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Carousel deck file not found for channel '{ch}'",
                )
            with open(ch_json, "r", encoding="utf-8") as f:
                deck_data = json.load(f)
            template = deck_data.get("template", "classic")
            pngs = render_deck_code(req.job_id, deck_data, template, channel=ch, target_dir=ch_dir)
            all_png_paths.extend(pngs)

        elif channel_folders:
            # Multi-channel folders exist: render all of them
            for ch_dir in channel_folders:
                ch = ch_dir.name.replace("carousel_", "").lower()
                ch_json = ch_dir / "carousel.json"
                if ch_json.exists():
                    with open(ch_json, "r", encoding="utf-8") as f:
                        deck_data = json.load(f)
                    template = deck_data.get("template", "classic")
                    pngs = render_deck_code(req.job_id, deck_data, template, channel=ch, target_dir=ch_dir)
                    all_png_paths.extend(pngs)

            # Also render root deck if carousel.json exists at root for legacy backward compatibility
            root_json = job_dir / "carousel.json"
            if root_json.exists():
                with open(root_json, "r", encoding="utf-8") as f:
                    root_deck = json.load(f)
                template = root_deck.get("template", "classic")
                pngs = render_deck_code(req.job_id, root_deck, template, channel="instagram", target_dir=job_dir)
                all_png_paths.extend(pngs)

        else:
            # Standard single deck at root
            root_json = job_dir / "carousel.json"
            if not root_json.exists():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Carousel deck file not found for job {req.job_id}",
                )
            with open(root_json, "r", encoding="utf-8") as f:
                deck_data = json.load(f)
            template = deck_data.get("template", "classic")
            if method == "ai":
                pngs = render_deck_ai(req.job_id, deck_data, template)
            else:
                pngs = render_deck_code(req.job_id, deck_data, template, channel="instagram", target_dir=job_dir)
            all_png_paths.extend(pngs)

        if req.content_id and all_png_paths:
            append_content_files(req.content_id, all_png_paths)

        return {
            "job_id": req.job_id,
            "content_id": req.content_id,
            "method": method,
            "files": all_png_paths,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Slide rendering failed: {str(e)}",
        )


class CarouselRerenderRequest(BaseModel):
    channel: Optional[str] = None


@app.post("/images/carousel/{job_id}/re-render")
def rerender_carousel_endpoint(job_id: str, req: Optional[CarouselRerenderRequest] = None):
    try:
        channel = req.channel if req else None
        return rerender_carousel_slides(job_id=job_id, channel=channel)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND if "not found" in str(ve).lower() else status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(ve),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to re-render carousel slides: {str(e)}",
        )
