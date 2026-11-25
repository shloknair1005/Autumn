"""Carousel generation pipeline supporting multi-channel tailored decks and HTML presentation."""

import html
import json
import logging
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional
from shared.config import DATA_DIR
from shared import registry
from shared.llm import generate
from shared.focus_hashtags import apply_focus_to_prompt, build_focus_prompt_block, parse_focus_hashtags
from shared.reflection import reflect_and_refine
from shared.queries_content import (
    create_content,
    format_effective_template_body,
    get_template,
    resolve_strategy_key,
)
from services.svc_carousel.html_generator import generate_carousel_html

logger = logging.getLogger("svc_carousel.pipeline")

# Ensure all carousel templates are registered
import services.svc_carousel.templates.classic  # noqa: F401
import services.svc_carousel.templates.listicle  # noqa: F401
import services.svc_carousel.templates.story  # noqa: F401
import services.svc_carousel.templates.visual_infographic  # noqa: F401
import services.svc_carousel.templates.one_pager  # noqa: F401
import services.svc_carousel.templates.bold_editorial  # noqa: F401


def _extract_json(text: str) -> Dict[str, Any]:
    """Extract JSON object from LLM response string with resilient syntax cleaning."""
    text_clean = text.strip()
    match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text_clean, re.DOTALL)
    if match:
        text_clean = match.group(1).strip()
    else:
        s = text_clean.find("{")
        e = text_clean.rfind("}")
        if s != -1 and e != -1 and e > s:
            text_clean = text_clean[s:e + 1].strip()

    # 1. Direct parse attempt
    try:
        return json.loads(text_clean)
    except Exception:
        pass

    # 2. Clean trailing commas before closing braces/brackets (e.g. [1, 2,] or {"a": 1,})
    cleaned = re.sub(r",\s*([\}\]])", r"\1", text_clean)
    try:
        return json.loads(cleaned)
    except Exception:
        pass

    # 3. Clean unescaped newlines in strings if any
    try:
        cleaned_no_newlines = re.sub(r'(?<!\\)\n', r'\\n', cleaned)
        return json.loads(cleaned_no_newlines)
    except Exception:
        pass

    # Final attempt with original text to raise standard error if still invalid
    return json.loads(text_clean)


def get_brand_settings() -> Dict[str, str]:
    """Fetch brand name and handle from database settings."""
    try:
        from shared.db import connect
        conn = connect()
        cur = conn.execute("SELECT key, value FROM settings WHERE key IN ('brand_name', 'brand_handle');")
        rows = {r["key"]: (r["value"] or "").strip() for r in cur.fetchall()}
        conn.close()
        return {
            "name": rows.get("brand_name", "Autumn"),
            "handle": rows.get("brand_handle", "@AutumnRepurpose"),
        }
    except Exception:
        return {"name": "Autumn", "handle": "@AutumnRepurpose"}


