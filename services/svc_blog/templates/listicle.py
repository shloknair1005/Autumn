"""Listicle blog template strategy matching Modern Data 101 editorial standard."""

from typing import Any, Dict, Optional, Tuple
from shared import registry
from services.svc_blog.html_renderer import render_editorial_html
from services.svc_blog.md_renderer import render_editorial_markdown


@registry.register("blog_template", "listicle")
class ListicleTemplate:
    """Strategic architectural pillars and high-impact takeaways template."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        system = (
            "You are a strategic technical leader and systems thinker in the style of Modern Data 101.\n"
            "You turn engineering insights into high-impact, numbered architectural essays "
            "(800 - 1,200 words across 3-4 core architectural pillars) that challenge conventional industry paradigms.\n\n"
            "CRITICAL TITLE & SUBTITLE INSTRUCTIONS:\n"
            "- 'title': You MUST write a numbered architectural pillars title specifically created for the requested TARGET TOPIC (e.g. '5 Core Architectural Pillars of [Topic]' or '3 Non-Negotiable Pillars of [Topic]'). Never output generic titles, examples, or placeholder text.\n"
            "- 'subtitle': You MUST write a strategic subtitle specifically explaining the paradigm shift for the TARGET TOPIC.\n\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "5 Core Architectural Pillars of [Target Topic]",\n'
            '  "subtitle": "How to engineer resilient, production-grade systems for [Target Topic]",\n'
            '  "reading_time": "7 min read",\n'
            '  "tldr": "Executive synthesis explaining why traditional architectures fail, outlining the 5 non-negotiable pillars, and highlighting measurable ROI.",\n'
            '  "sections": [\n'
            "    {\n"
            '      "kicker": "PILLAR 01 // CONTEXT LAYER",\n'
            '      "heading": "1. The Semantic Context Fabric",\n'
            '      "content": "Deep, authoritative technical breakdown of this pillar and its operational mechanics...",\n'
            '      "list_items": [\n'
            '        "Decouples logical business intent from physical table schemas",\n'
            '        "Eliminates silent hallucination loops across autonomous execution agents"\n'
            '      ],\n'
            '      "callout": {\n'
            '        "type": "insight",\n'
            '        "quote": "An AI agent without shared business context is just an expensive hallucination engine."\n'
            "      },\n"
            '      "code_snippet": {\n'
            '        "language": "python",\n'
            '        "filename": "context_resolver.py",\n'
            '        "code": "class SemanticFabric:\\n    def resolve(self, intent):\\n        return self.graph.query(intent)"\n'
            "      },\n"
            '      "comparison_table": {\n'
            '        "headers": ["Attribute", "Point Solutions / Chatbots", "Enterprise AI OS"],\n'
            '        "rows": [\n'
            '          ["Memory", "Session-bound text buffer", "Enterprise-wide semantic graph"],\n'
            '          ["Action", "Isolated webhook trigger", "Governed state machine with rollback"]\n'
            '        ]\n'
            "      }\n"
            "    }\n"
            "  ],\n"
            '  "infographics": [\n'
            "    {\n"
            '      "type": "primitives_grid" | "hub_and_spoke" | "quadrant_matrix" | "metrics_callout" | "anti_pattern_vs_solution" | "decision_matrix" | "flowchart" | "pipeline" | "layered_architecture" | "flywheel_loop" | "evolution_roadmap" | "narrative_story",\n'
            '      "title": "Architectural Impact Metrics / Core Trade-offs / System Primitives",\n'
            '      "caption": "Empirical engineering outcomes across architectural pillars",\n'
            '      "section_target": 0,\n'
            '      "pillars": [{"pill": "PILLAR 01", "title": "Context Plane", "subtitle": "Unified semantics", "items": ["Typed tools", "Schemas"]}],\n'
            '      "inputs": [{"name": "Databases", "type": "SQL"}],\n'
            '      "hub": {"title": "PROTOCOL HUB", "subtitle": "Decoupled", "badge": "MCP"},\n'
            '      "outputs": [{"name": "Agents", "type": "Reasoning"}],\n'
            '      "quadrants": {"top_right": {"title": "Target Architecture", "desc": "High governance, high autonomy", "recommended": true}},\n'
            '      "metrics": [\n'
            '        {"value": ">2x", "label": "Execution Velocity", "desc": "Faster completion without subagent handoffs"},\n'
            '        {"value": "-40%", "label": "Incident Rate", "desc": "Fewer context collision failures in production"},\n'
            '        {"value": "99.9%", "label": "Audit Traceability", "desc": "Complete end-to-end provenance verification"}\n'
            '      ],\n'
            '      "anti_pattern": {\n'
            '        "title": "Fragmented Point Wrappers",\n'
            '        "points": ["Scattered memory silos", "Zero audit trail", "Brittle fragile integrations"]\n'
            '      },\n'
            '      "solution": {\n'
            '        "title": "Governed Enterprise AI Fabric",\n'
            '        "points": ["Unified context graph", "Strict transactional rollback", "Autonomous resilience"]\n'
            '      }\n'
            "    }\n"
            "  ],\n"
            '  "tags": ["AI OS", "Data Strategy", "Architecture"]\n'
            "}\n\n"
            "TOPIC-TO-ARCHETYPE GUIDELINES (Select the archetype that best illustrates these pillars):\n"
            "- Primitives, Modular Building Blocks & Components -> 'primitives_grid' (pillars) or 'layered_architecture' (tiers)\n"
            "- Quantitative Outcomes, Benchmarks & ROI -> 'metrics_callout' (metrics)\n"
            "- Autonomy vs Complexity Matrix & Trade-offs -> 'quadrant_matrix' (quadrants) or 'decision_matrix' (items)\n"
            "- Hub Integration & Interoperability -> 'hub_and_spoke' (inputs, hub, outputs)\n"
            "- Paradigms & Failure Modes -> 'anti_pattern_vs_solution' (anti_pattern, solution) or 'narrative_story' (chapters, quote)\n\n"
            "Provide 3 to 4 core pillar sections (800 - 1,200 words total). Deliver high-density takeaways without conversational filler. Include quantitative impact metrics, architectural comparison tables, and at least 1 architectural diagram infographic (primitives_grid, hub_and_spoke, quadrant_matrix, metrics_callout, anti_pattern_vs_solution, or any of the 12 supported archetypes).\n"
            "Do not include markdown code block quotes around the JSON."
        )

        info_count_opt = opts.get("infographic_count")
        infographic_instruction = ""
        if info_count_opt == "2":
            infographic_instruction = (
                "INFOGRAPHIC DENSITY REQUIREMENT: Include exactly 2 distinct architectural diagram infographics in the 'infographics' array. "
                "Each infographic MUST use a DIFFERENT archetype (e.g. pair metrics_callout with anti_pattern_vs_solution or primitives_grid). "
                "Assign distinct 'section_target' values spaced across the pillars.\n\n"
            )
        elif info_count_opt == "3":
            infographic_instruction = (
                "INFOGRAPHIC DENSITY REQUIREMENT: Include exactly 3 distinct architectural diagram infographics in the 'infographics' array. "
                "Each infographic MUST use a DIFFERENT archetype (e.g. metrics_callout, primitives_grid, quadrant_matrix). "
                "Assign distinct 'section_target' values (0-indexed) spaced across early, middle, and late architectural pillars.\n\n"
            )
        elif info_count_opt == "per_section":
            infographic_instruction = (
                "INFOGRAPHIC DENSITY REQUIREMENT: Include 1 architectural diagram infographic for each major pillar in the 'infographics' array (up to 4-5 total). "
                "Ensure maximum archetype diversity without repeating the same archetype sequentially.\n\n"
            )
        elif info_count_opt == "auto":
            infographic_instruction = (
                "INFOGRAPHIC DENSITY REQUIREMENT: Include 2 to 3 distinct architectural diagram infographics in the 'infographics' array. "
                "Each infographic MUST use a DIFFERENT archetype and distinct 'section_target' (0-indexed) to provide rich visual coverage across early, middle, and late pillars.\n\n"
            )

        instructions = template_body or (
            "Write an authoritative breakdown of core architectural pillars with an executive TL;DR, "
            "comparative tables, and actionable technical analysis."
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
                f"MANDATORY REQUIREMENT: The essay MUST be strictly and deeply focused on '{topic_target}'. "
                f"The 'title' and 'subtitle' MUST be specifically crafted about '{topic_target}' (e.g. '5 Core Architectural Pillars of {topic_target}'). "
                f"Every pillar, narrative analysis, quantitative metric, and comparative matrix must directly evaluate '{topic_target}'. "
                f"Do NOT divert to generic definitions or tangential topics.\n\n"
            )

        user = (
            f"{instructions}\n\n"
            f"{infographic_instruction}"
            f"{topic_instruction}"
            f"SOURCE MATERIAL / RESEARCH CONTEXT:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and write comprehensively about the target subject. "
            f"Do NOT meta-comment on the source material or mention transcripts; directly produce the requested architectural pillars essay on this topic."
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
