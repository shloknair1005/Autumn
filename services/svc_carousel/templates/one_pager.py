"""Architectural One-Pager carousel template (Cheat Sheet / Executive One-Pager).

Produces a single publication-grade master slide (1080x1350 / 4:5 ratio) that
summarizes an entire topic on one page using diagrams and concise explanations.
Supports 5 distinct visual archetypes:
1. system_topology: Component flow + Scale KPI box + Bottlenecks/Fixes table (Alex Xu / ByteByteGo style).
2. dual_paradigm: Comparative before/after feedback loops + 6 pillar cards (SDLC vs ADLC style).
3. stack_architecture: 4-tier horizontal stack + protocol tags + latency margins.
4. decision_matrix: 2x2 quadrant + side-by-side criteria + decision heuristics.
5. anti_pattern_playbook: 3 warning anti-patterns vs 3 best practice rules + code remediation.
"""

from typing import Any, Dict, List, Optional, Tuple
from shared import registry
from services.svc_carousel.templates.classic import HOOK_ENGINE_INSTRUCTION


SUPPORTED_ONE_PAGER_ARCHETYPES = [
    "system_topology",
    "dual_paradigm",
    "stack_architecture",
    "decision_matrix",
    "anti_pattern_playbook",
]


def detect_one_pager_archetype(topic: str, source_text: str = "", override: Optional[str] = None) -> str:
    """Detect the most appropriate one-pager archetype based on topic semantics."""
    if override and override in SUPPORTED_ONE_PAGER_ARCHETYPES:
        return override
    combined = f"{topic} {source_text}".lower()
    if any(k in combined for k in ["vs", "evolution", "transition", "shift", "sdlc", "adlc", "before and after", "legacy to"]):
        return "dual_paradigm"
    if any(k in combined for k in ["tradeoff", "trade-off", "matrix", "decision", "comparison", "which database", "vs.", "compare"]):
        return "decision_matrix"
    if any(k in combined for k in ["stack", "layer", "tier", "architecture stack", "infrastructure", "lakehouse", "platform"]):
        return "stack_architecture"
    if any(k in combined for k in ["anti-pattern", "antipattern", "playbook", "checklist", "pitfalls", "mistakes", "failure modes"]):
        return "anti_pattern_playbook"
    # Default to system_topology for system design / engineering architecture topics
    return "system_topology"


