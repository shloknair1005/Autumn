"""Classic article blog template strategy matching Modern Data 101 editorial standard."""

import html
from typing import Any, Dict, Tuple
from shared import registry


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

    def render(self, draft: Dict[str, Any]) -> Dict[str, str]:
        title = draft.get("title", "Untitled Essay")
        subtitle = draft.get("subtitle", "")
        reading_time = draft.get("reading_time", "6 min read")
        tldr = draft.get("tldr", "")
        sections = draft.get("sections", [])
        tags = draft.get("tags", [])
        rendered_infographics = draft.get("rendered_infographics", [])

        # Markdown
        md_lines = [f"# {title}\n"]
        if subtitle:
            md_lines.append(f"*{subtitle}*\n")
        md_lines.append(f"**{reading_time}** • *Modern Data 101 Publication*\n")

        if tldr:
            md_lines.append(f"> **TL;DR:** {tldr}\n")

        for idx, s in enumerate(sections):
            kicker = s.get("kicker")
            heading = s.get("heading", "")
            h_text = f"[{kicker}] {heading}" if kicker else heading
            md_lines.append(f"## {h_text}\n")
            md_lines.append(f"{s.get('content', '')}\n")

            # Callout
            if s.get("callout"):
                call = s["callout"]
                c_type = call.get("type", "insight").title()
                quote = call.get("quote", "")
                md_lines.append(f"> **{c_type}:** *{quote}*\n")

            # Code Snippet
            if s.get("code_snippet"):
                cs = s["code_snippet"]
                lang = cs.get("language", "python")
                fname = cs.get("filename", "")
                code = cs.get("code", "")
                header = f"# {fname}\n" if fname else ""
                md_lines.append(f"```{lang}\n{header}{code}\n```\n")

            # Comparison Table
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

            # Infographics for this section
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
        tldr_html = f'<div class="tldr-box"><strong>💡 Executive TL;DR:</strong> {html.escape(tldr)}</div>' if tldr else ""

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
    .tldr-box {{ background: #f0fdf4; border-left: 4px solid #10b981; padding: 14px 18px; margin-bottom: 28px; border-radius: 4px; font-size: 0.95rem; color: #065f46; }}
    .kicker {{ font-size: 0.75rem; font-weight: 700; color: #0284c7; letter-spacing: 0.05em; margin-top: 24px; }}
    h2 {{ font-size: 1.4rem; color: #0f172a; margin-top: 6px; margin-bottom: 14px; }}
    p {{ font-size: 1.05rem; margin-bottom: 16px; }}
    .editorial-callout {{ border-left: 4px solid #0284c7; background: #f8fafc; padding: 12px 18px; margin: 18px 0; font-style: italic; color: #334155; }}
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
    <div class="byline"><strong>{html.escape(reading_time)}</strong> • Modern Data 101 Publication</div>
    {tldr_html}
    {''.join(html_sections)}
    <div class="tags">{tag_spans}</div>
  </article>
</body>
</html>"""
        return {"markdown": markdown_str, "html": html_str}
