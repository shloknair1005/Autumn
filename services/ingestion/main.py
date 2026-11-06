"""Ingestion service entrypoint and routes."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from shared.queries_jobs import get_job, update_job_transcript
from services.ingestion.search import search
from services.ingestion.source import parse_file, parse_media_video, parse_text

app = FastAPI(title="ingestion")


class IngestRequest(BaseModel):
    job_id: str


@app.get("/health")
def health():
    return {"service": "ingestion", "ok": True}


@app.post("/ingest")
def ingest(req: IngestRequest):
    job = get_job(req.job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {req.job_id} not found")

    kind = job.get("source_kind", "text")
    val = job.get("source_value", "")

    try:
        if kind == "text":
            transcript = parse_text(val)
            sources = []
        elif kind == "file":
            transcript = parse_file(val)
            sources = []
        elif kind == "video":
            transcript = parse_media_video(val)
            sources = []
        elif kind == "topic":
            res = search(val)
            transcript = (res.get("text") or "").strip()
            sources = res.get("sources", [])
            if not transcript:
                transcript = f"Topic overview and analysis: {val.strip()}"
        else:
            transcript = parse_text(val)
            sources = []

        if not transcript.strip() and val.strip():
            transcript = f"Content briefing: {val.strip()}"

        update_job_transcript(req.job_id, transcript, sources)
        return {"job_id": req.job_id, "transcript": transcript, "sources": sources}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {e}")
