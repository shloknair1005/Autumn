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
    opts: Optional[Dict[str, Any]] = None,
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
    entities = summary.get("technical_entities") or ["Ingestion Engine", "State Store", "Verification Sink"]
    paradigm_shift = summary.get("paradigm_shift") or {}
    tradeoffs = summary.get("tradeoffs") or {}
    granular_milestones = summary.get("granular_milestones") or []
    comparison_dimensions = summary.get("comparison_dimensions") or []

    clean_topic = topic or "Enterprise System Architecture"
    brand_dict = brand or {"brand_name": "Autumn Publication", "brand_handle": "@autumn"}
    entities_str = ", ".join(entities[:3]) if entities else clean_topic

    before_title = paradigm_shift.get("before_title") or "Legacy Monolith"
    before_desc = paradigm_shift.get("before_desc") or "Synchronous tight coupling with cascading latency spikes."
    after_title = paradigm_shift.get("after_title") or "Target Streaming Mesh"
    after_desc = paradigm_shift.get("after_desc") or "Decoupled asynchronous boundaries with contract enforcement."

    # Code card preparation
    opts_dict = opts or {}
    code_anchor = summary.get("code_anchor") or opts_dict.get("code_snippet") or {}
    ca_lang = code_anchor.get("language") or "python"
    ca_fname = code_anchor.get("filename") or f"{clean_topic.lower().replace(' ', '_')[:20]}_pipeline.{'py' if ca_lang == 'python' else 'sql'}"
    ca_snippet = code_anchor.get("snippet") or (
        f"# Production pipeline implementation for {entities[0] if entities else 'Ingress'}\n"
        f"from typing import AsyncIterator, Dict, Any\n\n"
        f"async def process_stream(event_stream: AsyncIterator[Dict[str, Any]]) -> None:\n"
        f"    async for record in event_stream:\n"
        f"        # Enforce strict contract boundary\n"
        f"        payload = validate_schema(record)\n"
        f"        await sink_to_{entities[1].lower().replace(' ', '_') if len(entities) > 1 else 'storage'}(payload)\n"
    )
    code_card = {
        "filename": ca_fname,
        "language": ca_lang,
        "code": ca_snippet,
        "is_synthetic": code_anchor.get("is_synthetic", True if not code_anchor.get("github_url") else False),
        "github_url": code_anchor.get("github_url", ""),
        "line_start": code_anchor.get("line_start"),
        "line_end": code_anchor.get("line_end"),
    }

    # Comparison table preparation
    if comparison_dimensions:
        comp_headers = ["Architectural Dimension", before_title[:28], after_title[:28]]
        comp_rows = [
            [
                cd.get("dimension", f"Criterion {i}"),
                cd.get("legacy", "High Coupling / Rigid"),
                cd.get("modern", "Sub-second / Resilient"),
            ]
            for i, cd in enumerate(comparison_dimensions, start=1)
        ]
    else:
        comp_headers = ["Architectural Dimension", before_title[:28], after_title[:28]]
        comp_rows = [
            ["Latency & Throughput", "Batch cycles (> 15m), lock contention", f"Sub-second streaming, target: {metrics[0] if metrics else '< 100ms'}"],
            ["State Isolation", "Shared relational DB, brittle coupling", f"Contract-enforced boundaries across {entities[0] if entities else 'services'}"],
            ["Failure Recovery", "Manual backfill scripts, cascade failures", "Deterministic checkpointing & replay isolation"],
        ]
    comparison_table = {
        "headers": comp_headers,
        "rows": comp_rows,
    }

    if template_id == "how_to":
        title = f"How to Architect {clean_topic[:40]}: An Engineering Walkthrough"
        subtitle = f"A step-by-step technical implementation guide based on production {entities_str} patterns."
        sections = [
            {
                "kicker": "PHASE 01 // SETUP & REQUIREMENTS",
                "heading": "1. Problem Framing & Core Thesis",
                "content": (
                    f"{thesis}\n\n"
                    f"Before deploying changes to production, teams must establish baseline latency profiles and boundary contracts across active components. "
                    f"Legacy patterns fail when synchronous bottlenecks introduce cascading backpressure under sudden traffic spikes."
                ),
                "list_items": [str(t)[:100] for t in takeaways[:3]],
                "callout": {
                    "type": "insight",
                    "quote": tradeoffs.get("tension", "Decoupled boundaries isolate failure domains while preserving engineering velocity."),
                },
            },
            {
                "kicker": "PHASE 02 // CODE & CONFIGURATION",
                "heading": "2. Step-by-Step Implementation & Configuration",
                "content": (
                    f"Follow this phased implementation to decouple state transitions and enforce schema contracts across {entities_str}.\n\n"
                    f"The execution pipeline below guarantees deterministic routing and backpressure management under high load."
                ),
                "code_snippet": code_card,
                "list_items": [f"Step {idx}: {s}" for idx, s in enumerate(flow[:4], start=1)],
            },
            {
                "kicker": "PHASE 03 // ARCHITECTURAL TRADE-OFFS",
                "heading": "3. Comparative Trade-offs & Production Invariants",
                "content": (
                    f"Evaluating {before_title} against {after_title} demonstrates why modern contract boundaries succeed in enterprise environments.\n\n"
                    f"Review the operational dimensions below before finalizing your production rollout plan."
                ),
                "comparison_table": comparison_table,
                "callout": {
                    "type": "warning",
                    "quote": tradeoffs.get("left", "Do not bypass schema validation for temporary throughput gains; silent data corruption cascades downstream."),
                },
            },
            {
                "kicker": "PHASE 04 // BENCHMARKS & RUNBOOK",
                "heading": "4. Measured Verification & Production Benchmarks",
                "content": (
                    f"Validate your rollout against rigorous production benchmarks. Target performance: {', '.join(metrics)}.\n\n"
                    f"Establish continuous canary telemetry to detect performance regressions before customer SLAs are impacted."
                ),
                "list_items": [f"Measured SLA Target: {m}" for m in metrics[:4]],
            },
        ]

    elif template_id == "listicle":
        title = f"Top Architectural Patterns in {clean_topic[:35]}: 5 Critical Lessons"
        subtitle = f"Key technical takeaways, failure modes, and performance trade-offs distilled from production {entities_str}."
        lesson_1_title = takeaways[0].split(":", 1)[0] if takeaways else "Decoupled Domain Isolation"
        lesson_1_body = takeaways[0].split(":", 1)[1] if (takeaways and ":" in takeaways[0]) else (takeaways[0] if takeaways else thesis)
        
        lesson_2_title = takeaways[1].split(":", 1)[0] if len(takeaways) > 1 else "Contract-First Ingestion"
        lesson_2_body = takeaways[1].split(":", 1)[1] if (len(takeaways) > 1 and ":" in takeaways[1]) else (takeaways[1] if len(takeaways) > 1 else "Enforce strict schema validation at entry boundaries.")

        lesson_3_title = takeaways[2].split(":", 1)[0] if len(takeaways) > 2 else "Distributed State Coordination"
        lesson_3_body = takeaways[2].split(":", 1)[1] if (len(takeaways) > 2 and ":" in takeaways[2]) else (takeaways[2] if len(takeaways) > 2 else "Isolate state mutations to preserve deterministic consistency.")

        sections = [
            {
                "kicker": "LESSON 01 // ISOLATION",
                "heading": f"1. {lesson_1_title[:38]}",
                "content": (
                    f"{lesson_1_body.strip()}\n\n"
                    f"Maintaining strict boundary contracts guarantees that component failures remain localized and non-cascading. "
                    f"When upstream dependencies experience latency spikes, circuit breakers prevent resource pool exhaustion."
                ),
                "list_items": [
                    f"Primary Entity: {entities[0] if entities else 'Ingestion Service'}",
                    f"Target Performance: {metrics[0] if metrics else '< 100ms'}",
                ],
            },
            {
                "kicker": "LESSON 02 // IMPLEMENTATION",
                "heading": f"2. {lesson_2_title[:38]}",
                "content": (
                    f"{lesson_2_body.strip()}\n\n"
                    f"The code snippet below illustrates how contract enforcement acts as a firewall against corrupted state propagation."
                ),
                "code_snippet": code_card,
                "list_items": [
                    "Automated schema validation on ingress",
                    "Deterministic backpressure with zero buffer overflows",
                ],
            },
            {
                "kicker": "LESSON 03 // ARCHITECTURAL DIVERGENCE",
                "heading": f"3. {lesson_3_title[:38]}",
                "content": (
                    f"Choosing between {before_title} and {after_title} is not merely a tooling preference—it dictates operational survivability.\n\n"
                    f"Compare the critical architectural criteria across both paradigms below:"
                ),
                "comparison_table": comparison_table,
            },
            {
                "kicker": "LESSON 04 // OPERATIONAL INVARIANTS",
                "heading": f"4. Deterministic Failover & Replayability",
                "content": (
                    f"Production systems must provide predictable recovery semantics during outage events.\n\n"
                    f"{tradeoffs.get('recommendation', 'Decouple stateful sinks to enable replay without side-effects on active producers.')}"
                ),
                "callout": {
                    "type": "insight",
                    "quote": tradeoffs.get("tension", "Balancing immediate consistency against horizontal scaling requires explicit boundary definitions."),
                },
                "list_items": [
                    f"Fault Tolerance SLA: {metrics[min(1, len(metrics)-1)]}",
                    "Automated dead-letter queue routing with active telemetry",
                ],
            },
            {
                "kicker": "LESSON 05 // CONTINUOUS VERIFICATION",
                "heading": "5. Continuous Verification & Production Telemetry",
                "content": (
                    f"Architectural choices remain valid only as long as telemetry confirms performance under authentic user load.\n\n"
                    f"Integrate synthetic workload testing directly into continuous deployment pipelines to safeguard SLA commitments."
                ),
                "list_items": [f"Production Indicator: {m}" for m in metrics[:3]],
            },
        ]

    else:  # classic
        title = f"Inside {clean_topic[:40]}: Deep-Dive System Architecture"
        subtitle = f"{thesis[:120]} An in-depth engineering breakdown of modern state dynamics, operational trade-offs, and production telemetry."
        sections = [
            {
                "kicker": "EXECUTIVE CONTEXT",
                "heading": "The Evolution of Modern Infrastructure",
                "content": (
                    f"{thesis}\n\n"
                    f"Legacy architectures struggle to balance real-time responsiveness with deterministic consistency. In high-concurrency environments involving {entities_str}, "
                    f"attempting to solve scaling bottlenecks with brute-force compute leads to escalating lock contention and fragile failure cascades."
                ),
                "callout": {
                    "type": "insight",
                    "quote": tradeoffs.get("tension", "Architectural resilience requires moving from monolithic shared state to event-driven, decoupled isolation."),
                },
                "list_items": [str(t)[:100] for t in takeaways[:3]],
            },
            {
                "kicker": "SYSTEM BLUEPRINT & RUNTIME",
                "heading": "Architectural Foundation & Ingress Pipeline",
                "content": (
                    f"To eliminate operational bottlenecks, system components must enforce rigorous schema validation and explicit isolation. "
                    f"The implementation boundary below illustrates deterministic handling for {entities[0] if entities else 'core ingress'}.\n\n"
                    f"Notice how backpressure and failure propagation are handled deterministically, preventing downstream cascades across {', '.join(entities[1:3]) if len(entities) > 1 else 'connected services'}."
                ),
                "code_snippet": code_card,
                "list_items": [
                    f"{p.get('title')}: {p.get('description')}" if isinstance(p, dict) else str(p)
                    for p in pillars
                ],
            },
            {
                "kicker": "ARCHITECTURAL MATRIX",
                "heading": "Comparative Trade-offs: Paradigm Analysis",
                "content": (
                    f"Evaluating {before_title} against {after_title} reveals critical operational divergence.\n\n"
                    f"By measuring SLA boundaries under peak concurrency, the target architecture demonstrates significant compounding benefits in throughput and fault tolerance."
                ),
                "comparison_table": comparison_table,
                "callout": {
                    "type": "warning",
                    "quote": tradeoffs.get("left", "Legacy synchronous chains expose every service to the weakest link's tail latency."),
                },
            },
            {
                "kicker": "OPERATIONAL RUNBOOK",
                "heading": "Measured Benchmarks & Production Runbook",
                "content": (
                    f"Production performance verifies the viability of this design. Key indicators: {', '.join(metrics)}.\n\n"
                    f"{tradeoffs.get('recommendation', 'Establish strict contracts before routing production traffic.')} "
                    f"Following this operational discipline guarantees consistent service levels even during major infrastructure disruptions."
                ),
                "list_items": [f"Verified Benchmark: {m}" for m in metrics[:4]],
            },
        ]

    draft = {
        "title": title,
        "subtitle": subtitle,
        "reading_time": "5 min read",
        "tldr": thesis,
        "sections": sections,
        "tags": entities[:5] if entities else ["Architecture", "Engineering", "SystemDesign"],
        "template": template_id,
    }

    preview_html = render_editorial_html(draft=draft, brand=brand_dict)

    return {
        "format": "blog",
        "template_id": template_id,
        "draft_data": draft,
        "preview_html": preview_html,
    }
