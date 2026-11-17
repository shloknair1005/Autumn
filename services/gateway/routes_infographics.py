"""Gateway API routes for Infographics Studio and Visual Showcase."""

import logging
from pathlib import Path
from typing import Any, Dict, Optional
import httpx
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from shared.config import PORTS
from services.svc_images.showcase_catalog import get_or_render_showcase_items, get_showcase_image_path
from services.svc_images.standalone_synthesizer import synthesize_diagram_spec
from services.svc_images.infographics import render_infographic

logger = logging.getLogger("gateway.routes_infographics")
router = APIRouter(prefix="/api/infographics", tags=["infographics"])


class GenerateDiagramPayload(BaseModel):
    topic: str = Field(..., min_length=2, description="Topic or prompt for diagram generation")
    archetype: str = Field(default="flowchart", description="Visual diagram archetype")
    title: Optional[str] = None
    caption: Optional[str] = None
    spec: Optional[Dict[str, Any]] = None


@router.get("/showcase")
def api_get_showcase(include_base64: bool = True):
    """Retrieve curated showcase gallery items across all archetypes."""
    url = f"http://127.0.0.1:{PORTS['svc_images']}/infographics/showcase?include_base64={str(include_base64).lower()}"
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(url)
            if resp.status_code == 200:
                return resp.json()
    except Exception as e:
        logger.info(f"Gateway direct fallback for showcase catalog: {e}")

    # Fallback to direct call
    items = get_or_render_showcase_items(include_base64=include_base64)
    return {"items": items, "total": len(items)}


@router.get("/showcase/image/{item_id}")
def api_get_showcase_image(item_id: str):
    """Serve a showcase diagram PNG file directly."""
    img_path = get_showcase_image_path(item_id)
    if not img_path or not img_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Showcase image '{item_id}' not found.",
        )
    return FileResponse(str(img_path), media_type="image/png")


@router.post("/generate")
def api_generate_diagram(payload: GenerateDiagramPayload):
    """Generate a standalone diagram on any topic and archetype in seconds."""
    url = f"http://127.0.0.1:{PORTS['svc_images']}/infographics/generate-standalone"
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, json=payload.model_dump())
            if resp.status_code == 200:
                return resp.json()
            elif resp.status_code == 422:
                raise HTTPException(status_code=422, detail=resp.json().get("detail", "Validation error"))
    except HTTPException:
        raise
    except Exception as e:
        logger.info(f"Gateway direct fallback for standalone diagram generation: {e}")

    # Fallback to direct Python generation
    archetype = (payload.archetype or "flowchart").lower().strip()
    valid_types = {
        "stats", "process", "comparison", "takeaway",
        "pipeline", "anti_pattern_vs_solution", "decision_matrix", "metrics_callout",
        "layered_architecture", "flywheel_loop", "primitives_grid", "hub_and_spoke",
        "evolution_roadmap", "quadrant_matrix",
        "flowchart", "narrative_story",
    }
    if archetype not in valid_types:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid archetype '{archetype}'. Must be one of: {', '.join(sorted(list(valid_types)))}.",
        )

    spec = payload.spec or synthesize_diagram_spec(
        topic=payload.topic,
        archetype=archetype,
        title=payload.title,
        caption=payload.caption,
    )

    import uuid
    import base64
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
            "archetype": archetype,
            "title": spec.get("title", payload.topic),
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
