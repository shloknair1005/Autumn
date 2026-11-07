"""Blog generation pipeline."""

import base64
import json
import logging
import re
from pathlib import Path
from typing import Any, Dict
import httpx

from shared.config import DATA_DIR, PORTS
from shared import registry
from shared.llm import generate
from shared.queries_content import create_content, get_template

# Ensure all blog templates are registered
import services.svc_blog.templates.classic  # noqa: F401
import services.svc_blog.templates.how_to  # noqa: F401
import services.svc_blog.templates.listicle  # noqa: F401

logger = logging.getLogger("svc_blog.pipeline")


def _normalize_editorial_draft(draft: Dict[str, Any], raw_text: str = "") -> Dict[str, Any]:
    """Ensure all Modern Data 101 editorial fields exist with sensible fallbacks."""
    title = (draft.get("title") or "Generated Architectural Essay").strip()
    sections = draft.get("sections") or []

    if not sections and raw_text:
        sections = [{"heading": "Overview", "content": raw_text.strip()}]

    total_words = sum(len(str(s.get("content", "")).split()) for s in sections)
    if total_words == 0:
        total_words = 600

    reading_time = draft.get("reading_time")
    if not reading_time:
        est_min = max(3, total_words // 200)
        reading_time = f"{est_min} min read"

    subtitle = draft.get("subtitle")
    if not subtitle:
        if sections and sections[0].get("heading"):
            subtitle = f"An architectural deep-dive into {sections[0]['heading'].lower()} and scalable systems."
        else:
            subtitle = f"An architectural exploration of {title.lower()}."

    tldr = draft.get("tldr")
    if not tldr:
        if sections:
            first_content = str(sections[0].get("content", ""))
            first_sentence = first_content.split(". ")[0].strip()
            if len(first_sentence) > 30:
                tldr = f"{first_sentence}. This essay explores the architectural mechanics, trade-offs, and practical execution."
            else:
                tldr = f"A strategic breakdown of {title}, analyzing core bottlenecks, structural paradigms, and concrete outcomes."
        else:
            tldr = f"A strategic breakdown of {title} and its foundational engineering principles."

    normalized_sections = []
    for idx, s in enumerate(sections):
        heading = (s.get("heading") or f"Section {idx + 1}").strip()
        kicker = s.get("kicker")
        if not kicker:
            kicker = f"PART {str(idx + 1).zfill(2)} // {heading.upper()[:24]}"

        content = (s.get("content") or "").strip()
        callout = s.get("callout")
        code_snippet = s.get("code_snippet")
        comparison_table = s.get("comparison_table")

        normalized_sections.append({
            "kicker": kicker,
            "heading": heading,
            "content": content,
            "callout": callout,
            "code_snippet": code_snippet,
            "comparison_table": comparison_table,
        })

    tags = draft.get("tags") or ["Architecture", "Engineering", "Systems"]

    return {
        **draft,
        "title": title,
        "subtitle": subtitle,
        "reading_time": reading_time,
        "tldr": tldr,
        "sections": normalized_sections,
        "tags": tags,
    }


def _extract_json(text: str) -> Dict[str, Any]:
    """Extract JSON object from LLM response string."""
    text_clean = text.strip()
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text_clean, re.DOTALL)
    if match:
        text_clean = match.group(1).strip()
    try:
        parsed = json.loads(text_clean)
        return _normalize_editorial_draft(parsed, raw_text=text_clean)
    except Exception:
        fallback = {
            "title": "Generated Architectural Essay",
            "sections": [{"heading": "Overview", "content": text_clean}],
            "tags": ["Architecture"],
        }
        return _normalize_editorial_draft(fallback, raw_text=text_clean)


def get_brand_settings() -> Dict[str, str]:
    """Retrieve brand and author settings with Modern Data 101 fallbacks."""
    defaults = {
        "brand_name": "Modern Data 101",
        "brand_handle": "@moderndata101",
        "author_name": "Data Platform Architect",
        "brand_bio": "Breaking down complex data engineering and enterprise AI systems.",
        "newsletter_url": "https://moderndata101.substack.com",
    }
    try:
        from shared.db import connect
        conn = connect()
        cur = conn.execute(
            "SELECT key, value FROM settings WHERE key IN ('brand_name', 'brand_handle', 'author_name', 'brand_bio', 'newsletter_url');"
        )
        for r in cur.fetchall():
            val = (r["value"] or "").strip()
            if val:
                defaults[r["key"]] = val
        conn.close()
    except Exception:
        pass
    return defaults


