"""Blog generation pipeline."""

import base64
import json
import logging
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

from shared.config import DATA_DIR, PORTS
from shared import registry
from shared.llm import generate
from shared.queries_content import create_content, get_template

# Ensure all blog templates are registered
import services.svc_blog.templates.classic  # noqa: F401
import services.svc_blog.templates.how_to  # noqa: F401
import services.svc_blog.templates.listicle  # noqa: F401

logger = logging.getLogger("svc_blog.pipeline")


def _clean_json_leak(val: str) -> str:
    """Strip leaked raw JSON syntax if present in human-facing text."""
    if not val or not str(val).strip():
        return ""
    text = str(val).strip()
    if text.startswith("{") or text.startswith("```") or '"title":' in text or '"sections":' in text:
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        # 1. If it has full sections content inside, extract all content paragraphs!
        contents = re.findall(r'"content"\s*:\s*"((?:[^"\\]|\\.)*?)"', text, re.DOTALL)
        if contents:
            clean_paras = []
            for c in contents:
                try:
                    clean_paras.append(json.loads(f'"{c}"'))
                except Exception:
                    clean_paras.append(c.replace('\\n', '\n').replace('\\"', '"'))
            return "\n\n".join(clean_paras)
        # 2. Try single field quote / tldr / title extraction
        m = re.search(r'"(?:content|tldr|title|quote)":\s*"((?:[^"\\]|\\.)*?)"', text)
        if m:
            try:
                return json.loads(f'"{m.group(1)}"')
            except Exception:
                return m.group(1).replace('\\n', '\n').replace('\\"', '"')
        # 3. Otherwise strip outer braces, quotes, and json labels
        text = re.sub(r'["{}\[\]]', '', text)
        text = re.sub(r'(?:title|subtitle|reading_time|tldr|kicker|heading|content|sections):\s*', '', text)
    return text.strip()


def _parse_markdown_draft(text: str) -> Optional[Dict[str, Any]]:
    """Parse pure markdown text into a structured editorial draft when LLM produces markdown or when loading saved markdown."""
    if not ("#" in text or "##" in text):
        return None

    lines = text.split("\n")
    title = ""
    subtitle = ""
    tldr = ""
    reading_time = "8 min read"

    for line in lines:
        line_str = line.strip()
        if not line_str:
            continue
        if line_str.startswith("# ") and not title:
            title = line_str[2:].strip()
        elif line_str.startswith("## "):
            break
        elif re.search(r"\b(\d+\s*min\s*read)\b", line_str, re.IGNORECASE):
            m_rt = re.search(r"\b(\d+\s*min\s*read)\b", line_str, re.IGNORECASE)
            if m_rt:
                reading_time = m_rt.group(1)
        elif line_str.startswith("> ") and not tldr:
            clean_tldr = re.sub(r"^>\s*(?:\[!NOTE\]\s*)?(?:\*\*Executive Architectural Summary:\*\*\s*)?", "", line_str).strip()
            if clean_tldr:
                tldr = clean_tldr
        elif line_str.startswith("*") and line_str.endswith("*") and not subtitle:
            subtitle = line_str.strip("*").strip()

    sec_blocks = re.split(r"\n(?=##\s+)", text)
    sections = []

    for block in sec_blocks:
        b_lines = block.strip().split("\n")
        if not b_lines or not b_lines[0].startswith("## "):
            continue

        sec_heading_line = b_lines[0][3:].strip()
        kicker = ""
        m_k = re.match(r"(?:\[(.*?)\]|(.*?)\s*//)\s*(.*)", sec_heading_line)
        if m_k:
            kicker = (m_k.group(1) or m_k.group(2) or "").strip()
            sec_heading = (m_k.group(3) or "").strip()
        else:
            sec_heading = sec_heading_line

        body_lines = b_lines[1:]
        clean_body_lines = []
        for bl in body_lines:
            line_str = bl.strip()
            if not clean_body_lines and re.match(r'^(?:Step|Part|Pillar|\d+[\.:])\s+', line_str, re.IGNORECASE):
                if not kicker:
                    kicker = sec_heading
                else:
                    kicker = f"{kicker} // {sec_heading}" if sec_heading else kicker
                sec_heading = line_str
                continue
            clean_body_lines.append(bl)
        body_text = "\n".join(clean_body_lines)

        # 1. Code snippet extraction
        code_snippet = None
        code_match = re.search(r"```([a-zA-Z0-9_]*)\n(?:#\s*([^\n]+)\n)?(.*?)```", body_text, re.DOTALL)
        if code_match:
            c_lang = code_match.group(1) or "python"
            c_fname = code_match.group(2) or ""
            c_code = code_match.group(3).strip()
            code_snippet = {"language": c_lang, "filename": c_fname, "code": c_code}
            body_text = body_text[:code_match.start()] + "\n" + body_text[code_match.end():]

        # 2. Table extraction
        comparison_table = None
        tbl_match = re.search(r"((?:^\|[^\n]+\|\r?\n)+)", body_text, re.MULTILINE)
        if tbl_match:
            tbl_lines = [tl.strip() for tl in tbl_match.group(1).strip().split("\n") if tl.strip()]
            if len(tbl_lines) >= 3:
                headers = [c.strip() for c in tbl_lines[0].strip("|").split("|")]
                rows = []
                for row_line in tbl_lines[2:]:
                    cells = [c.strip() for c in row_line.strip("|").split("|")]
                    if cells:
                        rows.append(cells)
                if headers and rows:
                    comparison_table = {"headers": headers, "rows": rows}
            body_text = body_text[:tbl_match.start()] + "\n" + body_text[tbl_match.end():]

        # 3. List items / Key Highlights extraction
        list_items = []
        list_items_match = re.findall(r"^>\s*-\s*(.+)$", body_text, re.MULTILINE)
        if list_items_match:
            list_items = [item.strip() for item in list_items_match if item.strip()]
            body_text = re.sub(r">\s*\[!TIP\]\s*\n?>\s*\*\*Key Architectural Highlights:\*\*\s*\n?(?:>\s*-\s*[^\n]+\n?)+", "", body_text)

        # 4. Callout extraction
        callout = None
        callout_match = re.search(r">\s*\[!(WARNING|TIP|NOTE|IMPORTANT)\]\s*\n>\s*\*\*([A-Za-z]+):\*\*\s*\"([^\"]+)\"", body_text)
        if callout_match:
            c_tag = callout_match.group(2).lower()
            c_quote = callout_match.group(3).strip()
            callout = {"type": c_tag, "quote": c_quote}
            body_text = body_text[:callout_match.start()] + "\n" + body_text[callout_match.end():]

        # 5. Clean remaining body text into prose paragraphs
        prose_paragraphs = []
        for chunk in body_text.split("\n\n"):
            clean_chunk = "\n".join(
                line.strip() for line in chunk.split("\n")
                if line.strip()
                and not line.strip().startswith(">")
                and not line.strip().startswith("![Infographic")
                and not line.strip().startswith("*Figure")
            ).strip()
            if clean_chunk:
                prose_paragraphs.append(clean_chunk)

        content = "\n\n".join(prose_paragraphs)

        sec_dict: Dict[str, Any] = {
            "kicker": kicker,
            "heading": sec_heading,
            "content": content,
        }
        if list_items:
            sec_dict["list_items"] = list_items
        if callout:
            sec_dict["callout"] = callout
        if code_snippet:
            sec_dict["code_snippet"] = code_snippet
        if comparison_table:
            sec_dict["comparison_table"] = comparison_table

        sections.append(sec_dict)

    if sections or title:
        return {
            "title": title or "Architectural Essay",
            "subtitle": subtitle,
            "tldr": tldr.strip(),
            "reading_time": reading_time,
            "sections": sections,
        }
    return None


