"""Curated Showcase Catalog of premier architectural diagrams and infographics across all archetypes."""

import base64
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from shared.config import DATA_DIR
from services.svc_images.infographics import render_infographic

logger = logging.getLogger("svc_images.showcase_catalog")

SHOWCASE_ITEMS: List[Dict[str, Any]] = [
    # -------------------------------------------------------------------------
    # Category 1: Systems Architecture
    # -------------------------------------------------------------------------
    {
        "id": "showcase-arch-01",
        "title": "Decoupling Semantics from Transport in Modern Agentic Systems",
        "caption": "Isolating cognitive definition from wire protocols prevents cross-layer breakage.",
        "category": "architecture",
        "archetype": "layered_architecture",
        "description": "Three-tier architecture isolating cognitive tools, protocol boundary, and network transports.",
        "tags": ["architecture", "layered", "mcp", "anthropic"],
        "spec": {
            "infog_type": "layered_architecture",
            "title": "Decoupling Semantics from Transport in Modern Agentic Systems",
            "caption": "Isolating cognitive definition from wire protocols prevents cross-layer breakage.",
            "tiers": [
                {
                    "name": "Cognitive & Semantic Plane",
                    "role": "Where capabilities and meaning are declared",
                    "badge": "SEMANTIC SURFACE",
                    "components": ["Typed Tool Contracts", "Grounding Knowledge Graphs", "Deterministic Prompts", "Constraint Schemas"],
                },
                {
                    "name": "Protocol & Orchestration Boundary",
                    "role": "Standardized interaction surface & dynamic discovery",
                    "badge": "INTEROP BOUNDARY",
                    "components": ["JSON-RPC Handshake", "Dynamic Capability Negotiation", "State Synchronizer"],
                },
                {
                    "name": "Transport & Network Infrastructure",
                    "role": "Where authentication, network channels, and security reside",
                    "badge": "PHYSICAL PIPES",
                    "components": ["HTTP / SSE Streaming", "Stdio Process Pipes", "TLS & OAuth2 Handshake", "Audit Trail Recorder"],
                },
            ],
        },
    },
    {
        "id": "showcase-arch-02",
        "title": "The Model Context Protocol: Eliminating M x N Chaos",
        "caption": "Unifying multi-agent access to disparate data silos through a single semantic hub.",
        "category": "architecture",
        "archetype": "hub_and_spoke",
        "description": "Centralized protocol hub topology replacing point-to-point spaghetti integrations.",
        "tags": ["architecture", "hub_and_spoke", "mcp", "integration"],
        "spec": {
            "infog_type": "hub_and_spoke",
            "title": "The Model Context Protocol: Eliminating M x N Chaos",
            "caption": "Unifying multi-agent access to disparate data silos through a single semantic hub.",
            "inputs": [
                {"name": "Production Warehouses", "type": "SQL / BigQuery / Snowflake"},
                {"name": "Microservice APIs", "type": "REST / gRPC / GraphQL"},
                {"name": "Knowledge Vaults", "type": "Obsidian / Markdown / Vector DB"},
            ],
            "hub": {
                "title": "MODEL CONTEXT PROTOCOL (MCP)",
                "subtitle": "Decoupled Semantic Bus",
                "badge": "UNIFIED PROTOCOL HUB",
            },
            "outputs": [
                {"name": "Autonomous Agents", "type": "Execution Trajectories"},
                {"name": "Human Decision Panels", "type": "Executive Dashboards"},
                {"name": "Scheduled Automations", "type": "Orchestrated Cron Jobs"},
            ],
        },
    },
    {
        "id": "showcase-arch-03",
        "title": "Four Architectural Primitives of the Autonomous Data Mesh",
        "caption": "Foundational pillars powering resilient multi-agent operational workflows.",
        "category": "architecture",
        "archetype": "primitives_grid",
        "description": "4-pillar structural substrate separating data contracts, semantic cache, traces, and self-healing jobs.",
        "tags": ["architecture", "primitives_grid", "data_mesh", "pillars"],
        "spec": {
            "infog_type": "primitives_grid",
            "title": "Four Architectural Primitives of the Autonomous Data Mesh",
            "caption": "Foundational pillars powering resilient multi-agent operational workflows.",
            "pillars": [
                {
                    "name": "Data Contracts",
                    "desc": "Machine-enforced schema guarantees with zero drift",
                    "badge": "PRIMITIVE 01",
                    "features": ["Semantic typing", "Backward compat checks", "Auto-rejection"],
                },
                {
                    "name": "Semantic Cache",
                    "desc": "High-throughput context memory for subagent teams",
                    "badge": "PRIMITIVE 02",
                    "features": ["Sub-millisecond retrieval", "Vector embeddings", "Deduplicated states"],
                },
                {
                    "name": "Observability Traces",
                    "desc": "Cryptographic provenance for every decision step",
                    "badge": "PRIMITIVE 03",
                    "features": ["OpenTelemetry spans", "Cost/token attribution", "Step audit logs"],
                },
                {
                    "name": "Self-Healing Jobs",
                    "desc": "Reflective loops auto-correcting pipeline errors",
                    "badge": "PRIMITIVE 04",
                    "features": ["Reflection heuristics", "Dynamic schema patch", "Escalation thresholds"],
                },
            ],
            "foundation_label": "⚡  STANDARDIZED PROTOCOL SUBSTRATE  •  SEPARATING CONCERNS TO SCALE ENTERPRISE AI",
        },
    },

    # -------------------------------------------------------------------------
    # Category 2: Flowcharts & Pipelines
    # -------------------------------------------------------------------------
    {
        "id": "showcase-flow-01",
        "title": "Deterministic Guardrails & Multi-Agent Execution Flow",
        "caption": "Branching validation gate routing valid payloads directly vs escalating anomalies to HITL review.",
        "category": "flowchart",
        "archetype": "flowchart",
        "description": "Branching decision workflow with automated fast path and human-in-the-loop escalation loop.",
        "tags": ["flowchart", "decision_gate", "branching", "guardrails"],
        "spec": {
            "infog_type": "flowchart",
            "title": "Deterministic Guardrails & Multi-Agent Execution Flow",
            "caption": "Branching validation gate routing valid payloads directly vs escalating anomalies to HITL review.",
            "stages": [
                {
                    "title": "Context Ingestion",
                    "description": "Capture prompt intent, parameters & grounding resources",
                    "badge": "STAGE 01: INPUT",
                    "chip": "● Live Event Stream",
                },
                {
                    "title": "Contract & Validation Gate",
                    "question": "Schema & Guardrails Satisfied?",
                    "description": "Verify structural types, safety constraints & token budget",
                    "badge": "DECISION GATE",
                },
                {
                    "title": "Direct Synthesis Engine",
                    "description": "Zero-shot autonomous tool execution with verified contracts",
                    "badge": "FAST PATH  •  DETERMINISTIC",
                    "metric": "Latency < 250ms  •  Auto-Passed",
                },
                {
                    "title": "Escalation & Repair Loop",
                    "description": "Reflective diagnosis, self-correction & HITL intervention",
                    "badge": "REVIEW GATE  •  ESCALATION",
                    "metric": "Feedback Repair  •  Audit Logged",
                },
                {
                    "title": "Verified Delivery State",
                    "description": "Published artifact with cryptographic trace provenance",
                    "badge": "TERMINAL STATE",
                    "chip": "✓ Production Ready",
                },
            ],
        },
    },
    {
        "id": "showcase-flow-02",
        "title": "Multi-Stage Progressive Verification Funnel",
        "caption": "From raw unstructured content to publication-ready artifacts through rigorous filtration gates.",
        "category": "flowchart",
        "archetype": "pipeline",
        "description": "Progressive funnel showing structural linting, grounding verification, and safety sign-off.",
        "tags": ["pipeline", "funnel", "verification", "filtration"],
        "spec": {
            "infog_type": "pipeline",
            "title": "Multi-Stage Progressive Verification Funnel",
            "caption": "From raw unstructured content to publication-ready artifacts through rigorous filtration gates.",
            "layers": [
                {
                    "name": "Unstructured Raw Context",
                    "desc": "Multimodal inputs, video transcripts, audio files and text streams",
                    "badge": "STAGE 1: INGESTION",
                    "detail": "100% Ingested Volume",
                },
                {
                    "name": "Structural & Schema Linter",
                    "desc": "Grammar, formatting constraints, JSON validation, and metadata extraction",
                    "badge": "STAGE 2: SYNTAX CHECK",
                    "detail": "84% Pass Rate",
                },
                {
                    "name": "Semantic Grounding & Fact Check",
                    "desc": "Cross-verifying claims against local knowledge vaults and database records",
                    "badge": "STAGE 3: GROUNDING",
                    "detail": "72% Pass Rate",
                },
                {
                    "name": "Publication Synthesis & Release",
                    "desc": "Production-ready blogs, carousels, and verified visual diagrams",
                    "badge": "STAGE 4: RELEASE",
                    "detail": "100% Certified Delivery",
                },
            ],
        },
    },
    {
        "id": "showcase-flow-03",
        "title": "The Continuous Context & Knowledge Flywheel",
        "caption": "How production operational feedback systematically refines foundational domain intelligence.",
        "category": "flowchart",
        "archetype": "flywheel_loop",
        "description": "Closed-loop flywheel diagram where production traces continuously feed model fine-tuning and context retrieval.",
        "tags": ["flywheel_loop", "feedback", "continuous_improvement", "cycle"],
        "spec": {
            "infog_type": "flywheel_loop",
            "title": "The Continuous Context & Knowledge Flywheel",
            "caption": "How production operational feedback systematically refines foundational domain intelligence.",
            "nodes": [
                {
                    "name": "Production Execution Traces",
                    "role": "Real-world agent runs & tool telemetry",
                    "badge": "STEP 1: TELEMETRY",
                },
                {
                    "name": "Automated Eval & Scoring",
                    "role": "Benchmarking fidelity, latency & token efficiency",
                    "badge": "STEP 2: BENCHMARK",
                },
                {
                    "name": "Obsidian Knowledge Enrichment",
                    "role": "Codifying decisions & constraints into vault notes",
                    "badge": "STEP 3: ENRICHMENT",
                },
                {
                    "name": "Ground-Truth Prompt Injection",
                    "role": "High-fidelity context delivered to subagents",
                    "badge": "STEP 4: SYNTHESIS",
                },
            ],
            "center_label": "COMPOUNDING DOMAIN INTELLIGENCE",
        },
    },

    # -------------------------------------------------------------------------
    # Category 3: Story & Strategy
    # -------------------------------------------------------------------------
    {
        "id": "showcase-story-01",
        "title": "The Enterprise Data Product Modernization Journey",
        "caption": "From fragile script spaghetti to an autonomous, contract-driven operational data mesh.",
        "category": "story",
        "archetype": "narrative_story",
        "description": "5-chapter timeline progression showing the evolution from friction to 10x engineering velocity.",
        "tags": ["story", "narrative", "timeline", "chapters", "manifesto"],
        "spec": {
            "infog_type": "narrative_story",
            "title": "The Enterprise Data Product Modernization Journey",
            "caption": "From fragile script spaghetti to an autonomous, contract-driven operational data mesh.",
            "quote": "The shift from brittle ad-hoc pipelines to decoupled semantic contracts turned our data platform into an autonomous flywheel.",
            "chapters": [
                {
                    "chapter": "01",
                    "phase": "The Catalyst",
                    "title": "Monolith Sprawl",
                    "description": "Fragmented ad-hoc scripts created brittle point-to-point maintenance traps across squads.",
                    "chip": "STATUS: HIGH FRICTION",
                },
                {
                    "chapter": "02",
                    "phase": "The Friction",
                    "title": "Silent Drift Crisis",
                    "description": "Unannounced upstream changes broke downstream analytics without alerting or audit logs.",
                    "chip": "RISK: BLIND REGRESSIONS",
                },
                {
                    "chapter": "03",
                    "phase": "The Shift",
                    "title": "Decoupled Contracts",
                    "description": "Standardized semantic interfaces established clear protocol boundaries across teams.",
                    "chip": "PARADIGM SHIFT",
                    "pivotal": True,
                },
                {
                    "chapter": "04",
                    "phase": "The Breakthrough",
                    "title": "Self-Healing Mesh",
                    "description": "Autonomous agents self-reconcile schema shifts with deterministic validation.",
                    "chip": "SPEED: 10X VELOCITY",
                },
                {
                    "chapter": "05",
                    "phase": "The Horizon",
                    "title": "Compounding Flywheel",
                    "description": "Continuous self-refinement and 99.9% verifiable reliability in production.",
                    "chip": "OUTCOME: 99.9% UPTIME",
                },
            ],
        },
    },
    {
        "id": "showcase-story-02",
        "title": "Four Eras of Agentic Architecture Evolution",
        "caption": "Tracking the technological paradigm shift from hardcoded scripts to self-evolving swarms.",
        "category": "story",
        "archetype": "evolution_roadmap",
        "description": "Chronological era roadmap showing the maturation of autonomous AI infrastructure.",
        "tags": ["evolution_roadmap", "eras", "roadmap", "timeline"],
        "spec": {
            "infog_type": "evolution_roadmap",
            "title": "Four Eras of Agentic Architecture Evolution",
            "caption": "Tracking the technological paradigm shift from hardcoded scripts to self-evolving swarms.",
            "stages": [
                {
                    "name": "Hardcoded Automations",
                    "desc": "Brittle regex & deterministic cron jobs",
                    "era": "ERA 1: 2018-2022",
                    "badge": "STATIC SCRIPTS",
                },
                {
                    "name": "Reactive LLM Wrappers",
                    "desc": "Single-shot prompts with hallucination risk",
                    "era": "ERA 2: 2023",
                    "badge": "PROMPT WRAPPERS",
                },
                {
                    "name": "Specialized Agent Crews",
                    "desc": "Coordinated subagents with typed tool use",
                    "era": "ERA 3: 2024-2025",
                    "badge": "MODULAR CREWS",
                },
                {
                    "name": "Self-Evolving Mesh",
                    "desc": "Autonomous reflection, memory & protocol bus",
                    "era": "ERA 4: 2026+",
                    "badge": "AUTONOMOUS MESH",
                },
            ],
        },
    },
    {
        "id": "showcase-story-03",
        "title": "Brittle Point-to-Point vs Decoupled Semantic Architecture",
        "caption": "Comparing operational failure modes against deterministic contract-first topologies.",
        "category": "story",
        "archetype": "anti_pattern_vs_solution",
        "description": "Side-by-side comparison diagram highlighting symptoms and resolutions.",
        "tags": ["anti_pattern_vs_solution", "comparison", "best_practices"],
        "spec": {
            "infog_type": "anti_pattern_vs_solution",
            "title": "Brittle Point-to-Point vs Decoupled Semantic Architecture",
            "caption": "Comparing operational failure modes against deterministic contract-first topologies.",
            "anti_pattern": {
                "title": "Brittle Point-to-Point Coupling",
                "badge": "ANTI-PATTERN (FAILURES)",
                "points": [
                    "Direct tight-coupling between ingest scripts and database schemas",
                    "Silent downstream breaks whenever table columns change",
                    "Multi-hour debugging cycles tracking undocumented regressions",
                    "Exponential maintenance cost as team and agent count grows",
                ],
            },
            "solution": {
                "title": "Decoupled Semantic Protocol Surface",
                "badge": "SOLUTION (RECOMMENDED)",
                "points": [
                    "Standardized protocol boundary (MCP) separating storage and intelligence",
                    "Explicit schema validation gates catch discrepancies at runtime",
                    "Autonomous reflection loops handle schema shifts without human pager alerts",
                    "Linear onboarding velocity for new subagents and data sources",
                ],
            },
        },
    },

    # -------------------------------------------------------------------------
    # Category 4: Decisions & Metrics
    # -------------------------------------------------------------------------
    {
        "id": "showcase-dec-01",
        "title": "Agentic Framework Selection Matrix",
        "caption": "Systematic trade-off analysis across latency, cost, autonomy, and failure recovery.",
        "category": "decision",
        "archetype": "decision_matrix",
        "description": "Multi-factor architectural evaluation table comparing Single LLM, Multi-Agent Swarm, and Hybrid Pipeline.",
        "tags": ["decision_matrix", "evaluation", "tradeoffs", "matrix"],
        "spec": {
            "infog_type": "decision_matrix",
            "title": "Agentic Framework Selection Matrix",
            "caption": "Systematic trade-off analysis across latency, cost, autonomy, and failure recovery.",
            "items": [
                {
                    "approach": "Single LLM Prompt",
                    "latency": "< 800ms",
                    "cost": "$",
                    "autonomy": "Low",
                    "resilience": "Poor",
                    "recommendation": "Simple summaries only",
                },
                {
                    "approach": "Static Chain-of-Thought",
                    "latency": "1 - 3s",
                    "cost": "$$",
                    "autonomy": "Medium",
                    "resilience": "Fair",
                    "recommendation": "Predictable task flows",
                },
                {
                    "approach": "Decoupled Subagent Swarm",
                    "latency": "2 - 8s",
                    "cost": "$$$",
                    "autonomy": "High",
                    "resilience": "Superior",
                    "recommendation": "Full-stack enterprise features",
                },
            ],
        },
    },
    {
        "id": "showcase-dec-02",
        "title": "Autonomous Capability vs Operational Blast Radius",
        "caption": "Strategic risk positioning framework for enterprise agent deployments.",
        "category": "decision",
        "archetype": "quadrant_matrix",
        "description": "4-quadrant strategic matrix balancing operational complexity with autonomous decision freedom.",
        "tags": ["quadrant_matrix", "risk", "strategy", "governance"],
        "spec": {
            "infog_type": "quadrant_matrix",
            "title": "Autonomous Capability vs Operational Blast Radius",
            "caption": "Strategic risk positioning framework for enterprise agent deployments.",
            "x_axis": {"label": "Operational Blast Radius", "low": "Sandboxed", "high": "Production Wide"},
            "y_axis": {"label": "Autonomous Freedom", "low": "Supervised", "high": "Fully Autonomous"},
            "quadrants": {
                "q1": {"title": "Autonomous Copilot", "badge": "SAFE VELOCITY", "desc": "High freedom in read-only and staging sandboxes"},
                "q2": {"title": "Autonomous Engine", "badge": "STRICT VERIFICATION", "desc": "Full autonomy with deterministic rollback gates"},
                "q3": {"title": "Assisted Task Runner", "badge": "LOW RISK", "desc": "Manual prompts for internal drafting workflows"},
                "q4": {"title": "Supervised Operator", "badge": "HITL MANDATORY", "desc": "High-risk mutations requiring dual human approvals"},
            },
        },
    },
    {
        "id": "showcase-dec-03",
        "title": "Production Impact Telemetry of Decoupled Architecture",
        "caption": "Quantitative performance benchmarks captured across 10,000+ autonomous pipeline executions.",
        "category": "decision",
        "archetype": "metrics_callout",
        "description": "4-metric high-impact telemetry cards showing quantifiable velocity and reliability gains.",
        "tags": ["metrics_callout", "telemetry", "kpi", "performance"],
        "spec": {
            "infog_type": "metrics_callout",
            "title": "Production Impact Telemetry of Decoupled Architecture",
            "caption": "Quantitative performance benchmarks captured across 10,000+ autonomous pipeline executions.",
            "metrics": [
                {
                    "value": "+85%",
                    "label": "Engineering Velocity",
                    "description": "Reduction in cycle time from spec to production release",
                    "badge": "VELOCITY",
                },
                {
                    "value": "99.4%",
                    "label": "Contract Adherence",
                    "description": "Zero schema drift incidents across microservice boundary",
                    "badge": "RELIABILITY",
                },
                {
                    "value": "< 180ms",
                    "label": "Decision P95",
                    "description": "Subagent tool dispatch and validation gate latency",
                    "badge": "PERFORMANCE",
                },
                {
                    "value": "0",
                    "label": "Silent Drift Failures",
                    "description": "Zero downstream breaks reached production consumers",
                    "badge": "SAFETY",
                },
            ],
        },
    },
]


