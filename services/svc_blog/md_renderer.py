"""Modern Data 101 editorial GitHub Flavored Markdown builder."""

from typing import Any, Dict, List


def render_editorial_markdown(draft: Dict[str, Any], brand: Dict[str, str]) -> str:
    """Render rich GitHub Flavored Markdown matching Modern Data 101 publication standards."""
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

    md_lines: List[str] = [f"# {title}\n"]

    if subtitle:
        md_lines.append(f"*{subtitle}*\n")

    md_lines.append(f"**{reading_time}** • *By {author_name} | {brand_name}*\n")

    if tldr:
        md_lines.append("> [!NOTE]")
        md_lines.append(f"> **Executive Architectural Summary:** {tldr}\n")

    figure_counter = 1

    for idx, s in enumerate(sections):
        kicker = s.get("kicker")
        heading = s.get("heading", "")
        h_text = f"[{kicker}] {heading}" if kicker else heading
        md_lines.append(f"## {h_text}\n")
        md_lines.append(f"{s.get('content', '')}\n")

        # Structured List Items / Takeaways
        list_items = s.get("list_items")
        if isinstance(list_items, list) and list_items:
            clean_items = [str(item).strip() for item in list_items if str(item).strip()]
            if clean_items:
                md_lines.append("> [!TIP]")
                md_lines.append("> **Key Architectural Highlights:**")
                for item in clean_items:
                    md_lines.append(f"> - {item}")
                md_lines.append("")

        # Callout Quote with GFM alert
        if s.get("callout"):
            call = s["callout"]
            c_type = (call.get("type") or "insight").lower()
            quote = call.get("quote", "")
            alert_type = "TIP" if c_type == "insight" else ("WARNING" if c_type == "warning" else "IMPORTANT")
            md_lines.append(f"> [!{alert_type}]")
            md_lines.append(f'> **{c_type.upper()}:** *"{quote}"*\n')

        # Code Block
        if s.get("code_snippet"):
            cs = s["code_snippet"]
            lang = cs.get("language", "python")
            fname = cs.get("filename", "")
            code = cs.get("code", "")
            l_start = cs.get("line_start")
            l_end = cs.get("line_end")
            gh_url = cs.get("github_url")
            line_str = f" (Lines {l_start}-{l_end})" if l_start and l_end else ""
            header = f"# Source: {fname}{line_str}\n" if fname else ""
            md_lines.append(f"```{lang}\n{header}{code}\n```\n")
            if gh_url:
                md_lines.append(f"> 🔗 **GitHub Repository:** [{fname}{line_str}]({gh_url})\n")

        # Comparison Table
        if s.get("comparison_table"):
            tbl = s["comparison_table"]
            headers = tbl.get("headers", [])
            rows = tbl.get("rows", [])
            if headers and rows:
                md_lines.append("| " + " | ".join(str(h) for h in headers) + " |")
                md_lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
                for r in rows:
                    md_lines.append("| " + " | ".join(str(cell) for cell in r) + " |")
                md_lines.append("")

        # Infographic figures mapped to this section
        for ig in rendered_infographics:
            if ig.get("section_target") == idx:
                img_src = ig.get("data_uri") or ig.get("filename")
                ititle = ig.get("title") or f"Figure {figure_counter}"
                icap = ig.get("caption") or ititle
                md_lines.append(f"\n![Infographic: {ititle}]({img_src})")
                md_lines.append(f"*Figure {figure_counter}: {icap}*\n")
                figure_counter += 1

    # Any unmapped infographics
    for ig in rendered_infographics:
        if ig.get("section_target") not in range(len(sections)):
            img_src = ig.get("data_uri") or ig.get("filename")
            ititle = ig.get("title") or f"Figure {figure_counter}"
            icap = ig.get("caption") or ititle
            md_lines.append(f"\n![Infographic: {ititle}]({img_src})")
            md_lines.append(f"*Figure {figure_counter}: {icap}*\n")
            figure_counter += 1

    if tags:
        md_lines.append(f"\n---\n*Tags: {', '.join(tags)}*")

    # Author Bio & Newsletter footer
    md_lines.append("\n---")
    md_lines.append(f"> **About the Author:** {author_name} ({brand_handle}) — {brand_bio}")
    md_lines.append(f"> **Newsletter:** Join 20,000+ data leaders receiving architectural breakdowns at [{brand_name}]({newsletter_url}).\n")

    return "\n".join(md_lines)
