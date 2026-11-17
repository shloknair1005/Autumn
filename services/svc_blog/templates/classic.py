"""Classic article blog template strategy matching Modern Data 101 editorial standard."""

from typing import Any, Dict, Optional, Tuple
from shared import registry
from services.svc_blog.html_renderer import render_editorial_html
from services.svc_blog.md_renderer import render_editorial_markdown


@registry.register("blog_template", "classic")
class ClassicArticleTemplate:
    """Classic long-form architectural essay template."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        system = (
            "You are an expert technical publication writer in the style of Modern Data 101.\n"
            "You turn transcripts, architecture notes, and engineering concepts into deep, publication-grade architectural essays "
            "(800 - 1,200 words across 3-4 structured, high-impact sections) that educate data engineers, platform architects, and tech leaders.\n\n"
            "CRITICAL TITLE & SUBTITLE INSTRUCTIONS:\n"
            "- 'title': You MUST write an authoritative, technical essay title created specifically for the requested TARGET TOPIC (e.g. '[Topic]: An Architectural Deep Dive' or 'The Modern [Topic] Pipeline'). Never output placeholder text or generic data catalog titles.\n"
            "- 'subtitle': You MUST write an explanatory subtitle or dek specifically explaining the core thesis for the TARGET TOPIC.\n\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "[Target Topic]: An Architectural Deep Dive",\n'
            '  "subtitle": "How to engineer scalable, governed systems for [Target Topic]",\n'
            '  "reading_time": "8 min read",\n'
            '  "tldr": "Executive architectural takeaway summarizing the core dilemma, mechanism, and measurable impact in 2-3 sentences.",\n'
            '  "sections": [\n'
            "    {\n"
            '      "kicker": "PART 01 // THE CORE DILEMMA",\n'
            '      "heading": "Section Heading Exploring Context, Friction, or Architecture",\n'
            '      "content": "Deep, comprehensive multi-paragraph technical narrative exploring the subject in detail...",\n'
            '      "list_items": [\n'
            '        "Key architectural takeaway or design constraint",\n'
            '        "Empirical trade-off observed at enterprise scale"\n'
            '      ],\n'
            '      "callout": {\n'
            '        "type": "insight",\n'
            '        "quote": "Memorable technical insight or thought-leadership aphorism."\n'
            "      },\n"
            '      "code_snippet": {\n'
            '        "language": "python",\n'
            '        "filename": "pipeline_architecture.py",\n'
            '        "code": "executable or illustrative code snippet demonstrating the concept"\n'
            "      },\n"
            '      "comparison_table": {\n'
            '        "headers": ["Dimension", "Traditional Lakehouse", "Modern Architecture"],\n'
            '        "rows": [\n'
            '          ["Context Layer", "Flat tables & metadata silos", "Unified Knowledge Graph"],\n'
            '          ["AI Readiness", "Manual brittle prompt glue", "Autonomous semantic traversal"]\n'
            "        ]\n"
            "      }\n"
            "    }\n"
            "  ],\n"
            '  "infographics": [\n'
            "    {\n"
            '      "type": "flowchart" | "narrative_story" | "layered_architecture" | "hub_and_spoke" | "primitives_grid" | "flywheel_loop" | "anti_pattern_vs_solution" | "decision_matrix" | "quadrant_matrix" | "metrics_callout" | "evolution_roadmap" | "pipeline",\n'
            '      "title": "Architectural Diagram Title (e.g. Decoupling Semantics from Transport / The Architectural Interlock)",\n'
            '      "caption": "Brief explanatory caption with engineering context",\n'
            '      "section_target": 0,\n'
            '      "stages": [{"title": "Stage 1", "description": "Ingestion", "badge": "STAGE 01"}],\n'
            '      "steps": [{"name": "Step 1", "desc": "Verification"}],\n'
            '      "decision_gate": {"question": "Schema Valid?", "yes": "Proceed", "no": "Escalate"},\n'
            '      "paths": {"fast": "Autonomous Merge", "recovery": "Review Gate"},\n'
            '      "chapters": [{"chapter": "01", "phase": "The Shift", "title": "Protocol Decoupling", "description": "Standardized surface"}],\n'
            '      "quote": "Decoupling runtime semantics transformed system velocity.",\n'
            '      "tiers": [{"name": "Context & Semantic Layer", "role": "Where meaning is defined", "badge": "SEMANTIC PLANE", "components": ["Typed Tools", "Resources", "Prompts"]}],\n'
            '      "nodes": [{"step": "01", "name": "Governed Production", "desc": "Typed data contracts"}, {"step": "02", "name": "Contextual Grounding", "desc": "Discovery via MCP"}, {"step": "03", "name": "Autonomous Execution", "desc": "Agentic tool invocation"}, {"step": "04", "name": "Evaluation & Feedback", "desc": "Continuous tuning"}],\n'
            '      "center_label": "THE INTERLOCK\\nFEEDBACK LOOP",\n'
            '      "pillars": [{"pill": "ACTION SURFACE", "title": "Tools (Verbs)", "subtitle": "Executable capabilities", "items": ["Mutations", "APIs"]}, {"pill": "GROUND TRUTH", "title": "Resources (Nouns)", "subtitle": "Passive contextual truth", "items": ["Schemas", "Telemetry"]}, {"pill": "WORKFLOWS", "title": "Prompts", "subtitle": "Structured intent", "items": ["Reflection", "Skill indexes"]}],\n'
            '      "inputs": [{"name": "Databases", "type": "SQL / Lakehouse"}, {"name": "APIs", "type": "Microservices"}],\n'
            '      "hub": {"title": "MODEL CONTEXT PROTOCOL", "subtitle": "Decoupled Semantic Surface", "badge": "UNIFIED HUB"},\n'
            '      "outputs": [{"name": "Autonomous Agents", "type": "Execution Trajectories"}, {"name": "BI Panels", "type": "Decisions"}],\n'
            '      "quadrants": {"top_right": {"title": "Composable Intelligence", "desc": "Strictly governed & autonomous", "recommended": true}, "top_left": {"title": "Rigid Automation", "desc": "Deterministic scripts"}, "bottom_left": {"title": "Fragile Ad-hoc Work", "desc": "Manual toil"}, "bottom_right": {"title": "Point-to-Point Chaos", "desc": "Unmanaged sprawl"}},\n'
            '      "anti_pattern": {"title": "Multi-Agent Org Chart Trap", "points": ["Telephone game context loss", "Frankenprompt conflicts", "Sprawl & unmanaged chaos"]},\n'
            '      "solution": {"title": "Single Main Loop + Progressive Disclosure", "points": ["One context window & trajectory", "On-demand Skills library", "Slashing runtime by up to 2x"]},\n'
            '      "layers": [{"name": "Pre-PR Verification", "desc": "Linters and diff-checks", "status": "VERIFIED"}, {"name": "Multi-Agent AI Review", "desc": "Contextual analysis panel", "status": "GATE"}],\n'
            '      "metrics": [{"value": ">2x", "label": "Execution Velocity", "desc": "Faster completion without subagent handoffs"}]\n'
            "    }\n"
            "  ],\n"
            '  "tags": ["Data Architecture", "AI Systems", "Engineering"]\n'
            "}\n\n"
            "TOPIC-TO-ARCHETYPE GUIDELINES (Select the archetype that best illustrates this topic):\n"
            "- Workflows, Gate Routing, CI/CD, Step Execution -> 'flowchart' (stages, decision_gate, paths, steps) or 'pipeline' (layers)\n"
            "- System Topology, Protocols, Stacks, Bus Structures -> 'layered_architecture' (tiers), 'hub_and_spoke' (inputs, hub, outputs), or 'primitives_grid' (pillars)\n"
            "- Strategic Shifts, Case Studies, Evolution, Pitfalls -> 'narrative_story' (chapters, quote), 'evolution_roadmap' (milestones), or 'anti_pattern_vs_solution' (anti_pattern, solution)\n"
            "- Trade-offs, Framework Evaluations, Strategic Benchmarks -> 'decision_matrix' (items), 'quadrant_matrix' (quadrants, x_axis, y_axis), or 'metrics_callout' (metrics)\n"
            "- Compounding Refinement Loops -> 'flywheel_loop' (nodes, center_label)\n\n"
            "Provide 3 to 4 concise, high-signal architectural sections (800 - 1,200 words total). Keep technical analysis sharp, dense, and authoritative without conversational filler. Include at least 1 code snippet, at least 1 comparison table, and at least 1 architectural diagram infographic across the article.\n"
            "Choose the most appropriate architectural diagram archetype (flowchart, narrative_story, layered_architecture, flywheel_loop, primitives_grid, hub_and_spoke, evolution_roadmap, quadrant_matrix, anti_pattern_vs_solution, pipeline, decision_matrix, or metrics_callout) and populate its respective schema fields.\n"
            "Do not include markdown code block quotes around the JSON."
        )

        info_count_opt = opts.get("infographic_count")
        infographic_instruction = ""
        if info_count_opt == "2":
            infographic_instruction = (
                "INFOGRAPHIC DENSITY REQUIREMENT: Include exactly 2 distinct architectural diagram infographics in the 'infographics' array. "
                "Each infographic MUST use a DIFFERENT archetype (e.g. pair layered_architecture or pipeline with anti_pattern_vs_solution or metrics_callout). "
                "Assign distinct 'section_target' values (e.g. 0 for foundational architecture in Section 1, and 2 for implementation/metrics in a later section).\n\n"
            )
        elif info_count_opt == "3":
            infographic_instruction = (
                "INFOGRAPHIC DENSITY REQUIREMENT: Include exactly 3 distinct architectural diagram infographics in the 'infographics' array. "
                "Each infographic MUST use a DIFFERENT archetype (e.g., Diagram 1: layered_architecture, Diagram 2: decision_matrix or anti_pattern_vs_solution, Diagram 3: metrics_callout or flywheel_loop). "
                "Assign distinct 'section_target' values (0-indexed) spaced across early, middle, and late sections.\n\n"
            )
        elif info_count_opt == "per_section":
            infographic_instruction = (
                "INFOGRAPHIC DENSITY REQUIREMENT: Include 1 architectural diagram infographic for each major section in the 'infographics' array (up to 4-5 total). "
                "Ensure maximum archetype diversity across all diagrams without repeating the same archetype sequentially.\n\n"
            )
        elif info_count_opt == "auto":
            infographic_instruction = (
                "INFOGRAPHIC DENSITY REQUIREMENT: Include 2 to 3 distinct architectural diagram infographics in the 'infographics' array. "
                "Each infographic MUST use a DIFFERENT archetype and distinct 'section_target' (0-indexed) to provide rich visual coverage across early, middle, and late sections of the essay.\n\n"
            )

        instructions = template_body or (
            "Write a deep, authoritative architectural essay with an executive TL;DR, "
            "progressive numbered sections, technical code examples, and structured comparison tables."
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
                f"The 'title' and 'subtitle' MUST be specifically crafted about '{topic_target}'. "
                f"Every section heading, narrative paragraph, code snippet, comparison table, and infographic diagram must directly address '{topic_target}'. "
                f"Do NOT divert to generic definitions or tangential topics.\n\n"
            )

        user = (
            f"{instructions}\n\n"
            f"{infographic_instruction}"
            f"{topic_instruction}"
            f"SOURCE MATERIAL / RESEARCH CONTEXT:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and write comprehensively about the target subject. "
            f"Do NOT meta-comment on the source material or mention transcripts; directly produce the requested publication-grade essay on this topic."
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
