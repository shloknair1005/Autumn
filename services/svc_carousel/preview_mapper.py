"""Deterministic code-rendered preview mapper for carousel templates.

Transforms a single executive structured summary (IR) into fully formatted carousel deck JSON
and pre-rendered preview HTML for all 6 carousel templates with 0 LLM calls, 0 tokens, and 0ms latency.
"""

from typing import Any, Dict, List, Optional
from services.svc_carousel.html_generator import generate_carousel_html
from services.svc_carousel.templates.bold_editorial import validate_and_normalize_bold_editorial_deck
from services.svc_carousel.templates.one_pager import validate_and_normalize_one_pager_deck


def _clean_str(val: Any, default: str = "") -> str:
    if val is None:
        return default
    s = str(val).strip()
    return s if s else default


def map_summary_to_bold_editorial(summary: Dict[str, Any], topic: str = "", brand: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Map executive structured summary to Bold Editorial Playbook (Neel Sikdar style)."""
    thesis = _clean_str(summary.get("thesis"), "Executive Architecture Playbook")
    takeaways = summary.get("takeaways") or ["Decouple system boundaries", "Implement zero-trust state", "Automate telemetry"]
    pillars = summary.get("pillars") or [
        {"title": "Core Architecture", "description": "Resilient foundation with strict isolation."},
        {"title": "Execution Flow", "description": "Event-driven reactive coordination."},
        {"title": "Measurable SLA", "description": "Sub-millisecond latency benchmarks."},
    ]
    metrics = summary.get("metrics") or ["10X IMPACT", "99.99% UPTIME"]
    flow = summary.get("flow") or ["1. Audit State", "2. Define Contract", "3. Guardrails", "4. Deployment"]

    clean_topic = topic or (pillars[0].get("title") if isinstance(pillars[0], dict) else "SYSTEM DESIGN")
    first_metric = metrics[0] if metrics else "10X VELOCITY"

    # Slide 1: Editorial Hook (Cover)
    slide_hook = {
        "archetype": "editorial_hook",
        "headline_pre": "HOW TO",
        "headline_accent": "MASTER",
        "brand_badge": {"name": (topic or "Autumn")[:18], "color": "navy"},
        "boxed_keyword": clean_topic[:20].upper(),
        "kicker": "EXECUTIVE CHEAT SHEET",
        "anchor_stat": {"label": "IMPACT MULTIPLIER:", "value": first_metric},
    }

    # Slide 2: Vertical Journey (Step-by-step roadmap)
    milestones = []
    for idx, step in enumerate(flow[:4], start=1):
        step_text = str(step).lstrip("0123456789. ")
        parts = step_text.split(":", 1) if ":" in step_text else (step_text, "Execute and verify phase milestones.")
        milestones.append({
            "num": f"0{idx}",
            "title": parts[0].strip()[:35],
            "desc": parts[1].strip()[:100] if len(parts) > 1 else "Execute and verify phase milestones.",
        })
    while len(milestones) < 4:
        idx = len(milestones) + 1
        milestones.append({"num": f"0{idx}", "title": f"Phase {idx} Verification", "desc": "Continuous monitoring and SLA guarantees."})

    slide_journey = {
        "archetype": "vertical_journey",
        "headline_black": "EXECUTION",
        "boxed_keyword": "ROADMAP",
        "milestones": milestones,
        "final_milestone": {"title": "Autonomous Operation", "badge": "check"},
    }

    # Slide 3: Proof Matrix (Show Proof, Not Traits)
    matrix_rows = []
    for p in pillars[:5]:
        p_title = p.get("title", "Capability") if isinstance(p, dict) else str(p)
        p_desc = p.get("description", "Verified system evidence") if isinstance(p, dict) else "Implemented pattern"
        matrix_rows.append({"left": p_title[:28], "right": p_desc[:65]})
    while len(matrix_rows) < 4:
        idx = len(matrix_rows) + 1
        matrix_rows.append({"left": f"Pillar 0{idx}", "right": "Concrete production implementation verified"})

    slide_matrix = {
        "archetype": "proof_matrix",
        "headline_pre": "SHOW",
        "boxed_keyword": "PROOF,",
        "headline_post": "NOT TRAITS.",
        "left_col_title": "ARCHITECTURAL PILLAR",
        "right_col_title": "WHAT TO DELIVER",
        "rows": matrix_rows,
        "punchline_banner": "BRING REAL PRODUCTION EVIDENCE FOR EACH.",
    }

    # Slide 4: Playbook Framework (Core Rules)
    framework_pillars = []
    for p in pillars[:3]:
        p_title = p.get("title", "Rule") if isinstance(p, dict) else str(p)
        p_desc = p.get("description", "Execute with high precision.") if isinstance(p, dict) else "Standard practice."
        framework_pillars.append({
            "num": f"0{len(framework_pillars)+1}",
            "title": p_title[:30],
            "principle": p_desc[:120],
            "tag": "CRITICAL",
        })

    slide_framework = {
        "archetype": "playbook_framework",
        "headline_black": "CORE",
        "boxed_keyword": "FRAMEWORK",
        "pillars": framework_pillars,
    }

    # Slide 5: Editorial CTA (Key takeaway summary)
    slide_cta = {
        "archetype": "editorial_cta",
        "headline_black": "STRATEGIC",
        "boxed_keyword": "TAKEAWAY",
        "summary_points": [str(t)[:100] for t in takeaways[:4]],
        "author_signature": thesis[:90],
    }

    deck = {
        "title": clean_topic,
        "template": "bold_editorial",
        "slides": [slide_hook, slide_journey, slide_matrix, slide_framework, slide_cta],
    }
    validate_and_normalize_bold_editorial_deck(deck)
    return deck


def map_summary_to_one_pager(summary: Dict[str, Any], topic: str = "", brand: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Map executive structured summary to Architectural One-Pager (4:5 Cheat Sheet)."""
    thesis = _clean_str(summary.get("thesis"), "Architectural Cheat Sheet")
    takeaways = summary.get("takeaways") or ["Decouple dependencies", "Bound system latency", "Eliminate single points of failure"]
    pillars = summary.get("pillars") or [
        {"title": "Legacy Approach", "description": "Tightly coupled monolithic design."},
        {"title": "Target Architecture", "description": "Event-driven asynchronous microservices."},
    ]
    metrics = summary.get("metrics") or ["99.999% SLA", "< 10ms LATENCY"]
    flow = summary.get("flow") or ["1. Ingestion", "2. Transform", "3. Verify", "4. Deploy"]

    clean_topic = topic or "Enterprise System Architecture"
    p1 = pillars[0] if len(pillars) > 0 and isinstance(pillars[0], dict) else {"title": "Legacy Stack", "description": "Stateful monolith"}
    p2 = pillars[1] if len(pillars) > 1 and isinstance(pillars[1], dict) else {"title": "Zero-Trust", "description": "Stateless distributed"}

    grid_cards = []
    for idx, t in enumerate(takeaways[:6], start=1):
        t_str = str(t)
        header = f"PILLAR 0{idx}"
        title = t_str.split(":")[0][:24] if ":" in t_str else f"Concept 0{idx}"
        desc = t_str.split(":", 1)[1].strip()[:90] if ":" in t_str else t_str[:90]
        grid_cards.append({
            "header": header,
            "title": title,
            "desc": desc,
        })
    while len(grid_cards) < 6:
        idx = len(grid_cards) + 1
        grid_cards.append({
            "header": f"PILLAR 0{idx}",
            "title": f"Reliability Principle 0{idx}",
            "desc": "Deterministic execution with automated monitoring.",
        })

    flow_steps = []
    for idx, step in enumerate(flow[:4], start=1):
        flow_steps.append({"num": f"0{idx}", "label": str(step).lstrip("0123456789. ")[:24]})

    master_slide = {
        "n": 1,
        "archetype": "dual_paradigm",
        "header_category": "AUTUMN • ARCHITECTURE",
        "header_format": "4:5 ONE-PAGER CHEAT SHEET",
        "badge_kicker": "SYSTEM PARADIGM SHIFT",
        "headline": f"Why Modern Teams Migrate to {clean_topic[:30]}",
        "subhead": thesis[:120],
        "left_paradigm": {
            "title": p1.get("title", "Legacy Architecture")[:25],
            "tag": "Legacy",
            "nodes": ["Monolith", "Synchronous DB", "Central Broker"],
            "footer_label": "High Latency",
        },
        "right_paradigm": {
            "title": p2.get("title", "Target Architecture")[:25],
            "tag": "Modern",
            "nodes": ["Event Sourcing", "Zero-Trust", "Edge Routing"],
            "footer_label": "Resilient Mesh",
        },
        "metric_banner": {
            "badge": metrics[0] if metrics else "99.99% CONFIDENTIALITY",
            "desc": thesis[:90],
        },
        "step_flow": flow_steps,
        "grid_cards": grid_cards,
        "footer_takeaway": f"TAKEAWAY: Adopt {clean_topic[:35]} patterns to eliminate structural bottlenecks.",
    }

    deck = {
        "title": clean_topic,
        "template": "one_pager",
        "slides": [master_slide],
    }
    validate_and_normalize_one_pager_deck(deck)
    return deck


def map_summary_to_visual_infographic(summary: Dict[str, Any], topic: str = "", brand: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Map executive structured summary to Visual Infographic carousel template."""
    thesis = _clean_str(summary.get("thesis"), "Visual Infographic Playbook")
    takeaways = summary.get("takeaways") or []
    pillars = summary.get("pillars") or []
    metrics = summary.get("metrics") or ["10X SCALE"]
    flow = summary.get("flow") or []

    clean_topic = topic or "System Architecture"

    slides = [
        # Slide 1: Visual Hook
        {
            "n": 1,
            "title": clean_topic,
            "subtitle": thesis[:100],
            "diagram": {
                "type": "metric_callout",
                "metric": metrics[0],
                "label": "Primary Architecture SLA",
            },
        },
        # Slide 2: Pillars Grid
        {
            "n": 2,
            "title": "Architectural Pillars",
            "body": "Core foundational patterns enabling high resilience.",
            "diagram": {
                "type": "primitives_grid",
                "items": [
                    {"label": p.get("title", f"Pillar {i}"), "desc": p.get("description", "")[:60]}
                    for i, p in enumerate(pillars[:4], start=1)
                ],
            },
        },
        # Slide 3: Step-by-Step Flow
        {
            "n": 3,
            "title": "Sequential Execution Flow",
            "body": "Step-by-step pipeline progression from source to destination.",
            "diagram": {
                "type": "flowchart",
                "steps": [str(s)[:40] for s in flow[:4]],
            },
        },
        # Slide 4: Key Metrics
        {
            "n": 4,
            "title": "Measured Impact & Performance",
            "body": "Quantitative benchmarks achieved under production load.",
            "metrics": [{"val": m, "label": f"Metric {i}"} for i, m in enumerate(metrics[:3], start=1)],
        },
        # Slide 5: Strategic Takeaways
        {
            "n": 5,
            "title": "Core Takeaways",
            "bullets": [str(t)[:90] for t in takeaways[:4]],
            "cta": "Bookmark this architectural overview.",
        },
    ]

    return {
        "title": clean_topic,
        "template": "visual_infographic",
        "slides": slides,
    }


def map_summary_to_standard_carousel(summary: Dict[str, Any], template_id: str, topic: str = "", brand: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Map summary to classic, listicle, or story carousel templates."""
    thesis = _clean_str(summary.get("thesis"), "Executive Overview")
    takeaways = summary.get("takeaways") or ["Key insight 1", "Key insight 2", "Key insight 3"]
    pillars = summary.get("pillars") or [{"title": "Foundation", "description": "Core architecture."}]
    metrics = summary.get("metrics") or ["10X Improvement"]
    clean_topic = topic or "Executive Strategy"

    if template_id == "listicle":
        slides = [
            {"n": 1, "title": clean_topic, "subtitle": thesis[:120], "bullets": ["5 Critical Engineering Insights"]},
        ]
        for idx, t in enumerate(takeaways[:4], start=1):
            t_str = str(t)
            parts = t_str.split(":", 1) if ":" in t_str else (f"Point 0{idx}", t_str)
            slides.append({
                "n": idx + 1,
                "title": f"0{idx}. {parts[0].strip()[:35]}",
                "body": parts[1].strip()[:140] if len(parts) > 1 else t_str[:140],
                "bullets": [f"Benchmark: {metrics[min(idx-1, len(metrics)-1)]}"],
            })
        slides.append({
            "n": len(slides) + 1,
            "title": "Summary & Next Steps",
            "body": "Apply these takeaways to accelerate your architecture roadmap.",
            "bullets": [str(t)[:80] for t in takeaways[:3]],
        })

    elif template_id == "story":
        slides = [
            {"n": 1, "title": f"The Crisis in {clean_topic[:30]}", "body": thesis[:140], "bullets": ["The Hidden Structural Bottleneck"]},
            {"n": 2, "title": "The Root Dilemma", "body": "Why legacy patterns fail under scale and complexity.", "bullets": [str(takeaways[0])[:80]] if takeaways else []},
            {"n": 3, "title": "The Breakthrough Strategy", "body": "Re-architecting with clean domain boundaries.", "bullets": [str(p.get("title", "Pattern"))[:60] for p in pillars[:3]]},
            {"n": 4, "title": "Production Validation", "body": f"Measured performance reached {metrics[0]}.", "bullets": [str(m) for m in metrics[:3]]},
            {"n": 5, "title": "The Moral of the Architecture", "body": "Decoupling systems unlocks compounding engineering velocity.", "bullets": [str(t)[:80] for t in takeaways[:3]]},
        ]

    else: # classic
        slides = [
            {"n": 1, "title": clean_topic, "subtitle": thesis[:120], "bullets": ["Executive Briefing"]},
            {"n": 2, "title": "Core Challenges & Context", "body": thesis[:150], "bullets": [str(t)[:80] for t in takeaways[:2]]},
            {"n": 3, "title": "Architectural Foundation", "body": "Key technical pillars and isolation boundaries.", "bullets": [str(p.get("title", "Pillar"))[:60] for p in pillars[:3]]},
            {"n": 4, "title": "Operational Performance", "body": "Quantitative benchmarks and observability metrics.", "bullets": [str(m) for m in metrics[:3]]},
            {"n": 5, "title": "Actionable Summary", "body": "Strategic execution plan for enterprise deployment.", "bullets": [str(t)[:80] for t in takeaways[:3]]},
        ]

    return {
        "title": clean_topic,
        "template": template_id,
        "slides": slides,
    }


def map_summary_to_carousel_draft(
    summary: Dict[str, Any],
    template_id: str,
    channel: str = "linkedin",
    topic: str = "",
    brand: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Universal pure-code mapper from executive summary to any carousel template draft."""
    if template_id == "bold_editorial":
        deck = map_summary_to_bold_editorial(summary, topic=topic, brand=brand)
    elif template_id == "one_pager":
        deck = map_summary_to_one_pager(summary, topic=topic, brand=brand)
    elif template_id == "visual_infographic":
        deck = map_summary_to_visual_infographic(summary, topic=topic, brand=brand)
    else:
        deck = map_summary_to_standard_carousel(summary, template_id=template_id, topic=topic, brand=brand)

    deck["channel"] = channel
    deck["template"] = template_id

    # Code-render HTML preview instantly (0ms latency, 0 tokens)
    preview_html = generate_carousel_html(deck_data=deck, channel=channel, brand=brand)

    return {
        "format": "carousel",
        "template_id": template_id,
        "draft_data": deck,
        "preview_html": preview_html,
    }
