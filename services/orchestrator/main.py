"""Orchestrator service entrypoint and routes."""

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from shared.queries_jobs import add_log, get_job, update_format_status
from services.orchestrator.graph import run_format, run_job

app = FastAPI(title="orchestrator")


class RunRequest(BaseModel):
    job_id: str


class RerunRequest(BaseModel):
    job_id: str
    format: str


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