def _normalize_editorial_draft(
    draft: Dict[str, Any],
    raw_text: str = "",
    opts: Optional[Dict[str, Any]] = None,
    transcript: str = "",
    template_id: str = "classic",
) -> Dict[str, Any]:
    """Ensure all Modern Data 101 editorial fields exist with sensible fallbacks and strict topic grounding."""
    topic_target = ""
    if opts and opts.get("topic"):
        topic_target = str(opts["topic"]).strip()
    if not topic_target and transcript:
        m_top = re.search(r"#\s*PRIMARY TARGET TOPIC:\s*([^\n]+)", transcript)
        if m_top:
            topic_target = m_top.group(1).strip()

    leaked_example_titles = {
        "how to build an ai operating system: an architectural guide",
        "how to build an ai operating system",
        "5 core pillars of a true enterprise ai operating system",
        "five core architectural pillars: building an autonomous enterprise ai system",
        "architectural essay title",
        "generated architectural essay",
        "generated blog post",
        "architectural essay",
        "deck title",
        "video title",
        "how to build [target topic]: an architectural guide",
        "5 core architectural pillars of [target topic]",
        "[target topic]: an architectural deep dive",
    }

    def _is_invalid_title(t: str) -> bool:
        t_clean = t.strip().lower()
        if not t_clean:
            return True
        if t_clean in leaked_example_titles:
            # If the user specifically requested AI Operating System, then it's valid
            if "ai operating system" in t_clean and topic_target and ("operating system" in topic_target.lower() or "ai os" in topic_target.lower()):
                return False
            return True
        if t_clean.startswith("<") and t_clean.endswith(">"):
            return True
        if "target topic" in t_clean or "placeholder" in t_clean:
            return True
        if t_clean.startswith("architectural essay title"):
            return True
        # If model copied "AI Operating System" when topic is not about AI OS
        if ("ai operating system" in t_clean or "enterprise ai operating system" in t_clean) and topic_target and "operating system" not in topic_target.lower() and "ai os" not in topic_target.lower():
            return True
        # If model copied "The Semantic Medallion" when topic is not about semantic/medallion
        if "the semantic medallion" in t_clean and topic_target and "semantic" not in topic_target.lower() and "medallion" not in topic_target.lower():
            return True
        return False

    leaked_example_subtitles = {
        "a step-by-step engineering blueprint to unblock autonomous agentic execution",
        "why standalone llm wrappers fail and how to engineer governed organizational autonomy",
        "explanatory subtitle or dek",
        "a step-by-step engineering blueprint to implement [target topic]",
        "how to engineer scalable, governed systems for [target topic]",
        "how to engineer resilient, production-grade systems for [target topic]",
    }

    def _is_invalid_subtitle(st: str) -> bool:
        st_clean = st.strip().lower()
        if not st_clean:
            return True
        if st_clean in leaked_example_subtitles:
            if "autonomous agentic execution" in st_clean and topic_target and "agentic" in topic_target.lower():
                return False
            return True
        if st_clean.startswith("<") and st_clean.endswith(">"):
            return True
        if "target topic" in st_clean or "placeholder" in st_clean:
            return True
        if "unblock autonomous agentic execution" in st_clean and topic_target and "agentic" not in topic_target.lower():
            return True
        if "standalone llm wrappers fail" in st_clean and topic_target and "wrapper" not in topic_target.lower():
            return True
        if "how you can transform raw data sources" in st_clean and topic_target and "data source" not in topic_target.lower() and "medallion" not in topic_target.lower():
            return True
        return False

    title = (draft.get("title") or "").strip()
    if not title or _is_invalid_title(title) or title.startswith("{"):
        if raw_text:
            m = re.search(r'"title"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', raw_text)
            if m:
                try:
                    cand = json.loads(f'"{m.group(1)}"')
                except Exception:
                    cand = m.group(1)
                if not _is_invalid_title(cand):
                    title = cand
    title = _clean_json_leak(title)

    sections = draft.get("sections") or []

    # If sections is 1 element and its content contains leaked JSON, unpack it!
    if len(sections) == 1 and ('"sections":' in str(sections[0].get("content", "")) or '"heading":' in str(sections[0].get("content", ""))):
        unpacked = extract_json_heuristic(str(sections[0].get("content", "")))
        if unpacked and unpacked.get("sections"):
            sections = unpacked["sections"]
            if unpacked.get("title") and (not title or _is_invalid_title(title)):
                title = unpacked["title"]
            if unpacked.get("subtitle") and not draft.get("subtitle"):
                draft["subtitle"] = unpacked["subtitle"]
            if unpacked.get("tldr") and not draft.get("tldr"):
                draft["tldr"] = unpacked["tldr"]

    if not title or _is_invalid_title(title):
        if topic_target:
            if template_id == "how_to":
                title = f"How to Build {topic_target.title()}: An Architectural Guide"
            elif template_id == "listicle":
                title = f"5 Core Architectural Pillars of {topic_target.title()}"
            else:
                title = f"{topic_target.title()}: An Architectural Guide"
        elif sections and sections[0].get("heading") and not sections[0]["heading"].startswith("Section"):
            clean_h = re.sub(r'^(?:Step|Part|Pillar|\d+[\.:])\s*', '', sections[0]["heading"], flags=re.IGNORECASE).strip()
            if template_id == "how_to":
                title = f"How to Implement {clean_h}: An Architectural Guide"
            else:
                title = f"{clean_h}: An Architectural Guide"
        else:
            title = "Generated Architectural Essay"
    title = _clean_json_leak(title)

    if not sections and raw_text:
        sections = [{"heading": "Overview", "content": _clean_json_leak(raw_text.strip())}]

    total_words = sum(len(str(s.get("content", "")).split()) for s in sections)
    if total_words == 0:
        total_words = 600

    reading_time = draft.get("reading_time")
    if not reading_time or reading_time.startswith("{"):
        if raw_text:
            m = re.search(r'"reading_time"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', raw_text)
            if m:
                reading_time = m.group(1)
        if not reading_time:
            est_min = max(3, total_words // 200)
            reading_time = f"{est_min} min read"

    subtitle = (draft.get("subtitle") or "").strip()
    if not subtitle or _is_invalid_subtitle(subtitle) or subtitle.startswith("{"):
        if raw_text:
            m = re.search(r'"subtitle"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', raw_text)
            if m:
                try:
                    cand_st = json.loads(f'"{m.group(1)}"')
                except Exception:
                    cand_st = m.group(1)
                if not _is_invalid_subtitle(cand_st):
                    subtitle = cand_st
    subtitle = _clean_json_leak(subtitle)
    if not subtitle or _is_invalid_subtitle(subtitle):
        if topic_target:
            if template_id == "how_to":
                subtitle = f"A step-by-step engineering blueprint and implementation guide for {topic_target}."
            elif template_id == "listicle":
                subtitle = f"Strategic architectural breakdown and key design patterns for {topic_target}."
            else:
                subtitle = f"An architectural deep-dive into {topic_target} and scalable production systems."
        elif sections and sections[0].get("heading") and not sections[0]["heading"].startswith("Section"):
            subtitle = f"An architectural deep-dive into {sections[0]['heading'].lower()} and scalable systems."
        else:
            subtitle = f"An architectural exploration of {title.lower()}."
    subtitle = _clean_json_leak(subtitle)

    tldr = draft.get("tldr")
    if not tldr or tldr.startswith("{") or '"title":' in str(tldr):
        if raw_text:
            m = re.search(r'"tldr"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', raw_text)
            if m:
                try:
                    tldr = json.loads(f'"{m.group(1)}"')
                except Exception:
                    tldr = m.group(1)
        if not tldr:
            if sections:
                first_content = str(sections[0].get("content", ""))
                first_content = _clean_json_leak(first_content)
                first_sentence = first_content.split(". ")[0].strip()
                if len(first_sentence) > 30 and not first_sentence.startswith("{"):
                    tldr = f"{first_sentence}. This essay explores the architectural mechanics, trade-offs, and practical execution."
                else:
                    tldr = f"A strategic breakdown of {title}, analyzing core bottlenecks, structural paradigms, and concrete outcomes."
            else:
                tldr = f"A strategic breakdown of {title} and its foundational engineering principles."
    tldr = _clean_json_leak(tldr)

    normalized_sections = []
    for idx, s in enumerate(sections):
        heading = (s.get("heading") or f"Section {idx + 1}").strip()
        heading = _clean_json_leak(heading)
        kicker = s.get("kicker")
        if not kicker or kicker.startswith("{"):
            kicker = f"PART {str(idx + 1).zfill(2)} // {heading.upper()[:24]}"
        kicker = _clean_json_leak(kicker)

        content = (s.get("content") or "").strip()
        content = _clean_json_leak(content)
        callout = s.get("callout")
        code_snippet = s.get("code_snippet")
        comparison_table = s.get("comparison_table")

        list_items = s.get("list_items") or s.get("key_takeaways") or s.get("bullet_points")
        normalized_list_items = []
        if isinstance(list_items, list):
            normalized_list_items = [str(it).strip() for it in list_items if str(it).strip()]

        normalized_sections.append({
            "kicker": kicker,
            "heading": heading,
            "content": content,
            "callout": callout,
            "code_snippet": code_snippet,
            "comparison_table": comparison_table,
            "list_items": normalized_list_items,
        })

    tags = draft.get("tags") or ["Architecture", "Engineering", "Systems"]

    return {
        **draft,
        "title": title,
        "subtitle": subtitle,
        "reading_time": reading_time,
        "tldr": tldr,
        "sections": normalized_sections,
        "tags": tags,
    }


def repair_truncated_json(raw: str) -> Any:
    """Attempt to repair truncated or unclosed JSON from LLM output."""
    start = raw.find('{')
    if start == -1:
        return None
    s = raw[start:].strip()
    if s.endswith("```"):
        s = s[:-3].strip()

    # Try direct parse
    try:
        return json.loads(s)
    except Exception:
        pass

    # Scan unescaped quotes and brackets
    in_string = False
    escape = False
    stack = []

    for ch in s:
        if escape:
            escape = False
            continue
        if ch == '\\':
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if not in_string:
            if ch in ('{', '['):
                stack.append(ch)
            elif ch in ('}', ']'):
                if stack:
                    stack.pop()

    closing = '"' if in_string else ''
    for opener in reversed(stack):
        closing += '}' if opener == '{' else ']'

    try:
        return json.loads(s + closing)
    except Exception:
        pass

    # If simple closing failed, step backwards to last complete key/value separator
    for trim_point in range(len(s), max(0, len(s) - 800), -1):
        sub = s[:trim_point]
        in_str = False
        esc = False
        st = []
        for ch in sub:
            if esc:
                esc = False
                continue
            if ch == '\\':
                esc = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if not in_str:
                if ch in ('{', '['):
                    st.append(ch)
                elif ch in ('}', ']'):
                    if st:
                        st.pop()
        cl = '"' if in_str else ''
        for op in reversed(st):
            cl += '}' if op == '{' else ']'
        try:
            return json.loads(sub + cl)
        except Exception:
            continue

    return None


def extract_json_heuristic(text: str) -> Dict[str, Any]:
    """Extract editorial components via regex when JSON cannot be parsed."""
    draft = {}
    title_m = re.search(r'"title"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', text)
    if title_m:
        try:
            draft["title"] = json.loads(f'"{title_m.group(1)}"')
        except Exception:
            draft["title"] = title_m.group(1)

    sub_m = re.search(r'"subtitle"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', text)
    if sub_m:
        try:
            draft["subtitle"] = json.loads(f'"{sub_m.group(1)}"')
        except Exception:
            draft["subtitle"] = sub_m.group(1)

    rt_m = re.search(r'"reading_time"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', text)
    if rt_m:
        draft["reading_time"] = rt_m.group(1)

    tldr_m = re.search(r'"tldr"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', text)
    if tldr_m:
        try:
            draft["tldr"] = json.loads(f'"{tldr_m.group(1)}"')
        except Exception:
            draft["tldr"] = tldr_m.group(1)

    # Extract sections
    sections = []
    sec_pattern = re.compile(
        r'\{\s*"kicker":\s*"([^"]*)",\s*"heading":\s*"([^"]*)",\s*"content":\s*"((?:[^"\\]|\\.)*?)"',
        re.DOTALL,
    )
    for m in sec_pattern.finditer(text):
        content_val = m.group(3)
        try:
            content_val = json.loads(f'"{content_val}"')
        except Exception:
            content_val = content_val.replace('\\n', '\n').replace('\\"', '"')
        sections.append({
            "kicker": m.group(1),
            "heading": m.group(2),
            "content": content_val,
        })

    if not sections:
        # Match section-like blocks regardless of property order
        raw_sections = re.findall(r'\{[^{}]*?"heading"\s*:\s*"[^"]*?"[^{}]*?"content"\s*:\s*"[^"]*?"[^{}]*?\}', text, re.DOTALL)
        for sec_str in raw_sections:
            h_m = re.search(r'"heading"\s*:\s*"((?:[^"\\]|\\.)*?)"', sec_str)
            c_m = re.search(r'"content"\s*:\s*"((?:[^"\\]|\\.)*?)"', sec_str, re.DOTALL)
            k_m = re.search(r'"kicker"\s*:\s*"((?:[^"\\]|\\.)*?)"', sec_str)
            if h_m and c_m:
                try:
                    h_val = json.loads(f'"{h_m.group(1)}"')
                except Exception:
                    h_val = h_m.group(1)
                try:
                    c_val = json.loads(f'"{c_m.group(1)}"')
                except Exception:
                    c_val = c_m.group(1).replace('\\n', '\n').replace('\\"', '"')
                k_val = k_m.group(1) if k_m else ""
                sections.append({
                    "kicker": k_val,
                    "heading": h_val,
                    "content": c_val,
                })

    if sections:
        draft["sections"] = sections

    return draft


def _extract_json(
    text: str,
    opts: Optional[Dict[str, Any]] = None,
    transcript: str = "",
    template_id: str = "classic",
) -> Dict[str, Any]:
    """Extract JSON object from LLM response string with automatic repair, fallback, and topic grounding."""
    text_clean = text.strip()
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text_clean, re.DOTALL)
    if match:
        text_clean = match.group(1).strip()
    elif text_clean.startswith("```json") or text_clean.startswith("```"):
        text_clean = re.sub(r"^```(?:json)?\s*", "", text_clean)
        text_clean = re.sub(r"\s*```$", "", text_clean).strip()

    # 1. Direct JSON parse
    try:
        parsed = json.loads(text_clean)
        return _normalize_editorial_draft(parsed, raw_text=text_clean, opts=opts, transcript=transcript, template_id=template_id)
    except Exception:
        pass

    # 2. Automated truncated JSON repair
    repaired = repair_truncated_json(text_clean)
    if repaired and isinstance(repaired, dict) and repaired.get("sections"):
        logger.info("Successfully repaired truncated LLM JSON response.")
        return _normalize_editorial_draft(repaired, raw_text=text_clean, opts=opts, transcript=transcript, template_id=template_id)

    # 3. Regex heuristic extraction
    heuristic = extract_json_heuristic(text_clean)
    if heuristic and (heuristic.get("sections") or heuristic.get("title")):
        logger.info("Extracted editorial structure via regex heuristic parser.")
        return _normalize_editorial_draft(heuristic, raw_text=text_clean, opts=opts, transcript=transcript, template_id=template_id)

    # 4. Native Markdown parser fallback
    md_draft = _parse_markdown_draft(text_clean)
    if md_draft and (md_draft.get("sections") or md_draft.get("title")):
        logger.info("Extracted editorial structure via markdown parser.")
        return _normalize_editorial_draft(md_draft, raw_text=text_clean, opts=opts, transcript=transcript, template_id=template_id)

    # 5. Ultimate fallback (clean text so raw JSON syntax is never shown)
    clean_prose = _clean_json_leak(text_clean)
    fallback = {
        "title": "Generated Architectural Essay",
        "sections": [{"heading": "Architectural Breakdown", "content": clean_prose.strip()}],
        "tags": ["Architecture"],
    }
    return _normalize_editorial_draft(fallback, raw_text=text_clean, opts=opts, transcript=transcript, template_id=template_id)


