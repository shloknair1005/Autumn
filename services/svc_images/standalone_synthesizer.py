"""Dynamic synthesizer for standalone infographic specifications from topics and archetypes."""

import json
import logging
import os
import re
from typing import Any, Dict, Optional

logger = logging.getLogger("svc_images.standalone_synthesizer")


def synthesize_diagram_spec(
    topic: str,
    archetype: str = "flowchart",
    title: Optional[str] = None,
    caption: Optional[str] = None,
    use_llm: bool = False,
) -> Dict[str, Any]:
    """Synthesize a complete infographic specification for a given topic and archetype."""
    topic_clean = (topic or "Modern Technical Architecture").strip()
    archetype_clean = (archetype or "flowchart").lower().strip()

    # Attempt LLM synthesis only if explicitly requested and API key is present
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if use_llm and api_key:
        try:
            from shared.llm import generate
            sys_prompt = (
                "You are an expert technical illustrator and system architect for Anthropic and Modern Data 101. "
                "Synthesize a publication-grade JSON specification for an infographic diagram matching the requested archetype. "
                "Return ONLY a valid JSON object matching the archetype schema. Do not wrap in markdown quotes if possible."
            )
            user_prompt = (
                f"Topic: {topic_clean}\n"
                f"Archetype: {archetype_clean}\n"
                f"Requirements: Highly technical, concrete names, realistic metrics, concise descriptions."
            )
            raw = generate(sys_prompt, user_prompt, temperature=0.3, max_tokens=1500)
            json_match = re.search(r"\{.*\}", raw, re.DOTALL)
            if json_match:
                spec = json.loads(json_match.group(0))
                spec["infog_type"] = archetype_clean
                if not spec.get("title"):
                    spec["title"] = title or f"{topic_clean}: System Architecture"
                if not spec.get("caption"):
                    spec["caption"] = caption or f"Architectural breakdown and operational topology for {topic_clean}."
                return spec
        except Exception as e:
            logger.info(f"LLM synthesis fallback to intelligent template generator: {e}")

    # Deterministic Intelligent Template Synthesizer
    disp_title = title or f"{topic_clean}: Operational Architecture"
    disp_caption = caption or f"Technical flow and systematic principles underpinning {topic_clean}."

    if archetype_clean == "flowchart":
        return {
            "infog_type": "flowchart",
            "title": disp_title,
            "caption": disp_caption,
            "stages": [
                {
                    "title": f"Context & Request Ingestion",
                    "description": f"Capture incoming payloads, parameters, and constraints for {topic_clean}",
                    "badge": "STAGE 01: INGESTION",
                    "chip": "● Live Event Stream",
                },
                {
                    "title": "Deterministic Validation Gate",
                    "question": f"Validates {topic_clean} Schema & Policies?",
                    "description": "Verifies boundary types, invariants, and security rules",
                    "badge": "DECISION GATE",
                },
                {
                    "title": f"Direct Execution Engine",
                    "description": f"Autonomous synthesis and processing of verified {topic_clean} inputs",
                    "badge": "FAST PATH  •  DETERMINISTIC",
                    "metric": "Latency < 200ms  •  Auto-Passed",
                },
                {
                    "title": "Escalation & Recovery Loop",
                    "description": f"Reflection diagnosis, schema repair, and HITL review for {topic_clean}",
                    "badge": "REVIEW GATE  •  ESCALATION",
                    "metric": "Self-Correction  •  Audit Logged",
                },
                {
                    "title": f"Verified Release State",
                    "description": f"Published {topic_clean} state with full trace telemetry and provenance",
                    "badge": "TERMINAL STATE",
                    "chip": "✓ Production Ready",
                },
            ],
        }

    elif archetype_clean == "narrative_story":
        return {
            "infog_type": "narrative_story",
            "title": disp_title,
            "caption": disp_caption,
            "quote": f"Transitioning to decoupled, self-healing architecture transformed our operational velocity for {topic_clean}.",
            "chapters": [
                {
                    "chapter": "01",
                    "phase": "The Catalyst",
                    "title": "Legacy Sprawl",
                    "description": f"Ad-hoc approaches to {topic_clean} caused brittle point-to-point operational debt.",
                    "chip": "STATUS: HIGH FRICTION",
                },
                {
                    "chapter": "02",
                    "phase": "The Friction",
                    "title": "Silent Regressions",
                    "description": f"Undetected schema mutations and missing guardrails broke downstream workflows.",
                    "chip": "RISK: BLIND REGRESSIONS",
                },
                {
                    "chapter": "03",
                    "phase": "The Shift",
                    "title": "Protocol Standardization",
                    "description": f"Decoupling semantic surfaces and establishing contract gates across services.",
                    "chip": "PARADIGM SHIFT",
                    "pivotal": True,
                },
                {
                    "chapter": "04",
                    "phase": "The Breakthrough",
                    "title": "Self-Healing Mesh",
                    "description": f"Microservices auto-reconcile state changes with deterministic validation.",
                    "chip": "SPEED: 10X VELOCITY",
                },
                {
                    "chapter": "05",
                    "phase": "The Horizon",
                    "title": "Compounding Flywheel",
                    "description": f"Continuous reliability, audit provenance, and 99.9% verifiable uptime.",
                    "chip": "OUTCOME: 99.9% UPTIME",
                },
            ],
        }

    elif archetype_clean == "layered_architecture":
        return {
            "infog_type": "layered_architecture",
            "title": disp_title,
            "caption": disp_caption,
            "tiers": [
                {
                    "name": f"Cognitive & Semantic Plane",
                    "role": f"Where {topic_clean} semantics, types, and logic are defined",
                    "badge": "SEMANTIC SURFACE",
                    "components": ["Typed Contracts", "Context Vaults", "Guardrail Rules", "Policy Enforcers"],
                },
                {
                    "name": "Protocol & Orchestration Boundary",
                    "role": f"Standardized interaction surface for {topic_clean}",
                    "badge": "INTEROP BOUNDARY",
                    "components": ["JSON-RPC Handshake", "Dynamic Capability Negotiation", "State Synchronizer"],
                },
                {
                    "name": "Transport & Infrastructure Layer",
                    "role": "Where physical pipes, storage, and security reside",
                    "badge": "PHYSICAL PIPES",
                    "components": ["HTTP / SSE Streaming", "Process Pipes", "TLS / OAuth2", "Trace Recorder"],
                },
            ],
        }

    elif archetype_clean == "hub_and_spoke":
        return {
            "infog_type": "hub_and_spoke",
            "title": disp_title,
            "caption": disp_caption,
            "inputs": [
                {"name": "Operational Databases", "type": "SQL / Warehouses"},
                {"name": "Microservice Services", "type": "REST / gRPC"},
                {"name": "Knowledge Repos", "type": "Docs / Vector DB"},
            ],
            "hub": {
                "title": f"{topic_clean.upper()} HUB",
                "subtitle": "Decoupled Semantic Bus",
                "badge": "UNIFIED PROTOCOL HUB",
            },
            "outputs": [
                {"name": "Autonomous Agents", "type": "Execution Trajectories"},
                {"name": "Executive Panels", "type": "Decision Interfaces"},
                {"name": "Scheduled Pipelines", "type": "Automation Batches"},
            ],
        }

    elif archetype_clean == "primitives_grid":
        return {
            "infog_type": "primitives_grid",
            "title": disp_title,
            "caption": disp_caption,
            "pillars": [
                {
                    "name": "Data Contracts",
                    "desc": f"Machine-enforced schema guarantees for {topic_clean}",
                    "badge": "PRIMITIVE 01",
                    "features": ["Semantic typing", "Backward compat checks", "Auto-rejection"],
                },
                {
                    "name": "Semantic Memory",
                    "desc": f"High-throughput context retrieval for {topic_clean}",
                    "badge": "PRIMITIVE 02",
                    "features": ["Sub-millisecond access", "Vector embeddings", "Deduplicated state"],
                },
                {
                    "name": "Observability Traces",
                    "desc": f"Cryptographic audit logs for every decision step",
                    "badge": "PRIMITIVE 03",
                    "features": ["OpenTelemetry spans", "Cost attribution", "Step audit logs"],
                },
                {
                    "name": "Self-Healing Jobs",
                    "desc": f"Reflective loops auto-correcting errors in {topic_clean}",
                    "badge": "PRIMITIVE 04",
                    "features": ["Reflection heuristics", "Dynamic patching", "Escalation thresholds"],
                },
            ],
            "foundation_label": f"⚡  STANDARDIZED {topic_clean.upper()} SUBSTRATE  •  SEPARATING CONCERNS TO SCALE ENTERPRISE AI",
        }

    elif archetype_clean == "flywheel_loop":
        return {
            "infog_type": "flywheel_loop",
            "title": disp_title,
            "caption": disp_caption,
            "nodes": [
                {
                    "name": f"Production Telemetry",
                    "role": f"Real-world {topic_clean} execution metrics",
                    "badge": "STEP 1: TELEMETRY",
                },
                {
                    "name": "Automated Evaluation",
                    "role": "Benchmarking fidelity, latency & efficiency",
                    "badge": "STEP 2: BENCHMARK",
                },
                {
                    "name": "Knowledge Codification",
                    "role": "Updating guidelines, contracts & policies",
                    "badge": "STEP 3: ENRICHMENT",
                },
                {
                    "name": "Targeted Deployment",
                    "role": f"High-fidelity execution of refined {topic_clean}",
                    "badge": "STEP 4: SYNTHESIS",
                },
            ],
            "center_label": f"COMPOUNDING {topic_clean.upper()} INTELLIGENCE",
        }

    elif archetype_clean == "anti_pattern_vs_solution":
        return {
            "infog_type": "anti_pattern_vs_solution",
            "title": disp_title,
            "caption": disp_caption,
            "anti_pattern": {
                "title": f"Fragmented Ad-Hoc {topic_clean}",
                "badge": "ANTI-PATTERN (FAILURES)",
                "points": [
                    f"Direct point-to-point coupling across {topic_clean} components",
                    "Silent regressions without runtime guardrails or telemetry",
                    "Multi-hour manual triage when upstream schema shifts occur",
                    "Exponential operational complexity as workload scales",
                ],
            },
            "solution": {
                "title": f"Decoupled & Verified {topic_clean}",
                "badge": "SOLUTION (RECOMMENDED)",
                "points": [
                    f"Unified protocol interface standardizing all {topic_clean} interactions",
                    "Strict schema validation gates catching anomalies before release",
                    "Self-healing reflection loops resolving edge cases autonomously",
                    "Linear scaling velocity with full cryptographic trace provenance",
                ],
            },
        }

    elif archetype_clean == "decision_matrix":
        return {
            "infog_type": "decision_matrix",
            "title": disp_title,
            "caption": disp_caption,
            "items": [
                {
                    "approach": "Monolithic Ad-Hoc",
                    "latency": "< 500ms",
                    "cost": "$",
                    "autonomy": "Low",
                    "resilience": "Poor",
                    "recommendation": "Trivial scripts only",
                },
                {
                    "approach": "Standard Pipeline",
                    "latency": "1 - 2s",
                    "cost": "$$",
                    "autonomy": "Medium",
                    "resilience": "Fair",
                    "recommendation": "Predictable batch jobs",
                },
                {
                    "approach": f"Decoupled {topic_clean}",
                    "latency": "2 - 5s",
                    "cost": "$$$",
                    "autonomy": "High",
                    "resilience": "Superior",
                    "recommendation": "Mission-critical enterprise workloads",
                },
            ],
        }

    elif archetype_clean == "quadrant_matrix":
        return {
            "infog_type": "quadrant_matrix",
            "title": disp_title,
            "caption": disp_caption,
            "x_axis": {"label": "Operational Complexity", "low": "Low", "high": "High"},
            "y_axis": {"label": f"{topic_clean} Autonomy", "low": "Supervised", "high": "Autonomous"},
            "quadrants": {
                "q1": {"title": "Assisted Copilot", "badge": "SAFE VELOCITY", "desc": "High autonomy in sandboxed environments"},
                "q2": {"title": "Autonomous Engine", "badge": "STRICT VERIFICATION", "desc": "Full autonomy with deterministic gates"},
                "q3": {"title": "Manual Runner", "badge": "LOW RISK", "desc": "Manual invocation for internal utilities"},
                "q4": {"title": "Supervised Operator", "badge": "HITL MANDATORY", "desc": "High blast radius requiring human sign-off"},
            },
        }

    elif archetype_clean == "metrics_callout":
        return {
            "infog_type": "metrics_callout",
            "title": disp_title,
            "caption": disp_caption,
            "metrics": [
                {
                    "value": "+85%",
                    "label": "Operational Velocity",
                    "description": f"Faster iteration cycle for {topic_clean}",
                    "badge": "VELOCITY",
                },
                {
                    "value": "99.8%",
                    "label": "Contract Accuracy",
                    "description": f"Verified conformance to {topic_clean} specifications",
                    "badge": "ACCURACY",
                },
                {
                    "value": "< 200ms",
                    "label": "P95 Decision Latency",
                    "description": "Validation and policy check turnaround",
                    "badge": "PERFORMANCE",
                },
                {
                    "value": "0",
                    "label": "Silent Failures",
                    "description": "Zero unhandled regressions reaching production",
                    "badge": "SAFETY",
                },
            ],
        }

    elif archetype_clean == "pipeline":
        return {
            "infog_type": "pipeline",
            "title": disp_title,
            "caption": disp_caption,
            "layers": [
                {
                    "name": f"Raw {topic_clean} Ingestion",
                    "desc": "Input stream capture and payload parsing",
                    "badge": "STAGE 1: INGEST",
                    "detail": "100% Inflow",
                },
                {
                    "name": "Structural Validation",
                    "desc": "Checking schemas, types, and parameter boundaries",
                    "badge": "STAGE 2: LINTER",
                    "detail": "92% Pass Rate",
                },
                {
                    "name": "Semantic Verification",
                    "desc": "Cross-checking facts, grounding, and domain constraints",
                    "badge": "STAGE 3: GROUNDING",
                    "detail": "85% Pass Rate",
                },
                {
                    "name": "Production Release",
                    "desc": f"Publication-ready {topic_clean} delivery with audit trace",
                    "badge": "STAGE 4: RELEASE",
                    "detail": "100% Certified Delivery",
                },
            ],
        }

    else:
        # Default evolution / takeaway
        return {
            "infog_type": "evolution_roadmap",
            "title": disp_title,
            "caption": disp_caption,
            "stages": [
                {"name": "Initial Manual Baseline", "desc": "Ad-hoc workflows", "era": "PHASE 1", "badge": "MANUAL"},
                {"name": "Deterministic Scripts", "desc": "Basic automation", "era": "PHASE 2", "badge": "AUTOMATED"},
                {"name": "Contract-Driven Architecture", "desc": "Typed protocol boundary", "era": "PHASE 3", "badge": "CONTRACTS"},
                {"name": "Self-Evolving Ecosystem", "desc": "Autonomous reflection & mesh", "era": "PHASE 4", "badge": "AUTONOMOUS"},
            ],
        }
