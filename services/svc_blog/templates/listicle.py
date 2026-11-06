"""Listicle blog template strategy."""

import html
from typing import Any, Dict, Tuple
from shared import registry


@registry.register("blog_template", "listicle")
class ListicleTemplate:
    """Punchy numbered listicle template."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        system = (
            "You are a modern growth content creator. You write highly engaging listicles with punchy insights "
            "accompanied by visual stat or takeaway infographics. Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "N Tips / Insights On ...",\n'
            '  "sections": [\n'
            '    {"heading": "1. Key Insight", "content": "Concise high-value takeaway..."}\n'
            "  ],\n"
            '  "infographics": [\n'
            '    {\n'
            '      "type": "stats",\n'
            '      "title": "Metrics / Key Data",\n'
            '      "caption": "Core quantitative takeaways",\n'
            '      "section_target": 0,\n'
            '      "items": [\n'
            '        {"label": "Insight Metric", "value": "10x / 85%", "description": "High value impact"}\n'
            '      ]\n'
            '    }\n'
            '  ],\n'
            '  "tags": ["growth", "tips"]\n'
            "}\n"
            "Provide at least 1 relevant stats or takeaway infographic in the infographics list. "
            "Do not include markdown code block quotes around the JSON."
        )
        instructions = template_body or "Write a listicle highlighting the top insights or tactics."
        user = (
            f"{instructions}\n\n"
            f"SOURCE MATERIAL / TOPIC:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and write comprehensively about the subject above. "
            f"Do NOT meta-comment on the source material or mention transcripts; directly produce the requested listicle on this topic."
        )
        return system, user

    def render(self, draft: Dict[str, Any]) -> Dict[str, str]:
        title = draft.get("title", "Top Takeaways")
        sections = draft.get("sections", [])
        tags = draft.get("tags", [])
        rendered_infographics = draft.get("rendered_infographics", [])

        md_lines = [f"# {title}\n"]
        for idx, s in enumerate(sections):
            md_lines.append(f"## {s.get('heading', '')}\n")
            md_lines.append(f"{s.get('content', '')}\n")
            for ig in rendered_infographics:
                if ig.get("section_target") == idx:
                    img_src = ig.get("data_uri") or ig.get("filename")
                    md_lines.append(f"\n![Infographic: {ig.get('title')}]({img_src})\n")
                    if ig.get("caption"):
                        md_lines.append(f"*{ig.get('caption')}*\n")

        for ig in rendered_infographics:
            if ig.get("section_target") not in range(len(sections)):
                img_src = ig.get("data_uri") or ig.get("filename")
                md_lines.append(f"\n![Infographic: {ig.get('title')}]({img_src})\n")
                if ig.get("caption"):
                    md_lines.append(f"*{ig.get('caption')}*\n")

        if tags:
            md_lines.append(f"---\n*Tags: {', '.join(tags)}*")
        markdown_str = "\n".join(md_lines)

        html_sections = []
        for idx, s in enumerate(sections):
            h = html.escape(s.get("heading", ""))
            c = html.escape(s.get("content", "")).replace("\n", "<br>")
            sec_html = f"<div class='item'><h2>{h}</h2><p>{c}</p>"
            for ig in rendered_infographics:
                if ig.get("section_target") == idx:
                    img_src = ig.get("data_uri") or html.escape(ig.get("filename", ""))
                    ititle = html.escape(ig.get("title", "Infographic"))
                    icap = html.escape(ig.get("caption", ""))
                    sec_html += (
                        f'<figure class="blog-infographic" style="margin: 24px 0; text-align: center;">'
                        f'<img src="{img_src}" alt="{ititle}" style="max-width: 100%; height: auto; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.15);" loading="lazy">'
                        f'<figcaption style="font-size: 0.9rem; color: #64748b; margin-top: 8px;"><strong style="color: #7c3aed;">Infographic:</strong> {icap or ititle}</figcaption>'
                        f'</figure>'
                    )
            sec_html += "</div>"
            html_sections.append(sec_html)

        for ig in rendered_infographics:
            if ig.get("section_target") not in range(len(sections)):
                img_src = ig.get("data_uri") or html.escape(ig.get("filename", ""))
                ititle = html.escape(ig.get("title", "Infographic"))
                icap = html.escape(ig.get("caption", ""))
                html_sections.append(
                    f'<figure class="blog-infographic" style="margin: 24px 0; text-align: center;">'
                    f'<img src="{img_src}" alt="{ititle}" style="max-width: 100%; height: auto; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.15);" loading="lazy">'
                    f'<figcaption style="font-size: 0.9rem; color: #64748b; margin-top: 8px;"><strong style="color: #7c3aed;">Infographic:</strong> {icap or ititle}</figcaption>'
                    f'</figure>'
                )

        tag_spans = " ".join(f'<span class="tag">#{html.escape(t)}</span>' for t in tags)
        html_str = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>{html.escape(title)}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; max-width: 760px; margin: 40px auto; padding: 0 20px; line-height: 1.6; color: #1e293b; }}
    h1 {{ font-size: 2.2rem; color: #7c3aed; margin-bottom: 24px; }}
    .item {{ background: #faf5ff; border-left: 4px solid #a855f7; padding: 12px 18px; margin-bottom: 20px; border-radius: 4px; }}
    h2 {{ font-size: 1.3rem; color: #581c87; margin-top: 0; }}
    p {{ font-size: 1.05rem; margin-bottom: 8px; }}
    .blog-infographic img {{ max-width: 100%; height: auto; border-radius: 8px; }}
    .tags {{ margin-top: 32px; padding-top: 16px; border-top: 1px solid #e2e8f0; }}
    .tag {{ background: #f3e8ff; padding: 4px 8px; border-radius: 4px; font-size: 0.85rem; color: #7e22ce; margin-right: 8px; }}
  </style>
</head>
<body>
  <article>
    <h1>{html.escape(title)}</h1>
    {''.join(html_sections)}
    <div class="tags">{tag_spans}</div>
  </article>
</body>
</html>"""
        return {"markdown": markdown_str, "html": html_str}