def get_brand_settings() -> Dict[str, str]:
    """Retrieve brand and author settings with Modern Data 101 fallbacks."""
    defaults = {
        "brand_name": "Modern Data 101",
        "brand_handle": "@moderndata101",
        "author_name": "Data Platform Architect",
        "brand_bio": "Breaking down complex data engineering and enterprise AI systems.",
        "newsletter_url": "https://moderndata101.substack.com",
    }
    try:
        from shared.db import connect
        conn = connect()
        cur = conn.execute(
            "SELECT key, value FROM settings WHERE key IN ('brand_name', 'brand_handle', 'author_name', 'brand_bio', 'newsletter_url');"
        )
        for r in cur.fetchall():
            val = (r["value"] or "").strip()
            if val:
                defaults[r["key"]] = val
        conn.close()
    except Exception:
        pass
    return defaults


def run_blog_pipeline(job_id: str, transcript: str, template_id: str = "classic", opts: Dict[str, Any] = None) -> Dict[str, Any]:
    """Execute blog generation pipeline and save Markdown and HTML files."""
    opts = opts or {}
    if not (transcript or "").strip():
        from shared.queries_jobs import get_job
        job = get_job(job_id)
        if job and job.get("source_value"):
            transcript = job["source_value"].strip()

    template_row = get_template(template_id, format_type="blog")
    if not template_row:
        raise ValueError(f"Unknown blog template: '{template_id}'")

    strategy = registry.create("blog_template", template_id)
    template_body = template_row.get("body", "")

    system_prompt, user_prompt = strategy.build_prompt(transcript, opts, template_body)
    raw_response = generate(system_prompt, user_prompt)
    draft = _extract_json(raw_response, opts=opts, transcript=transcript, template_id=template_id)

    title = draft.get("title", "Generated Blog Post")
    sections = draft.get("sections") or []

    # Infographics processing
    include_infographics = opts.get("include_infographics", True)
    rendered_infographics = []
    infographic_files = []

    if include_infographics:
        raw_infogs = draft.get("infographics") or []

        # Guarantee at least 1 infographic: fallback synthesis if none returned by LLM
        if not raw_infogs:
            sec0 = sections[0].get("heading", "Strategic Focus") if sections else "Key Insight"
            sec1 = sections[1].get("heading", "Actionable Plan") if len(sections) > 1 else "Execution Approach"
            sec2 = sections[-1].get("heading", "Future Outlook") if len(sections) > 2 else "Measurable Value"
            clean_title = title[:40] if title else "Architecture Overview"

            if template_id == "how_to":
                raw_infogs = [{
                    "type": "pipeline",
                    "title": f"Implementation Pipeline: {clean_title}",
                    "caption": "Continuous progressive validation stages",
                    "section_target": 0,
                    "layers": [
                        {"name": f"Stage 1: {sec0[:24]}", "desc": "Context ingestion and schema check", "status": "VERIFIED"},
                        {"name": f"Stage 2: {sec1[:24]}", "desc": "Execution logic and state management", "status": "GATE"},
                        {"name": f"Stage 3: {sec2[:24]}", "desc": "Production verification and guardrails", "status": "AUTO-MERGE"},
                    ],
                }]
            elif template_id == "listicle":
                raw_infogs = [{
                    "type": "metrics_callout",
                    "title": f"Core Impact Metrics: {clean_title}",
                    "caption": "Empirical engineering outcomes across architectural pillars",
                    "section_target": 0,
                    "metrics": [
                        {"value": ">2x", "label": "Velocity", "desc": f"Accelerated throughput in {sec0[:20]}"},
                        {"value": "-40%", "label": "Incidents", "desc": f"Reduced failure modes in {sec1[:20]}"},
                        {"value": "99.9%", "label": "Reliability", "desc": f"Measurable uptime and auditability in {sec2[:20]}"},
                    ],
                }]
            else:
                raw_infogs = [{
                    "type": "anti_pattern_vs_solution",
                    "title": f"Architectural Paradigm: {clean_title}",
                    "caption": "Contrasting legacy anti-patterns with modern unified architectures",
                    "section_target": 0,
                    "anti_pattern": {
                        "title": "Legacy / Anti-Pattern",
                        "points": [
                            f"Fragmented silos: {sec0[:28]}",
                            "Context decay & handoff friction",
                            "Brittle point integrations",
                        ],
                    },
                    "solution": {
                        "title": "Unified Solution Loop",
                        "points": [
                            f"Governed layer: {sec1[:28]}",
                            "Single execution context window",
                            f"Continuous impact: {sec2[:28]}",
                        ],
                    },
                }]

        images_url = f"http://127.0.0.1:{PORTS['svc_images']}/infographic"
        for idx, spec in enumerate(raw_infogs, start=1):
            try:
                with httpx.Client(timeout=15.0) as client:
                    resp = client.post(
                        images_url,
                        json={
                            "job_id": job_id,
                            "index": idx,
                            "type": spec.get("type", "takeaway"),
                            "title": spec.get("title", f"Infographic {idx}"),
                            "caption": spec.get("caption", ""),
                            "items": spec.get("items", []),
                            "layers": spec.get("layers"),
                            "anti_pattern": spec.get("anti_pattern"),
                            "solution": spec.get("solution"),
                            "nodes": spec.get("nodes"),
                            "metrics": spec.get("metrics"),
                            "template": template_id,
                            "method": opts.get("image_method", "code_rendered"),
                        },
                    )
                    if resp.status_code == 200:
                        path_str = resp.json().get("infographic_path")
                        p = Path(path_str)
                        if p.exists():
                            b64_str = base64.b64encode(p.read_bytes()).decode("ascii")
                            data_uri = f"data:image/png;base64,{b64_str}"
                            rendered_infographics.append({
                                "filename": p.name,
                                "full_path": str(p.resolve()),
                                "data_uri": data_uri,
                                "ref_id": f"infographic_{idx}",
                                "title": spec.get("title", f"Infographic {idx}"),
                                "caption": spec.get("caption", ""),
                                "section_target": spec.get("section_target", idx - 1),
                            })
                            infographic_files.append(str(p.resolve()))
            except Exception as e:
                logger.warning(f"Infographic rendering request failed (service isolation active): {e}")

    draft["rendered_infographics"] = rendered_infographics
    brand = get_brand_settings()
    rendered = strategy.render(draft, brand=brand)

    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    md_path = job_dir / "blog.md"
    html_path = job_dir / "blog.html"

    md_path.write_text(rendered["markdown"], encoding="utf-8")
    html_path.write_text(rendered["html"], encoding="utf-8")
    (job_dir / "blog.draft.json").write_text(json.dumps(draft, indent=2, ensure_ascii=False), encoding="utf-8")

    files = [str(md_path.resolve()), str(html_path.resolve())] + infographic_files
    content_item = create_content(
        job_id=job_id,
        format_type="blog",
        template=template_id,
        title=title,
        files=files,
    )

    return {
        "content_id": content_item["id"],
        "title": title,
        "files": files,
        "infographics": rendered_infographics,
    }