def get_showcase_cache_dir() -> Path:
    cache_dir = DATA_DIR / "showcase_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir


def get_showcase_image_path(item_id: str) -> Optional[Path]:
    cache_dir = get_showcase_cache_dir()
    path = cache_dir / f"{item_id}.png"
    if path.exists():
        return path
    # If not rendered yet, trigger rendering
    for item in SHOWCASE_ITEMS:
        if item["id"] == item_id:
            spec = item["spec"]
            out_path = render_infographic(
                job_id="showcase_cache",
                index=1,
                **spec,
            )
            import shutil
            shutil.copy(out_path, str(path))
            return path
    return None


def get_or_render_showcase_items(include_base64: bool = True) -> List[Dict[str, Any]]:
    """Return all curated showcase items with paths and base64 data URIs."""
    cache_dir = get_showcase_cache_dir()
    results = []

    for item in SHOWCASE_ITEMS:
        item_id = item["id"]
        cache_file = cache_dir / f"{item_id}.png"

        if not cache_file.exists():
            try:
                spec = item["spec"]
                out_path = render_infographic(
                    job_id="showcase_cache",
                    index=1,
                    **spec,
                )
                import shutil
                shutil.copy(out_path, str(cache_file))
            except Exception as e:
                logger.error(f"Failed to render showcase item {item_id}: {e}")
                continue

        item_copy = dict(item)
        item_copy["image_path"] = str(cache_file.resolve())
        item_copy["image_url"] = f"/api/infographics/showcase/image/{item_id}"

        if include_base64 and cache_file.exists():
            try:
                with open(cache_file, "rb") as f:
                    b64_data = base64.b64encode(f.read()).decode("utf-8")
                    item_copy["data_uri"] = f"data:image/png;base64,{b64_data}"
            except Exception as e:
                logger.warning(f"Failed to read image for base64 {item_id}: {e}")

        results.append(item_copy)

    return results
