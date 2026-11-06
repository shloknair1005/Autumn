"""High-resolution code-rendered and hybrid infographic generator for Autumn blogs."""

import json
import logging
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional
from PIL import Image, ImageDraw, ImageFont

from shared.config import DATA_DIR
from shared.db import connect
from services.svc_images.render import (
    THEMES,
    get_brand_settings,
    get_font,
    wrap_text_px,
)

logger = logging.getLogger("svc_images.infographics")

WIDTH = 1200
HEIGHT = 675


def _draw_header_and_footer(
    draw: ImageDraw.ImageDraw,
    title: str,
    caption: str,
    infog_type: str,
    theme: Dict[str, Any],
    brand: Dict[str, str],
) -> int:
    """Draw common header (category, type badge, title, caption) and footer. Returns content start Y."""
    f_badge = get_font(20, bold=True)
    f_title = get_font(36, bold=True)
    f_caption = get_font(22, bold=False)
    f_footer = get_font(18, bold=False)

    # 1. Top Header Row
    brand_title = (brand.get("name") or "AUTUMN EDITORIAL").upper()
    draw.text((60, 42), brand_title, fill=theme["muted"], font=f_badge)

    # Top right type badge pill
    type_label = f"INFOGRAPHIC  •  {infog_type.upper()}"
    draw.rounded_rectangle([(WIDTH - 300, 32), (WIDTH - 60, 72)], radius=20, fill=theme["card_bg"], outline=theme["accent"], width=2)
    draw.text((WIDTH - 280, 42), type_label, fill=theme["accent"], font=f_badge)

    # 2. Title & Caption
    title_lines = wrap_text_px(title, f_title, max_width_px=1080)
    y_pos = 90
    for line in title_lines[:2]:
        draw.text((60, y_pos), line, fill=theme["title"], font=f_title)
        y_pos += 44

    if caption:
        cap_lines = wrap_text_px(caption, f_caption, max_width_px=1080)
        for cline in cap_lines[:1]:
            draw.text((60, y_pos + 6), cline, fill=theme["text"], font=f_caption)
            y_pos += 34

    # Header accent line
    y_pos += 12
    draw.line([(60, y_pos), (360, y_pos)], fill=theme["accent"], width=4)
    content_start_y = y_pos + 24

    # 3. Bottom Footer
    footer_y = HEIGHT - 52
    draw.line([(60, footer_y), (WIDTH - 60, footer_y)], fill=theme["card_border"], width=1)

    brand_parts = []
    if brand.get("name"):
        brand_parts.append(brand["name"])
    if brand.get("handle"):
        brand_parts.append(brand["handle"])
    if brand.get("hashtags"):
        brand_parts.append(brand["hashtags"])

    footer_text = "  •  ".join(brand_parts) if brand_parts else "Autumn Content Platform"
    draw.text((60, footer_y + 14), footer_text, fill=theme["brand"], font=f_footer)
    draw.text((WIDTH - 260, footer_y + 14), "Autumn Visual Intelligence", fill=theme["muted"], font=f_footer)

    return content_start_y


