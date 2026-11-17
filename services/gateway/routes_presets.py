"""Gateway API routes for configuration presets management."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from shared.queries_presets import (
    create_preset,
    delete_preset,
    get_preset,
    get_preset_by_name,
    list_presets,
    set_default_preset,
    update_preset,
)

router = APIRouter(prefix="/api/presets", tags=["presets"])


class PresetCreatePayload(BaseModel):
    name: str = Field(..., min_length=2, max_length=60, description="Unique preset name")
    description: Optional[str] = Field(default="", max_length=250)
    is_default: Optional[bool] = Field(default=False)
    formats: Optional[List[str]] = Field(default=["blog", "carousel", "video"])
    templates: Optional[Dict[str, str]] = Field(default_factory=dict)
    target_channels: Optional[List[str]] = Field(default=["instagram", "linkedin"])
    image_method: Optional[str] = Field(default="code_rendered")
    include_infographics: Optional[bool] = Field(default=True)
    infographic_count: Optional[str] = Field(default="auto")
    brand_name: Optional[str] = Field(default="")
    brand_handle: Optional[str] = Field(default="")
    brand_hashtags: Optional[str] = Field(default="")


class PresetUpdatePayload(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=60)
    description: Optional[str] = Field(default=None, max_length=250)
    is_default: Optional[bool] = None
    formats: Optional[List[str]] = None
    templates: Optional[Dict[str, str]] = None
    target_channels: Optional[List[str]] = None
    image_method: Optional[str] = None
    include_infographics: Optional[bool] = None
    infographic_count: Optional[str] = None
    brand_name: Optional[str] = None
    brand_handle: Optional[str] = None
    brand_hashtags: Optional[str] = None


@router.get("")
def api_list_presets():
    """List all saved configuration presets."""
    return {"presets": list_presets()}


@router.get("/{preset_id}")
def api_get_preset(preset_id: str):
    """Retrieve a single preset by ID."""
    preset = get_preset(preset_id)
    if not preset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Preset '{preset_id}' not found",
        )
    return preset


@router.post("", status_code=status.HTTP_201_CREATED)
def api_create_preset(payload: PresetCreatePayload):
    """Save a new configuration preset."""
    clean_name = payload.name.strip()
    if not clean_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Preset name cannot be blank",
        )

    existing = get_preset_by_name(clean_name)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A preset named '{clean_name}' already exists. Choose a different name or edit the existing preset.",
        )

    preset = create_preset(
        name=clean_name,
        description=payload.description or "",
        is_default=bool(payload.is_default),
        formats=payload.formats or ["blog", "carousel", "video"],
        templates=payload.templates or {},
        target_channels=payload.target_channels or ["instagram", "linkedin"],
        image_method=payload.image_method or "code_rendered",
        include_infographics=True if payload.include_infographics is None else bool(payload.include_infographics),
        brand_name=payload.brand_name or "",
        brand_handle=payload.brand_handle or "",
        brand_hashtags=payload.brand_hashtags or "",
        infographic_count=payload.infographic_count or "auto",
    )
    return preset


@router.put("/{preset_id}")
def api_update_preset(preset_id: str, payload: PresetUpdatePayload):
    """Update an existing configuration preset."""
    existing = get_preset(preset_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Preset '{preset_id}' not found",
        )

    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        clean_name = data["name"].strip()
        same_name = get_preset_by_name(clean_name)
        if same_name and same_name["id"] != preset_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Another preset named '{clean_name}' already exists",
            )
        data["name"] = clean_name

    updated = update_preset(preset_id, data)
    return updated


@router.delete("/{preset_id}")
def api_delete_preset(preset_id: str):
    """Delete a configuration preset."""
    existing = get_preset(preset_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Preset '{preset_id}' not found",
        )

    success = delete_preset(preset_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete preset",
        )
    return {"status": "deleted", "preset_id": preset_id}


@router.post("/{preset_id}/default")
def api_set_default_preset(preset_id: str):
    """Set a preset as the system default."""
    existing = get_preset(preset_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Preset '{preset_id}' not found",
        )

    updated = set_default_preset(preset_id)
    return updated
