"""Ingestion service entrypoint and routes."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from shared.focus_hashtags import (
    analyze_focus_weights,
    build_focus_prompt_block,
    parse_focus_hashtags,
)
from shared.queries_jobs import get_job, update_job_options, update_job_transcript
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
    raw_opts = job.get("options")
    job_options = dict(raw_opts) if isinstance(raw_opts, dict) else {}
    focus_hashtags = parse_focus_hashtags(job_options.get("focus_hashtags"))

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
            focus_plan = None
            if focus_hashtags:
                focus_plan = analyze_focus_weights(focus_hashtags, clean_topic)
                job_options["focus_hashtags"] = focus_hashtags
                job_options["focus_plan"] = focus_plan
                update_job_options(req.job_id, job_options)

            res = search(clean_topic, focus_plan=focus_plan)
            snippets_text = (res.get("text") or "").strip()
            sources = res.get("sources", [])

            transcript_parts = [
                f"# PRIMARY TARGET TOPIC: {clean_topic}",
                f"Topic Focus: Write an authoritative, technical, and comprehensive publication strictly and directly about '{clean_topic}'.",
            ]
            if focus_plan:
                focus_block = build_focus_prompt_block(focus_plan, "general")
                if focus_block:
                    transcript_parts.append(focus_block.strip())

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

        if kind != "topic" and focus_hashtags:
            context_sample = transcript.strip()[:1500] or val.strip()
            focus_plan = analyze_focus_weights(focus_hashtags, context_sample)
            job_options["focus_hashtags"] = focus_hashtags
            job_options["focus_plan"] = focus_plan
            update_job_options(req.job_id, job_options)
            focus_block = build_focus_prompt_block(focus_plan, "general")
            if focus_block and transcript.strip():
                transcript = f"{focus_block.strip()}\n\n{transcript}"

        if not transcript.strip() and val.strip():
            transcript = f"Content briefing: {val.strip()}"

        update_job_transcript(req.job_id, transcript, sources)
        return {"job_id": req.job_id, "transcript": transcript, "sources": sources}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {e}")
