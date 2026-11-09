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
            '      "type": "pipeline" or "decision_matrix",\n'
            '      "title": "7 Layers of Continuous Validation / Decision Matrix",\n'
            '      "caption": "Information flow and progressive verification gates",\n'
            '      "section_target": 0,\n'
            '      "layers": [\n'
            '        {"name": "Pre-PR Verification", "desc": "Linters and diff-checks", "status": "VERIFIED"},\n'
            '        {"name": "Multi-Agent AI Review", "desc": "Contextual analysis panel", "status": "GATE"},\n'
            '        {"name": "Dynamic Approvals", "desc": "Low risk auto-merge, high risk human", "status": "AUTO-MERGE"}\n'
            '      ],\n'
            '      "nodes": [\n'
            '        {"question": "Requires clean slate / no bias?", "yes": "Keep Subagent (Fresh Context)", "no": "Fold into Loop"}\n'
            '      ]\n'
            "    }\n"
            "  ],\n"
            '  "tags": ["Tutorial", "Architecture", "Engineering"]\n'
            "}\n\n"
            "Provide 3 to 4 concise, high-signal sequential steps (800 - 1,200 words total). Keep explanations dense and actionable without conversational filler. Include actionable code snippets, guardrail tables, and at least 1 Anthropic architectural diagram (pipeline or decision_matrix).\n"
            "Do not include markdown code block quotes around the JSON."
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
