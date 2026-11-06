"""Carousel generation pipeline."""

import json
import re
from pathlib import Path
from typing import Any, Dict
from shared.config import DATA_DIR
from shared import registry
from shared.llm import generate
from shared.queries_content import create_content, get_template

# Ensure all carousel templates are registered
import services.svc_carousel.templates.classic  # noqa: F401
import services.svc_carousel.templates.listicle  # noqa: F401
import services.svc_carousel.templates.story  # noqa: F401


def _extract_json(text: str) -> Dict[str, Any]:
    """Extract JSON object from LLM response string."""
    text_clean = text.strip()
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text_clean, re.DOTALL)
    if match:
        text_clean = match.group(1).strip()
    return json.loads(text_clean)


def run_carousel_pipeline(
    job_id: str,
    transcript: str,
    template_id: str = "classic",
    opts: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """Execute carousel generation pipeline, validate slides, and write carousel.json."""
    if not (transcript or "").strip():
        from shared.queries_jobs import get_job
        job = get_job(job_id)
        if job and job.get("source_value"):
            transcript = job["source_value"].strip()

    template_row = get_template(template_id, format_type="carousel")
    if not template_row:
        raise ValueError(f"Unknown carousel template: '{template_id}'")

    strategy = registry.create("carousel_template", template_id)
    template_body = template_row.get("body", "")

    system_prompt, user_prompt = strategy.build_prompt(transcript, opts or {}, template_body)
    raw_response = generate(system_prompt, user_prompt)

    try:
        deck = _extract_json(raw_response)
    except Exception as e:
        raise ValueError(f"Model output is not valid JSON: {e}")

    errors = strategy.validate(deck)
    if errors:
        raise ValueError(f"Deck validation failed: {'; '.join(errors)}")

    title = deck.get("title", "Social Carousel Deck")
    slides = deck.get("slides", [])

    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    json_path = job_dir / "carousel.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(deck, f, indent=2)

    files = [str(json_path.resolve())]
    content_item = create_content(
        job_id=job_id,
        format_type="carousel",
        template=template_id,
        title=title,
        files=files,
    )

    return {
        "content_id": content_item["id"],
        "title": title,
        "files": files,
        "slide_count": len(slides),
    }
