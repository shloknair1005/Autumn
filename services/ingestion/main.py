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
            clean_topic = val.strip()
            res = search(clean_topic)
            snippets_text = (res.get("text") or "").strip()
            sources = res.get("sources", [])

            transcript_parts = [
                f"# PRIMARY TARGET TOPIC: {clean_topic}",
                f"Topic Focus: Write an authoritative, technical, and comprehensive publication strictly and directly about '{clean_topic}'.",
            ]
            if snippets_text:
                transcript_parts.append(f"## Verified Research & Technical Context\n{snippets_text}")
            else:
                transcript_parts.append(
                    f"## Topic Overview & Architectural Analysis\n"
                    f"Core principles, system dynamics, engineering trade-offs, and implementation strategies for {clean_topic}."
                )
            transcript = "\n\n".join(transcript_parts)
        else:
            transcript = parse_text(val)
            sources = []

        if not transcript.strip() and val.strip():
            transcript = f"Content briefing: {val.strip()}"

        update_job_transcript(req.job_id, transcript, sources)
        return {"job_id": req.job_id, "transcript": transcript, "sources": sources}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {e}")
