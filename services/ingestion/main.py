"""Ingestion service entrypoint and routes."""

from typing import Any, Dict, List, Optional
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from shared.focus_hashtags import (
    analyze_focus_weights,
    build_focus_prompt_block,
    parse_focus_hashtags,
)
from shared.queries_jobs import get_job, update_job_options, update_job_transcript
from services.ingestion.document_parser import extract_text_from_file
from services.ingestion.search import search
from services.ingestion.source import parse_file, parse_media_video, parse_text
from services.ingestion.summarizer import generate_executive_summary

app = FastAPI(title="ingestion")


class IngestRequest(BaseModel):
    job_id: str


class DirectTextRequest(BaseModel):
    text: str = Field(..., description="Raw text, article, or notes to ingest")
    title: Optional[str] = Field(default=None, description="Optional title or topic")


@app.get("/health")
def health():
    return {"service": "ingestion", "ok": True}


@app.post("/ingest/text")
def ingest_text_direct(req: DirectTextRequest):
    """Directly ingest and summarize raw text or article content."""
    clean_text = parse_text(req.text)
    if not clean_text:
        raise HTTPException(status_code=422, detail="Text must not be empty")

    summary = generate_executive_summary(clean_text, topic=req.title)
    return {
        "text": clean_text,
        "title": req.title or "Pasted Content",
        "executive_summary": summary,
    }


@app.post("/ingest/document")
async def ingest_document_direct(file: UploadFile = File(...)):
    """Directly ingest and summarize uploaded document (.pdf, .docx, .txt, .md)."""
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=422, detail="Uploaded file is empty")

    try:
        clean_text = extract_text_from_file(filename=file.filename, file_bytes=file_bytes)
        summary = generate_executive_summary(clean_text, topic=file.filename)
        return {
            "filename": file.filename,
            "text": clean_text,
            "executive_summary": summary,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to parse document: {e}")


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
        elif kind in ["file", "document"]:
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

        # Generate multi-tier executive summary (IR) and save in job options
        executive_summary = generate_executive_summary(
            transcript,
            topic=val if kind == "topic" else (job_options.get("topic") or None),
        )
        job_options["executive_summary"] = executive_summary
        update_job_options(req.job_id, job_options)

        update_job_transcript(req.job_id, transcript, sources)
        return {
            "job_id": req.job_id,
            "transcript": transcript,
            "sources": sources,
            "executive_summary": executive_summary,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {e}")
