"""Modern Data 101 editorial HTML builder."""

import html
import re
from datetime import datetime, timezone
from typing import Any, Dict, List


def format_inline_markdown(text: str) -> str:
    """Format inline markdown formatting: bold, italic, and code."""
    s = html.escape(text)
    # Bold: **text** or __text__
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"__(.+?)__", r"<strong>\1</strong>", s)
    # Inline code: `code`
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    # Italic: *text* or _text_ (not inside words)
    s = re.sub(r"(?<!\w)\*([^*]+?)\*(?!\w)", r"<em>\1</em>", s)
    s = re.sub(r"(?<!\w)_([^_]+?)_(?!\w)", r"<em>\1</em>", s)
    return s


def format_content_to_html(raw_content: str) -> str:
    """Convert raw section content with markdown lists and paragraphs into publication-grade HTML."""
    if not raw_content or not raw_content.strip():
        return ""

    blocks = [b.strip() for b in raw_content.split("\n\n") if b.strip()]
    html_parts = []

    for block in blocks:
        lines = block.split("\n")

        # Check if block has list items
        has_bullet = any(re.match(r"^\s*[-*•]\s+", line) for line in lines)
        has_numbered = any(re.match(r"^\s*\d+[\.)]\s+", line) for line in lines)

        if not (has_bullet or has_numbered):
            # Pure paragraph
            p_text = " ".join(line.strip() for line in lines if line.strip())
            if p_text:
                html_parts.append(f"<p>{format_inline_markdown(p_text)}</p>")
            continue

        # Mixed block or list block: parse lines
        current_prose: List[str] = []
        current_list: List[str] = []
        list_type = None  # "ul" or "ol"

        def flush_prose():
            if current_prose:
                p_text = " ".join(current_prose)
                html_parts.append(f"<p>{format_inline_markdown(p_text)}</p>")
                current_prose.clear()

        def flush_list():
            nonlocal list_type
            if current_list:
                cls = "editorial-list" if list_type == "ul" else "editorial-numbered-list"
                items_html = "".join(f"<li>{format_inline_markdown(item)}</li>" for item in current_list)
                html_parts.append(f'<{list_type} class="{cls}">{items_html}</{list_type}>')
                current_list.clear()
                list_type = None

        for line in lines:
            line_str = line.strip()
            bullet_m = re.match(r"^[-*•]\s+(.*)", line_str)
            num_m = re.match(r"^\d+[\.)]\s+(.*)", line_str)

            if bullet_m:
                flush_prose()
                if list_type and list_type != "ul":
                    flush_list()
                list_type = "ul"
                current_list.append(bullet_m.group(1))
            elif num_m:
                flush_prose()
                if list_type and list_type != "ol":
                    flush_list()
                list_type = "ol"
                current_list.append(num_m.group(1))
            else:
                if list_type:
                    if line_str:
                        flush_list()
                        current_prose.append(line_str)
                else:
                    if line_str:
                        current_prose.append(line_str)

        flush_prose()
        flush_list()

    return "\n".join(html_parts)


def _build_blog_theme_override(theme: Any) -> str:
    """Build CSS variable overrides when a custom template supplies theme_config."""
    if not isinstance(theme, dict) or not theme:
        return ""
    vars_css = []
    if theme.get("bg_color"):
        vars_css.append(f"--bg-stone: {html.escape(str(theme['bg_color']))};")
    if theme.get("card_color"):
        vars_css.append(f"--card-white: {html.escape(str(theme['card_color']))};")
    if theme.get("accent_color"):
        ac = html.escape(str(theme["accent_color"]))
        vars_css.append(f"--brand-blue: {ac}; --brand-blue-hover: {ac};")
    if theme.get("text_color"):
        tc = html.escape(str(theme["text_color"]))
        vars_css.append(f"--text-body: {tc}; --text-main: {tc};")

    extra = []
    if vars_css:
        extra.append(f":root {{ {' '.join(vars_css)} }}")
    if theme.get("body_font"):
        extra.append(f"body {{ font-family: {html.escape(str(theme['body_font']))}, -apple-system, sans-serif; }}")
    if theme.get("heading_font"):
        extra.append(f".article-title, .article-section h2 {{ font-family: {html.escape(str(theme['heading_font']))}, sans-serif; }}")
    return "\n    ".join(extra)


