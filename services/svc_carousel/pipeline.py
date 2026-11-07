"""Carousel generation pipeline supporting multi-channel tailored decks and HTML presentation."""

import json
import re
from pathlib import Path
from typing import Any, Dict, List
from shared.config import DATA_DIR
from shared import registry
from shared.llm import generate
from shared.queries_content import create_content, get_template
from services.svc_carousel.html_generator import generate_carousel_html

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


def get_brand_settings() -> Dict[str, str]:
    """Fetch brand name and handle from database settings."""
    try:
        from shared.db import connect
        conn = connect()
        cur = conn.execute("SELECT key, value FROM settings WHERE key IN ('brand_name', 'brand_handle');")
        rows = {r["key"]: (r["value"] or "").strip() for r in cur.fetchall()}
        conn.close()
        return {
            "name": rows.get("brand_name", "Autumn"),
            "handle": rows.get("brand_handle", "@AutumnRepurpose"),
        }
    except Exception:
        return {"name": "Autumn", "handle": "@AutumnRepurpose"}


def run_carousel_pipeline(
    job_id: str,
    transcript: str,
    template_id: str = "classic",
    opts: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """Execute multi-channel carousel generation pipeline, validate slides, and write JSON & HTML."""
    opts = opts or {}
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

    # Resolve target channels
    allowed_channels = ["instagram", "linkedin", "x", "facebook"]
    has_explicit_channels = bool(opts.get("target_channels") or opts.get("channels"))
    if has_explicit_channels:
        raw_channels = opts.get("target_channels") or opts.get("channels")
        if isinstance(raw_channels, str):
            raw_channels = [c.strip() for c in raw_channels.split(",") if c.strip()]
        target_channels = [c.lower() for c in raw_channels if c.lower() in allowed_channels]
        if not target_channels:
            target_channels = ["instagram", "linkedin"]
    elif opts.get("channel"):
        target_channels = [opts["channel"].lower()]
    else:
        target_channels = ["instagram"]

    brand = get_brand_settings()
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    all_files: List[str] = []
    primary_title = "Social Carousel Deck"
    total_slide_count = 0
    root_json = job_dir / "carousel.json"

    # Generate tailored deck per channel
    for idx, channel in enumerate(target_channels):
        channel_opts = {**opts, "channel": channel}
        system_prompt, user_prompt = strategy.build_prompt(transcript, channel_opts, template_body)
        raw_response = generate(system_prompt, user_prompt)

        try:
            deck = _extract_json(raw_response)
        except Exception as e:
            raise ValueError(f"Model output is not valid JSON for channel '{channel}': {e}")

        deck["channel"] = channel
        errors = strategy.validate(deck)
        if errors:
            raise ValueError(f"Deck validation failed for channel '{channel}': {'; '.join(errors)}")

        title = deck.get("title", f"Social Carousel Deck ({channel.title()})")
        if idx == 0:
            primary_title = title
        slides = deck.get("slides", [])
        total_slide_count += len(slides)

        # Per-channel folder
        channel_dir = job_dir / f"carousel_{channel}"
        channel_dir.mkdir(parents=True, exist_ok=True)

        json_path = channel_dir / "carousel.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(deck, f, indent=2)
        all_files.append(str(json_path.resolve()))

        html_content = generate_carousel_html(deck_data=deck, channel=channel, brand=brand)
        html_path = channel_dir / "carousel.html"
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        all_files.append(str(html_path.resolve()))

        # If primary channel, also maintain root files for backwards compatibility
        if idx == 0:
            root_json = job_dir / "carousel.json"
            with open(root_json, "w", encoding="utf-8") as f:
                json.dump(deck, f, indent=2)

            root_html = job_dir / "carousel.html"
            with open(root_html, "w", encoding="utf-8") as f:
                f.write(html_content)

    if has_explicit_channels:
        files_to_record = all_files
    else:
        # Maintain legacy single-item list when target_channels was not specified
        files_to_record = [str(root_json.resolve())]

    content_item = create_content(
        job_id=job_id,
        format_type="carousel",
        template=template_id,
        title=primary_title,
        files=files_to_record,
    )

    return {
        "content_id": content_item["id"],
        "title": primary_title,
        "files": files_to_record,
        "channels": target_channels,
        "slide_count": total_slide_count,
    }