def run_blog_pipeline(job_id: str, transcript: str, template_id: str = "classic", opts: Dict[str, Any] = None) -> Dict[str, Any]:
    """Execute blog generation pipeline and save Markdown and HTML files."""
    opts = opts or {}
    if not (transcript or "").strip():
        from shared.queries_jobs import get_job
        job = get_job(job_id)
        if job and job.get("source_value"):
            transcript = job["source_value"].strip()

    template_row = get_template(template_id, format_type="blog")
    if not template_row:
        raise ValueError(f"Unknown blog template: '{template_id}'")

    strategy = registry.create("blog_template", template_id)
    template_body = template_row.get("body", "")

    system_prompt, user_prompt = strategy.build_prompt(transcript, opts, template_body)
    raw_response = generate(system_prompt, user_prompt)
    draft = _extract_json(raw_response)

    title = draft.get("title", "Generated Blog Post")
    sections = draft.get("sections") or []

    # Infographics processing
    include_infographics = opts.get("include_infographics", True)
    rendered_infographics = []
    infographic_files = []

    if include_infographics:
        raw_infogs = draft.get("infographics") or []

        # Guarantee at least 1 infographic: fallback synthesis if none returned by LLM
        if not raw_infogs:
            sec0 = sections[0].get("heading", "Strategic Focus") if sections else "Key Insight"
            sec1 = sections[1].get("heading", "Actionable Plan") if len(sections) > 1 else "Execution Approach"
            sec2 = sections[-1].get("heading", "Future Outlook") if len(sections) > 2 else "Measurable Value"
            clean_title = title[:40] if title else "Architecture Overview"

            if template_id == "how_to":
                raw_infogs = [{
                    "type": "pipeline",
                    "title": f"Implementation Pipeline: {clean_title}",
                    "caption": "Continuous progressive validation stages",
                    "section_target": 0,
                    "layers": [
                        {"name": f"Stage 1: {sec0[:24]}", "desc": "Context ingestion and schema check", "status": "VERIFIED"},
                        {"name": f"Stage 2: {sec1[:24]}", "desc": "Execution logic and state management", "status": "GATE"},
                        {"name": f"Stage 3: {sec2[:24]}", "desc": "Production verification and guardrails", "status": "AUTO-MERGE"},
                    ],
                }]
            elif template_id == "listicle":
                raw_infogs = [{
                    "type": "metrics_callout",
                    "title": f"Core Impact Metrics: {clean_title}",
                    "caption": "Empirical engineering outcomes across architectural pillars",
                    "section_target": 0,
                    "metrics": [
                        {"value": ">2x", "label": "Velocity", "desc": f"Accelerated throughput in {sec0[:20]}"},
                        {"value": "-40%", "label": "Incidents", "desc": f"Reduced failure modes in {sec1[:20]}"},
                        {"value": "99.9%", "label": "Reliability", "desc": f"Measurable uptime and auditability in {sec2[:20]}"},
                    ],
                }]
            else:
                raw_infogs = [{
                    "type": "anti_pattern_vs_solution",
                    "title": f"Architectural Paradigm: {clean_title}",
                    "caption": "Contrasting legacy anti-patterns with modern unified architectures",
                    "section_target": 0,
                    "anti_pattern": {
                        "title": "Legacy / Anti-Pattern",
                        "points": [
                            f"Fragmented silos: {sec0[:28]}",
                            "Context decay & handoff friction",
                            "Brittle point integrations",
                        ],
                    },
                    "solution": {
                        "title": "Unified Solution Loop",
                        "points": [
                            f"Governed layer: {sec1[:28]}",
                            "Single execution context window",
                            f"Continuous impact: {sec2[:28]}",
                        ],
                    },
                }]

        images_url = f"http://127.0.0.1:{PORTS['svc_images']}/infographic"
        for idx, spec in enumerate(raw_infogs, start=1):
            try:
                with httpx.Client(timeout=15.0) as client:
                    resp = client.post(
                        images_url,
                        json={
                            "job_id": job_id,
                            "index": idx,
                            "type": spec.get("type", "takeaway"),
                            "title": spec.get("title", f"Infographic {idx}"),
                            "caption": spec.get("caption", ""),
                            "items": spec.get("items", []),
                            "layers": spec.get("layers"),
                            "anti_pattern": spec.get("anti_pattern"),
                            "solution": spec.get("solution"),
                            "nodes": spec.get("nodes"),
                            "metrics": spec.get("metrics"),
                            "template": template_id,
                            "method": opts.get("image_method", "code_rendered"),
                        },
                    )
                    if resp.status_code == 200:
                        path_str = resp.json().get("infographic_path")
                        p = Path(path_str)
                        if p.exists():
                            b64_str = base64.b64encode(p.read_bytes()).decode("ascii")
                            data_uri = f"data:image/png;base64,{b64_str}"
                            rendered_infographics.append({
                                "filename": p.name,
                                "full_path": str(p.resolve()),
                                "data_uri": data_uri,
                                "ref_id": f"infographic_{idx}",
                                "title": spec.get("title", f"Infographic {idx}"),
                                "caption": spec.get("caption", ""),
                                "section_target": spec.get("section_target", idx - 1),
                            })
                            infographic_files.append(str(p.resolve()))
            except Exception as e:
                logger.warning(f"Infographic rendering request failed (service isolation active): {e}")

    draft["rendered_infographics"] = rendered_infographics
    brand = get_brand_settings()
    rendered = strategy.render(draft, brand=brand)

    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    md_path = job_dir / "blog.md"
    html_path = job_dir / "blog.html"

    md_path.write_text(rendered["markdown"], encoding="utf-8")
    html_path.write_text(rendered["html"], encoding="utf-8")

    files = [str(md_path.resolve()), str(html_path.resolve())] + infographic_files
    content_item = create_content(
        job_id=job_id,
        format_type="blog",
        template=template_id,
        title=title,
        files=files,
    )

    return {
        "content_id": content_item["id"],
        "title": title,
        "files": files,
        "infographics": rendered_infographics,
    }
