"""Blog generation pipeline."""

import json
import re
from pathlib import Path
from typing import Any, Dict
from shared.config import DATA_DIR
from shared import registry
from shared.llm import generate
from shared.queries_content import create_content, get_template

# Ensure all blog templates are registered
import services.svc_blog.templates.classic  # noqa: F401
import services.svc_blog.templates.how_to  # noqa: F401
import services.svc_blog.templates.listicle  # noqa: F401


def _extract_json(text: str) -> Dict[str, Any]:
    """Extract JSON object from LLM response string."""
    text_clean = text.strip()
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text_clean, re.DOTALL)
    if match:
        text_clean = match.group(1).strip()
    try:
        return json.loads(text_clean)
    except Exception:
        # Fallback: simple title and single section
        return {
            "title": "Generated Article",
            "sections": [{"heading": "Overview", "content": text_clean}],
            "tags": ["content"],
        }


def run_blog_pipeline(job_id: str, transcript: str, template_id: str = "classic", opts: Dict[str, Any] = None) -> Dict[str, Any]:
    """Execute blog generation pipeline and save Markdown and HTML files."""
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

    system_prompt, user_prompt = strategy.build_prompt(transcript, opts or {}, template_body)
    raw_response = generate(system_prompt, user_prompt)
    draft = _extract_json(raw_response)

    title = draft.get("title", "Generated Blog Post")
    rendered = strategy.render(draft)

    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    md_path = job_dir / "blog.md"
    html_path = job_dir / "blog.html"

    md_path.write_text(rendered["markdown"], encoding="utf-8")
    html_path.write_text(rendered["html"], encoding="utf-8")

    files = [str(md_path.resolve()), str(html_path.resolve())]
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
    }
