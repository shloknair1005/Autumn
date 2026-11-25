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
    granular_milestones = summary.get("granular_milestones") or []
    hook_data = summary.get("contrarian_hook") or {}
    paradigm_shift = summary.get("paradigm_shift") or {}
    tradeoffs = summary.get("tradeoffs") or {}
    comparison_dimensions = summary.get("comparison_dimensions") or []

    clean_topic = topic or (pillars[0].get("title") if isinstance(pillars[0], dict) else "SYSTEM DESIGN")
    first_metric = metrics[0] if metrics else "10X VELOCITY"

    # Slide 1: Editorial Hook (Cover)
    pre_word = hook_data.get("pre") or "HOW TO ARCHITECT"
    accent_word = hook_data.get("accent") or "ENTERPRISE"
    topic_keyword = hook_data.get("topic") or clean_topic.upper()

    slide_hook = {
        "archetype": "editorial_hook",
        "headline_pre": pre_word,
        "headline_accent": accent_word,
        "brand_badge": {"name": (topic or "Autumn")[:18], "color": "navy"},
        "boxed_keyword": topic_keyword[:24],
        "kicker": "EXECUTIVE ARCHITECTURE PLAYBOOK",
        "anchor_stat": {"label": "PRIMARY TARGET SLA:", "value": first_metric},
    }

    # Slide 2: Vertical Journey (Step-by-step roadmap)
    milestones = []
    if granular_milestones:
        for idx, gm in enumerate(granular_milestones[:4], start=1):
            gm_phase = gm.get("phase") or f"0{idx}"
            gm_title = gm.get("title") or f"Phase {idx}"
            gm_desc = gm.get("desc") or "Execute architectural milestone."
            gm_metric = gm.get("metric") or ""
            full_desc = f"{gm_desc} ({gm_metric})" if gm_metric else gm_desc
            milestones.append({
                "num": str(gm_phase)[:4],
                "title": gm_title[:35],
                "desc": full_desc[:120],
            })
    else:
        flow = summary.get("flow") or ["1. Ingestion", "2. Processing", "3. Benchmarks", "4. Deployment"]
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

    final_title = paradigm_shift.get("after_title") or "Autonomous Production Target"
    slide_journey = {
        "archetype": "vertical_journey",
        "headline_black": "EXECUTION",
        "boxed_keyword": "ROADMAP",
        "milestones": milestones,
        "final_milestone": {"title": final_title[:35], "badge": "check"},
    }

    # Slide 3: Proof Matrix (Show Proof, Not Traits)
    matrix_rows = []
    if comparison_dimensions:
        for cd in comparison_dimensions[:5]:
            crit = cd.get("criterion", "Dimension")
            target = cd.get("target", "Target SLA")
            matrix_rows.append({"left": crit[:28], "right": target[:65]})
    else:
        for p in pillars[:5]:
            p_title = p.get("title", "Capability") if isinstance(p, dict) else str(p)
            p_desc = p.get("description", "Verified system evidence") if isinstance(p, dict) else "Implemented pattern"
            matrix_rows.append({"left": p_title[:28], "right": p_desc[:65]})

    while len(matrix_rows) < 4:
        idx = len(matrix_rows) + 1
        matrix_rows.append({"left": f"Pillar 0{idx}", "right": "Concrete production implementation verified"})

    punchline = tradeoffs.get("recommendation") or "BRING REAL PRODUCTION EVIDENCE FOR EACH."
    slide_matrix = {
        "archetype": "proof_matrix",
        "headline_pre": "SHOW",
        "boxed_keyword": "PROOF,",
        "headline_post": "NOT TRAITS.",
        "left_col_title": "CRITERIA / DIMENSION",
        "right_col_title": "BENCHMARK SPECIFICATION",
        "rows": matrix_rows,
        "punchline_banner": punchline[:65].upper(),
    }

    # Slide 4: Playbook Framework (Core Rules)
    framework_pillars = []
    tags = ["CRITICAL", "HIGH-SLA", "RESILIENCE", "THROUGHPUT"]
    for idx, p in enumerate(pillars[:3]):
        p_title = p.get("title", "Rule") if isinstance(p, dict) else str(p)
        p_desc = p.get("description", "Execute with high precision.") if isinstance(p, dict) else "Standard practice."
        framework_pillars.append({
            "num": f"0{idx + 1}",
            "title": p_title[:30],
            "principle": p_desc[:120],
            "tag": tags[idx % len(tags)],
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
    entities = summary.get("technical_entities") or ["Kafka", "Spark", "PostgreSQL", "gRPC"]
    paradigm_shift = summary.get("paradigm_shift") or {}
    tradeoffs = summary.get("tradeoffs") or {}

    clean_topic = topic or "Enterprise System Architecture"

    before_title = paradigm_shift.get("before_title") or (pillars[0].get("title") if pillars else "Legacy Approach")
    before_desc = paradigm_shift.get("before_desc") or "Stateful monolith with high latency"
    after_title = paradigm_shift.get("after_title") or (pillars[1].get("title") if len(pillars) > 1 else "Modern System")
    after_desc = paradigm_shift.get("after_desc") or "Event-driven asynchronous services"

    # 6-Card Breakdown Grid with authentic technical titles
    grid_cards = []
    for idx, t in enumerate(takeaways[:6], start=1):
        t_str = str(t)
        header = f"PILLAR 0{idx}"
        if ":" in t_str:
            parts = t_str.split(":", 1)
            title = parts[0].strip()[:24]
            desc = parts[1].strip()[:90]
        else:
            # Derive title from entity or actionable phrase
            entity_hint = entities[idx - 1] if idx - 1 < len(entities) else f"Principle 0{idx}"
            title = entity_hint[:24]
            desc = t_str[:90]
        grid_cards.append({
            "header": header,
            "title": title,
            "desc": desc,
        })

    while len(grid_cards) < 6:
        idx = len(grid_cards) + 1
        entity_hint = entities[idx - 1] if idx - 1 < len(entities) else f"Pattern 0{idx}"
        grid_cards.append({
            "header": f"PILLAR 0{idx}",
            "title": entity_hint[:24],
            "desc": "Deterministic execution with automated monitoring and failover.",
        })

    flow_steps = []
    for idx, step in enumerate(flow[:4], start=1):
        flow_steps.append({"num": f"0{idx}", "label": str(step).lstrip("0123456789. ")[:24]})

    node_left = [entities[0] if len(entities) > 0 else "Synchronous App", "Central DB", "Batch Ingress"]
    node_right = [entities[1] if len(entities) > 1 else "Event Streams", "State Store", "Edge Routing"]

    master_slide = {
        "n": 1,
        "archetype": "dual_paradigm",
        "header_category": "AUTUMN • ARCHITECTURE",
        "header_format": "4:5 ONE-PAGER CHEAT SHEET",
        "badge_kicker": "SYSTEM PARADIGM SHIFT",
        "headline": f"Why Modern Teams Migrate to {clean_topic[:30]}",
        "subhead": thesis[:120],
        "left_paradigm": {
            "title": before_title[:25],
            "tag": "Legacy",
            "nodes": node_left,
            "footer_label": before_desc[:35],
        },
        "right_paradigm": {
            "title": after_title[:25],
            "tag": "Target",
            "nodes": node_right,
            "footer_label": after_desc[:35],
        },
        "metric_banner": {
            "badge": metrics[0] if metrics else "99.99% AVAILABILITY",
            "desc": tradeoffs.get("recommendation", thesis)[:90],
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
    granular_milestones = summary.get("granular_milestones") or []
    flow = summary.get("flow") or []
    entities = summary.get("technical_entities") or ["Architecture Core"]

    clean_topic = topic or "System Architecture"

    # Step labels from granular milestones or flow
    flow_labels = []
    if granular_milestones:
        flow_labels = [gm.get("title", f"Step {i}")[:40] for i, gm in enumerate(granular_milestones[:4], start=1)]
    else:
        flow_labels = [str(s).lstrip("0123456789. ")[:40] for s in flow[:4]]

    metric_labels = ["Primary SLA Target", "Processing Latency", "Throughput Benchmark", "Uptime Guarantee"]

    slides = [
        # Slide 1: Visual Hook
        {
            "n": 1,
            "title": clean_topic,
            "subtitle": thesis[:100],
            "diagram": {
                "type": "metric_callout",
                "metric": metrics[0],
                "label": f"{entities[0]} SLA Benchmark" if entities else "Primary Architecture SLA",
            },
        },
        # Slide 2: Pillars Grid
        {
            "n": 2,
            "title": "Architectural Pillars",
            "body": "Core foundational patterns enabling high resilience and decoupling.",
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
                "steps": flow_labels,
            },
        },
        # Slide 4: Key Metrics
        {
            "n": 4,
            "title": "Measured Impact & Performance",
            "body": "Quantitative benchmarks achieved under production load.",
            "metrics": [{"val": m, "label": metric_labels[i % len(metric_labels)]} for i, m in enumerate(metrics[:3], start=1)],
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
    takeaways = summary.get("takeaways") or ["Decouple boundaries", "Enforce contracts", "Automate failover"]
    pillars = summary.get("pillars") or [{"title": "Foundation", "description": "Core architecture."}]
    metrics = summary.get("metrics") or ["10X Improvement"]
    paradigm_shift = summary.get("paradigm_shift") or {}
    tradeoffs = summary.get("tradeoffs") or {}
    granular_milestones = summary.get("granular_milestones") or []
    entities = summary.get("technical_entities") or ["Ingestion", "State Store", "Production Sink"]
    clean_topic = topic or "Executive Strategy"

    if template_id == "listicle":
        entities_str = ", ".join(entities[:3]) if entities else "Modern System Design"
        slides = [
            {
                "n": 1,
                "title": clean_topic,
                "subtitle": f"Strategic architecture across {entities_str}. {thesis[:80]}",
                "bullets": [f"Focus: {entities_str[:50]}", "5 Critical Engineering Insights"],
            },
        ]
        for idx, t in enumerate(takeaways[:4], start=1):
            t_str = str(t)
            if ":" in t_str:
                parts = t_str.split(":", 1)
                item_title = parts[0].strip()
                item_body = parts[1].strip()
            else:
                words = t_str.split()
                item_title = " ".join(words[:4])
                item_body = t_str
            entity_tag = entities[min(idx-1, len(entities)-1)] if entities else "Architecture"
            slides.append({
                "n": idx + 1,
                "title": f"0{idx}. {item_title[:35]}",
                "body": item_body[:140],
                "bullets": [f"{entity_tag} Benchmark: {metrics[min(idx-1, len(metrics)-1)]}"],
            })
        slides.append({
            "n": len(slides) + 1,
            "title": "Summary & Next Steps",
            "body": tradeoffs.get("recommendation", "Apply these takeaways to accelerate your architecture roadmap.")[:140],
            "bullets": [str(t)[:80] for t in takeaways[:3]],
        })

    elif template_id == "story":
        before_title = paradigm_shift.get("before_title") or "The Legacy Bottleneck"
        before_desc = paradigm_shift.get("before_desc") or thesis[:140]
        after_title = paradigm_shift.get("after_title") or "The Modern Architecture"
        after_desc = paradigm_shift.get("after_desc") or "Decoupled asynchronous boundaries."

        slides = [
            {"n": 1, "title": f"The Crisis in {clean_topic[:30]}", "body": before_desc[:140], "bullets": [before_title[:45], f"Targeting {entities[0]}"] if entities else [before_title[:45]]},
            {"n": 2, "title": "The Root Dilemma", "body": tradeoffs.get("left", "Why legacy patterns fail under scale and concurrency.")[:140], "bullets": [f"{entities[min(1, len(entities)-1)]}: {tradeoffs.get('left', 'Scale bottleneck')[:40]}"]},
            {"n": 3, "title": "The Breakthrough Strategy", "body": after_desc[:140], "bullets": [after_title[:45], f"Driven by {entities[-1]}"]},
            {"n": 4, "title": "Production Validation", "body": f"Measured performance reached {metrics[0]}.", "bullets": [str(m) for m in metrics[:3]]},
            {"n": 5, "title": "The Moral of the Architecture", "body": tradeoffs.get("recommendation", "Decoupling systems unlocks compounding engineering velocity.")[:140], "bullets": [str(t)[:80] for t in takeaways[:3]]},
        ]

    else:  # classic
        entities = summary.get("technical_entities") or ["Ingestion", "State Store", "Production Sink"]
        before_title = paradigm_shift.get("before_title") or "LEGACY PATTERN"
        before_desc = paradigm_shift.get("before_desc") or thesis[:100]
        after_title = paradigm_shift.get("after_title") or "TARGET ARCHITECTURE"
        after_desc = paradigm_shift.get("after_desc") or "Decoupled asynchronous boundaries."

        circuit_nodes = [
            {"badge": "01", "title": (entities[0] if entities else "Source Ingress")[:16], "sub": "Input Source"},
            {"badge": "✓", "title": (entities[1] if len(entities) > 1 else "State Core")[:16], "sub": "Validation"},
            {"badge": (metrics[0][:6] if metrics else "10x"), "title": (entities[2] if len(entities) > 2 else "Verified Sink")[:16], "sub": "SLA Target"},
        ]

        old_points = [before_desc[:70]]
        if takeaways:
            old_points.append(str(takeaways[0])[:70])
        new_points = [after_desc[:70]]
        if len(takeaways) > 1:
            new_points.append(str(takeaways[1])[:70])

        step_items = []
        if granular_milestones:
            for i, gm in enumerate(granular_milestones[:2], start=1):
                step_items.append({
                    "num": i,
                    "title": gm.get("title", f"Phase {i}")[:28],
                    "badge": gm.get("metric", "Verified")[:14],
                    "desc": gm.get("desc", "Production deployment milestone.")[:100],
                })
        else:
            step_items = [
                {"num": 1, "title": "Contract Ingestion", "badge": "Automated", "desc": "Schema validation and producer boundary decoupling."},
                {"num": 2, "title": "Stream Execution", "badge": "SLA Guard", "desc": "Continuous processing with deterministic checkpoint recovery."},
            ]

        slides = [
            {
                "n": 1,
                "title": clean_topic,
                "subtitle": thesis[:120],
                "circuit_nodes": circuit_nodes,
                "bullets": ["Executive Briefing"],
            },
            {
                "n": 2,
                "title": f"The Shift from {before_title[:24]}",
                "kicker": "ARCHITECTURAL BOTTLENECK",
                "old_way": {
                    "label": before_title[:24].upper(),
                    "badge": "High Friction",
                    "points": old_points,
                },
                "new_way": {
                    "label": after_title[:24].upper(),
                    "badge": (metrics[0][:14] if metrics else "10x Faster"),
                    "points": new_points,
                },
            },
            {
                "n": 3,
                "title": "Architectural Foundation & Pillars",
                "kicker": "SYSTEM INTEGRITY",
                "steps": step_items,
                "warning_box": {
                    "title": "Production Invariant",
                    "desc": (tradeoffs.get("recommendation", "Establish strict contracts before routing production traffic.")[:120]),
                },
            },
            {
                "n": 4,
                "title": "Operational Performance",
                "body": f"Production benchmarks verified across {metrics[0]}.",
                "bullets": [str(m) for m in metrics[:3]],
            },
            {
                "n": 5,
                "title": "Actionable Summary",
                "body": tradeoffs.get("recommendation", "Strategic execution plan for enterprise deployment.")[:150],
                "bullets": [str(t)[:80] for t in takeaways[:3]],
            },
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
