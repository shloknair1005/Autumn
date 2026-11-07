"""Listicle blog template strategy matching Modern Data 101 editorial standard."""

import html
from typing import Any, Dict, Tuple
from shared import registry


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

    def render(self, draft: Dict[str, Any]) -> Dict[str, str]:
        title = draft.get("title", "Core Architectural Pillars")
        subtitle = draft.get("subtitle", "")
        reading_time = draft.get("reading_time", "7 min read")
        tldr = draft.get("tldr", "")
        sections = draft.get("sections", [])
        tags = draft.get("tags", [])
        rendered_infographics = draft.get("rendered_infographics", [])

        # Markdown
        md_lines = [f"# {title}\n"]
        if subtitle:
            md_lines.append(f"*{subtitle}*\n")
        md_lines.append(f"**{reading_time}** • *Modern Data 101 Pillars*\n")

        if tldr:
            md_lines.append(f"> **TL;DR:** {tldr}\n")

        for idx, s in enumerate(sections):
            kicker = s.get("kicker")
            heading = s.get("heading", "")
            h_text = f"[{kicker}] {heading}" if kicker else heading
            md_lines.append(f"## {h_text}\n")
            md_lines.append(f"{s.get('content', '')}\n")

            if s.get("callout"):
                call = s["callout"]
                c_type = call.get("type", "insight").title()
                quote = call.get("quote", "")
                md_lines.append(f"> **{c_type}:** *{quote}*\n")

            if s.get("code_snippet"):
                cs = s["code_snippet"]
                lang = cs.get("language", "python")
                fname = cs.get("filename", "")
                code = cs.get("code", "")
                header = f"# {fname}\n" if fname else ""
                md_lines.append(f"```{lang}\n{header}{code}\n```\n")

            if s.get("comparison_table"):
                tbl = s["comparison_table"]
                headers = tbl.get("headers", [])
                rows = tbl.get("rows", [])
                if headers and rows:
                    md_lines.append("| " + " | ".join(headers) + " |")
                    md_lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
                    for r in rows:
                        md_lines.append("| " + " | ".join(str(cell) for cell in r) + " |")
                    md_lines.append("")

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
            md_lines.append(f"\n---\n*Tags: {', '.join(tags)}*")
        markdown_str = "\n".join(md_lines)

        # Standalone HTML
        html_sections = []
        for idx, s in enumerate(sections):
            kicker_html = f'<div class="kicker">{html.escape(s.get("kicker", ""))}</div>' if s.get("kicker") else ""
            h = html.escape(s.get("heading", ""))
            c = html.escape(s.get("content", "")).replace("\n", "<br>")

            callout_html = ""
            if s.get("callout"):
                call = s["callout"]
                callout_html = (
                    f'<blockquote class="editorial-callout {html.escape(call.get("type", "insight"))}">'
                    f'<strong>{html.escape(call.get("type", "Insight").title())}:</strong> "{html.escape(call.get("quote", ""))}"'
                    f'</blockquote>'
                )

            code_html = ""
            if s.get("code_snippet"):
                cs = s["code_snippet"]
                fname_html = f'<div class="code-header">{html.escape(cs.get("filename", ""))}</div>' if cs.get("filename") else ""
                code_html = f'<div class="code-block">{fname_html}<pre><code>{html.escape(cs.get("code", ""))}</code></pre></div>'

            table_html = ""
            if s.get("comparison_table"):
                tbl = s["comparison_table"]
                headers = tbl.get("headers", [])
                rows = tbl.get("rows", [])
                if headers and rows:
                    th_html = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
                    tr_html = "".join("<tr>" + "".join(f"<td>{html.escape(str(cell))}</td>" for cell in r) + "</tr>" for r in rows)
                    table_html = f'<div class="table-container"><table class="editorial-table"><thead><tr>{th_html}</tr></thead><tbody>{tr_html}</tbody></table></div>'

            sec_html = f"<section>{kicker_html}<h2>{h}</h2><p>{c}</p>{callout_html}{code_html}{table_html}"

            for ig in rendered_infographics:
                if ig.get("section_target") == idx:
                    img_src = ig.get("data_uri") or html.escape(ig.get("filename", ""))
                    ititle = html.escape(ig.get("title", "Infographic"))
                    icap = html.escape(ig.get("caption", ""))
                    sec_html += (
                        f'<figure class="blog-infographic" style="margin: 28px 0; text-align: center;">'
                        f'<img src="{img_src}" alt="{ititle}" style="max-width: 100%; height: auto; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.15);" loading="lazy">'
                        f'<figcaption style="font-size: 0.9rem; color: #64748b; margin-top: 8px;"><strong style="color: #0284c7;">Figure {idx + 1}:</strong> {icap or ititle}</figcaption>'
                        f'</figure>'
                    )
            sec_html += "</section>"
            html_sections.append(sec_html)

        for ig in rendered_infographics:
            if ig.get("section_target") not in range(len(sections)):
                img_src = ig.get("data_uri") or html.escape(ig.get("filename", ""))
                ititle = html.escape(ig.get("title", "Infographic"))
                icap = html.escape(ig.get("caption", ""))
                html_sections.append(
                    f'<figure class="blog-infographic" style="margin: 28px 0; text-align: center;">'
                    f'<img src="{img_src}" alt="{ititle}" style="max-width: 100%; height: auto; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.15);" loading="lazy">'
                    f'<figcaption style="font-size: 0.9rem; color: #64748b; margin-top: 8px;"><strong style="color: #0284c7;">Infographic:</strong> {icap or ititle}</figcaption>'
                    f'</figure>'
                )

        tag_spans = " ".join(f'<span class="tag">#{html.escape(t)}</span>' for t in tags)
        subtitle_html = f'<p class="subtitle">{html.escape(subtitle)}</p>' if subtitle else ""
        tldr_html = f'<div class="tldr-box"><strong>💡 Strategic TL;DR:</strong> {html.escape(tldr)}</div>' if tldr else ""

        html_str = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>{html.escape(title)}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; max-width: 760px; margin: 40px auto; padding: 0 20px; line-height: 1.6; color: #1e293b; background: #faf8f5; }}
    article {{ background: #ffffff; padding: 36px 40px; border-radius: 10px; border: 1px solid #e7e4dd; }}
    h1 {{ font-size: 2.2rem; color: #0f172a; margin-bottom: 8px; }}
    .subtitle {{ font-size: 1.15rem; color: #475569; font-style: italic; margin-bottom: 16px; }}
    .byline {{ font-size: 0.85rem; color: #64748b; margin-bottom: 24px; border-bottom: 1px solid #e2e8f0; padding-bottom: 12px; }}
    .tldr-box {{ background: #f5f3ff; border-left: 4px solid #8b5cf6; padding: 14px 18px; margin-bottom: 28px; border-radius: 4px; font-size: 0.95rem; color: #5b21b6; }}
    .kicker {{ font-size: 0.75rem; font-weight: 700; color: #0284c7; letter-spacing: 0.05em; margin-top: 24px; }}
    h2 {{ font-size: 1.4rem; color: #0f172a; margin-top: 6px; margin-bottom: 14px; }}
    p {{ font-size: 1.05rem; margin-bottom: 16px; }}
    .editorial-callout {{ border-left: 4px solid #8b5cf6; background: #faf5ff; padding: 12px 18px; margin: 18px 0; font-style: italic; color: #581c87; }}
    .code-block {{ background: #0f172a; color: #f8fafc; padding: 14px; border-radius: 6px; margin: 18px 0; overflow-x: auto; font-family: monospace; font-size: 0.9rem; }}
    .code-header {{ font-size: 0.75rem; color: #94a3b8; margin-bottom: 8px; border-bottom: 1px solid #334155; padding-bottom: 4px; }}
    .table-container {{ overflow-x: auto; margin: 20px 0; }}
    .editorial-table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
    .editorial-table th {{ background: #f1f5f9; text-align: left; padding: 8px 12px; border: 1px solid #cbd5e1; color: #0f172a; }}
    .editorial-table td {{ padding: 8px 12px; border: 1px solid #e2e8f0; }}
    .blog-infographic img {{ max-width: 100%; height: auto; border-radius: 8px; }}
    .tags {{ margin-top: 32px; padding-top: 16px; border-top: 1px solid #e2e8f0; }}
    .tag {{ background: #f1f5f9; padding: 4px 8px; border-radius: 4px; font-size: 0.85rem; color: #64748b; margin-right: 8px; }}
  </style>
</head>
<body>
  <article>
    <h1>{html.escape(title)}</h1>
    {subtitle_html}
    <div class="byline"><strong>{html.escape(reading_time)}</strong> • Modern Data 101 Strategic Pillars</div>
    {tldr_html}
    {''.join(html_sections)}
    <div class="tags">{tag_spans}</div>
  </article>
</body>
</html>"""
        return {"markdown": markdown_str, "html": html_str}
