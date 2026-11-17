"""Orchestrator service entrypoint and routes."""

from typing import List, Optional
from fastapi import BackgroundTasks, FastAPI, HTTPException, status
from pydantic import BaseModel
from shared.queries_jobs import add_log, get_job, update_format_status, update_job_status
from services.orchestrator.graph import run_format, run_formats_regenerate, run_job

app = FastAPI(title="orchestrator")


class RunRequest(BaseModel):
    job_id: str


class RerunRequest(BaseModel):
    job_id: str
    format: str


class RegenerateRequest(BaseModel):
    job_id: str
    formats: List[str]
    feedback: Optional[str] = None
    event_id: Optional[str] = None
    pre_marked: bool = False


@app.get("/health")
def health():
    return {"service": "orchestrator", "ok": True}


@app.post("/run")
def run(req: RunRequest):
    job = get_job(req.job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {req.job_id} not found")

    try:
        result = run_job(req.job_id)
        latest = get_job(req.job_id)
        status_val = latest["status"] if latest else result.get("status", "complete")
        return {"status": status_val}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/rerun")
def rerun(req: RerunRequest):
    job = get_job(req.job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {req.job_id} not found")

    fmt = req.format.lower().strip()
    if fmt not in ["blog", "carousel", "video"]:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Unsupported format '{req.format}'")

    current_status = job.get("format_status", {}).get(fmt)
    if current_status != "error":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Format '{fmt}' is currently '{current_status}'. Only formats in 'error' status can be retried.",
        )

    update_format_status(req.job_id, fmt, "running")
    add_log(req.job_id, f"Retrying format '{fmt}' on demand")

    success = run_format(req.job_id, fmt)
    latest_status = "complete" if success else "error"
    return {"status": latest_status}


@app.post("/regenerate", status_code=status.HTTP_202_ACCEPTED)
def regenerate(req: RegenerateRequest, background_tasks: BackgroundTasks):
    job = get_job(req.job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {req.job_id} not found")

    allowed = {"blog", "carousel", "video"}
    requested = []
    for f in req.formats:
        fmt = f.lower().strip()
        if fmt not in allowed:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Unsupported format '{f}'")
        if fmt not in requested:
            requested.append(fmt)

    if not requested:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="At least one format must be specified")

    if not req.pre_marked:
        fmt_status = job.get("format_status", {})
        for fmt in requested:
            if fmt_status.get(fmt) == "running":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Format '{fmt}' is currently running. Please wait until it finishes.",
                )

    for fmt in requested:
        update_format_status(req.job_id, fmt, "running")
    update_job_status(req.job_id, "running")

    fb_preview = (req.feedback or "").strip()
    log_msg = (
        f"Starting reflection refinement for {requested} with feedback: {fb_preview[:120]}"
        if fb_preview
        else f"Starting autonomous reflection refinement for {requested}"
    )
    add_log(req.job_id, log_msg)

    background_tasks.add_task(run_formats_regenerate, req.job_id, requested, req.feedback, req.event_id)
    return {"status": "running", "formats": requested}