def render_stats_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
) -> None:
    """Render 2 to 4 big numeric metric callouts with labels and descriptions."""
    items = data.get("items") or []
    if not items:
        items = [
            {"value": "10x", "label": "Workflow Acceleration", "description": "Speed up content production"},
            {"value": "85%", "label": "Resource Reduction", "description": "Lower manual repetitive work"},
            {"value": "100%", "label": "Multi-Platform Coverage", "description": "Blogs, carousels, and videos"},
        ]

    count = min(max(len(items), 2), 4)
    items = items[:count]

    card_h = (HEIGHT - 75) - start_y
    card_gap = 20
    total_gaps = (count - 1) * card_gap
    card_w = (WIDTH - 120 - total_gaps) // count

    f_stat = get_font(52, bold=True)
    f_label = get_font(24, bold=True)
    f_desc = get_font(18, bold=False)

    for i, item in enumerate(items):
        cx = 60 + i * (card_w + card_gap)
        card_box = [(cx, start_y), (cx + card_w, start_y + card_h)]
        draw.rounded_rectangle(card_box, radius=18, fill=theme["card_bg"], outline=theme["card_border"], width=2)

        # Top stat accent bar
        draw.rounded_rectangle([(cx + 20, start_y + 18), (cx + 80, start_y + 24)], radius=3, fill=theme["accent"])

        val = str(item.get("value") or item.get("stat") or f"0{i+1}")
        lbl = str(item.get("label") or item.get("title") or "Metric")
        desc = str(item.get("description") or item.get("desc") or "")

        # Value
        draw.text((cx + 24, start_y + 40), val, fill=theme["accent"], font=f_stat)

        # Label
        lbl_y = start_y + 120
        lbl_lines = wrap_text_px(lbl, f_label, max_width_px=card_w - 48)
        for lline in lbl_lines[:2]:
            draw.text((cx + 24, lbl_y), lline, fill=theme["title"], font=f_label)
            lbl_y += 32

        # Description
        if desc:
            lbl_y += 10
            draw.line([(cx + 24, lbl_y), (cx + card_w - 24, lbl_y)], fill=theme["card_border"], width=1)
            lbl_y += 16
            desc_lines = wrap_text_px(desc, f_desc, max_width_px=card_w - 48)
            for dline in desc_lines[:3]:
                draw.text((cx + 24, lbl_y), dline, fill=theme["text"], font=f_desc)
                lbl_y += 24


def render_process_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
) -> None:
    """Render 3 to 5 connected sequential milestone steps."""
    items = data.get("items") or []
    if not items:
        items = [
            {"label": "Phase 1: Ingest", "description": "Extract content from text, video, or topic brief."},
            {"label": "Phase 2: Synthesize", "description": "AI models reframe core ideas into structured formats."},
            {"label": "Phase 3: Render", "description": "Pillow and FFmpeg assemble high-res visual assets."},
            {"label": "Phase 4: Publish", "description": "Automated dispatch across social platforms."},
        ]

    count = min(max(len(items), 3), 5)
    items = items[:count]

    card_h = (HEIGHT - 75) - start_y
    card_gap = 24
    total_gaps = (count - 1) * card_gap
    card_w = (WIDTH - 120 - total_gaps) // count

    f_step_num = get_font(20, bold=True)
    f_step_title = get_font(24, bold=True)
    f_desc = get_font(18, bold=False)

    for i, item in enumerate(items):
        cx = 60 + i * (card_w + card_gap)
        card_box = [(cx, start_y), (cx + card_w, start_y + card_h)]
        draw.rounded_rectangle(card_box, radius=18, fill=theme["card_bg"], outline=theme["card_border"], width=2)

        # Step badge circle
        badge_box = [(cx + 24, start_y + 24), (cx + 74, start_y + 74)]
        draw.ellipse(badge_box, fill=theme["accent"])
        draw.text((cx + 38, start_y + 36), f"{i+1:02d}", fill=(15, 23, 42), font=f_step_num)

        # Arrow indicator between cards (except last)
        if i < count - 1:
            arrow_x = cx + card_w + 4
            arrow_y = start_y + (card_h // 2) - 14
            draw.text((arrow_x, arrow_y), "➔", fill=theme["accent"], font=f_step_num)

        title_text = str(item.get("label") or item.get("title") or f"Step {i+1}")
        desc_text = str(item.get("description") or item.get("value") or "")

        ty = start_y + 96
        for tline in wrap_text_px(title_text, f_step_title, max_width_px=card_w - 48)[:2]:
            draw.text((cx + 24, ty), tline, fill=theme["title"], font=f_step_title)
            ty += 32

        ty += 10
        draw.line([(cx + 24, ty), (cx + card_w - 24, ty)], fill=theme["card_border"], width=1)
        ty += 16

        for dline in wrap_text_px(desc_text, f_desc, max_width_px=card_w - 48)[:5]:
            draw.text((cx + 24, ty), dline, fill=theme["text"], font=f_desc)
            ty += 24


def render_comparison_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
) -> None:
    """Render side-by-side 2-column comparison cards (e.g. Traditional vs AI Modern)."""
    items = data.get("items") or []
    col_a_items = []
    col_b_items = []

    for it in items:
        if it.get("category") == "a" or "traditional" in str(it).lower() or "before" in str(it).lower():
            col_a_items.append(it)
        else:
            col_b_items.append(it)

    if not col_a_items or not col_b_items:
        # Balanced split or default fallback
        half = len(items) // 2
        col_a_items = items[:half] if half else [
            {"label": "Manual Production", "description": "Hours spent writing and formatting per channel."},
            {"label": "Inconsistent Design", "description": "Manual editing leads to mismatched visuals."},
            {"label": "High Bottlenecks", "description": "Single-channel publishing limits reach."},
        ]
        col_b_items = items[half:] if half else [
            {"label": "Automated Multi-Format", "description": "One topic immediately seeds blogs, carousels & video."},
            {"label": "Consistent Brand Tokens", "description": "Programmatic typography and color palettes."},
            {"label": "Scalable Scheduling", "description": "Direct social dispatch to 5 platforms."},
        ]

    card_h = (HEIGHT - 75) - start_y
    card_w = (WIDTH - 120 - 28) // 2

    f_badge = get_font(20, bold=True)
    f_col_title = get_font(26, bold=True)
    f_bullet = get_font(20, bold=False)

    columns = [
        {"x": 60, "title": "TRADITIONAL WORKFLOW", "badge_color": (100, 116, 139), "items": col_a_items},
        {"x": 60 + card_w + 28, "title": "AUTUMN AI WORKFLOW", "badge_color": theme["accent"], "items": col_b_items},
    ]

    for col in columns:
        cx = col["x"]
        card_box = [(cx, start_y), (cx + card_w, start_y + card_h)]
        draw.rounded_rectangle(card_box, radius=18, fill=theme["card_bg"], outline=theme["card_border"], width=2)

        # Header pill
        pill_box = [(cx + 24, start_y + 20), (cx + 340, start_y + 60)]
        draw.rounded_rectangle(pill_box, radius=14, fill=theme["bg"], outline=col["badge_color"], width=2)
        draw.text((cx + 40, start_y + 28), col["title"], fill=col["badge_color"], font=f_badge)

        draw.line([(cx + 24, start_y + 75), (cx + card_w - 24, start_y + 75)], fill=theme["card_border"], width=1)

        iy = start_y + 95
        for itm in col["items"][:4]:
            # Dot bullet
            draw.ellipse([(cx + 28, iy + 6), (cx + 38, iy + 16)], fill=col["badge_color"])
            lbl = str(itm.get("label") or itm.get("title") or "")
            desc = str(itm.get("description") or itm.get("value") or "")
            full_text = f"{lbl}: {desc}" if desc and lbl else (lbl or desc)

            for line in wrap_text_px(full_text, f_bullet, max_width_px=card_w - 68)[:2]:
                draw.text((cx + 48, iy), line, fill=theme["text"], font=f_bullet)
                iy += 26
            iy += 14


