"""Gateway routes for selective content regeneration / reflection refinement."""

from typing import Any, Dict, List, Optional
import httpx
from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from pydantic import BaseModel, Field

from shared.config import PORTS
from shared.queries_jobs import (
    create_regeneration_event,
    get_job,
    list_regeneration_events,
    update_format_status,
    update_job_status,
)

router = APIRouter(prefix="/api/jobs", tags=["regenerate"])

ALLOWED_FORMATS = ["blog", "carousel", "video"]


class RegenerateRequest(BaseModel):
    formats: List[str] = Field(
        ...,
        description="One or more of ['blog', 'carousel', 'video'] or ['all']",
    )
    feedback: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="Optional user comment describing what to change or improve",
    )


async def _trigger_orchestrator_regenerate(
    job_id: str,
    formats: List[str],
    feedback: Optional[str],
    event_id: str,
) -> None:
    """Trigger orchestrator reflection-loop refinement asynchronously."""
    url = f"http://127.0.0.1:{PORTS['orchestrator']}/regenerate"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=2.0)) as client:
            await client.post(
                url,
                json={
                    "job_id": job_id,
                    "formats": formats,
                    "feedback": feedback,
                    "event_id": event_id,
                    "pre_marked": True,
                },
            )
    except Exception:
        pass


@router.post("/{job_id}/regenerate", status_code=status.HTTP_202_ACCEPTED)
async def api_regenerate_job_content(
    job_id: str,
    payload: RegenerateRequest,
    background_tasks: BackgroundTasks,
):
    job = get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job '{job_id}' not found",
        )

    raw_formats = [f.lower().strip() for f in (payload.formats or []) if str(f).strip()]
    if not raw_formats:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one format must be provided ('blog', 'carousel', 'video', or 'all').",
        )

    invalid = [f for f in raw_formats if f not in ALLOWED_FORMATS + ["all"]]
    if invalid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported format(s): {invalid}. Allowed: {ALLOWED_FORMATS + ['all']}",
        )

    if "all" in raw_formats:
        configured = job.get("options", {}).get("formats") or ALLOWED_FORMATS
        target_formats = [f for f in configured if f in ALLOWED_FORMATS]
        if not target_formats:
            target_formats = list(ALLOWED_FORMATS)
    else:
        target_formats = []
        for f in raw_formats:
            if f not in target_formats:
                target_formats.append(f)

    fmt_status = job.get("format_status", {})
    running_conflicts = [f for f in target_formats if fmt_status.get(f) == "running"]
    if running_conflicts:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Format(s) already running: {running_conflicts}. Wait until current generation completes.",
        )

    clean_feedback = (payload.feedback or "").strip()
    event = create_regeneration_event(
        job_id=job_id,
        formats=target_formats,
        feedback=clean_feedback,
    )

    for fmt in target_formats:
        update_format_status(job_id, fmt, "running")
    update_job_status(job_id, "running")

    background_tasks.add_task(
        _trigger_orchestrator_regenerate,
        job_id,
        target_formats,
        clean_feedback or None,
        event["id"],
    )

    updated_job = get_job(job_id)
    return {
        "status": "running",
        "job": updated_job,
        "regenerating_formats": target_formats,
        "feedback": clean_feedback,
        "event_id": event["id"],
    }


@router.get("/{job_id}/regenerations")
def api_list_regeneration_events(job_id: str):
    job = get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job '{job_id}' not found",
        )
    return {"events": list_regeneration_events(job_id)}
