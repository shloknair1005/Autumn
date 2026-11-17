"""Gateway routes for listing, extracting (from URL/text), and managing custom templates."""

from typing import Any, Dict, Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from shared.queries_content import (
    create_custom_template,
    delete_custom_template,
    get_template,
    get_template_by_name,
    list_templates,
    update_custom_template,
)
from shared.template_extractor import (
    ALLOWED_BASE_TEMPLATES,
    BlockedSourceError,
    DEFAULT_BASE_TEMPLATE,
    UnsafeURLError,
    extract_template_from_post,
)

router = APIRouter(prefix="/api/templates", tags=["templates"])


class ExtractTemplateRequest(BaseModel):
    format: str = Field(default="blog", description="Target format: blog | carousel | video")
    url: Optional[str] = Field(default=None, description="Public URL to reference post")
    raw_text: Optional[str] = Field(default=None, description="Optional fallback post text or HTML")


class CreateTemplateRequest(BaseModel):
    format: str = Field(..., description="Target format: blog | carousel | video")
    name: str = Field(..., min_length=2, max_length=60)
    body: str = Field(..., min_length=10, max_length=4000)
    base_template_id: Optional[str] = Field(default=None)
    source_url: Optional[str] = Field(default="")
    structure_spec: Optional[Dict[str, Any]] = Field(default_factory=dict)
    theme_config: Optional[Dict[str, Any]] = Field(default_factory=dict)


class UpdateTemplateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=60)
    body: Optional[str] = Field(default=None, min_length=10, max_length=4000)
    base_template_id: Optional[str] = None
    structure_spec: Optional[Dict[str, Any]] = None
    theme_config: Optional[Dict[str, Any]] = None


@router.get("/{format_type}")
def api_list_templates(format_type: str):
    """List built-in and custom templates for a given format."""
    fmt = format_type.lower().strip()
    if fmt not in ALLOWED_BASE_TEMPLATES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported format '{format_type}'. Allowed: {list(ALLOWED_BASE_TEMPLATES.keys())}",
        )
    return {"templates": list_templates(format_filter=fmt)}


@router.post("/extract")
def api_extract_template(payload: ExtractTemplateRequest):
    """Analyze a reference post link or pasted text and return a reviewable template blueprint."""
    fmt = (payload.format or "blog").lower().strip()
    if fmt not in ALLOWED_BASE_TEMPLATES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported format '{payload.format}'. Allowed: {list(ALLOWED_BASE_TEMPLATES.keys())}",
        )

    try:
        preview = extract_template_from_post(
            target_format=fmt,
            url=payload.url,
            raw_text=payload.raw_text,
        )
        return preview
    except UnsafeURLError as ue:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ue))
    except BlockedSourceError as be:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(be))
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ve))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Template extraction error: {str(e)}",
        )


@router.post("", status_code=status.HTTP_201_CREATED)
def api_create_custom_template(payload: CreateTemplateRequest):
    """Persist a reviewed custom template into SQLite templates."""
    fmt = payload.format.lower().strip()
    if fmt not in ALLOWED_BASE_TEMPLATES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported format '{payload.format}'. Allowed: {list(ALLOWED_BASE_TEMPLATES.keys())}",
        )

    clean_name = payload.name.strip()
    if not clean_name:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Template name cannot be blank.")

    if get_template_by_name(fmt, clean_name):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A {fmt} template named '{clean_name}' already exists.",
        )

    base_id = (payload.base_template_id or DEFAULT_BASE_TEMPLATE[fmt]).strip().lower()
    if base_id not in ALLOWED_BASE_TEMPLATES[fmt]:
        base_id = DEFAULT_BASE_TEMPLATE[fmt]

    created = create_custom_template(
        format_type=fmt,
        name=clean_name,
        body=payload.body.strip(),
        base_template_id=base_id,
        source_url=(payload.source_url or "").strip(),
        structure_spec=payload.structure_spec or {},
        theme_config=payload.theme_config or {},
    )
    return created


@router.put("/{format_type}/{template_id}")
def api_update_custom_template(format_type: str, template_id: str, payload: UpdateTemplateRequest):
    """Update an existing custom template."""
    fmt = format_type.lower().strip()
    existing = get_template(template_id, format_type=fmt)
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Template '{template_id}' not found")
    if not existing.get("is_custom"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Built-in templates cannot be modified.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"]:
        other = get_template_by_name(fmt, updates["name"])
        if other and other["id"] != template_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Another {fmt} template named '{updates['name']}' already exists.",
            )

    updated = update_custom_template(fmt, template_id, updates)
    return updated


@router.delete("/{format_type}/{template_id}")
def api_delete_custom_template(format_type: str, template_id: str):
    """Delete a custom template (built-in templates are protected)."""
    fmt = format_type.lower().strip()
    existing = get_template(template_id, format_type=fmt)
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Template '{template_id}' not found")
    if not existing.get("is_custom"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Built-in templates cannot be deleted.",
        )

    delete_custom_template(fmt, template_id)
    return {"status": "deleted", "id": template_id, "format": fmt}
