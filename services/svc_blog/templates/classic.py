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
            "(1,500 - 2,200 words across 5-7 structured sections) that educate data engineers, platform architects, and tech leaders.\n\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "Architectural Essay Title (e.g. The Semantic Medallion: Building a Knowledge Graph-Powered Data Catalog)",\n'
            '  "subtitle": "Explanatory subtitle or dek (e.g. How you can transform raw data sources into a unified knowledge graph in four lines of Python)",\n'
            '  "reading_time": "8 min read",\n'
            '  "tldr": "Executive architectural takeaway summarizing the core dilemma, mechanism, and measurable impact in 2-3 sentences.",\n'
            '  "sections": [\n'
            "    {\n"
            '      "kicker": "PART 01 // THE CORE DILEMMA",\n'
            '      "heading": "Section Heading Exploring Context, Friction, or Architecture",\n'
            '      "content": "Deep, comprehensive multi-paragraph technical narrative exploring the subject in detail...",\n'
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
            '      "type": "takeaway" or "comparison" or "process" or "stats",\n'
            '      "title": "Infographic Title",\n'
            '      "caption": "Brief explanatory caption",\n'
            '      "section_target": 0,\n'
            '      "items": [\n'
            '        {"label": "Bronze Layer", "description": "Raw data ingestion"},\n'
            '        {"label": "Silver Layer", "description": "Relational cleaning"},\n'
            '        {"label": "Semantic Gold", "description": "Ontological knowledge graph"}\n'
            "      ]\n"
            "    }\n"
            "  ],\n"
            '  "tags": ["Data Architecture", "AI Systems", "Engineering"]\n'
            "}\n\n"
            "Provide 5 to 7 detailed sections. Include at least 1 code snippet, at least 1 comparison table, and at least 1 infographic across the article.\n"
            "Do not include markdown code block quotes around the JSON."
        )
        instructions = template_body or (
            "Write a deep, authoritative architectural essay with an executive TL;DR, "
            "progressive numbered sections, technical code examples, and structured comparison tables."
        )
        user = (
            f"{instructions}\n\n"
            f"SOURCE MATERIAL / TOPIC:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and write comprehensively about the subject above. "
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
