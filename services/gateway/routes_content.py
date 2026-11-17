"""Gateway routes for interactive content editing, rollback, AI auto-trim, and image sync."""

from typing import Any, Dict, Optional
import httpx
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from shared.config import PORTS
from shared.queries_jobs import get_job

router = APIRouter(tags=["content_editing"])


class BlogUpdatePayload(BaseModel):
    title: Optional[str] = None
    subtitle: Optional[str] = None
    tldr: Optional[str] = None
    reading_time: Optional[str] = None
    sections: Optional[list] = None
    tags: Optional[list] = None
    template_id: Optional[str] = None
    draft: Optional[Dict[str, Any]] = None


class CarouselUpdatePayload(BaseModel):
    channel: Optional[str] = Field(default="instagram")
    sync_all: Optional[bool] = Field(default=False)
    rerender_images: Optional[bool] = Field(default=False)
    deck: Optional[Dict[str, Any]] = None
    title: Optional[str] = None
    slides: Optional[list] = None
    html: Optional[str] = None


class TrimAIPayload(BaseModel):
    text: str
    target_reduction_pct: Optional[int] = Field(default=20)
    context: Optional[str] = Field(default="general")


class RerenderImagesPayload(BaseModel):
    channel: Optional[str] = None


class ExportVideoPayload(BaseModel):
    channel: Optional[str] = Field(default="instagram")
    duration: Optional[float] = Field(default=6.0)
    fps: Optional[int] = Field(default=30)


@router.patch("/api/jobs/{job_id}/content/blog")
async def api_update_blog_content(job_id: str, payload: BlogUpdatePayload):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")

    url = f"http://127.0.0.1:{PORTS['svc_blog']}/blog/content/{job_id}"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.patch(url, json=payload.model_dump(exclude_unset=True))
        if resp.status_code != 200:
            raise HTTPException(status_code=resp.status_code, detail=resp.json().get("detail", "Blog update failed"))
        return resp.json()
    except httpx.RequestError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"svc_blog unreachable: {e}")


@router.patch("/api/jobs/{job_id}/content/carousel")
async def api_update_carousel_content(job_id: str, payload: CarouselUpdatePayload):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")

    req_data = payload.model_dump(exclude_unset=True)
    rerender_images = bool(req_data.pop("rerender_images", False))

    url = f"http://127.0.0.1:{PORTS['svc_carousel']}/carousel/content/{job_id}"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.patch(url, json=req_data)
        if resp.status_code != 200:
            raise HTTPException(status_code=resp.status_code, detail=resp.json().get("detail", "Carousel update failed"))

        result = resp.json()
        result["images_rerendered"] = False

        if rerender_images:
            images_url = f"http://127.0.0.1:{PORTS['svc_images']}/images/carousel/{job_id}/re-render"
            ch = req_data.get("channel") if not req_data.get("sync_all") else None
            async with httpx.AsyncClient(timeout=60.0) as img_client:
                img_resp = await img_client.post(images_url, json={"channel": ch})
            if img_resp.status_code == 200:
                result["images_rerendered"] = True
                result["image_sync"] = img_resp.json()

        return result
    except httpx.RequestError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Downstream service unreachable: {e}")


@router.post("/api/jobs/{job_id}/content/{format_type}/revert")
async def api_revert_content(job_id: str, format_type: str):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")

    if format_type == "blog":
        url = f"http://127.0.0.1:{PORTS['svc_blog']}/blog/content/{job_id}/revert"
    elif format_type == "carousel":
        url = f"http://127.0.0.1:{PORTS['svc_carousel']}/carousel/content/{job_id}/revert"
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Revert is not supported for format '{format_type}'",
        )

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url)
        if resp.status_code != 200:
            raise HTTPException(status_code=resp.status_code, detail=resp.json().get("detail", "Revert failed"))
        return resp.json()
    except httpx.RequestError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Service unreachable: {e}")


@router.post("/api/jobs/{job_id}/content/trim-ai")
async def api_trim_ai(job_id: str, payload: TrimAIPayload):
    url = f"http://127.0.0.1:{PORTS['svc_blog']}/blog/trim-ai"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, json=payload.model_dump())
        if resp.status_code != 200:
            raise HTTPException(status_code=resp.status_code, detail=resp.json().get("detail", "AI trim failed"))
        return resp.json()
    except httpx.RequestError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Service unreachable: {e}")


@router.post("/api/jobs/{job_id}/content/carousel/re-render-images")
async def api_rerender_carousel_images(job_id: str, payload: Optional[RerenderImagesPayload] = None):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")

    url = f"http://127.0.0.1:{PORTS['svc_images']}/images/carousel/{job_id}/re-render"
    req_json = {"channel": payload.channel} if payload and payload.channel else {}
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, json=req_json)
        if resp.status_code != 200:
            raise HTTPException(status_code=resp.status_code, detail=resp.json().get("detail", "Image re-rendering failed"))
        return resp.json()
    except httpx.RequestError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"svc_images unreachable: {e}")


@router.post("/api/jobs/{job_id}/content/carousel/export-video")
async def api_export_carousel_video(job_id: str, payload: Optional[ExportVideoPayload] = None):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")

    url = f"http://127.0.0.1:{PORTS['svc_carousel']}/carousel/export-video/{job_id}"
    req_json = payload.model_dump(exclude_unset=True) if payload else {}
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, json=req_json)
        if resp.status_code != 200:
            raise HTTPException(status_code=resp.status_code, detail=resp.json().get("detail", "Video export failed"))
        return resp.json()
    except httpx.RequestError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"svc_carousel unreachable: {e}")
