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
            "(1,500 - 2,200 words across 5-7 core pillars) that challenge conventional industry paradigms.\n\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "5 Core Pillars of a True Enterprise AI Operating System",\n'
            '  "subtitle": "Why standalone LLM wrappers fail and how to engineer governed organizational autonomy",\n'
            '  "reading_time": "7 min read",\n'
            '  "tldr": "Executive synthesis explaining why traditional architectures fail, outlining the 5 non-negotiable pillars, and highlighting measurable ROI.",\n'
            '  "sections": [\n'
            "    {\n"
            '      "kicker": "PILLAR 01 // CONTEXT LAYER",\n'
            '      "heading": "1. The Semantic Context Fabric",\n'
            '      "content": "Deep, authoritative technical breakdown of this pillar and its operational mechanics...",\n'
            '      "callout": {\n'
            '        "type": "insight",\n'
            '        "quote": "An AI agent without shared business context is just an expensive hallucination engine."\n'
            "      },\n"
            '      "code_snippet": {\n'
            '        "language": "python",\n'
            '        "filename": "context_resolver.py",\n'
            '        "code": "class SemanticFabric:\n    def resolve(self, intent):\n        return self.graph.query(intent)"\n'
            "      },\n"
            '      "comparison_table": {\n'
            '        "headers": ["Attribute", "Point Solutions / Chatbots", "Enterprise AI OS"],\n'
            '        "rows": [\n'
            '          ["Memory", "Session-bound text buffer", "Enterprise-wide semantic graph"],\n'
            '          ["Action", "Isolated webhook trigger", "Governed state machine with rollback"]\n'
            "        ]\n"
            "      }\n"
            "    }\n"
            "  ],\n"
            '  "infographics": [\n'
            "    {\n"
            '      "type": "stats",\n'
            '      "title": "Pillar Impact Metrics",\n'
            '      "caption": "Measurable ROI across architectural pillars",\n'
            '      "section_target": 0,\n'
            '      "items": [\n'
            '        {"label": "Incident Reduction", "description": "85% fewer unhandled edge cases"},\n'
            '        {"label": "Time to Value", "description": "10x faster agent deployment"},\n'
            '        {"label": "Cost Savings", "description": "60% compute efficiency gain"}\n'
            "      ]\n"
            "    }\n"
            "  ],\n"
            '  "tags": ["AI OS", "Data Strategy", "Architecture"]\n'
            "}\n\n"
            "Provide 5 to 7 detailed pillar sections. Include quantitative impact metrics and architectural comparison tables.\n"
            "Do not include markdown code block quotes around the JSON."
        )
        instructions = template_body or (
            "Write an authoritative breakdown of core architectural pillars with an executive TL;DR, "
            "comparative tables, and actionable technical analysis."
        )
        user = (
            f"{instructions}\n\n"
            f"SOURCE MATERIAL / TOPIC:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and write comprehensively about the subject above. "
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