def render_takeaway_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
) -> None:
    """Render a comprehensive key takeaway & strategic conclusions card."""
    items = data.get("items") or []
    if not items:
        items = [
            {"label": "Strategic Alignment", "description": "Technology amplifies human creativity rather than replacing it."},
            {"label": "Unified Architecture", "description": "One clean source transcript powers blog, slide deck, and video."},
            {"label": "Actionable Delivery", "description": "Continuous scheduling connects directly with audience networks."},
        ]

    card_h = (HEIGHT - 75) - start_y
    card_w = WIDTH - 120

    f_badge = get_font(20, bold=True)
    f_quote = get_font(30, bold=True)
    f_item_title = get_font(22, bold=True)
    f_item_desc = get_font(19, bold=False)

    card_box = [(60, start_y), (60 + card_w, start_y + card_h)]
    draw.rounded_rectangle(card_box, radius=20, fill=theme["card_bg"], outline=theme["accent"], width=2)

    # Left visual accent bar
    draw.rounded_rectangle([(60, start_y), (74, start_y + card_h)], radius=6, fill=theme["accent"])

    # Left Column (Core premise / takeaway quote)
    left_w = 420
    draw.text((95, start_y + 30), "✦ CORE STRATEGIC INSIGHT", fill=theme["accent"], font=f_badge)

    main_quote = data.get("title") or "Key Takeaways and Next Horizons"
    qy = start_y + 75
    for qline in wrap_text_px(main_quote, f_quote, max_width_px=left_w)[:4]:
        draw.text((95, qy), qline, fill=theme["title"], font=f_quote)
        qy += 40

    qy += 16
    draw.line([(95, qy), (95 + left_w, qy)], fill=theme["card_border"], width=1)
    qy += 20

    sub_note = data.get("caption") or "Synthesized key findings for immediate strategic application."
    for sline in wrap_text_px(sub_note, f_item_desc, max_width_px=left_w)[:3]:
        draw.text((95, qy), sline, fill=theme["muted"], font=f_item_desc)
        qy += 26

    # Vertical divider
    div_x = 60 + left_w + 60
    draw.line([(div_x, start_y + 24), (div_x, start_y + card_h - 24)], fill=theme["card_border"], width=2)

    # Right Column (Numbered key points)
    right_x = div_x + 36
    right_w = card_w - (left_w + 96)

    ry = start_y + 32
    draw.text((right_x, ry), "ACTIONABLE PRINCIPLES", fill=theme["muted"], font=f_badge)
    ry += 42

    for i, itm in enumerate(items[:3], start=1):
        # Number badge pill
        draw.rounded_rectangle([(right_x, ry), (right_x + 38, ry + 36)], radius=8, fill=theme["accent"])
        draw.text((right_x + 10, ry + 6), f"{i:02d}", fill=(15, 23, 42), font=f_badge)

        lbl = str(itm.get("label") or itm.get("title") or f"Takeaway {i}")
        desc = str(itm.get("description") or itm.get("value") or "")

        draw.text((right_x + 52, ry + 6), lbl, fill=theme["title"], font=f_item_title)
        ry += 40

        for dline in wrap_text_px(desc, f_item_desc, max_width_px=right_w - 52)[:2]:
            draw.text((right_x + 52, ry), dline, fill=theme["text"], font=f_item_desc)
            ry += 24
        ry += 18


