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
            '      "type": "anti_pattern_vs_solution" or "pipeline" or "decision_matrix" or "metrics_callout",\n'
            '      "title": "Architectural Diagram Title (e.g. The Multi-Agent Trap vs. Single Agent Loop)",\n'
            '      "caption": "Brief explanatory caption with engineering context",\n'
            '      "section_target": 0,\n'
            '      "anti_pattern": {"title": "Multi-Agent Org Chart Trap", "points": ["Telephone game context loss", "Frankenprompt conflicts", "Sprawl & unmanaged chaos"]},\n'
            '      "solution": {"title": "Single Main Loop + Progressive Disclosure", "points": ["One context window & trajectory", "On-demand Skills library", "Slashing runtime by up to 2x"]},\n'
            '      "layers": [{"name": "Pre-PR Verification", "desc": "Linters and diff-checks", "status": "VERIFIED"}, {"name": "Multi-Agent AI Review", "desc": "Contextual analysis panel", "status": "GATE"}],\n'
            '      "nodes": [{"question": "Requires clean slate / no bias?", "yes": "Keep Subagent (Fresh Context)", "no": "Fold into Loop"}],\n'
            '      "metrics": [{"value": ">2x", "label": "Execution Velocity", "desc": "Faster completion without subagent handoffs"}]\n'
            "    }\n"
            "  ],\n"
            '  "tags": ["Data Architecture", "AI Systems", "Engineering"]\n'
            "}\n\n"
            "Provide 3 to 4 concise, high-signal architectural sections (800 - 1,200 words total). Keep technical analysis sharp, dense, and authoritative without conversational filler. Include at least 1 code snippet, at least 1 comparison table, and at least 1 Anthropic architectural diagram infographic across the article.\n"
            "Choose the most appropriate architectural diagram archetype (anti_pattern_vs_solution, pipeline, decision_matrix, or metrics_callout) and populate its respective schema fields.\n"
            "Do not include markdown code block quotes around the JSON."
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