def render_editorial_html(draft: Dict[str, Any], brand: Dict[str, str]) -> str:
    """Render a standalone, publication-grade HTML article matching Modern Data 101 Substack layout."""
    title = draft.get("title", "Untitled Essay")
    subtitle = draft.get("subtitle", "")
    reading_time = draft.get("reading_time", "6 min read")
    tldr = draft.get("tldr", "")
    sections = draft.get("sections", [])
    tags = draft.get("tags", [])
    rendered_infographics = draft.get("rendered_infographics", [])

    brand_name = brand.get("brand_name", "Modern Data 101")
    brand_handle = brand.get("brand_handle", "@moderndata101")
    author_name = brand.get("author_name", "Data Platform Architect")
    brand_bio = brand.get("brand_bio", "Breaking down complex data engineering and enterprise AI systems.")
    newsletter_url = brand.get("newsletter_url", "https://moderndata101.substack.com")

    author_initial = author_name[:1].upper() if author_name else "M"
    pub_date = datetime.now(timezone.utc).strftime("%b %d, %Y")

    # Header components
    subtitle_html = f'<p class="article-subtitle" data-field="subtitle">{html.escape(subtitle)}</p>' if subtitle else ""
    tldr_html = ""
    if tldr:
        tldr_html = f"""
        <div class="tldr-card">
          <div class="tldr-header">
            <span class="tldr-icon">💡</span>
            <span class="tldr-title">Executive Architectural Summary</span>
          </div>
          <p class="tldr-body" data-field="tldr">{format_inline_markdown(tldr)}</p>
        </div>
        """

    # Sections loop
    html_sections = []
    figure_counter = 1

    for idx, s in enumerate(sections):
        kicker = s.get("kicker", "")
        kicker_html = f'<div class="section-kicker">{html.escape(kicker)}</div>' if kicker else ""
        h = html.escape(s.get("heading", ""))

        raw_content = s.get("content", "")
        content_html = format_content_to_html(raw_content)

        # Structured List Items / Takeaways Card
        list_html = ""
        list_items = s.get("list_items")
        if isinstance(list_items, list) and list_items:
            clean_items = [str(item).strip() for item in list_items if str(item).strip()]
            if clean_items:
                items_li = "".join(f"<li>{format_inline_markdown(item)}</li>" for item in clean_items)
                list_html = f"""
                <div class="editorial-takeaways-card">
                  <div class="takeaways-header">
                    <span class="takeaways-icon">📌</span>
                    <span class="takeaways-title">Key Architectural Highlights</span>
                  </div>
                  <ul class="editorial-list">
                    {items_li}
                  </ul>
                </div>
                """

        # Callout Quote
        callout_html = ""
        if s.get("callout"):
            call = s["callout"]
            c_type = (call.get("type") or "insight").lower()
            quote = call.get("quote", "")
            callout_html = f"""
            <blockquote class="editorial-callout {html.escape(c_type)}">
              <span class="callout-tag">{html.escape(c_type.upper())}</span>
              <p>"{format_inline_markdown(quote)}"</p>
            </blockquote>
            """

        # Code Block
        code_html = ""
        if s.get("code_snippet"):
            cs = s["code_snippet"]
            fname = cs.get("filename", "")
            lang = (cs.get("language") or "python").lower()
            code_text = cs.get("code", "")
            gh_url = cs.get("github_url", "")
            l_start = cs.get("line_start")
            l_end = cs.get("line_end")
            is_synthetic = cs.get("is_synthetic", True if not gh_url else False)

            lines_badge = ""
            if l_start and l_end:
                lines_badge = f'<span class="code-lines">L{l_start}-L{l_end}</span>'

            gh_btn = ""
            if gh_url:
                gh_btn = f'''
                <a href="{html.escape(gh_url)}" target="_blank" rel="noopener noreferrer" class="btn-github-link" title="Open source line range on GitHub">
                  <svg width="13" height="13" viewBox="0 0 16 16" fill="currentColor" style="vertical-align:-1px;"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>
                  <span>View on GitHub ↗</span>
                </a>
                '''

            meta_tag = '<span class="badge-synthetic">Synthetic Example</span>' if is_synthetic else '<span class="badge-authentic">Authentic Repository Code</span>'

            code_html = f"""
            <div class="code-card">
              <div class="code-bar">
                <div class="code-bar-left">
                  <span class="code-file" data-field="code_file" data-section-idx="{idx}">{html.escape(fname or 'snippet')}</span>
                  {lines_badge}
                  {meta_tag}
                </div>
                <div class="code-bar-right">
                  <span class="code-lang" data-field="code_lang" data-section-idx="{idx}">{html.escape(lang.upper())}</span>
                  {gh_btn}
                  <button type="button" class="btn-copy-code" onclick="navigator.clipboard.writeText(this.closest('.code-card').querySelector('code').innerText);this.textContent='Copied!';setTimeout(()=>this.textContent='Copy',2000)">Copy</button>
                </div>
              </div>
              <pre><code class="language-{html.escape(lang)}" data-field="code_snippet" data-section-idx="{idx}">{html.escape(code_text)}</code></pre>
            </div>
            """

        # Comparison Table
        table_html = ""
        if s.get("comparison_table"):
            tbl = s["comparison_table"]
            headers = tbl.get("headers", [])
            rows = tbl.get("rows", [])
            if headers and rows:
                th_html = "".join(f"<th>{format_inline_markdown(str(th))}</th>" for th in headers)
                tr_html = "".join("<tr>" + "".join(f"<td>{format_inline_markdown(str(cell))}</td>" for cell in r) + "</tr>" for r in rows)
                table_html = f"""
                <div class="table-wrap">
                  <table class="editorial-table">
                    <thead><tr>{th_html}</tr></thead>
                    <tbody>{tr_html}</tbody>
                  </table>
                </div>
                """

        # Infographic figures mapped to this section
        infog_html = ""
        for ig in rendered_infographics:
            if ig.get("section_target") == idx:
                img_src = ig.get("data_uri") or html.escape(ig.get("filename", ""))
                ititle = html.escape(ig.get("title", "Infographic"))
                icap = html.escape(ig.get("caption", ""))
                infog_html += f"""
                <figure class="blog-infographic">
                  <img src="{img_src}" alt="{ititle}" loading="lazy">
                  <figcaption><strong>Figure {figure_counter}:</strong> {icap or ititle}</figcaption>
                </figure>
                """
                figure_counter += 1

        sec_html = f"""
        <section class="article-section" data-section-idx="{idx}">
          {kicker_html}
          <h2 class="section-title" data-field="section_title" data-section-idx="{idx}">{h}</h2>
          <div class="section-body" data-field="section_content" data-section-idx="{idx}">{content_html}</div>
          {list_html}
          {callout_html}
          {code_html}
          {table_html}
          {infog_html}
        </section>
        """
        html_sections.append(sec_html)

    # Any unmapped infographics
    orphan_infogs = ""
    for ig in rendered_infographics:
        if ig.get("section_target") not in range(len(sections)):
            img_src = ig.get("data_uri") or html.escape(ig.get("filename", ""))
            ititle = html.escape(ig.get("title", "Infographic"))
            icap = html.escape(ig.get("caption", ""))
            orphan_infogs += f"""
            <figure class="blog-infographic">
              <img src="{img_src}" alt="{ititle}" loading="lazy">
              <figcaption><strong>Figure {figure_counter}:</strong> {icap or ititle}</figcaption>
            </figure>
            """
            figure_counter += 1

    # Tags
    tags_html = ""
    if tags:
        tag_spans = " ".join(f'<span class="tag">#{html.escape(t)}</span>' for t in tags)
        tags_html = f'<div class="tags-container">{tag_spans}</div>'

    html_str = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)} — {html.escape(brand_name)}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,600;0,6..72,700;1,6..72,400;1,6..72,600&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap" rel="stylesheet">
  <style>
    :root {{
      --bg-stone: #FAF8F5;
      --card-white: #FFFFFF;
      --border-stone: #E7E4DD;
      --border-subtle: #E2E8F0;
      --text-main: #0F172A;
      --text-body: #1E293B;
      --text-muted: #64748B;
      --brand-blue: #0284C7;
      --brand-blue-hover: #0369A1;
      --accent-emerald: #059669;
      --accent-amber: #D97706;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background-color: var(--bg-stone);
      color: var(--text-body);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      line-height: 1.7;
      padding: 32px 16px;
      -webkit-font-smoothing: antialiased;
    }}
    .article-wrap {{
      max-width: 740px;
      margin: 0 auto;
      background: var(--card-white);
      border: 1px solid var(--border-stone);
      border-radius: 12px;
      padding: 56px 64px;
      box-shadow: 0 4px 20px rgba(15, 23, 42, 0.03);
    }}
    @media (max-width: 768px) {{
      .article-wrap {{ padding: 32px 20px; }}
    }}
    .pub-badge {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-family: "JetBrains Mono", monospace;
      font-size: 0.78rem;
      font-weight: 700;
      color: var(--brand-blue);
      letter-spacing: 0.08em;
      text-transform: uppercase;
      margin-bottom: 20px;
    }}
    .pub-dot {{
      width: 8px;
      height: 8px;
      background-color: var(--brand-blue);
      border-radius: 50%;
      display: inline-block;
    }}
    .article-title {{
      font-family: "Plus Jakarta Sans", sans-serif;
      font-size: 2.35rem;
      font-weight: 800;
      color: var(--text-main);
      line-height: 1.25;
      letter-spacing: -0.02em;
      margin-bottom: 14px;
    }}
    .article-subtitle {{
      font-family: "Newsreader", Georgia, serif;
      font-size: 1.25rem;
      color: #475569;
      font-style: italic;
      line-height: 1.5;
      margin-bottom: 28px;
    }}
    .byline-bar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-top: 1px solid var(--border-stone);
      border-bottom: 1px solid var(--border-stone);
      padding: 14px 0;
      margin-bottom: 36px;
      flex-wrap: wrap;
      gap: 12px;
    }}
    .byline-left {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}
    .author-avatar {{
      width: 40px;
      height: 40px;
      background: #0F172A;
      color: #FFFFFF;
      border-radius: 50%;
      display: flex;
      align-items: center;
      justify-content: center;
      font-family: "Plus Jakarta Sans", sans-serif;
      font-weight: 700;
      font-size: 1.1rem;
    }}
    .author-avatar.lg {{
      width: 54px;
      height: 54px;
      font-size: 1.4rem;
    }}
    .author-name {{
      font-family: "Plus Jakarta Sans", sans-serif;
      font-size: 0.95rem;
      font-weight: 700;
      color: var(--text-main);
    }}
    .author-role {{
      font-size: 0.8rem;
      color: var(--text-muted);
    }}
    .byline-right {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}
    .reading-pill {{
      background: #F1F5F9;
      color: var(--text-main);
      padding: 4px 10px;
      border-radius: 4px;
      font-family: "JetBrains Mono", monospace;
      font-size: 0.78rem;
      font-weight: 600;
    }}
    .pub-date {{
      font-size: 0.82rem;
      color: var(--text-muted);
    }}
    .tldr-card {{
      background: #EFF6FF;
      border-left: 4px solid var(--brand-blue);
      border-radius: 8px;
      padding: 20px 24px;
      margin-bottom: 40px;
    }}
    .tldr-header {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-family: "Plus Jakarta Sans", sans-serif;
      font-size: 0.95rem;
      font-weight: 700;
      color: #1E40AF;
      margin-bottom: 8px;
    }}
    .tldr-body {{
      font-family: "Newsreader", Georgia, serif;
      font-size: 1.12rem;
      color: #0F172A;
      line-height: 1.6;
    }}
    .article-section {{
      margin-bottom: 44px;
    }}
    .section-kicker {{
      font-family: "JetBrains Mono", monospace;
      font-size: 0.76rem;
      font-weight: 700;
      color: var(--brand-blue);
      letter-spacing: 0.08em;
      text-transform: uppercase;
      margin-bottom: 6px;
    }}
    .section-title {{
      font-family: "Plus Jakarta Sans", sans-serif;
      font-size: 1.65rem;
      font-weight: 700;
      color: var(--text-main);
      letter-spacing: -0.01em;
      margin-bottom: 16px;
      line-height: 1.35;
    }}
    .section-body p {{
      font-family: "Newsreader", Georgia, serif;
      font-size: 1.25rem;
      line-height: 1.8;
      color: var(--text-body);
      margin-bottom: 20px;
    }}
    .section-body code, .editorial-list code, .editorial-numbered-list code, .editorial-table code {{
      font-family: "JetBrains Mono", monospace;
      background: #F1F5F9;
      color: #0F172A;
      padding: 2px 6px;
      border-radius: 4px;
      font-size: 0.88em;
      border: 1px solid #E2E8F0;
    }}
    .section-body strong, .editorial-list strong, .editorial-numbered-list strong {{
      font-weight: 700;
      color: var(--text-main);
    }}
    .editorial-list, .editorial-numbered-list {{
      margin: 18px 0 24px 28px;
      font-family: "Newsreader", Georgia, serif;
      font-size: 1.22rem;
      line-height: 1.8;
      color: var(--text-body);
    }}
    .editorial-list {{
      list-style-type: disc;
    }}
    .editorial-numbered-list {{
      list-style-type: decimal;
    }}
    .editorial-list li, .editorial-numbered-list li {{
      margin-bottom: 10px;
      padding-left: 6px;
    }}
    .editorial-takeaways-card {{
      background: #F8FAFC;
      border: 1px solid var(--border-stone);
      border-left: 4px solid var(--accent-emerald);
      border-radius: 8px;
      padding: 20px 24px;
      margin: 28px 0;
    }}
    .takeaways-header {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-family: "Plus Jakarta Sans", sans-serif;
      font-size: 0.95rem;
      font-weight: 700;
      color: #0F172A;
      margin-bottom: 12px;
    }}
    .takeaways-icon {{
      font-size: 1.1rem;
    }}
    .takeaways-title {{
      letter-spacing: -0.01em;
    }}
    .editorial-takeaways-card .editorial-list {{
      margin: 0 0 0 20px;
      font-size: 1.14rem;
    }}
    .editorial-takeaways-card .editorial-list li {{
      margin-bottom: 8px;
    }}
    .editorial-callout {{
      background: #F8FAFC;
      border-left: 4px solid var(--brand-blue);
      border-radius: 6px;
      padding: 18px 22px;
      margin: 28px 0;
    }}
    .editorial-callout.warning {{
      background: #FFFBEB;
      border-left-color: var(--accent-amber);
    }}
    .editorial-callout.success {{
      background: #F0FDF4;
      border-left-color: var(--accent-emerald);
    }}
    .callout-tag {{
      display: block;
      font-family: "JetBrains Mono", monospace;
      font-size: 0.72rem;
      font-weight: 700;
      color: var(--brand-blue);
      letter-spacing: 0.08em;
      margin-bottom: 6px;
    }}
    .editorial-callout.warning .callout-tag {{ color: var(--accent-amber); }}
    .editorial-callout.success .callout-tag {{ color: var(--accent-emerald); }}
    .editorial-callout p {{
      font-family: "Newsreader", Georgia, serif;
      font-size: 1.18rem;
      font-style: italic;
      color: #334155;
      line-height: 1.6;
      margin-bottom: 0;
    }}
    .code-card {{
      background: #0F172A;
      border-radius: 8px;
      margin: 28px 0;
      overflow: hidden;
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.15);
    }}
    .code-bar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      background: #1E293B;
      padding: 8px 16px;
      font-family: "JetBrains Mono", monospace;
      font-size: 0.78rem;
      color: #94A3B8;
      border-bottom: 1px solid #334155;
    }}
    .code-bar-left, .code-bar-right {{
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .code-lines {{
      color: #38BDF8;
      font-size: 0.72rem;
      background: #0F172A;
      padding: 2px 6px;
      border-radius: 4px;
      border: 1px solid #1E293B;
    }}
    .btn-github-link {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      color: #38BDF8;
      background: rgba(56, 189, 248, 0.12);
      border: 1px solid rgba(56, 189, 248, 0.35);
      font-size: 0.72rem;
      font-weight: 600;
      padding: 3px 8px;
      border-radius: 4px;
      text-decoration: none;
      transition: background 0.15s ease;
    }}
    .btn-github-link:hover {{
      background: rgba(56, 189, 248, 0.25);
    }}
    .btn-copy-code {{
      background: #334155;
      border: none;
      color: #CBD5E1;
      font-family: inherit;
      font-size: 0.72rem;
      padding: 3px 8px;
      border-radius: 4px;
      cursor: pointer;
    }}
    .btn-copy-code:hover {{
      background: #475569;
      color: #FFFFFF;
    }}
    .badge-authentic {{
      font-size: 0.68rem;
      color: #34D399;
      background: rgba(52, 211, 153, 0.12);
      border: 1px solid rgba(52, 211, 153, 0.3);
      padding: 2px 6px;
      border-radius: 4px;
    }}
    .badge-synthetic {{
      font-size: 0.68rem;
      color: #94A3B8;
      background: rgba(148, 163, 184, 0.12);
      border: 1px solid rgba(148, 163, 184, 0.25);
      padding: 2px 6px;
      border-radius: 4px;
    }}
    .code-card pre {{
      padding: 18px 20px;
      overflow-x: auto;
      font-family: "JetBrains Mono", monospace;
      font-size: 0.9rem;
      line-height: 1.6;
      color: #F8FAFC;
    }}
    .table-wrap {{
      overflow-x: auto;
      margin: 28px 0;
      border: 1px solid var(--border-stone);
      border-radius: 8px;
    }}
    .editorial-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.94rem;
      font-family: "Plus Jakarta Sans", sans-serif;
    }}
    .editorial-table th {{
      background: #F8FAFC;
      text-align: left;
      padding: 12px 16px;
      font-weight: 700;
      color: var(--text-main);
      border-bottom: 2px solid var(--border-stone);
    }}
    .editorial-table td {{
      padding: 12px 16px;
      border-bottom: 1px solid var(--border-stone);
      color: var(--text-body);
    }}
    .editorial-table tr:nth-child(even) {{ background: #FAFAFA; }}
    .editorial-table tr:last-child td {{ border-bottom: none; }}
    .editorial-figure, .blog-infographic {{
      margin: 36px 0;
      text-align: center;
    }}
    .editorial-figure img, .blog-infographic img {{
      max-width: 100%;
      height: auto;
      border-radius: 8px;
      border: 1px solid var(--border-stone);
      box-shadow: 0 4px 16px rgba(0, 0, 0, 0.08);
      display: block;
      margin: 0 auto;
    }}
    .editorial-figure figcaption, .blog-infographic figcaption {{
      font-family: "Plus Jakarta Sans", sans-serif;
      font-size: 0.88rem;
      color: var(--text-muted);
      margin-top: 10px;
      line-height: 1.5;
    }}
    .tags-container {{
      margin-top: 40px;
      padding-top: 20px;
      border-top: 1px solid var(--border-stone);
    }}
    .tag {{
      background: #F1F5F9;
      color: var(--text-muted);
      padding: 4px 10px;
      border-radius: 4px;
      font-size: 0.85rem;
      margin-right: 8px;
      display: inline-block;
      margin-bottom: 6px;
    }}
    .author-bio-card {{
      display: flex;
      align-items: center;
      gap: 16px;
      background: #FAF8F5;
      border: 1px solid var(--border-stone);
      border-radius: 8px;
      padding: 24px;
      margin-top: 48px;
      margin-bottom: 28px;
    }}
    .author-bio-card h4 {{
      font-family: "Plus Jakarta Sans", sans-serif;
      font-size: 1.05rem;
      font-weight: 700;
      color: var(--text-main);
      margin-bottom: 4px;
    }}
    .author-bio-card p {{
      font-size: 0.92rem;
      color: var(--text-muted);
      line-height: 1.5;
      margin-bottom: 6px;
    }}
    .author-bio-card .handle {{
      font-family: "JetBrains Mono", monospace;
      font-size: 0.8rem;
      color: var(--brand-blue);
      font-weight: 600;
    }}
    .newsletter-cta-card {{
      background: #0F172A;
      color: #FFFFFF;
      border-radius: 10px;
      padding: 36px 32px;
      text-align: center;
      margin-top: 24px;
    }}
    .newsletter-cta-card h3 {{
      font-family: "Plus Jakarta Sans", sans-serif;
      font-size: 1.45rem;
      font-weight: 800;
      margin-bottom: 8px;
      color: #FFFFFF;
    }}
    .newsletter-cta-card p {{
      font-size: 0.98rem;
      color: #94A3B8;
      max-width: 480px;
      margin: 0 auto 20px auto;
      line-height: 1.6;
    }}
    .cta-subscribe-btn {{
      display: inline-block;
      background: var(--brand-blue);
      color: #FFFFFF;
      text-decoration: none;
      padding: 10px 24px;
      border-radius: 6px;
      font-family: "Plus Jakarta Sans", sans-serif;
      font-weight: 700;
      font-size: 0.95rem;
      transition: background 0.2s ease;
    }}
    .cta-subscribe-btn:hover {{
      background: var(--brand-blue-hover);
    }}
    {_build_blog_theme_override(draft.get("theme_config"))}
  </style>
</head>
<body>
  <article class="article-wrap">
    <div class="pub-badge"><span class="pub-dot"></span>{html.escape(brand_name.upper())} // ARCHITECTURAL ESSAY</div>
    <h1 class="article-title" data-field="title">{html.escape(title)}</h1>
    {subtitle_html}
    <div class="byline-bar">
      <div class="byline-left">
        <div class="author-avatar">{html.escape(author_initial)}</div>
        <div>
          <div class="author-name">{html.escape(author_name)}</div>
          <div class="author-role">{html.escape(brand_name)}</div>
        </div>
      </div>
      <div class="byline-right">
        <span class="reading-pill">{html.escape(reading_time)}</span>
        <span class="pub-date">{html.escape(pub_date)}</span>
      </div>
    </div>
    {tldr_html}
    {''.join(html_sections)}
    {orphan_infogs}
    {tags_html}
    <div class="author-bio-card">
      <div class="author-avatar lg">{html.escape(author_initial)}</div>
      <div>
        <h4>Written by {html.escape(author_name)}</h4>
        <p>{html.escape(brand_bio)}</p>
        <span class="handle">{html.escape(brand_handle)}</span>
      </div>
    </div>
    <div class="newsletter-cta-card">
      <h3>Subscribe to {html.escape(brand_name)}</h3>
      <p>Join 20,000+ data platform architects, engineers, and tech leaders receiving high-signal architectural breakdowns.</p>
      <a href="{html.escape(newsletter_url)}" target="_blank" class="cta-subscribe-btn">Read on Substack ↗</a>
    </div>
  </article>
</body>
</html>"""
    return html_str