def update_blog_content(job_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Update existing blog content, preserving original backup on first edit."""
    job_dir = DATA_DIR / "jobs" / job_id
    if not job_dir.exists():
        raise ValueError(f"Job directory not found for job_id: '{job_id}'")

    md_path = job_dir / "blog.md"
    html_path = job_dir / "blog.html"
    orig_md_path = job_dir / "blog.orig.md"
    orig_html_path = job_dir / "blog.orig.html"

    # 1. Preserve backup on first edit
    draft_json_path = job_dir / "blog.draft.json"
    orig_json_path = job_dir / "blog.orig.json"

    if not orig_md_path.exists() and md_path.exists():
        shutil.copyfile(md_path, orig_md_path)
    if not orig_html_path.exists() and html_path.exists():
        shutil.copyfile(html_path, orig_html_path)
    if not orig_json_path.exists() and draft_json_path.exists():
        shutil.copyfile(draft_json_path, orig_json_path)

    # 2. Extract fields from payload (can be direct or nested inside 'draft')
    draft_data = payload.get("draft") if isinstance(payload.get("draft"), dict) else payload

    title = (draft_data.get("title") or "").strip()
    subtitle = (draft_data.get("subtitle") or "").strip()
    tldr = (draft_data.get("tldr") or "").strip()
    reading_time = (draft_data.get("reading_time") or "").strip()
    sections = draft_data.get("sections") or []
    tags = draft_data.get("tags") or ["Architecture", "Engineering", "Systems"]

    # 2.5 Load base draft from existing files to safeguard against any blanked/omitted fields
    base_draft: Optional[Dict[str, Any]] = None
    if orig_json_path.exists():
        try:
            base_draft = json.loads(orig_json_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    elif draft_json_path.exists():
        try:
            base_draft = json.loads(draft_json_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    if not base_draft:
        if orig_md_path.exists():
            base_draft = _parse_markdown_draft(orig_md_path.read_text(encoding="utf-8"))
        elif md_path.exists():
            base_draft = _parse_markdown_draft(md_path.read_text(encoding="utf-8"))

    if base_draft:
        if (not title or title == "Updated Blog Post") and base_draft.get("title"):
            title = base_draft["title"]
        if not subtitle and base_draft.get("subtitle"):
            subtitle = base_draft["subtitle"]
        if not tldr and base_draft.get("tldr"):
            tldr = base_draft["tldr"]
        if not reading_time and base_draft.get("reading_time"):
            reading_time = base_draft["reading_time"]

        base_sections = base_draft.get("sections") or []
        if sections and base_sections:
            merged_sections = []
            for idx, s in enumerate(sections):
                base_s = base_sections[idx] if idx < len(base_sections) else {}
                sec_dict = dict(s)
                # Content fallback
                if not (sec_dict.get("content") or "").strip() and base_s.get("content"):
                    sec_dict["content"] = base_s["content"]
                # Heading fallback
                if not (sec_dict.get("heading") or "").strip() and base_s.get("heading"):
                    sec_dict["heading"] = base_s["heading"]
                # Kicker fallback
                if not sec_dict.get("kicker") and base_s.get("kicker"):
                    sec_dict["kicker"] = base_s["kicker"]
                # List items fallback
                if not sec_dict.get("list_items") and base_s.get("list_items"):
                    sec_dict["list_items"] = base_s["list_items"]
                # Callout fallback
                if not sec_dict.get("callout") and base_s.get("callout"):
                    sec_dict["callout"] = base_s["callout"]
                # Code snippet fallback
                if not sec_dict.get("code_snippet") and base_s.get("code_snippet"):
                    sec_dict["code_snippet"] = base_s["code_snippet"]
                # Comparison table fallback
                if not sec_dict.get("comparison_table") and base_s.get("comparison_table"):
                    sec_dict["comparison_table"] = base_s["comparison_table"]

                merged_sections.append(sec_dict)
            sections = merged_sections
        elif not sections and base_sections:
            sections = base_sections

    if not title:
        title = "Updated Blog Post"
    if not reading_time:
        reading_time = "8 min read"

    # 3. Preserve infographics: check draft or inspect job_dir
    rendered_infographics = draft_data.get("rendered_infographics") or []
    if not rendered_infographics:
        for idx in range(10):
            p = job_dir / f"infographic_{idx}.png"
            if p.exists():
                b64_str = base64.b64encode(p.read_bytes()).decode("ascii")
                data_uri = f"data:image/png;base64,{b64_str}"
                rendered_infographics.append({
                    "filename": p.name,
                    "full_path": str(p.resolve()),
                    "data_uri": data_uri,
                    "ref_id": f"infographic_{idx}",
                    "title": f"Infographic {idx}",
                    "caption": "",
                    "section_target": max(0, idx - 1),
                })

    # 4. Resolve template strategy
    template_id = payload.get("template_id") or "classic"
    try:
        from shared.db import connect
        conn = connect()
        cur = conn.execute("SELECT template FROM content_items WHERE job_id = ? AND format = 'blog';", (job_id,))
        row = cur.fetchone()
        if row and row["template"]:
            template_id = row["template"]
        conn.close()
    except Exception:
        pass

    try:
        strategy = registry.create("blog_template", template_id)
    except Exception:
        strategy = registry.create("blog_template", "classic")

    brand = get_brand_settings()
    draft = _normalize_editorial_draft({
        "title": title,
        "subtitle": subtitle,
        "tldr": tldr,
        "reading_time": reading_time,
        "sections": sections,
        "tags": tags,
        "rendered_infographics": rendered_infographics,
    })

    rendered = strategy.render(draft, brand=brand)
    md_path.write_text(rendered["markdown"], encoding="utf-8")
    html_path.write_text(rendered["html"], encoding="utf-8")
    (job_dir / "blog.draft.json").write_text(json.dumps(draft, indent=2, ensure_ascii=False), encoding="utf-8")

    from shared.queries_content import update_content_title
    update_content_title(job_id=job_id, format_type="blog", title=title)

    return {
        "status": "updated",
        "job_id": job_id,
        "title": title,
        "has_backup": orig_md_path.exists(),
        "files": [str(md_path.resolve()), str(html_path.resolve())],
    }


def revert_blog_content(job_id: str) -> Dict[str, Any]:
    """Revert blog content to original version before edits."""
    job_dir = DATA_DIR / "jobs" / job_id
    if not job_dir.exists():
        raise ValueError(f"Job directory not found for job_id: '{job_id}'")

    md_path = job_dir / "blog.md"
    html_path = job_dir / "blog.html"
    orig_md_path = job_dir / "blog.orig.md"
    orig_html_path = job_dir / "blog.orig.html"
    draft_json_path = job_dir / "blog.draft.json"
    orig_json_path = job_dir / "blog.orig.json"

    if not orig_md_path.exists():
        raise ValueError("No original backup exists to revert for this blog.")

    shutil.copyfile(orig_md_path, md_path)
    if orig_html_path.exists():
        shutil.copyfile(orig_html_path, html_path)
    if orig_json_path.exists():
        shutil.copyfile(orig_json_path, draft_json_path)

    # Clean up backups once restored
    orig_md_path.unlink(missing_ok=True)
    if orig_html_path.exists():
        orig_html_path.unlink(missing_ok=True)
    if orig_json_path.exists():
        orig_json_path.unlink(missing_ok=True)

    # Extract restored title
    content = md_path.read_text(encoding="utf-8")
    m = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
    title = m.group(1).strip() if m else "Blog Post"

    from shared.queries_content import update_content_title
    update_content_title(job_id=job_id, format_type="blog", title=title)

    return {
        "status": "reverted",
        "job_id": job_id,
        "title": title,
        "has_backup": False,
    }


def trim_text_ai(text: str, target_reduction_pct: int = 20, context: str = "general") -> Dict[str, Any]:
    """Fast AI copy condensation for visual container fit."""
    if not text or not str(text).strip():
        return {"trimmed_text": "", "original_length": 0, "trimmed_length": 0, "reduction_pct": 0.0}

    clean_text = str(text).strip()
    orig_len = len(clean_text)
    pct = max(10, min(50, target_reduction_pct))

    system = (
        f"You are an expert technical editor. Condense the input text by approximately {pct}% "
        "to fit into a strict visual container without overflowing. "
        "Preserve key technical concepts, active voice, and precision. "
        "Return ONLY the tightened text with NO quotation marks, NO introductions, and NO conversational filler."
    )
    user = f"Condense this text:\n\n{clean_text}"
    trimmed = generate(system, user).strip()
    if trimmed.startswith('"') and trimmed.endswith('"') and len(trimmed) > 1:
        trimmed = trimmed[1:-1].strip()

    return {
        "trimmed_text": trimmed,
        "original_length": orig_len,
        "trimmed_length": len(trimmed),
        "reduction_pct": round((1 - len(trimmed) / max(orig_len, 1)) * 100, 1),
    }
