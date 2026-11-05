"""Gateway routes for per-format retry."""

from typing import Any, Dict
from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel
import httpx

from shared.config import PORTS
from shared.queries_jobs import get_job

router = APIRouter(prefix="/api/jobs", tags=["retry"])


class RetryRequest(BaseModel):
    format: str


@router.post("/{job_id}/retry")
def retry_format(job_id: str, req: RetryRequest):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job '{job_id}' not found")

    fmt = req.format.lower().strip()
    if fmt not in ["blog", "carousel", "video"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported format '{req.format}'. Supported: ['blog', 'carousel', 'video']",
        )

    current_status = job.get("format_status", {}).get(fmt)
    if current_status != "error":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Format '{fmt}' is currently '{current_status}'. Only failed formats ('error') can be retried.",
        )

    orchestrator_url = f"http://127.0.0.1:{PORTS['orchestrator']}/rerun"
    try:
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(orchestrator_url, json={"job_id": job_id, "format": fmt})
            if resp.status_code == 409:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=resp.text)
            elif resp.status_code == 404:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=resp.text)
            elif resp.status_code != 200:
                raise HTTPException(status_code=resp.status_code, detail=resp.text)

        updated = get_job(job_id)
        return updated
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Orchestrator unavailable: {str(e)}",
        )