def render_infographic(
    job_id: str,
    index: int = 1,
    infog_type: str = "takeaway",
    title: str = "Key Concept",
    caption: str = "",
    items: Optional[List[Dict[str, Any]]] = None,
    template: str = "classic",
    method: str = "code_rendered",
) -> str:
    """Render a landscape 1200x675 infographic image and save it under data/jobs/<job_id>/infographic_NN.png."""
    infog_type = (infog_type or "takeaway").lower().strip()
    if infog_type not in ["stats", "process", "comparison", "takeaway"]:
        infog_type = "takeaway"

    theme = THEMES.get(template, THEMES["classic"])
    brand = get_brand_settings()

    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    out_file = job_dir / f"infographic_{index:02d}.png"

    # Hybrid AI method: attempt to fetch AI illustration if requested
    if method == "ai":
        try:
            import httpx
            prompt = f"Editorial modern diagram illustration for {title}, {caption}, clean vector infographic banner style"
            encoded_prompt = urllib.parse.quote(prompt)
            url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1200&height=675&nologo=true"
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(url)
                if resp.status_code == 200 and len(resp.content) > 2000:
                    with open(out_file, "wb") as f:
                        f.write(resp.content)
                    with Image.open(str(out_file)) as test_img:
                        test_img.verify()
                    return str(out_file.resolve())
        except Exception as e:
            logger.warning(f"AI infographic generation fallback to code rendering: {e}")

    # Pure Pillow Code-Rendering
    img = Image.new("RGB", (WIDTH, HEIGHT), color=theme["bg"])
    draw = ImageDraw.Draw(img)

    start_y = _draw_header_and_footer(draw, title, caption, infog_type, theme, brand)
    data = {"title": title, "caption": caption, "items": items or []}

    if infog_type == "stats":
        render_stats_infographic(draw, data, theme, start_y)
    elif infog_type == "process":
        render_process_infographic(draw, data, theme, start_y)
    elif infog_type == "comparison":
        render_comparison_infographic(draw, data, theme, start_y)
    else:
        render_takeaway_infographic(draw, data, theme, start_y)

    img.save(str(out_file), "PNG")
    return str(out_file.resolve())