def validate_and_normalize_one_pager_deck(deck: Dict[str, Any]) -> List[str]:
    """Validate one_pager deck structure ensuring exactly 1 master slide normalized to its archetype."""
    slides = deck.get("slides", [])
    errors = []

    if len(slides) != 1:
        if not slides:
            slides.append({})
            deck["slides"] = slides
        else:
            deck["slides"] = [slides[0]]

    slide = deck["slides"][0]
    slide["n"] = 1

    archetype = slide.get("archetype")
    # Backwards compatibility: map older archetypes
    if archetype == "one_pager_dual":
        archetype = "dual_paradigm"
    elif archetype == "one_pager_blueprint":
        archetype = "system_topology"

    if archetype not in SUPPORTED_ONE_PAGER_ARCHETYPES:
        archetype = detect_one_pager_archetype(deck.get("title") or slide.get("title") or "")
    slide["archetype"] = archetype

    if not slide.get("title"):
        slide["title"] = deck.get("title") or "Architectural Master One-Pager"

    if not slide.get("subtitle"):
        slide["subtitle"] = "An end-to-end architectural synthesis of modern high-scale engineering systems."

    # 1. SYSTEM TOPOLOGY BLUEPRINT
    if archetype == "system_topology":
        if not slide.get("kicker"):
            slide["kicker"] = "SYSTEM TOPOLOGY BLUEPRINT"
        if not slide.get("scale_kpis"):
            slide["scale_kpis"] = [
                {"metric": "2B+", "label": "Active Users", "badge": "SCALE"},
                {"metric": "< 15ms", "label": "P99 Timeline", "badge": "LATENCY"},
                {"metric": "99.999%", "label": "Ingest SLA", "badge": "UPTIME"},
                {"metric": "98.4%", "label": "Cache Hit Ratio", "badge": "CDN"},
            ]
        if not slide.get("topology_steps"):
            slide["topology_steps"] = [
                {"step": "01", "tier": "CLIENT & CDN", "name": "Direct Ingest", "desc": "Pre-signed S3 upload + Cloudflare edge cache.", "protocol": "HTTP/3"},
                {"step": "02", "tier": "API GATEWAY", "name": "Kong Envoy", "desc": "JWT auth, rate limits, circuit breaker fallback.", "protocol": "gRPC"},
                {"step": "03", "tier": "ASYNC PIPELINE", "name": "Fanout Queue", "desc": "Kafka event streams with Celery consumers.", "protocol": "Kafka"},
                {"step": "04", "tier": "STORAGE & CACHE", "name": "Sharded DB", "desc": "PostgreSQL partitions + precomputed Redis lists.", "protocol": "TCP"},
            ]
        if not slide.get("bottlenecks_and_fixes"):
            slide["bottlenecks_and_fixes"] = [
                {"bottleneck": "Celebrity Post Fanout", "fix": "Hybrid push/pull model for 100k+ followers"},
                {"bottleneck": "Timeline Write Amplification", "fix": "Pre-computed top 800 feed items in Redis"},
                {"bottleneck": "Primary DB Lock Contention", "fix": "User ID hash ring partitioning"},
            ]
        if not slide.get("footer_takeaway"):
            slide["footer_takeaway"] = "Decouple write ingest from timeline read generation with asynchronous fanout queues."

    # 2. DUAL PARADIGM SHIFT
    elif archetype == "dual_paradigm":
        if not slide.get("kicker"):
            slide["kicker"] = "PARADIGM SHIFT"
        if not slide.get("left_paradigm"):
            slide["left_paradigm"] = {
                "name": "Traditional SDLC",
                "tag": "Sequential / Human Handoffs",
                "center_label": "Linear Gates",
                "nodes": [
                    {"step": "01", "label": "Requirements", "sub": "PRD drafts"},
                    {"step": "02", "label": "Design Spec", "sub": "Architecture"},
                    {"step": "03", "label": "Implementation", "sub": "Manual coding"},
                    {"step": "04", "label": "Manual QA", "sub": "Ticket cycles"},
                    {"step": "05", "label": "Deployment", "sub": "Release freeze"},
                ],
            }
        if not slide.get("right_paradigm"):
            slide["right_paradigm"] = {
                "name": "Agentic ADLC",
                "tag": "Autonomous / Continuous Loop",
                "center_label": "Agent Loop",
                "nodes": [
                    {"step": "01", "label": "Intent & Prompt", "sub": "Spec prompt"},
                    {"step": "02", "label": "Agent Synthesis", "sub": "Multi-agent graph"},
                    {"step": "03", "label": "Continuous Tests", "sub": "Deterministic gates"},
                    {"step": "04", "label": "Auto-Refactor", "sub": "Self-healing"},
                    {"step": "05", "label": "Live Rollout", "sub": "Autonomous deploy"},
                ],
            }
        if not slide.get("artifact_chain"):
            slide["artifact_chain"] = [
                {"label": "Product Intent", "badge": "Input"},
                {"label": "Architecture Contract", "badge": "DDL"},
                {"label": "Deterministic Tests", "badge": "Gate"},
                {"label": "Shipped Code", "badge": "Production"},
            ]
        if not slide.get("breakdown_cards"):
            slide["breakdown_cards"] = [
                {"kicker": "01 VELOCITY", "title": "Cycle Time", "desc": "From 2-week sprint cycles to sub-minute autonomous pipeline runs."},
                {"kicker": "02 OWNERSHIP", "title": "Code Authorship", "desc": "Engineers shift from writing boilerplate to architecting guardrails."},
                {"kicker": "03 INTEGRITY", "title": "Verification Gates", "desc": "Deterministic assertions block flawed code before it ever touches main."},
                {"kicker": "04 COGNITION", "title": "Context Budget", "desc": "Active working memory is scoped strictly to active tasks to prevent drift."},
                {"kicker": "05 TOOLING", "title": "CLI & Native MCP", "desc": "Agents execute real local tool harnesses instead of simulated scripts."},
                {"kicker": "06 DELIVERY", "title": "Multi-Channel COPE", "desc": "One source drop autonomously yields blog, carousel, and video streams."},
            ]
        if not slide.get("impact_multiplier"):
            slide["impact_multiplier"] = "+10x Delivery Velocity • -85% Manual Bottlenecks"
        if not slide.get("footer_takeaway"):
            slide["footer_takeaway"] = "The transition to agentic engineering is not about typing faster—it is about replacing linear human handoffs with continuous autonomous verification."

    # 3. 4-TIER STACK ARCHITECTURE
    elif archetype == "stack_architecture":
        if not slide.get("kicker"):
            slide["kicker"] = "4-TIER STACK ARCHITECTURE"
        if not slide.get("tiers"):
            slide["tiers"] = [
                {
                    "tier_num": "01",
                    "name": "Edge & Experience Tier",
                    "role": "User Interface, Client Routing & Local Cache",
                    "components": ["Next.js SSR", "Tailwind CSS", "WebAssembly Client"],
                    "latency": "< 10ms",
                    "protocol": "HTTPS / WSS",
                },
                {
                    "tier_num": "02",
                    "name": "Gateway & Orchestration",
                    "role": "Authentication, Rate Limiting & Service Routing",
                    "components": ["Envoy Proxy", "LangGraph Engine", "Redis State"],
                    "latency": "< 25ms",
                    "protocol": "gRPC / REST",
                },
                {
                    "tier_num": "03",
                    "name": "Autonomous Compute Tier",
                    "role": "Model Inference, Code Execution & Tool Sandboxes",
                    "components": ["Gemini / Claude APIs", "Docker Sandboxes", "MCP Host"],
                    "latency": "100-300ms",
                    "protocol": "MCP / stdio",
                },
                {
                    "tier_num": "04",
                    "name": "Deterministic Storage Tier",
                    "role": "Persistent State, Vector Memory & Transactional DDL",
                    "components": ["PostgreSQL 16", "Qdrant Vector DB", "S3 Storage"],
                    "latency": "< 5ms",
                    "protocol": "TCP / Wire",
                },
            ]
        if not slide.get("side_summary"):
            slide["side_summary"] = {
                "headline": "Decoupled Modern Stack",
                "bullets": [
                    "Stateless edge compute handles 95% of incoming traffic.",
                    "Asynchronous message brokers isolate downstream backpressure.",
                    "Dual-speed storage separates transactional OLTP from vector similarity.",
                ],
            }
        if not slide.get("footer_takeaway"):
            slide["footer_takeaway"] = "Architectural decoupling ensures individual tier failures cannot cascade across the entire system."

    # 4. 2x2 DECISION MATRIX
    elif archetype == "decision_matrix":
        if not slide.get("kicker"):
            slide["kicker"] = "TECHNOLOGY TRADE-OFF MATRIX"
        if not slide.get("quadrant"):
            slide["quadrant"] = {
                "x_axis": "Latency Sensitivity (Low → High)",
                "y_axis": "Schema Flexibility (Rigid → Dynamic)",
                "items": [
                    {"name": "PostgreSQL", "pos": "top_left", "tag": "Relational ACID"},
                    {"name": "MongoDB", "pos": "top_right", "tag": "Document Store"},
                    {"name": "Redis", "pos": "bottom_right", "tag": "In-Memory KV"},
                    {"name": "Cassandra", "pos": "bottom_left", "tag": "Wide-Column"},
                ],
            }
        if not slide.get("comparison_table"):
            slide["comparison_table"] = [
                {"criterion": "Transactional ACID", "option_a": "Strict serializable guarantees", "option_b": "Eventual consistency by default"},
                {"criterion": "Query Patterns", "option_a": "Complex multi-table JOINs", "option_b": "Key-value / single-document lookups"},
                {"criterion": "Horizontal Scale", "option_a": "Read replicas + hash sharding", "option_b": "Native distributed clustering"},
            ]
        if not slide.get("rule_box"):
            slide["rule_box"] = {
                "title": "DECISION HEURISTIC",
                "rule": "If transactions span multiple entities with strict financial integrity, choose PostgreSQL. If scale demands dynamic schemas with auto-partitioned multi-region writes, choose MongoDB.",
            }
        if not slide.get("footer_takeaway"):
            slide["footer_takeaway"] = "There are no best solutions in software architecture—only trade-offs aligned to specific access patterns."

    # 5. ANTI-PATTERN PLAYBOOK
    elif archetype == "anti_pattern_playbook":
        if not slide.get("kicker"):
            slide["kicker"] = "PRODUCTION RELIABILITY PLAYBOOK"
        if not slide.get("anti_patterns"):
            slide["anti_patterns"] = [
                {"title": "Direct Synchronous Fanout", "danger": "Cascading thread exhaustion when processing viral post notifications.", "chip": "ANTIPATTERN"},
                {"title": "Dual Writes Without Outbox", "danger": "Silent state drift between PostgreSQL database and search indices.", "chip": "ANTIPATTERN"},
                {"title": "Unbounded Cache Invalidation", "danger": "Thundering herd stampedes crashing the primary relational DB.", "chip": "ANTIPATTERN"},
            ]
        if not slide.get("best_practices"):
            slide["best_practices"] = [
                {"title": "Transactional Outbox Pattern", "solution": "Commit business state and event logs in a single atomic ACID transaction.", "chip": "BEST PRACTICE"},
                {"title": "Hybrid Push/Pull Feed Fanout", "solution": "Pull feeds on-demand for accounts with > 50k followers to protect queues.", "chip": "BEST PRACTICE"},
                {"title": "Probabilistic Early Expiration", "solution": "Use XFetch algorithm to refresh cache entries before TTL expires.", "chip": "BEST PRACTICE"},
            ]
        if not slide.get("code_snippet"):
            slide["code_snippet"] = {
                "language": "python",
                "title": "Transactional Outbox Pattern Implementation",
                "code": "@transaction.atomic\ndef create_order(user_id, item_id):\n    order = Order.create(user=user_id, item=item_id)\n    OutboxEvent.create(topic='order.created', payload=order.id)\n    return order",
            }
        if not slide.get("footer_takeaway"):
            slide["footer_takeaway"] = "Reliable systems are designed around failure modes: treat networks as unreliable and processes as ephemeral."

    slide["bullets"] = [slide["footer_takeaway"]]
    return errors


