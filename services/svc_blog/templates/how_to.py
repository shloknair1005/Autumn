"""How-to guide blog template strategy matching Modern Data 101 editorial standard."""

from typing import Any, Dict, Optional, Tuple
from shared import registry
from services.svc_blog.html_renderer import render_editorial_html
from services.svc_blog.md_renderer import render_editorial_markdown


@registry.register("blog_template", "how_to")
class HowToTemplate:
    """Step-by-step technical implementation blueprint template."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        system = (
            "You are a technical educator and systems architect in the style of Modern Data 101.\n"
            "You turn technical guides into comprehensive, publication-grade implementation blueprints "
            "(800 - 1,200 words across 3-4 structured, high-impact steps) that walk engineers through building resilient architectures.\n\n"
            "CRITICAL TITLE & SUBTITLE INSTRUCTIONS:\n"
            "- 'title': You MUST write a compelling, technical guide title created specifically for the requested TARGET TOPIC (e.g. 'How to Build an AI-Driven Film Pipeline: An Architectural Guide' or 'Implementing [Topic]: An Architectural Blueprint'). Never output generic titles, examples, or placeholder text.\n"
            "- 'subtitle': You MUST write an engineering subtitle specifically explaining what will be built for the TARGET TOPIC.\n\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "How to Build [Target Topic]: An Architectural Guide",\n'
            '  "subtitle": "A step-by-step engineering blueprint to implement [Target Topic]",\n'
            '  "reading_time": "9 min read",\n'
            '  "tldr": "Executive blueprint summary explaining the end-to-end architecture, implementation milestones, and operational guardrails.",\n'
            '  "sections": [\n'
            "    {\n"
            '      "kicker": "STEP 01 // CONTEXT INGESTION",\n'
            '      "heading": "Step 1: Establishing the Unified Metadata Fabric",\n'
            '      "content": "Deep, actionable technical explanation detailing why and how to build this step...",\n'
            '      "list_items": [\n'
            '        "Index all active schema and semantic catalog definitions",\n'
            '        "Establish deterministic access control and rate-limiting boundaries"\n'
            '      ],\n'
            '      "callout": {\n'
            '        "type": "warning",\n'
            '        "quote": "Never wire autonomous agents directly to raw database connections without a governed proxy."\n'
            "      },\n"
            '      "code_snippet": {\n'
            '        "language": "python",\n'
            '        "filename": "step1_catalog.py",\n'
            '        "code": "def initialize_fabric():\\n    return CatalogService(governance_mode=\\"strict\\")"\n'
            "      },\n"
            '      "comparison_table": {\n'
            '        "headers": ["Phase", "Common Anti-Pattern", "Governed Practice"],\n'
            '        "rows": [\n'
            '          ["Authentication", "Shared service tokens", "Ephemeral workload identities"],\n'
            '          ["Schema Drift", "Silent failure in prod", "Automated contract gate in CI/CD"]\n'
            '        ]\n'
            "      }\n"
            "    }\n"
            "  ],\n"
            '  "infographics": [\n'
            "    {\n"
            '      "type": "flowchart" | "pipeline" | "decision_matrix" | "layered_architecture" | "anti_pattern_vs_solution" | "metrics_callout" | "narrative_story" | "hub_and_spoke" | "primitives_grid" | "flywheel_loop" | "evolution_roadmap" | "quadrant_matrix",\n'
            '      "title": "Implementation Flowchart / 7 Layers of Continuous Validation / Decision Gate",\n'
            '      "caption": "Step-by-step information flow, execution gates, and progressive verification",\n'
            '      "section_target": 0,\n'
            '      "stages": [{"title": "Stage 1", "description": "Context Discovery & Ingestion", "badge": "STAGE 01"}],\n'
            '      "steps": [{"name": "Step 1", "desc": "Schema Linters & Type Checking"}],\n'
            '      "decision_gate": {"question": "Requires fresh context or isolated workspace?", "yes": "Spawn Branch", "no": "Fold into Loop"},\n'
            '      "paths": {"fast": "Deterministic Execution", "recovery": "Escalation & Review"},\n'
            '      "tiers": [{"name": "Execution Tier", "role": "Tool invocation and agent runtime", "badge": "RUNTIME", "components": ["Agent Loop", "Sandboxed Shell"]}],\n'
            '      "layers": [\n'
            '        {"name": "Pre-PR Verification", "desc": "Linters and diff-checks", "status": "VERIFIED"},\n'
            '        {"name": "Multi-Agent AI Review", "desc": "Contextual analysis panel", "status": "GATE"},\n'
            '        {"name": "Dynamic Approvals", "desc": "Low risk auto-merge, high risk human", "status": "AUTO-MERGE"}\n'
            '      ],\n'
            '      "items": [\n'
            '        {"approach": "Ad-hoc Scripts", "latency": "< 200ms", "cost": "$", "autonomy": "Low", "resilience": "Poor", "recommendation": "Trivial tasks only"},\n'
            '        {"approach": "Governed Pipeline", "latency": "1 - 2s", "cost": "$$", "autonomy": "High", "resilience": "Superior", "recommendation": "Production systems"}\n'
            '      ]\n'
            "    }\n"
            "  ],\n"
            '  "tags": ["Tutorial", "Architecture", "Engineering"]\n'
            "}\n\n"
            "TOPIC-TO-ARCHETYPE GUIDELINES (Select the archetype that best illustrates this tutorial):\n"
            "- Step Execution, Routing & Decision Trees -> 'flowchart' (stages, decision_gate, paths, steps) or 'pipeline' (layers)\n"
            "- Architecture Stacks & Runtime Environments -> 'layered_architecture' (tiers) or 'hub_and_spoke' (inputs, hub, outputs)\n"
            "- Guardrails, Best Practices & Traps -> 'anti_pattern_vs_solution' (anti_pattern, solution) or 'decision_matrix' (items)\n"
            "- Performance & Observability Outcomes -> 'metrics_callout' (metrics) or 'flywheel_loop' (nodes, center_label)\n\n"
            "Provide 3 to 4 concise, high-signal sequential steps (800 - 1,200 words total). Keep explanations dense and actionable without conversational filler. Include actionable code snippets, guardrail tables, and at least 1 architectural diagram infographic (flowchart, pipeline, decision_matrix, layered_architecture, or any of the 12 supported archetypes).\n"
            "Do not include markdown code block quotes around the JSON."
        )

        info_count_opt = opts.get("infographic_count")
        infographic_instruction = ""
        if info_count_opt == "2":
            infographic_instruction = (
                "INFOGRAPHIC DENSITY REQUIREMENT: Include exactly 2 distinct architectural diagram infographics in the 'infographics' array. "
                "Each infographic MUST use a DIFFERENT archetype (e.g. pair pipeline or layered_architecture with decision_matrix or anti_pattern_vs_solution). "
                "Assign distinct 'section_target' values spaced across the implementation steps.\n\n"
            )
        elif info_count_opt == "3":
            infographic_instruction = (
                "INFOGRAPHIC DENSITY REQUIREMENT: Include exactly 3 distinct architectural diagram infographics in the 'infographics' array. "
                "Each infographic MUST use a DIFFERENT archetype (e.g. pipeline, decision_matrix, layered_architecture). "
                "Assign distinct 'section_target' values (0-indexed) spaced across early, middle, and late implementation steps.\n\n"
            )
        elif info_count_opt == "per_section":
            infographic_instruction = (
                "INFOGRAPHIC DENSITY REQUIREMENT: Include 1 architectural diagram infographic for each major step in the 'infographics' array (up to 4-5 total). "
                "Ensure maximum archetype diversity without repeating the same archetype sequentially.\n\n"
            )
        elif info_count_opt == "auto":
            infographic_instruction = (
                "INFOGRAPHIC DENSITY REQUIREMENT: Include 2 to 3 distinct architectural diagram infographics in the 'infographics' array. "
                "Each infographic MUST use a DIFFERENT archetype and distinct 'section_target' (0-indexed) to provide rich visual coverage across early, middle, and late steps.\n\n"
            )

        instructions = template_body or (
            "Write a step-by-step architectural blueprint breaking down the implementation into progressive technical steps."
        )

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
                f"MANDATORY REQUIREMENT: The tutorial MUST be strictly and deeply focused on '{topic_target}'. "
                f"The 'title' and 'subtitle' MUST be specifically crafted about '{topic_target}' (e.g. 'How to Build an AI-Driven Film Pipeline: An Architectural Guide' or 'Implementing {topic_target}: An Architectural Blueprint'). "
                f"Every step heading, narrative paragraph, code snippet, guardrail table, and architectural diagram must directly implement '{topic_target}'. "
                f"Do NOT divert to generic definitions or tangential topics.\n\n"
            )

        user = (
            f"{instructions}\n\n"
            f"{infographic_instruction}"
            f"{topic_instruction}"
            f"SOURCE MATERIAL / RESEARCH CONTEXT:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and write comprehensively about the target subject. "
            f"Do NOT meta-comment on the source material or mention transcripts; directly produce the requested tutorial on this topic."
        )
        return system, user

    def render(self, draft: Dict[str, Any], brand: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        brand_meta = brand or {
            "brand_name": "Modern Data 101",
            "brand_handle": "@moderndata101",
            "author_name": "Data Platform Architect",
            "brand_bio": "Breaking down complex data engineering and enterprise AI systems.",
            "newsletter_url": "https://moderndata101.substack.com",
        }
        return {
            "markdown": render_editorial_markdown(draft, brand_meta),
            "html": render_editorial_html(draft, brand_meta),
        }
