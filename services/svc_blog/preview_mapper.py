"""Deterministic code-rendered preview mapper for blog templates.

Transforms a single executive structured summary (IR) into fully formatted blog draft JSON
and pre-rendered publication-grade HTML for all 3 blog templates with 0 LLM calls, 0 tokens, and 0ms latency.
"""

from typing import Any, Dict, List, Optional
from services.svc_blog.html_renderer import render_editorial_html


def _clean_str(val: Any, default: str = "") -> str:
    if val is None:
        return default
    s = str(val).strip()
    return s if s else default


def map_summary_to_blog_draft(
    summary: Dict[str, Any],
    template_id: str = "classic",
    topic: str = "",
    brand: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Universal pure-code mapper from executive summary to any blog template draft."""
    thesis = _clean_str(summary.get("thesis"), "Modern System Architecture Overview")
    takeaways = summary.get("takeaways") or ["Decouple boundaries", "Enforce strict contracts", "Observe telemetry"]
    pillars = summary.get("pillars") or [
        {"title": "Core Architecture", "description": "Resilient foundation with strict isolation."},
        {"title": "Execution Flow", "description": "Event-driven reactive coordination."},
    ]
    metrics = summary.get("metrics") or ["10X SCALE", "99.999% SLA"]
    flow = summary.get("flow") or ["1. Ingestion", "2. State Mapping", "3. Sink Verification"]

    clean_topic = topic or "Enterprise System Architecture"
    brand_dict = brand or {"brand_name": "Autumn Publication", "brand_handle": "@autumn"}

    if template_id == "how_to":
        title = f"How to Architect {clean_topic[:40]}: An Engineering Walkthrough"
        subtitle = f"A step-by-step technical implementation guide based on real production patterns."
        sections = [
            {
                "kicker": "PREREQUISITES & OBJECTIVE",
                "heading": "1. Problem Framing & Core Thesis",
                "content": f"{thesis}\n\nBefore deploying changes, establish baseline latency profiles and boundary contracts across all active components.",
                "list_items": [str(t)[:100] for t in takeaways[:3]],
            },
            {
                "kicker": "STEP-BY-STEP IMPLEMENTATION",
                "heading": "2. Step-by-Step Execution Sequence",
                "content": "Follow this phased progression to transition state safely without customer disruption.",
                "list_items": [str(s)[:100] for s in flow],
            },
            {
                "kicker": "ARCHITECTURAL BLUEPRINT",
                "heading": "3. Foundation Pillars & Safety Checks",
                "content": "Isolate critical failure domains using deterministic fallback guards.",
                "list_items": [
                    f"{p.get('title')}: {p.get('description')}" if isinstance(p, dict) else str(p)
                    for p in pillars
                ],
            },
            {
                "kicker": "VERIFICATION",
                "heading": "4. Measured Verification & Production Benchmarks",
                "content": f"Validate your rollout against hard production targets. Target benchmarks: {', '.join(metrics)}.",
                "list_items": [
                    f"Measured Metric: {m}" for m in metrics[:3]
                ],
            },
        ]

    elif template_id == "listicle":
        title = f"Top Architectural Patterns in {clean_topic[:35]}: 5 Critical Lessons"
        subtitle = "Key technical takeaways and engineering trade-offs distilled from production systems."
        sections = []
        for idx, t in enumerate(takeaways[:5], start=1):
            t_str = str(t)
            parts = t_str.split(":", 1) if ":" in t_str else (f"Principle {idx}", t_str)
            sections.append({
                "kicker": f"LESSON 0{idx}",
                "heading": f"{idx}. {parts[0].strip()[:40]}",
                "content": f"{parts[1].strip() if len(parts) > 1 else t_str}\n\nMaintaining strict boundary contracts guarantees that component failures remain localized and non-cascading.",
                "list_items": [
                    f"Target SLA: {metrics[min(idx-1, len(metrics)-1)]}",
                    "Automated circuit-breaking verification enabled.",
                ],
            })
        if not sections:
            sections = [{
                "kicker": "CORE LESSON",
                "heading": "1. Decoupled State & Domain Isolation",
                "content": thesis,
                "list_items": takeaways,
            }]

    else: # classic
        title = f"Inside {clean_topic[:40]}: Deep-Dive System Architecture"
        subtitle = f"{thesis[:120]} An in-depth breakdown of engineering dynamics and performance trade-offs."
        sections = [
            {
                "kicker": "EXECUTIVE CONTEXT",
                "heading": "The Evolution of Modern Infrastructure",
                "content": f"{thesis}\n\nLegacy architectures struggle to balance real-time responsiveness with deterministic consistency. The following principles resolve that friction.",
                "list_items": [str(t)[:100] for t in takeaways[:3]],
            },
            {
                "kicker": "SYSTEM PILLARS",
                "heading": "Architectural Pillars & Component Boundaries",
                "content": "Designing decoupled building blocks that scale independently without tight coupling.",
                "list_items": [
                    f"{p.get('title')}: {p.get('description')}" if isinstance(p, dict) else str(p)
                    for p in pillars
                ],
            },
            {
                "kicker": "OPERATIONAL FLOW",
                "heading": "Data Ingestion & Lifecycle Telemetry",
                "content": "Following data from entry ingress to deterministic storage verification.",
                "list_items": [str(s)[:100] for s in flow],
            },
            {
                "kicker": "STRATEGIC IMPACT",
                "heading": "Measured Benchmarks & Long-Term Outlook",
                "content": f"Production performance verifies the viability of this design. Key indicators: {', '.join(metrics)}.",
                "list_items": [f"Verified Benchmark: {m}" for m in metrics[:4]],
            },
        ]

    draft = {
        "title": title,
        "subtitle": subtitle,
        "reading_time": "5 min read",
        "tldr": thesis,
        "sections": sections,
        "template": template_id,
    }

    preview_html = render_editorial_html(draft=draft, brand=brand_dict)

    return {
        "format": "blog",
        "template_id": template_id,
        "draft_data": draft,
        "preview_html": preview_html,
    }
