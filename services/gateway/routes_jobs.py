"""Gateway routes for job lifecycle management, file uploads, templates, and content."""

import json
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx
from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from shared.config import DATA_DIR, PORTS
from shared.queries_jobs import (
    create_job,
    delete_job,
    get_job,
    list_jobs,
)
from shared.queries_content import list_all_content, list_content, list_templates

router = APIRouter(tags=["jobs"])
UPLOADS_DIR = DATA_DIR / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_BYTES = 200 * 1024 * 1024  # 200 MB


class CreateJobRequest(BaseModel):
    source_kind: str = Field(..., description="text | file | video | topic")
    source_value: str = Field(..., description="Input text, file path, or topic name")
    target_channels: Optional[List[str]] = Field(default=None, description="Optional target channels for carousels: instagram, linkedin, x, facebook")
    options: Optional[Dict[str, Any]] = None


async def _trigger_orchestrator(job_id: str) -> None:
    """Fire-and-forget notification to orchestrator to run the job."""
    url = f"http://127.0.0.1:{PORTS['orchestrator']}/run"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(2.0, connect=1.0)) as client:
            await client.post(url, json={"job_id": job_id})
    except Exception:
        pass


@router.post("/api/jobs", status_code=status.HTTP_201_CREATED)
async def api_create_job(payload: CreateJobRequest, background_tasks: BackgroundTasks):
    source_value = (payload.source_value or "").strip()
    if not source_value:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="source_value must not be empty",
        )

    if payload.source_kind not in ["text", "file", "video", "topic"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported source_kind: '{payload.source_kind}'",
        )

    opts = payload.options or {
        "formats": ["blog", "carousel", "video"],
        "templates": {},
        "image_method": "code_rendered",
        "include_infographics": True,
    }
    if "formats" not in opts or not opts["formats"]:
        opts["formats"] = ["blog", "carousel", "video"]
    if "include_infographics" not in opts:
        opts["include_infographics"] = True
    if payload.target_channels:
        opts["target_channels"] = payload.target_channels
    elif "target_channels" not in opts:
        opts["target_channels"] = ["instagram", "linkedin"]

    job = create_job(
        source_kind=payload.source_kind,
        source_value=source_value,
        options=opts,
    )

    background_tasks.add_task(_trigger_orchestrator, job["id"])
    return job


@router.post("/api/jobs/upload", status_code=status.HTTP_201_CREATED)
async def api_upload_job(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    formats: Optional[str] = Form(None),
    blog_template: Optional[str] = Form("classic"),
    carousel_template: Optional[str] = Form("classic"),
    target_channels: Optional[str] = Form(None),
    include_infographics: Optional[str] = Form("true"),
):
    """Upload audio, video, or transcript file and create a job."""
    job_id = uuid.uuid4().hex
    job_upload_dir = UPLOADS_DIR / job_id
    job_upload_dir.mkdir(parents=True, exist_ok=True)

    dest_file = job_upload_dir / file.filename
    bytes_read = 0

    with open(dest_file, "wb") as buffer:
        while chunk := await file.read(1024 * 1024):
            bytes_read += len(chunk)
            if bytes_read > MAX_UPLOAD_BYTES:
                buffer.close()
                if dest_file.exists():
                    dest_file.unlink()
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Upload exceeds maximum allowed limit of 200 MB",
                )
            buffer.write(chunk)

    if bytes_read == 0:
        if dest_file.exists():
            dest_file.unlink()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Uploaded file is empty",
        )

    ext = dest_file.suffix.lower()
    if ext in [".mp4", ".mov", ".wav", ".mp3"]:
        source_kind = "video"
    else:
        source_kind = "file"

    parsed_formats = ["blog", "carousel", "video"]
    if formats:
        try:
            parsed_formats = json.loads(formats)
        except Exception:
            parsed_formats = [f.strip() for f in formats.split(",") if f.strip()]

    inc_infog = True
    if include_infographics is not None:
        inc_infog = str(include_infographics).lower() in ["true", "1", "yes"]

    parsed_channels = ["instagram", "linkedin"]
    if target_channels:
        try:
            parsed_channels = json.loads(target_channels)
        except Exception:
            parsed_channels = [c.strip() for c in target_channels.split(",") if c.strip()]

    opts = {
        "formats": parsed_formats,
        "templates": {
            "blog": blog_template or "classic",
            "carousel": carousel_template or "classic",
        },
        "target_channels": parsed_channels,
        "image_method": "code_rendered",
        "include_infographics": inc_infog,
    }

    job = create_job(
        source_kind=source_kind,
        source_value=str(dest_file.resolve()),
        options=opts,
        job_id=job_id,
    )

    background_tasks.add_task(_trigger_orchestrator, job["id"])
    return job


@router.get("/api/jobs")
def api_list_jobs():
    jobs = list_jobs()
    return {"jobs": jobs}


@router.get("/api/jobs/{job_id}")
def api_get_job(job_id: str):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")
    return job


@router.delete("/api/jobs/{job_id}")
def api_delete_job(job_id: str):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")

    job_upload_dir = UPLOADS_DIR / job_id
    if job_upload_dir.exists():
        shutil.rmtree(job_upload_dir, ignore_errors=True)

    job_artifacts_dir = DATA_DIR / "jobs" / job_id
    if job_artifacts_dir.exists():
        shutil.rmtree(job_artifacts_dir, ignore_errors=True)

    delete_job(job_id)
    return {"ok": True}


@router.get("/api/templates/{format_type}")
def api_list_templates(format_type: str):
    templates = list_templates(format_filter=format_type)
    return {"templates": templates}


@router.get("/api/content")
def api_list_all_content():
    return {"items": list_all_content()}


@router.get("/api/content/{job_id}")
def api_list_content(job_id: str):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")
    items = list_content(job_id)
    return {"items": items}


@router.get("/api/files/view")
def api_view_file(path: str):
    p = Path(path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(p)