@registry.register("carousel_template", "one_pager")
class OnePagerCarouselTemplate:
    """Architectural One-Pager carousel template producing a single comprehensive master cheat sheet."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        channel = (opts.get("channel") or "linkedin").lower()
        forced_archetype = opts.get("one_pager_archetype") or opts.get("archetype")

        system = (
            "You are a principal enterprise architect, author, and visual systems designer.\n"
            "You turn technical concepts and transcripts into a single publication-grade ARCHITECTURAL ONE-PAGER cheat sheet (1080x1350 / 4:5 ratio).\n"
            f"TARGET CHANNEL: {channel.upper()}.\n\n"
            f"{HOOK_ENGINE_INSTRUCTION}"
            "ONE-PAGER ARCHETYPE SELECTION (EXACTLY 1 MASTER SLIDE):\n"
            "Choose the most appropriate archetype based on the topic semantics (or forced option):\n"
            "  1. 'system_topology': Best for system designs and high-scale architectures (e.g. Instagram, Netflix, Uber).\n"
            "     * 'scale_kpis': 3-4 key metrics with 'metric', 'label', 'badge' (e.g. Scale, Latency, SLA).\n"
            "     * 'topology_steps': 4 connected component pipeline steps ('step', 'tier', 'name', 'desc', 'protocol').\n"
            "     * 'bottlenecks_and_fixes': 3 key bottlenecks and governed fixes ('bottleneck', 'fix').\n"
            "     * 'footer_takeaway': Authoritative executive thesis.\n\n"
            "  2. 'dual_paradigm': Best for paradigm shifts, evolutions, and migrations (e.g. SDLC vs ADLC, Monolith to Microservices).\n"
            "     * 'left_paradigm': Legacy/traditional model (name, tag, center_label, 5 nodes).\n"
            "     * 'right_paradigm': Modern/agentic autonomous model (name, tag, center_label, 5 nodes).\n"
            "     * 'artifact_chain': 4-stage pipeline chain (Input -> Contract -> Gate -> Production).\n"
            "     * 'breakdown_cards': 6 comparative pillar cards with 'kicker', 'title', 'desc'.\n"
            "     * 'impact_multiplier': Short quantitative impact badge.\n"
            "     * 'footer_takeaway': Authoritative executive thesis.\n\n"
            "  3. 'stack_architecture': Best for platform stacks, layered ecosystems, and cloud architectures.\n"
            "     * 'tiers': 4 horizontal decoupled tiers ('tier_num', 'name', 'role', 'components' [3 items], 'latency', 'protocol').\n"
            "     * 'side_summary': Core architectural principles ('headline', 'bullets' [3 items]).\n"
            "     * 'footer_takeaway': Authoritative executive thesis.\n\n"
            "  4. 'decision_matrix': Best for technology/tool selections and trade-off evaluations.\n"
            "     * 'quadrant': 2x2 positioning grid ('x_axis', 'y_axis', 'items' [4 items with name, pos, tag]).\n"
            "     * 'comparison_table': 3-4 evaluation criteria ('criterion', 'option_a', 'option_b').\n"
            "     * 'rule_box': Actionable recommendation heuristic ('title', 'rule').\n"
            "     * 'footer_takeaway': Authoritative executive thesis.\n\n"
            "  5. 'anti_pattern_playbook': Best for production readiness, reliability, and security postmortems.\n"
            "     * 'anti_patterns': 3 critical pitfalls ('title', 'danger', 'chip').\n"
            "     * 'best_practices': 3 battle-tested mitigations ('title', 'solution', 'chip').\n"
            "     * 'code_snippet': Remediation snippet ('language', 'title', 'code').\n"
            "     * 'footer_takeaway': Authoritative executive thesis.\n\n"
            "CRITICAL JSON FORMATTING: Do NOT include trailing commas before '}' or ']'. Do NOT add comments or markdown explanations. Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "Master One-Pager Title",\n'
            '  "channel": "' + channel + '",\n'
            '  "template": "one_pager",\n'
            '  "slides": [\n'
            '    {\n'
            '      "n": 1,\n'
            '      "archetype": "system_topology",\n'
            '      "kicker": "SYSTEM TOPOLOGY BLUEPRINT",\n'
            '      "title": "System Design of Instagram: High-Scale Ingest & Timeline Fanout",\n'
            '      "subtitle": "How Instagram handles 2B+ users with asynchronous decoupled fanout queues.",\n'
            '      "scale_kpis": [\n'
            '        {"metric": "2B+", "label": "Active Users", "badge": "SCALE"},\n'
            '        {"metric": "< 15ms", "label": "P99 Timeline", "badge": "LATENCY"},\n'
            '        {"metric": "99.999%", "label": "Ingest SLA", "badge": "UPTIME"},\n'
            '        {"metric": "98.4%", "label": "Cache Hit Ratio", "badge": "CDN"}\n'
            '      ],\n'
            '      "topology_steps": [\n'
            '        {"step": "01", "tier": "CLIENT & CDN", "name": "Direct Ingest", "desc": "Pre-signed S3 upload + Cloudflare edge cache.", "protocol": "HTTP/3"},\n'
            '        {"step": "02", "tier": "API GATEWAY", "name": "Kong Envoy", "desc": "JWT auth, rate limits, circuit breaker fallback.", "protocol": "gRPC"},\n'
            '        {"step": "03", "tier": "ASYNC PIPELINE", "name": "Fanout Queue", "desc": "Kafka event streams with Celery consumers.", "protocol": "Kafka"},\n'
            '        {"step": "04", "tier": "STORAGE & CACHE", "name": "Sharded DB", "desc": "PostgreSQL partitions + precomputed Redis lists.", "protocol": "TCP"}\n'
            '      ],\n'
            '      "bottlenecks_and_fixes": [\n'
            '        {"bottleneck": "Celebrity Post Fanout", "fix": "Hybrid push/pull model for 100k+ followers"},\n'
            '        {"bottleneck": "Timeline Write Amplification", "fix": "Pre-computed top 800 feed items in Redis"},\n'
            '        {"bottleneck": "Primary DB Lock Contention", "fix": "User ID hash ring partitioning"}\n'
            '      ],\n'
            '      "footer_takeaway": "Decouple write ingest from timeline read generation with asynchronous fanout queues.",\n'
            '      "bullets": []\n'
            '    }\n'
            '  ]\n'
            "}\n"
            "Do not include markdown code block formatting around the JSON."
        )

        instructions = template_body or f"Create a comprehensive 1-slide Architectural One-Pager cheat sheet for {channel.upper()}."

        import re
        topic_target = (opts.get("topic") or "").strip()
        if not topic_target:
            m_top = re.search(r"#\s*PRIMARY TARGET TOPIC:\s*([^\n]+)", transcript)
            if m_top:
                topic_target = m_top.group(1).strip()

        topic_instruction = ""
        if topic_target:
            topic_instruction = (
                f"TARGET TOPIC: {topic_target}\n"
                f"MANDATORY REQUIREMENT: The Architectural One-Pager MUST be strictly and directly focused on '{topic_target}'. "
                f"All diagrams, flow boxes, and technical tables must directly analyze '{topic_target}'.\n\n"
            )

        forced_instruction = ""
        if forced_archetype and forced_archetype in SUPPORTED_ONE_PAGER_ARCHETYPES:
            forced_instruction = f"MANDATORY ARCHETYPE OVERRIDE: You MUST use the '{forced_archetype}' archetype for this One-Pager.\n\n"

        user = (
            f"{instructions}\n\n"
            f"{topic_instruction}"
            f"{forced_instruction}"
            f"SOURCE MATERIAL / RESEARCH CONTEXT:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and design an authoritative single-slide architectural one-pager about this subject for {channel.upper()}. "
            f"Do NOT meta-comment on the source material or mention transcripts; directly produce the requested single-slide master cheat sheet."
        )
        return system, user

    def validate(self, deck: Dict[str, Any]) -> List[str]:
        return validate_and_normalize_one_pager_deck(deck)