def run_carousel_pipeline(
    job_id: str,
    transcript: str,
    template_id: str = "classic",
    opts: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """Execute multi-channel carousel generation pipeline, validate slides, and write JSON & HTML."""
    opts = opts or {}
    if not (transcript or "").strip():
        from shared.queries_jobs import get_job
        job = get_job(job_id)
        if job and job.get("source_value"):
            transcript = job["source_value"].strip()

    template_row = get_template(template_id, format_type="carousel")
    if not template_row:
        raise ValueError(f"Unknown carousel template: '{template_id}'")

    strategy_key = resolve_strategy_key(registry.list_registered("carousel_template"), template_row, "classic")
    strategy = registry.create("carousel_template", strategy_key)
    template_body = format_effective_template_body(template_row)

    # Resolve target channels
    allowed_channels = ["instagram", "linkedin", "x", "facebook"]
    has_explicit_channels = bool(opts.get("target_channels") or opts.get("channels"))
    if has_explicit_channels:
        raw_channels = opts.get("target_channels") or opts.get("channels")
        if isinstance(raw_channels, str):
            raw_channels = [c.strip() for c in raw_channels.split(",") if c.strip()]
        target_channels = [c.lower() for c in raw_channels if c.lower() in allowed_channels]
        if not target_channels:
            target_channels = ["instagram", "linkedin"]
    elif opts.get("channel"):
        target_channels = [opts["channel"].lower()]
    else:
        target_channels = ["instagram"]

    brand = get_brand_settings()
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    all_files: List[str] = []
    primary_title = "Social Carousel Deck"
    total_slide_count = 0
    root_json = job_dir / "carousel.json"
    reflection_summary = ""

    # Generate tailored deck per channel
    focus_block = build_focus_prompt_block(
        opts.get("focus_plan"),
        "carousel",
        parse_focus_hashtags(opts.get("focus_hashtags")),
    )
    for idx, channel in enumerate(target_channels):
        channel_opts = {**opts, "channel": channel}
        system_prompt, user_prompt = strategy.build_prompt(transcript, channel_opts, template_body)
        user_prompt = apply_focus_to_prompt(user_prompt, channel_opts, "carousel")
        if opts.get("is_regeneration"):
            existing_deck: Optional[Dict[str, Any]] = (opts.get("existing_decks") or {}).get(channel)
            if not existing_deck:
                ch_json_file = job_dir / f"carousel_{channel}" / "carousel.json"
                if ch_json_file.exists():
                    try:
                        existing_deck = json.loads(ch_json_file.read_text(encoding="utf-8"))
                    except Exception:
                        existing_deck = None
                elif (job_dir / "carousel.json").exists():
                    try:
                        existing_deck = json.loads((job_dir / "carousel.json").read_text(encoding="utf-8"))
                    except Exception:
                        existing_deck = None

            feedback = (opts.get("regeneration_feedback") or "").strip()
            if existing_deck:
                raw_response, ch_summary = reflect_and_refine(
                    format_type="carousel",
                    existing_data=existing_deck,
                    system_schema_prompt=system_prompt,
                    feedback=feedback,
                    topic=opts.get("topic", ""),
                    transcript=transcript,
                    focus_block=focus_block,
                )
                if ch_summary and not reflection_summary:
                    reflection_summary = ch_summary
            else:
                if feedback:
                    user_prompt = f"{user_prompt}\n\nUSER REVISION COMMENT:\n{feedback}"
                raw_response = generate(system_prompt, user_prompt)
                if not reflection_summary:
                    reflection_summary = f"Generated carousel applying feedback: {feedback[:140]}" if feedback else "Generated fresh carousel deck."
        else:
            raw_response = generate(system_prompt, user_prompt)

        try:
            deck = _extract_json(raw_response)
        except Exception as e:
            raise ValueError(f"Model output is not valid JSON for channel '{channel}': {e}")

        deck["channel"] = channel
        if template_row.get("theme_config"):
            deck["theme_config"] = template_row["theme_config"]
        errors = strategy.validate(deck)
        if errors:
            raise ValueError(f"Deck validation failed for channel '{channel}': {'; '.join(errors)}")

        title = deck.get("title", f"Social Carousel Deck ({channel.title()})")
        if idx == 0:
            primary_title = title
        slides = deck.get("slides", [])
        total_slide_count += len(slides)

        # Per-channel folder
        channel_dir = job_dir / f"carousel_{channel}"
        channel_dir.mkdir(parents=True, exist_ok=True)

        json_path = channel_dir / "carousel.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(deck, f, indent=2)
        all_files.append(str(json_path.resolve()))

        html_content = generate_carousel_html(deck_data=deck, channel=channel, brand=brand)
        html_path = channel_dir / "carousel.html"
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        all_files.append(str(html_path.resolve()))

        # If primary channel, also maintain root files for backwards compatibility
        if idx == 0:
            root_json = job_dir / "carousel.json"
            with open(root_json, "w", encoding="utf-8") as f:
                json.dump(deck, f, indent=2)

            root_html = job_dir / "carousel.html"
            with open(root_html, "w", encoding="utf-8") as f:
                f.write(html_content)

    if has_explicit_channels:
        files_to_record = all_files
    else:
        # Maintain legacy single-item list when target_channels was not specified
        files_to_record = [str(root_json.resolve())]

    content_item = create_content(
        job_id=job_id,
        format_type="carousel",
        template=template_id,
        title=primary_title,
        files=files_to_record,
    )

    return {
        "content_id": content_item["id"],
        "title": primary_title,
        "files": files_to_record,
        "channels": target_channels,
        "slide_count": total_slide_count,
        "reflection_summary": reflection_summary,
    }


def _val(x: Any) -> str:
    """Safely unwrap scalar strings even if supplied as a single-element list."""
    if isinstance(x, list):
        return str(x[0]) if x else ""
    return str(x or "")


def extract_slide_fields_from_html(html_str: str) -> Dict[int, Dict[str, Any]]:
    """Extract annotated data-field values grouped by slide index from raw HTML."""
    if not html_str:
        return {}

    slide_map: Dict[int, Dict[str, Any]] = {}
    # Split by slide containers: id="slide-N" or data-slide-idx="M"
    slide_chunks = re.split(r'(?=<div[^>]+(?:id=["\']slide-\d+["\']|data-slide-idx=["\']\d+["\']))', html_str)

    for chunk in slide_chunks:
        idx_match = re.search(r'data-slide-idx=["\'](\d+)["\']', chunk)
        if not idx_match:
            id_match = re.search(r'id=["\']slide-(\d+)["\']', chunk)
            if not id_match:
                continue
            slide_idx = int(id_match.group(1)) - 1
        else:
            slide_idx = int(idx_match.group(1))

        fields: Dict[str, Any] = {}
        # Find all elements with data-field
        for tag_match in re.finditer(r'<([a-zA-Z0-9]+)[^>]*data-field=["\']([^"\']+)["\']([^>]*)>(.*?)</\1>', chunk, re.DOTALL):
            field_name = tag_match.group(2)
            attrs = tag_match.group(3)
            raw_text = tag_match.group(4)
            clean_text = re.sub(r'<[^>]+>', '', raw_text).strip()
            clean_text = html.unescape(clean_text)

            sub_idx_match = re.search(r'data-sub-idx=["\'](\d+)["\']', attrs)
            if sub_idx_match:
                sub_idx = int(sub_idx_match.group(1))
                if field_name not in fields or not isinstance(fields[field_name], list):
                    fields[field_name] = []
                while len(fields[field_name]) <= sub_idx:
                    fields[field_name].append("")
                fields[field_name][sub_idx] = clean_text
            else:
                fields[field_name] = clean_text

        # Extract element positions if any element has data-pos-x and data-pos-y
        element_positions = {}
        for tag_match in re.finditer(r'<([a-zA-Z0-9]+)[^>]*data-pos-x=["\']([^"\']+)["\'][^>]*data-pos-y=["\']([^"\']+)["\']([^>]*)>', chunk):
            try:
                pos_x = float(tag_match.group(2))
                pos_y = float(tag_match.group(3))
            except (ValueError, TypeError):
                continue
            full_tag = tag_match.group(0)
            f_match = re.search(r'data-field=["\']([^"\']+)["\']', full_tag)
            s_match = re.search(r'data-sub-idx=["\'](\d+)["\']', full_tag)
            id_match = re.search(r'id=["\']([^"\']+)["\']', full_tag)
            if f_match and s_match:
                field_id = f"{f_match.group(1)}_{s_match.group(1)}"
            elif f_match:
                field_id = f_match.group(1)
            elif id_match:
                field_id = id_match.group(1)
            else:
                field_id = f"elem_{len(element_positions)}"
            element_positions[field_id] = {"x": pos_x, "y": pos_y}
        if element_positions:
            fields["element_positions"] = element_positions

        if fields:
            slide_map[slide_idx] = fields

    return slide_map


def update_carousel_content(job_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Update existing carousel content, preserving original backup on first edit."""
    job_dir = DATA_DIR / "jobs" / job_id
    if not job_dir.exists():
        raise ValueError(f"Job directory not found for job_id: '{job_id}'")

    root_json = job_dir / "carousel.json"
    root_html = job_dir / "carousel.html"
    orig_json = job_dir / "carousel.orig.json"
    orig_html = job_dir / "carousel.orig.html"

    # 1. Preserve backup on first edit
    if not orig_json.exists() and root_json.exists():
        shutil.copyfile(root_json, orig_json)
    if not orig_html.exists() and root_html.exists():
        shutil.copyfile(root_html, orig_html)

    # 2. Extract payload fields
    channel = (payload.get("channel") or "instagram").lower()
    sync_all = bool(payload.get("sync_all", False))
    deck = payload.get("deck") or payload
    title = (deck.get("title") or "Social Carousel Deck").strip()

    raw_html = payload.get("html")
    html_slide_fields: Dict[int, Dict[str, Any]] = {}
    if raw_html:
        html_slide_fields = extract_slide_fields_from_html(raw_html)
        raw_html = re.sub(r'\s*contenteditable="true"', '', raw_html)
        raw_html = re.sub(r'\s*contenteditable="false"', '', raw_html)
        raw_html = re.sub(r'<style\s+id="autumn-editable-style"[^>]*>.*?</style>', '', raw_html, flags=re.DOTALL)

    # 2.5 Load base deck to safeguard against any blanked/omitted slide content
    base_deck: Dict[str, Any] = {}
    source_json = orig_json if orig_json.exists() else (root_json if root_json.exists() else None)
    if source_json:
        try:
            with open(source_json, "r", encoding="utf-8") as f:
                base_deck = json.load(f)
        except Exception:
            pass

    if (not title or title == "Social Carousel Deck") and base_deck.get("title"):
        title = base_deck["title"]
        deck["title"] = title

    base_slides = base_deck.get("slides") or []
    incoming_slides = deck.get("slides") or []
    if incoming_slides and base_slides:
        merged_slides = []
        for idx, s in enumerate(incoming_slides):
            base_s = base_slides[idx] if idx < len(base_slides) else {}
            s_dict = dict(base_s)
            s_dict.update(dict(s))

            cf: Dict[str, Any] = dict(s.get("custom_fields") or {})
            if idx in html_slide_fields:
                for k, v in html_slide_fields[idx].items():
                    if k not in cf or not cf[k]:
                        cf[k] = v

            # 1. Headline / Title
            incoming_title = (cf.get("headline") or cf.get("title") or s.get("headline") or s.get("title") or "").strip()
            if incoming_title:
                s_dict["title"] = incoming_title
                s_dict["headline"] = incoming_title
            elif base_s.get("headline") or base_s.get("title"):
                s_dict["title"] = base_s.get("title") or base_s.get("headline")
                s_dict["headline"] = s_dict["title"]

            # 2. Kicker / Subtitle
            if cf.get("kicker"):
                s_dict["kicker"] = cf["kicker"]
            elif s.get("kicker"):
                s_dict["kicker"] = s["kicker"]
            if cf.get("subtitle"):
                s_dict["subtitle"] = cf["subtitle"]
            elif s.get("subtitle"):
                s_dict["subtitle"] = s["subtitle"]

            # 3. Bullets
            if cf.get("bullet") and isinstance(cf["bullet"], list):
                valid_bullets = [b for b in cf["bullet"] if b]
                if valid_bullets:
                    s_dict["bullets"] = valid_bullets
            elif s.get("bullets"):
                s_dict["bullets"] = s["bullets"]

            # 4. Old Way / New Way (Comparison archetype)
            if "old_way" in base_s and isinstance(base_s["old_way"], dict):
                ow = dict(base_s["old_way"])
                if cf.get("old_way_label"): ow["label"] = cf["old_way_label"]
                if cf.get("old_way_badge"): ow["badge"] = cf["old_way_badge"]
                if cf.get("old_way_point") and isinstance(cf["old_way_point"], list):
                    ow["points"] = [p for p in cf["old_way_point"] if p]
                s_dict["old_way"] = ow

            if "new_way" in base_s and isinstance(base_s["new_way"], dict):
                nw = dict(base_s["new_way"])
                if cf.get("new_way_label"): nw["label"] = cf["new_way_label"]
                if cf.get("new_way_badge"): nw["badge"] = cf["new_way_badge"]
                if cf.get("new_way_point") and isinstance(cf["new_way_point"], list):
                    nw["points"] = [p for p in cf["new_way_point"] if p]
                s_dict["new_way"] = nw

            # 5. Pipeline Steps
            if "steps" in base_s and isinstance(base_s["steps"], list):
                stps = [dict(st) for st in base_s["steps"]]
                if cf.get("step_title") and isinstance(cf["step_title"], list):
                    for st_i, st_t in enumerate(cf["step_title"]):
                        if st_i < len(stps) and st_t: stps[st_i]["title"] = st_t
                if cf.get("step_badge") and isinstance(cf["step_badge"], list):
                    for st_i, st_b in enumerate(cf["step_badge"]):
                        if st_i < len(stps) and st_b: stps[st_i]["badge"] = st_b
                if cf.get("step_desc") and isinstance(cf["step_desc"], list):
                    for st_i, st_d in enumerate(cf["step_desc"]):
                        if st_i < len(stps) and st_d: stps[st_i]["desc"] = st_d
                s_dict["steps"] = stps

            if "warning_box" in base_s and isinstance(base_s["warning_box"], dict):
                wb = dict(base_s["warning_box"])
                if cf.get("warning_title"): wb["title"] = cf["warning_title"]
                if cf.get("warning_desc"): wb["desc"] = cf["warning_desc"]
                s_dict["warning_box"] = wb

            # 6. Multiplier Streams
            if "streams" in base_s and isinstance(base_s["streams"], list):
                strs = [dict(st) for st in base_s["streams"]]
                if cf.get("stream_title") and isinstance(cf["stream_title"], list):
                    for st_i, st_t in enumerate(cf["stream_title"]):
                        if st_i < len(strs) and st_t: strs[st_i]["title"] = st_t
                if cf.get("stream_badge") and isinstance(cf["stream_badge"], list):
                    for st_i, st_b in enumerate(cf["stream_badge"]):
                        if st_i < len(strs) and st_b: strs[st_i]["badge"] = st_b
                if cf.get("stream_desc") and isinstance(cf["stream_desc"], list):
                    for st_i, st_d in enumerate(cf["stream_desc"]):
                        if st_i < len(strs) and st_d: strs[st_i]["desc"] = st_d
                s_dict["streams"] = strs

            # 7. Metrics & CTA Box
            if "metrics" in base_s and isinstance(base_s["metrics"], list):
                mets = [dict(m) for m in base_s["metrics"]]
                if cf.get("metric_val") and isinstance(cf["metric_val"], list):
                    for m_i, m_v in enumerate(cf["metric_val"]):
                        if m_i < len(mets) and m_v: mets[m_i]["val"] = m_v
                if cf.get("metric_label") and isinstance(cf["metric_label"], list):
                    for m_i, m_l in enumerate(cf["metric_label"]):
                        if m_i < len(mets) and m_l: mets[m_i]["label"] = m_l
                if cf.get("metric_sub") and isinstance(cf["metric_sub"], list):
                    for m_i, m_s in enumerate(cf["metric_sub"]):
                        if m_i < len(mets) and m_s: mets[m_i]["sub"] = m_s
                s_dict["metrics"] = mets

            if "cta_box" in base_s and isinstance(base_s["cta_box"], dict):
                cb = dict(base_s["cta_box"])
                if cf.get("cta_title"): cb["title"] = cf["cta_title"]
                if cf.get("cta_sub"): cb["sub"] = cf["cta_sub"]
                s_dict["cta_box"] = cb

            # 8. Bold Editorial Archetypes
            if cf.get("headline_pre"): s_dict["headline_pre"] = _val(cf["headline_pre"])
            if cf.get("headline_accent"): s_dict["headline_accent"] = _val(cf["headline_accent"])
            if cf.get("boxed_keyword"): s_dict["boxed_keyword"] = _val(cf["boxed_keyword"])

            if "anchor_stat" in base_s:
                astat = dict(base_s["anchor_stat"]) if isinstance(base_s["anchor_stat"], dict) else {}
                if cf.get("anchor_stat_label"): astat["label"] = _val(cf["anchor_stat_label"])
                if cf.get("anchor_stat_value"): astat["value"] = _val(cf["anchor_stat_value"])
                s_dict["anchor_stat"] = astat

            if "milestones" in base_s and isinstance(base_s["milestones"], list):
                ms = [dict(m) for m in base_s["milestones"]]
                if cf.get("milestone_title") and isinstance(cf["milestone_title"], list):
                    for m_i, m_t in enumerate(cf["milestone_title"]):
                        if m_i < len(ms) and m_t: ms[m_i]["title"] = _val(m_t)
                elif cf.get("milestone_title"):
                    if len(ms) > 0: ms[0]["title"] = _val(cf["milestone_title"])
                if cf.get("milestone_desc") and isinstance(cf["milestone_desc"], list):
                    for m_i, m_d in enumerate(cf["milestone_desc"]):
                        if m_i < len(ms) and m_d: ms[m_i]["desc"] = _val(m_d)
                elif cf.get("milestone_desc"):
                    if len(ms) > 0: ms[0]["desc"] = _val(cf["milestone_desc"])
                s_dict["milestones"] = ms

            if "final_milestone" in base_s:
                fm = dict(base_s["final_milestone"]) if isinstance(base_s["final_milestone"], dict) else {}
                if cf.get("final_milestone_title"): fm["title"] = _val(cf["final_milestone_title"])
                if cf.get("final_milestone_desc"): fm["desc"] = _val(cf["final_milestone_desc"])
                s_dict["final_milestone"] = fm

            if "rows" in base_s and isinstance(base_s["rows"], list):
                rw = [dict(r) if isinstance(r, dict) else {"left": str(r), "right": ""} for r in base_s["rows"]]
                if cf.get("row_left") and isinstance(cf["row_left"], list):
                    for r_i, r_l in enumerate(cf["row_left"]):
                        if r_i < len(rw) and r_l: rw[r_i]["left"] = _val(r_l)
                if cf.get("row_right") and isinstance(cf["row_right"], list):
                    for r_i, r_r in enumerate(cf["row_right"]):
                        if r_i < len(rw) and r_r: rw[r_i]["right"] = _val(r_r)
                s_dict["rows"] = rw
            if cf.get("left_col_title"): s_dict["left_col_title"] = _val(cf["left_col_title"])
            if cf.get("right_col_title"): s_dict["right_col_title"] = _val(cf["right_col_title"])
            if cf.get("bottom_punchline"): s_dict["bottom_punchline"] = _val(cf["bottom_punchline"])

            if "pillars" in base_s and isinstance(base_s["pillars"], list):
                pil = [dict(p) if isinstance(p, dict) else {"title": str(p), "desc": ""} for p in base_s["pillars"]]
                if cf.get("pillar_title") and isinstance(cf["pillar_title"], list):
                    for p_i, p_t in enumerate(cf["pillar_title"]):
                        if p_i < len(pil) and p_t: pil[p_i]["title"] = _val(p_t)
                if cf.get("pillar_desc") and isinstance(cf["pillar_desc"], list):
                    for p_i, p_d in enumerate(cf["pillar_desc"]):
                        if p_i < len(pil) and p_d: pil[p_i]["desc"] = _val(p_d)
                s_dict["pillars"] = pil

            if cf.get("summary_point") and isinstance(cf["summary_point"], list):
                s_dict["summary_points"] = [_val(p) for p in cf["summary_point"] if p]
            if cf.get("call_to_action"): s_dict["call_to_action"] = _val(cf["call_to_action"])

            # 9. One-Pager Archetypes
            if cf.get("footer_takeaway"): s_dict["footer_takeaway"] = _val(cf["footer_takeaway"])
            if "left_paradigm" in base_s and isinstance(base_s["left_paradigm"], dict):
                lp = dict(base_s["left_paradigm"])
                if cf.get("left_paradigm_name"): lp["name"] = _val(cf["left_paradigm_name"])
                if cf.get("left_paradigm_tag"): lp["tag"] = _val(cf["left_paradigm_tag"])
                if cf.get("left_paradigm_center"): lp["center_label"] = _val(cf["left_paradigm_center"])
                s_dict["left_paradigm"] = lp
            if "right_paradigm" in base_s and isinstance(base_s["right_paradigm"], dict):
                rp = dict(base_s["right_paradigm"])
                if cf.get("right_paradigm_name"): rp["name"] = _val(cf["right_paradigm_name"])
                if cf.get("right_paradigm_tag"): rp["tag"] = _val(cf["right_paradigm_tag"])
                if cf.get("right_paradigm_center"): rp["center_label"] = _val(cf["right_paradigm_center"])
                s_dict["right_paradigm"] = rp

            # Element Positions (Canvas Drag-and-Drop)
            if "element_positions" in s:
                s_dict["element_positions"] = s["element_positions"]
            elif "element_positions" in cf:
                s_dict["element_positions"] = cf["element_positions"]
            elif idx in html_slide_fields and "element_positions" in html_slide_fields[idx]:
                s_dict["element_positions"] = html_slide_fields[idx]["element_positions"]
            elif "element_positions" in base_s:
                s_dict["element_positions"] = base_s["element_positions"]

            merged_slides.append(s_dict)
        deck["slides"] = merged_slides
    elif not incoming_slides and base_slides:
        deck["slides"] = base_slides

    brand = get_brand_settings()

    # 3. Detect present channel directories
    channel_dirs = [d for d in job_dir.iterdir() if d.is_dir() and d.name.startswith("carousel_")]
    target_channels = [d.name.replace("carousel_", "") for d in channel_dirs]
    if not target_channels:
        target_channels = [channel]

    if sync_all:
        for ch in target_channels:
            ch_dir = job_dir / f"carousel_{ch}"
            ch_dir.mkdir(parents=True, exist_ok=True)
            ch_json = ch_dir / "carousel.json"
            ch_html = ch_dir / "carousel.html"

            ch_deck = dict(deck)
            ch_deck["channel"] = ch
            with open(ch_json, "w", encoding="utf-8") as f:
                json.dump(ch_deck, f, indent=2)

            if raw_html and ch == channel:
                with open(ch_html, "w", encoding="utf-8") as f:
                    f.write(raw_html)
            else:
                ch_html_content = generate_carousel_html(deck_data=ch_deck, channel=ch, brand=brand)
                with open(ch_html, "w", encoding="utf-8") as f:
                    f.write(ch_html_content)

        # Update root files
        with open(root_json, "w", encoding="utf-8") as f:
            json.dump(deck, f, indent=2)
        if raw_html:
            with open(root_html, "w", encoding="utf-8") as f:
                f.write(raw_html)
        else:
            root_html_content = generate_carousel_html(deck_data=deck, channel=channel, brand=brand)
            with open(root_html, "w", encoding="utf-8") as f:
                f.write(root_html_content)
    else:
        ch_dir = job_dir / f"carousel_{channel}"
        ch_dir.mkdir(parents=True, exist_ok=True)
        ch_json = ch_dir / "carousel.json"
        ch_html = ch_dir / "carousel.html"

        ch_deck = dict(deck)
        ch_deck["channel"] = channel
        with open(ch_json, "w", encoding="utf-8") as f:
            json.dump(ch_deck, f, indent=2)

        if raw_html:
            with open(ch_html, "w", encoding="utf-8") as f:
                f.write(raw_html)
        else:
            ch_html_content = generate_carousel_html(deck_data=ch_deck, channel=channel, brand=brand)
            with open(ch_html, "w", encoding="utf-8") as f:
                f.write(ch_html_content)

        if channel in ("instagram", target_channels[0]):
            with open(root_json, "w", encoding="utf-8") as f:
                json.dump(ch_deck, f, indent=2)
            if raw_html:
                with open(root_html, "w", encoding="utf-8") as f:
                    f.write(raw_html)
            else:
                with open(root_html, "w", encoding="utf-8") as f:
                    f.write(ch_html_content)

    from shared.queries_content import update_content_title
    update_content_title(job_id=job_id, format_type="carousel", title=title)

    return {
        "status": "updated",
        "job_id": job_id,
        "title": title,
        "channel": channel,
        "sync_all": sync_all,
        "has_backup": orig_json.exists(),
    }


def revert_carousel_content(job_id: str) -> Dict[str, Any]:
    """Revert carousel content to original version before edits."""
    job_dir = DATA_DIR / "jobs" / job_id
    if not job_dir.exists():
        raise ValueError(f"Job directory not found for job_id: '{job_id}'")

    root_json = job_dir / "carousel.json"
    root_html = job_dir / "carousel.html"
    orig_json = job_dir / "carousel.orig.json"
    orig_html = job_dir / "carousel.orig.html"

    if not orig_json.exists():
        raise ValueError("No original backup exists to revert for this carousel.")

    shutil.copyfile(orig_json, root_json)
    if orig_html.exists():
        shutil.copyfile(orig_html, root_html)

    with open(orig_json, "r", encoding="utf-8") as f:
        orig_deck = json.load(f)

    brand = get_brand_settings()

    channel_dirs = [d for d in job_dir.iterdir() if d.is_dir() and d.name.startswith("carousel_")]
    for ch_dir in channel_dirs:
        ch = ch_dir.name.replace("carousel_", "")
        ch_deck = dict(orig_deck)
        ch_deck["channel"] = ch
        with open(ch_dir / "carousel.json", "w", encoding="utf-8") as f:
            json.dump(ch_deck, f, indent=2)
        ch_html_content = generate_carousel_html(deck_data=ch_deck, channel=ch, brand=brand)
        with open(ch_dir / "carousel.html", "w", encoding="utf-8") as f:
            f.write(ch_html_content)

    orig_json.unlink(missing_ok=True)
    if orig_html.exists():
        orig_html.unlink(missing_ok=True)

    title = orig_deck.get("title", "Social Carousel Deck")
    from shared.queries_content import update_content_title
    update_content_title(job_id=job_id, format_type="carousel", title=title)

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



def synthesize_carousel_draft(
    job_id: str,
    transcript: str,
    template_id: str = "classic",
    channel: str = "linkedin",
    opts: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Synthesize a single candidate carousel deck and pre-rendered preview HTML without persisting to content_items."""
    opts = opts or {}
    if not (transcript or "").strip():
        from shared.queries_jobs import get_job
        job = get_job(job_id)
        if job and job.get("source_value"):
            transcript = job["source_value"].strip()

    template_row = get_template(template_id, format_type="carousel")
    if not template_row:
        raise ValueError(f"Unknown carousel template: '{template_id}'")

    strategy_key = resolve_strategy_key(registry.list_registered("carousel_template"), template_row, "classic")
    strategy = registry.create("carousel_template", strategy_key)
    template_body = format_effective_template_body(template_row)

    channel_opts = {**opts, "channel": channel}
    system_prompt, user_prompt = strategy.build_prompt(transcript, channel_opts, template_body)
    user_prompt = apply_focus_to_prompt(user_prompt, channel_opts, "carousel")
    raw_response = generate(system_prompt, user_prompt)

    deck = _extract_json(raw_response)
    deck["channel"] = channel
    deck["template"] = template_id
    if template_row.get("theme_config"):
        deck["theme_config"] = template_row["theme_config"]

    brand = get_brand_settings()
    from services.svc_carousel.html_generator import generate_carousel_html
    preview_html = generate_carousel_html(deck_data=deck, channel=channel, brand=brand)

    return {
        "job_id": job_id,
        "format": "carousel",
        "template_id": template_id,
        "draft_data": deck,
        "preview_html": preview_html,
    }


def synthesize_all_carousel_drafts(
    job_id: str,
    transcript: str,
    template_ids: Optional[List[str]] = None,
    channel: str = "linkedin",
    opts: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Synthesize candidate drafts for all specified carousel templates using code mappers (zero LLM calls)."""
    from services.svc_carousel.preview_mapper import map_summary_to_carousel_draft
    from services.ingestion.summarizer import generate_executive_summary

    opts = opts or {}
    summary = opts.get("executive_summary")
    if not summary:
        from shared.queries_jobs import get_job
        job = get_job(job_id)
        if job and job.get("options", {}).get("executive_summary"):
            summary = job["options"]["executive_summary"]
    if not summary:
        summary = generate_executive_summary(transcript or "", topic=opts.get("topic"))

    brand = get_brand_settings()
    topic = opts.get("topic") or ""

    templates = template_ids or [
        "bold_editorial",
        "one_pager",
        "visual_infographic",
        "classic",
        "listicle",
        "story",
    ]
    results = []
    for tid in templates:
        try:
            draft_res = map_summary_to_carousel_draft(
                summary=summary,
                template_id=tid,
                channel=channel,
                topic=topic,
                brand=brand,
            )
            draft_res["job_id"] = job_id
            results.append(draft_res)
        except Exception as e:
            logger.warning(f"Failed to code-render draft for carousel template '{tid}': {e}")
    return results
