"""Code-rendered slide image generator using Pillow supporting Modern Data 101 editorial archetypes."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont

from shared.config import DATA_DIR
from shared.db import connect

# Channel Canvas Dimensions
CHANNEL_DIMENSIONS: Dict[str, Tuple[int, int]] = {
    "instagram": (1080, 1350),  # 4:5
    "linkedin": (1080, 1350),   # 4:5
    "x": (1200, 675),           # 16:9
    "facebook": (1080, 1080),   # 1:1
}

# Modern Data 101 Editorial Palette
EDITORIAL_THEME = {
    "bg": (250, 248, 245),          # Light Stone #FAF8F5
    "card_bg": (255, 255, 255),     # Clean White #FFFFFF
    "card_border": (231, 228, 221), # Border #E7E4DD
    "accent": (2, 132, 199),        # Accent Blue #0284C7
    "title": (15, 23, 42),          # Deep Slate #0F172A
    "text": (51, 65, 85),           # Slate #334155
    "brand": (148, 163, 184),       # Slate Gray #94A3B8
    "muted": (100, 116, 139),       # Stone Slate #64748B
    "accent_sky": (2, 132, 199),    # Sky Blue #0284C7
    "accent_emerald": (5, 150, 105),# Emerald #059669
    "accent_rose": (225, 29, 72),   # Rose #E11D48
    "accent_purple": (147, 51, 234),# Purple #9333EA
    "accent_amber": (217, 119, 6),  # Amber #D97706
    # Card tints
    "rose_bg": (255, 241, 242),
    "rose_border": (254, 205, 211),
    "rose_text": (159, 18, 57),
    "emerald_bg": (236, 253, 245),
    "emerald_border": (167, 243, 208),
    "emerald_text": (6, 95, 70),
    "teal_bg": (240, 253, 250),
    "teal_border": (153, 246, 228),
    "teal_text": (17, 94, 89),
    "sky_bg": (240, 249, 255),
    "sky_border": (186, 230, 253),
    "sky_text": (7, 89, 133),
    "pink_bg": (253, 242, 248),
    "pink_border": (251, 207, 232),
    "pink_text": (157, 23, 77),
    "dark_cta": (15, 23, 42),
}

# Anthropic Research & Engineering Editorial Palette
ANTHROPIC_THEME = {
    "bg": (251, 249, 245),          # Soft Warm Sand / Light Cream #FBF9F5
    "card_bg": (255, 255, 255),     # Clean White #FFFFFF
    "card_border": (229, 226, 220), # Warm Stone Border #E5E2DC
    "accent": (200, 90, 50),        # Signature Anthropic Terracotta / Burnt Orange #C85A32
    "accent_terracotta": (200, 90, 50), # #C85A32
    "title": (26, 26, 26),          # Deep Charcoal / Obsidian #1A1A1A
    "text": (90, 96, 106),          # Muted Slate #5A606A
    "brand": (140, 149, 160),       # Warm Slate Gray #8C95A0
    "muted": (110, 119, 129),       # Muted Gray #6E7781
    "accent_sage": (46, 125, 50),   # Verification Sage Green #2E7D32
    "sage_bg": (240, 248, 242),     # Soft Sage Tint #F0F8F2
    "sage_border": (180, 215, 185), # Sage Border #B4D7B9
    "sage_text": (46, 125, 50),
    "anti_pattern_bg": (255, 240, 238),     # Soft Coral Tint #FFF0EE
    "anti_pattern_border": (224, 122, 95),  # Coral Red Border #E07A5F
    "anti_pattern_text": (180, 50, 30),
    "solution_bg": (238, 244, 255),         # Soft Blue Tint #EEF4FF
    "solution_border": (74, 144, 226),      # Soft Blue Border #4A90E2
    "solution_text": (20, 80, 160),
    "highlight_badge": (250, 238, 230),     # Terracotta Tint #FAEEE6
}

# Preserve legacy theme dict for template parameter compatibility
THEMES = {
    "classic": EDITORIAL_THEME,
    "listicle": EDITORIAL_THEME,
    "story": EDITORIAL_THEME,
    "anthropic": ANTHROPIC_THEME,
}


def get_font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.ImageFont:
    """Load system TrueType font or fall back gracefully to PIL default."""
    if mono:
        candidates = ["C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/cour.ttf", "consola.ttf", "cour.ttf"]
    elif bold:
        candidates = ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "segoeuib.ttf", "arialbd.ttf"]
    else:
        candidates = ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "segoeui.ttf", "arial.ttf"]

    for path in candidates:
        try:
            return ImageFont.truetype(path, size=size)
        except Exception:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def get_brand_settings() -> Dict[str, str]:
    """Retrieve brand_name and brand_handle from settings table."""
    try:
        conn = connect()
        cur = conn.execute("SELECT key, value FROM settings WHERE key IN ('brand_name', 'brand_handle');")
        rows = {r["key"]: (r["value"] or "").strip() for r in cur.fetchall()}
        conn.close()
        return {
            "name": rows.get("brand_name", "AUTUMN"),
            "handle": rows.get("brand_handle", "@AutumnRepurpose"),
        }
    except Exception:
        return {"name": "AUTUMN", "handle": "@AutumnRepurpose"}


def wrap_text_px(text: str, font: ImageFont.ImageFont, max_width_px: int) -> List[str]:
    """Wrap text so that each line's rendered pixel width fits within max_width_px."""
    words = (text or "").split()
    if not words:
        return []
    lines: List[str] = []
    current_line: List[str] = []

    for word in words:
        test = " ".join(current_line + [word])
        bbox = font.getbbox(test)
        w = bbox[2] - bbox[0]
        if w <= max_width_px or not current_line:
            current_line.append(word)
        else:
            lines.append(" ".join(current_line))
            current_line = [word]

    if current_line:
        lines.append(" ".join(current_line))
    return lines


# ==============================================================================
# Editorial Archetype Drawing Subroutines
# ==============================================================================

def _draw_header_footer(draw: ImageDraw.ImageDraw, W: int, H: int, slide_idx: int, total_slides: int,
                        brand_name: str, brand_handle: str, channel: str, theme: Dict[str, Any], is_landscape: bool):
    """Draw top category bar, counter, and bottom series footer."""
    f_badge = get_font(int(20 if is_landscape else 24), bold=True)
    f_footer = get_font(int(18 if is_landscape else 22), bold=False)

    pad_x = int(W * 0.065)
    top_y = int(H * 0.045)

    # 1. Top Category & Counter
    category = f"{brand_name.upper()} • STRATEGY"
    draw.text((pad_x, top_y), category, fill=theme["accent_sky"], font=f_badge)

    counter_str = f"{slide_idx:02d} / {total_slides:02d}"
    c_bbox = f_badge.getbbox(counter_str)
    c_w = c_bbox[2] - c_bbox[0]
    draw.text((W - pad_x - c_w, top_y), counter_str, fill=theme["muted"], font=f_badge)

    div_y = top_y + int(28 if is_landscape else 36)
    draw.line([(pad_x, div_y), (W - pad_x, div_y)], fill=theme["card_border"], width=1)

    # 2. Bottom Footer
    footer_div_y = H - int(H * 0.08)
    draw.line([(pad_x, footer_div_y), (W - pad_x, footer_div_y)], fill=theme["card_border"], width=1)

    bot_y = footer_div_y + int(12 if is_landscape else 18)
    series_text = f"{brand_name} Architecture Series"
    draw.text((pad_x, bot_y), series_text, fill=theme["muted"], font=f_footer)

    cue_map = {"instagram": "SWIPE →", "linkedin": "NEXT →", "x": "NEXT →", "facebook": "NEXT →"}
    cta_map = {"instagram": "♥ SHARE DECK", "linkedin": "DISCUSS →", "x": "BOOKMARK POST", "facebook": "SHARE WITH TEAM"}
    end_cue = cta_map.get(channel, "SHARE DECK") if slide_idx == total_slides else cue_map.get(channel, "NEXT →")

    cue_bbox = f_badge.getbbox(end_cue)
    cue_w = cue_bbox[2] - cue_bbox[0]
    draw.text((W - pad_x - cue_w, bot_y), end_cue, fill=theme["accent_sky"], font=f_badge)


def _draw_hook_circuit(draw: ImageDraw.ImageDraw, W: int, H: int, slide: Dict[str, Any], theme: Dict[str, Any], is_landscape: bool):
    """Slide 1 Archetype: Bold Cover Hook + 3-Node Connected Circuit."""
    pad_x = int(W * 0.065)
    f_kicker = get_font(int(18 if is_landscape else 22), bold=True)
    f_title = get_font(int(30 if is_landscape else 44), bold=True)
    f_sub = get_font(int(18 if is_landscape else 24), bold=False)
    f_node_b = get_font(int(16 if is_landscape else 22), bold=True)
    f_node_t = get_font(int(15 if is_landscape else 19), bold=True)
    f_node_s = get_font(int(13 if is_landscape else 16), bold=False)

    y_pos = int(H * (0.13 if is_landscape else 0.11))

    # Kicker
    kicker = (slide.get("kicker") or "ENGINEERING BOTTLENECK SOLVED").upper()
    draw.text((pad_x, y_pos), kicker, fill=theme["accent_rose"], font=f_kicker)
    y_pos += int(28 if is_landscape else 38)

    # Headline
    title = slide.get("title") or "Why Our Engineers Stopped Writing Marketing Blogs."
    t_lines = wrap_text_px(title, f_title, max_width_px=W - (2 * pad_x))
    for t_line in t_lines[:(2 if is_landscape else 3)]:
        draw.text((pad_x, y_pos), t_line, fill=theme["title"], font=f_title)
        y_pos += int(38 if is_landscape else 54)

    # Subtitle
    sub = slide.get("subtitle") or slide.get("notes") or "And how we replaced blank-page syndrome with an automated asynchronous engine."
    s_lines = wrap_text_px(sub, f_sub, max_width_px=W - (2 * pad_x))
    y_pos += int(6 if is_landscape else 12)
    for s_line in s_lines[:(2 if is_landscape else 3)]:
        draw.text((pad_x, y_pos), s_line, fill=theme["text"], font=f_sub)
        y_pos += int(24 if is_landscape else 34)

    # Center Visual Graphic (3-Node Circuit Card)
    card_top = max(y_pos + int(12 if is_landscape else 30), int(H * (0.50 if is_landscape else 0.44)))
    card_bottom = card_top + int(120 if is_landscape else 220)
    card_box = [(pad_x, card_top), (W - pad_x, card_bottom)]
    draw.rounded_rectangle(card_box, radius=16, fill=theme["card_bg"], outline=theme["card_border"], width=1)

    # Card Tag
    draw.text((pad_x + 20, card_top + int(12 if is_landscape else 18)), "THE 3-TIER ENGINE", fill=theme["muted"], font=get_font(int(13 if is_landscape else 16), bold=True))

    nodes = slide.get("circuit_nodes") or [
        {"badge": "15m", "title": "Raw Drop", "sub": "Obsidian Vault"},
        {"badge": "✓", "title": "CI/CD Gate", "sub": "Whisper + Audit"},
        {"badge": "3x", "title": "Shipped", "sub": "Blog / Reel / Deck"},
    ]

    avail_w = W - (2 * pad_x) - 40
    step_w = avail_w // 3
    center_y = card_top + int(65 if is_landscape else 125)

    # Draw horizontal connection lines
    line_left = pad_x + 20 + (step_w // 2)
    line_right = pad_x + 20 + 2 * step_w + (step_w // 2)
    draw.line([(line_left, center_y), (line_right, center_y)], fill=theme["card_border"], width=3)

    for idx, node in enumerate(nodes[:3]):
        node_cx = pad_x + 20 + idx * step_w + (step_w // 2)
        badge_val = node.get("badge", f"{idx+1}")
        n_title = node.get("title", f"Tier {idx+1}")
        n_sub = node.get("sub", "")

        color_bg = theme["sky_bg"] if idx == 0 else (theme["emerald_bg"] if idx == 1 else theme["pink_bg"])
        color_bd = theme["sky_border"] if idx == 0 else (theme["emerald_border"] if idx == 1 else theme["pink_border"])
        color_tx = theme["sky_text"] if idx == 0 else (theme["emerald_text"] if idx == 1 else theme["pink_text"])

        # Badge circle / box
        b_radius = int(20 if is_landscape else 30)
        b_box = [(node_cx - b_radius, center_y - b_radius), (node_cx + b_radius, center_y + b_radius)]
        draw.rounded_rectangle(b_box, radius=10, fill=color_bg, outline=color_bd, width=2)

        # Center badge text
        bbox = f_node_b.getbbox(badge_val)
        bw = bbox[2] - bbox[0]
        bh = bbox[3] - bbox[1]
        draw.text((node_cx - (bw // 2), center_y - (bh // 2) - 2), badge_val, fill=color_tx, font=f_node_b)

        # Labels below badge
        t_bbox = f_node_t.getbbox(n_title)
        tw = t_bbox[2] - t_bbox[0]
        draw.text((node_cx - (tw // 2), center_y + b_radius + 6), n_title, fill=theme["title"], font=f_node_t)

        if not is_landscape:
            s_bbox = f_node_s.getbbox(n_sub)
            sw = s_bbox[2] - s_bbox[0]
            draw.text((node_cx - (sw // 2), center_y + b_radius + 30), n_sub, fill=theme["muted"], font=f_node_s)


def _draw_comparison(draw: ImageDraw.ImageDraw, W: int, H: int, slide: Dict[str, Any], theme: Dict[str, Any], is_landscape: bool):
    """Slide 2 Archetype: Old Way vs New Way Comparison Cards."""
    pad_x = int(W * 0.065)
    f_kicker = get_font(int(18 if is_landscape else 22), bold=True)
    f_title = get_font(int(26 if is_landscape else 38), bold=True)
    f_card_h = get_font(int(17 if is_landscape else 24), bold=True)
    f_badge = get_font(int(15 if is_landscape else 20), bold=True)
    f_bullet = get_font(int(15 if is_landscape else 22), bold=False)

    y_pos = int(H * (0.13 if is_landscape else 0.11))
    kicker = (slide.get("kicker") or "THE CONTEXT TAX").upper()
    draw.text((pad_x, y_pos), kicker, fill=theme["muted"], font=f_kicker)
    y_pos += int(26 if is_landscape else 36)

    title = slide.get("title") or "Developers Should Solve Problems, Not Write Copy."
    t_lines = wrap_text_px(title, f_title, max_width_px=W - (2 * pad_x))
    for t_line in t_lines[:2]:
        draw.text((pad_x, y_pos), t_line, fill=theme["title"], font=f_title)
        y_pos += int(34 if is_landscape else 48)

    y_pos += int(10 if is_landscape else 24)

    old_way = slide.get("old_way") or {
        "label": "THE OLD AGENCY MODEL", "badge": "4-6 Hrs / Post",
        "points": ["Engineers suffer from blank-page paralysis", "Marketers lack technical depth", "Context switching burns out key architects"]
    }
    new_way = slide.get("new_way") or {
        "label": "THE COPE ASYNC MODEL", "badge": "15 Mins Total",
        "points": ["Dev records a 10m raw screen demo", "Drops real SQL/code into repository", "Git push. Developer involvement finished"]
    }

    if is_landscape:
        # Two side-by-side columns
        col_w = (W - (2 * pad_x) - 24) // 2
        card_h = H - y_pos - int(H * 0.10)

        # Left Column: Old Way
        left_box = [(pad_x, y_pos), (pad_x + col_w, y_pos + card_h)]
        draw.rounded_rectangle(left_box, radius=14, fill=theme["rose_bg"], outline=theme["rose_border"], width=1)
        draw.text((pad_x + 16, y_pos + 14), f"✗ {old_way.get('label')}", fill=theme["rose_text"], font=f_card_h)
        draw.text((pad_x + col_w - 120, y_pos + 14), str(old_way.get("badge")), fill=theme["rose_text"], font=f_badge)

        by = y_pos + 46
        for pt in old_way.get("points", [])[:3]:
            for pl in wrap_text_px(f"• {pt}", f_bullet, col_w - 32)[:2]:
                draw.text((pad_x + 16, by), pl, fill=theme["title"], font=f_bullet)
                by += 22

        # Right Column: New Way
        rx = pad_x + col_w + 24
        right_box = [(rx, y_pos), (rx + col_w, y_pos + card_h)]
        draw.rounded_rectangle(right_box, radius=14, fill=theme["emerald_bg"], outline=theme["emerald_border"], width=1)
        draw.text((rx + 16, y_pos + 14), f"✓ {new_way.get('label')}", fill=theme["emerald_text"], font=f_card_h)
        draw.text((rx + col_w - 110, y_pos + 14), str(new_way.get("badge")), fill=theme["emerald_text"], font=f_badge)

        by = y_pos + 46
        for pt in new_way.get("points", [])[:3]:
            for pl in wrap_text_px(f"• {pt}", f_bullet, col_w - 32)[:2]:
                draw.text((rx + 16, by), pl, fill=theme["title"], font=f_bullet)
                by += 22

    else:
        # Stacked Cards
        card_h = int((H - y_pos - int(H * 0.12)) / 2) - 14

        # Card 1: Old Way
        box_1 = [(pad_x, y_pos), (W - pad_x, y_pos + card_h)]
        draw.rounded_rectangle(box_1, radius=16, fill=theme["rose_bg"], outline=theme["rose_border"], width=1)
        draw.text((pad_x + 24, y_pos + 20), f"✗ {old_way.get('label')}", fill=theme["rose_text"], font=f_card_h)

        badge_txt = str(old_way.get("badge"))
        draw.text((W - pad_x - 180, y_pos + 20), badge_txt, fill=theme["rose_text"], font=f_badge)

        by = y_pos + 65
        for pt in old_way.get("points", [])[:3]:
            for pl in wrap_text_px(f"• {pt}", f_bullet, W - (2 * pad_x) - 48)[:2]:
                draw.text((pad_x + 24, by), pl, fill=theme["title"], font=f_bullet)
                by += 34

        # Card 2: New Way
        y_pos2 = y_pos + card_h + 20
        box_2 = [(pad_x, y_pos2), (W - pad_x, y_pos2 + card_h)]
        draw.rounded_rectangle(box_2, radius=16, fill=theme["emerald_bg"], outline=theme["emerald_border"], width=1)
        draw.text((pad_x + 24, y_pos2 + 20), f"✓ {new_way.get('label')}", fill=theme["emerald_text"], font=f_card_h)

        badge_txt2 = str(new_way.get("badge"))
        draw.text((W - pad_x - 160, y_pos2 + 20), badge_txt2, fill=theme["emerald_text"], font=f_badge)

        by = y_pos2 + 65
        for pt in new_way.get("points", [])[:3]:
            for pl in wrap_text_px(f"• {pt}", f_bullet, W - (2 * pad_x) - 48)[:2]:
                draw.text((pad_x + 24, by), pl, fill=theme["title"], font=f_bullet)
                by += 34


def _draw_pipeline_steps(draw: ImageDraw.ImageDraw, W: int, H: int, slide: Dict[str, Any], theme: Dict[str, Any], is_landscape: bool):
    """Slide 3 Archetype: Deterministic Steps & Safety Guardrail Gate."""
    pad_x = int(W * 0.065)
    f_kicker = get_font(int(18 if is_landscape else 22), bold=True)
    f_title = get_font(int(26 if is_landscape else 38), bold=True)
    f_card_h = get_font(int(17 if is_landscape else 24), bold=True)
    f_badge = get_font(int(14 if is_landscape else 18), bold=True)
    f_body = get_font(int(15 if is_landscape else 22), bold=False)

    y_pos = int(H * (0.13 if is_landscape else 0.11))
    kicker = (slide.get("kicker") or "AUTOMATED INTEGRITY").upper()
    draw.text((pad_x, y_pos), kicker, fill=theme["accent_emerald"], font=f_kicker)
    y_pos += int(26 if is_landscape else 36)

    title = slide.get("title") or "The Guardrail Gate: Zero AI Hallucinations."
    for t_line in wrap_text_px(title, f_title, max_width_px=W - (2 * pad_x))[:2]:
        draw.text((pad_x, y_pos), t_line, fill=theme["title"], font=f_title)
        y_pos += int(34 if is_landscape else 48)

    y_pos += int(10 if is_landscape else 24)

    steps = slide.get("steps") or [
        {"num": 1, "title": "Deterministic Extraction", "badge": "$0 Compute", "desc": "Local speech transcription with millisecond timestamps and high-res frame capture.", "code": "faster-whisper"},
        {"num": 2, "title": "Guardrail Audit Gate", "badge": "Claude / Gemini", "desc": "Senior Architect logic audit against repository standards before publishing."},
    ]
    warning_box = slide.get("warning_box") or {
        "title": "The Safety Detour",
        "desc": "If low quality is detected, the run blocks and opens an issue. Bad code never ships."
    }

    step_h = int(90 if is_landscape else 155)
    for idx, stp in enumerate(steps[:2]):
        s_num = stp.get("num", idx + 1)
        s_title = stp.get("title", f"Step {s_num}")
        s_badge = stp.get("badge", "")
        s_desc = stp.get("desc", "")

        bg = theme["card_bg"] if idx == 0 else theme["emerald_bg"]
        bd = theme["card_border"] if idx == 0 else theme["emerald_border"]

        box = [(pad_x, y_pos), (W - pad_x, y_pos + step_h)]
        draw.rounded_rectangle(box, radius=14, fill=bg, outline=bd, width=1)

        draw.text((pad_x + 20, y_pos + 16), f"{s_num}. {s_title}", fill=theme["title"], font=f_card_h)
        if s_badge:
            draw.text((W - pad_x - 170, y_pos + 16), s_badge, fill=theme["accent_sky"], font=f_badge)

        dy = y_pos + int(42 if is_landscape else 64)
        for dl in wrap_text_px(s_desc, f_body, W - (2 * pad_x) - 40)[:2]:
            draw.text((pad_x + 20, dy), dl, fill=theme["text"], font=f_body)
            dy += int(20 if is_landscape else 30)

        y_pos += step_h + int(10 if is_landscape else 18)

    # Warning Box
    warn_h = int(60 if is_landscape else 100)
    w_box = [(pad_x, y_pos), (W - pad_x, y_pos + warn_h)]
    draw.rounded_rectangle(w_box, radius=12, fill=theme["rose_bg"], outline=theme["rose_border"], width=1)
    draw.text((pad_x + 20, y_pos + 12), f"⚠ {warning_box.get('title')}:", fill=theme["rose_text"], font=f_card_h)
    for wl in wrap_text_px(warning_box.get("desc", ""), f_body, W - (2 * pad_x) - 40)[:1]:
        draw.text((pad_x + 20, y_pos + int(32 if is_landscape else 48)), wl, fill=theme["title"], font=f_body)


def _draw_multiplier_streams(draw: ImageDraw.ImageDraw, W: int, H: int, slide: Dict[str, Any], theme: Dict[str, Any], is_landscape: bool):
    """Slide 4 Archetype: 1 Input -> 3 Shipped Asset Streams."""
    pad_x = int(W * 0.065)
    f_kicker = get_font(int(18 if is_landscape else 22), bold=True)
    f_title = get_font(int(26 if is_landscape else 38), bold=True)
    f_card_h = get_font(int(17 if is_landscape else 24), bold=True)
    f_badge = get_font(int(14 if is_landscape else 18), bold=True)
    f_body = get_font(int(15 if is_landscape else 22), bold=False)

    y_pos = int(H * (0.13 if is_landscape else 0.11))
    kicker = (slide.get("kicker") or "MULTIPLIER EFFECT").upper()
    draw.text((pad_x, y_pos), kicker, fill=theme["accent_purple"], font=f_kicker)
    y_pos += int(26 if is_landscape else 36)

    title = slide.get("title") or "1 Video Drop → 3 Verified Asset Streams."
    for t_line in wrap_text_px(title, f_title, max_width_px=W - (2 * pad_x))[:2]:
        draw.text((pad_x, y_pos), t_line, fill=theme["title"], font=f_title)
        y_pos += int(34 if is_landscape else 48)

    y_pos += int(10 if is_landscape else 20)

    streams = slide.get("streams") or [
        {"color": "teal", "title": "LinkedIn & IG Carousel", "badge": "1080x1350 PDF/PNG", "desc": "Structured 5-slide breakdown: Problem → Fix → Metrics → CTA."},
        {"color": "sky", "title": "Substack Tech Blog", "badge": "Markdown + SVG", "desc": "Deep technical article with embedded vector diagrams and figures."},
        {"color": "pink", "title": "60-Second Vertical Reel", "badge": "9:16 Video MP4", "desc": "Audio narration + synchronized scene cards + burned captions."},
    ]

    card_h = int((H - y_pos - int(H * 0.10)) / 3) - 10
    for st in streams[:3]:
        c_name = st.get("color", "teal")
        bg = theme[f"{c_name}_bg"] if f"{c_name}_bg" in theme else theme["card_bg"]
        bd = theme[f"{c_name}_border"] if f"{c_name}_border" in theme else theme["card_border"]
        tx = theme[f"{c_name}_text"] if f"{c_name}_text" in theme else theme["title"]

        box = [(pad_x, y_pos), (W - pad_x, y_pos + card_h)]
        draw.rounded_rectangle(box, radius=14, fill=bg, outline=bd, width=1)

        draw.text((pad_x + 20, y_pos + int(10 if is_landscape else 16)), f"▪ {st.get('title')}", fill=tx, font=f_card_h)
        draw.text((W - pad_x - 190, y_pos + int(10 if is_landscape else 16)), str(st.get("badge")), fill=tx, font=f_badge)

        by = y_pos + int(34 if is_landscape else 54)
        for bl in wrap_text_px(st.get("desc", ""), f_body, W - (2 * pad_x) - 40)[:2]:
            draw.text((pad_x + 20, by), bl, fill=theme["title"], font=f_body)
            by += int(18 if is_landscape else 28)

        y_pos += card_h + int(8 if is_landscape else 14)


def _draw_metric_grid_cta(draw: ImageDraw.ImageDraw, W: int, H: int, slide: Dict[str, Any], theme: Dict[str, Any], brand_handle: str, is_landscape: bool):
    """Slide 5 Archetype: 2x2 Metric Grid + Dark Takeaway CTA Banner."""
    pad_x = int(W * 0.065)
    f_kicker = get_font(int(18 if is_landscape else 22), bold=True)
    f_title = get_font(int(26 if is_landscape else 38), bold=True)
    f_val = get_font(int(26 if is_landscape else 48), bold=True)
    f_lbl = get_font(int(14 if is_landscape else 20), bold=True)
    f_sub = get_font(int(12 if is_landscape else 18), bold=False)
    f_cta = get_font(int(16 if is_landscape else 24), bold=True)
    f_cta_sub = get_font(int(14 if is_landscape else 20), bold=False)

    y_pos = int(H * (0.13 if is_landscape else 0.11))
    kicker = (slide.get("kicker") or "THE HARD NUMBERS").upper()
    draw.text((pad_x, y_pos), kicker, fill=theme["accent_amber"], font=f_kicker)
    y_pos += int(26 if is_landscape else 36)

    title = slide.get("title") or "The Math of Zero-Friction Content Engine."
    for t_line in wrap_text_px(title, f_title, max_width_px=W - (2 * pad_x))[:2]:
        draw.text((pad_x, y_pos), t_line, fill=theme["title"], font=f_title)
        y_pos += int(34 if is_landscape else 48)

    y_pos += int(10 if is_landscape else 20)

    metrics = slide.get("metrics") or [
        {"val": "15m", "label": "Dev Screen Time", "sub": "90% Time Saved"},
        {"val": "< 3m", "label": "CI/CD Run", "sub": "Fully Autonomous"},
        {"val": "$0", "label": "Compute Spend", "sub": "Open Source"},
        {"val": "100%", "label": "First-Party Truth", "sub": "Zero Hallucination"},
    ]
    cta_box = slide.get("cta_box") or {
        "title": "Don't ask engineers to become copywriters.",
        "sub": "Automate the extraction. Guardrail the output."
    }

    # 2x2 Metric Grid
    grid_w = W - (2 * pad_x)
    col_w = (grid_w - 16) // 2
    row_h = int(60 if is_landscape else 135)

    colors = [theme["title"], theme["accent_sky"], theme["accent_purple"], theme["accent_emerald"]]

    for idx, m in enumerate(metrics[:4]):
        col = idx % 2
        row = idx // 2
        gx = pad_x + col * (col_w + 16)
        gy = y_pos + row * (row_h + 12)

        g_box = [(gx, gy), (gx + col_w, gy + row_h)]
        draw.rounded_rectangle(g_box, radius=12, fill=theme["card_bg"], outline=theme["card_border"], width=1)

        val = str(m.get("val", "100%"))
        lbl = str(m.get("label", ""))
        sub = str(m.get("sub", ""))

        draw.text((gx + 16, gy + int(6 if is_landscape else 14)), val, fill=colors[idx % len(colors)], font=f_val)
        draw.text((gx + 16, gy + int(34 if is_landscape else 70)), lbl.upper(), fill=theme["muted"], font=f_lbl)
        if not is_landscape:
            draw.text((gx + 16, gy + 98), sub, fill=theme["accent_emerald"], font=f_sub)

    y_pos += 2 * (row_h + 12) + int(6 if is_landscape else 16)

    # Dark CTA Takeaway Card
    cta_h = int(55 if is_landscape else 115)
    cta_rect = [(pad_x, y_pos), (W - pad_x, y_pos + cta_h)]
    draw.rounded_rectangle(cta_rect, radius=14, fill=theme["dark_cta"])

    c_title = cta_box.get("title", "Don't write copy manually.")
    c_sub = cta_box.get("sub", "Automate extraction. Guardrail output.")

    draw.text((pad_x + 24, y_pos + int(10 if is_landscape else 22)), c_title, fill=(255, 255, 255), font=f_cta)
    draw.text((pad_x + 24, y_pos + int(30 if is_landscape else 62)), c_sub, fill=(148, 163, 184), font=f_cta_sub)


def _draw_fallback(draw: ImageDraw.ImageDraw, W: int, H: int, slide: Dict[str, Any], theme: Dict[str, Any], is_landscape: bool):
    """Fallback / generic slide drawer for slides 6+ or unstructured decks."""
    pad_x = int(W * 0.065)
    f_kicker = get_font(int(18 if is_landscape else 22), bold=True)
    f_title = get_font(int(26 if is_landscape else 38), bold=True)
    f_bullet = get_font(int(16 if is_landscape else 24), bold=False)

    y_pos = int(H * (0.13 if is_landscape else 0.11))
    draw.text((pad_x, y_pos), "KEY INSIGHT", fill=theme["accent_sky"], font=f_kicker)
    y_pos += int(26 if is_landscape else 36)

    title = slide.get("title") or "Core Architectural Principle"
    for t_line in wrap_text_px(title, f_title, max_width_px=W - (2 * pad_x))[:2]:
        draw.text((pad_x, y_pos), t_line, fill=theme["title"], font=f_title)
        y_pos += int(34 if is_landscape else 48)

    y_pos += int(10 if is_landscape else 24)

    bullets = slide.get("bullets", [])
    count = min(len(bullets), 4) or 1
    avail_h = (H - int(H * 0.10)) - y_pos
    card_h = min(int(65 if is_landscape else 140), max(int(45 if is_landscape else 90), avail_h // count - 12))

    for idx, bullet in enumerate(bullets[:4], start=1):
        box = [(pad_x, y_pos), (W - pad_x, y_pos + card_h)]
        draw.rounded_rectangle(box, radius=12, fill=theme["card_bg"], outline=theme["card_border"], width=1)

        # Numeral circle
        circ_r = int(12 if is_landscape else 20)
        cx = pad_x + int(20 if is_landscape else 32)
        cy = y_pos + int(card_h // 2)
        draw.ellipse([(cx - circ_r, cy - circ_r), (cx + circ_r, cy + circ_r)], fill=theme["sky_bg"], outline=theme["sky_border"])
        draw.text((cx - 5, cy - 8), str(idx), fill=theme["sky_text"], font=get_font(int(13 if is_landscape else 18), bold=True))

        by = y_pos + int(10 if is_landscape else 24)
        for bl in wrap_text_px(bullet, f_bullet, W - (2 * pad_x) - 75)[:2]:
            draw.text((pad_x + int(45 if is_landscape else 75), by), bl, fill=theme["title"], font=f_bullet)
            by += int(18 if is_landscape else 30)

        y_pos += card_h + int(8 if is_landscape else 14)


# ==============================================================================
# Public Rendering API
# ==============================================================================

def render_slide_image(
    slide: Dict[str, Any],
    slide_index: int,
    total_slides: int,
    template: str,
    brand: Dict[str, str],
    output_path: Path,
    channel: str = "instagram",
) -> Path:
    """Draw a single high-resolution editorial slide matching channel aspect ratio."""
    ch = (channel or "instagram").lower()
    dims = CHANNEL_DIMENSIONS.get(ch, CHANNEL_DIMENSIONS["instagram"])
    width, height = dims
    is_landscape = (width > height)

    theme = EDITORIAL_THEME
    img = Image.new("RGB", (width, height), color=theme["bg"])
    draw = ImageDraw.Draw(img)

    brand_name = brand.get("name") or "AUTUMN"
    brand_handle = brand.get("handle") or "@AutumnRepurpose"

    # 1. Header & Footer
    _draw_header_footer(draw, width, height, slide_index, total_slides, brand_name, brand_handle, ch, theme, is_landscape)

    # 2. Body based on archetype
    archetype = slide.get("archetype")
    is_last = (slide_index == total_slides)

    if archetype == "hook_circuit" or (slide_index == 1 and not slide.get("bullets")):
        _draw_hook_circuit(draw, width, height, slide, theme, is_landscape)
    elif archetype == "comparison" or slide_index == 2:
        _draw_comparison(draw, width, height, slide, theme, is_landscape)
    elif archetype == "pipeline_steps" or slide_index == 3:
        _draw_pipeline_steps(draw, width, height, slide, theme, is_landscape)
    elif archetype == "multiplier_streams" or slide_index == 4:
        _draw_multiplier_streams(draw, width, height, slide, theme, is_landscape)
    elif archetype == "metric_grid_cta" or is_last:
        _draw_metric_grid_cta(draw, width, height, slide, theme, brand_handle, is_landscape)
    else:
        _draw_fallback(draw, width, height, slide, theme, is_landscape)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(output_path), "PNG")
    return output_path


def render_deck_code(job_id: str, deck_data: Dict[str, Any], template: str = "classic", channel: str = "instagram",
                     target_dir: Optional[Path] = None) -> List[str]:
    """Render all slides in a deck into slide_NN.png files using Pillow."""
    slides = deck_data.get("slides", [])
    brand = get_brand_settings()
    out_dir = target_dir or (DATA_DIR / "jobs" / job_id)
    out_dir.mkdir(parents=True, exist_ok=True)

    png_paths: List[str] = []
    for idx, slide in enumerate(slides, start=1):
        filename = f"slide_{idx:02d}.png"
        out_file = out_dir / filename
        render_slide_image(
            slide=slide,
            slide_index=idx,
            total_slides=len(slides),
            template=template,
            brand=brand,
            output_path=out_file,
            channel=channel,
        )
        png_paths.append(str(out_file.resolve()))

    return png_paths


# ==============================================================================
# Video Frame Renderer (Preserved from Phase 8)
# ==============================================================================

def render_video_frame(job_id: str, n: int, title: str, narration: str) -> str:
    """Render a video scene frame (1080x1350) with high-contrast titles, visuals, and clear narration captions."""
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    out_file = job_dir / f"frame_{n:02d}.png"
    WIDTH, HEIGHT = 1080, 1350

    img = Image.new("RGB", (WIDTH, HEIGHT), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)

    f_badge = get_font(26, bold=True)
    f_title = get_font(48, bold=True)
    f_card_title = get_font(40, bold=True)
    f_card_body = get_font(32, bold=False)
    f_caption = get_font(34, bold=True)

    # 1. Top Header
    badge_box = [(80, 60), (280, 115)]
    draw.rounded_rectangle(badge_box, radius=24, fill=(56, 189, 248))
    draw.text((105, 74), f"SCENE {n:02d}", fill=(15, 23, 42), font=f_badge)

    title_lines = wrap_text_px(title, f_title, max_width_px=920)
    y_pos = 145
    for line in title_lines[:3]:
        draw.text((80, y_pos), line, fill=(248, 250, 252), font=f_title)
        y_pos += 62

    y_pos += 15
    draw.line([(80, y_pos), (360, y_pos)], fill=(56, 189, 248), width=6)

    # 2. Central Visual Concept Card
    card_top = max(y_pos + 35, 280)
    card_bottom = 880
    card_box = [(80, card_top), (WIDTH - 80, card_bottom)]
    draw.rounded_rectangle(card_box, radius=24, fill=(30, 41, 59), outline=(56, 189, 248), width=3)

    draw.text((130, card_top + 45), "★ KEY FOCUS & TAKEAWAY", fill=(56, 189, 248), font=f_badge)

    concept_lines = wrap_text_px(title, f_card_title, max_width_px=820)
    c_y = card_top + 105
    for cline in concept_lines[:3]:
        draw.text((130, c_y), cline, fill=(255, 255, 255), font=f_card_title)
        c_y += 54

    c_y += 15
    draw.line([(130, c_y), (420, c_y)], fill=(51, 65, 85), width=3)
    c_y += 35

    card_desc = f"Exploring scene {n} insights with dynamic speech synthesis and synced frames."
    for dline in wrap_text_px(card_desc, f_card_body, max_width_px=820)[:2]:
        draw.text((130, c_y), dline, fill=(203, 213, 225), font=f_card_body)
        c_y += 44

    draw.text((130, card_bottom - 55), f"Autumn Video Engine  •  Scene {n}", fill=(148, 163, 184), font=f_badge)

    # 3. Bottom Subtitle / Captions Bar
    caption_box = [(80, 930), (WIDTH - 80, HEIGHT - 70)]
    draw.rounded_rectangle(caption_box, radius=20, fill=(15, 23, 42), outline=(56, 189, 248), width=3)

    draw.text((120, 955), "❝ NARRATION AUDIO ❞", fill=(56, 189, 248), font=f_badge)

    narration_lines = wrap_text_px(narration, f_caption, max_width_px=840)
    cy_pos = 1015
    for n_line in narration_lines[:6]:
        draw.text((120, cy_pos), n_line, fill=(255, 255, 255), font=f_caption)
        cy_pos += 48

    img.save(str(out_file), "PNG")
    return str(out_file.resolve())


def rerender_carousel_slides(job_id: str, channel: Optional[str] = None) -> Dict[str, Any]:
    """Re-render server-side PNG slide images for a carousel job from updated carousel.json."""
    job_dir = DATA_DIR / "jobs" / job_id
    if not job_dir.exists():
        raise ValueError(f"Job directory not found for job_id: '{job_id}'")

    rendered_files: List[str] = []
    if channel:
        ch = channel.lower()
        ch_dir = job_dir / f"carousel_{ch}"
        json_file = ch_dir / "carousel.json" if ch_dir.exists() and (ch_dir / "carousel.json").exists() else job_dir / "carousel.json"
        if not json_file.exists():
            raise ValueError(f"No carousel.json found for job '{job_id}' channel '{ch}'")
        with open(json_file, "r", encoding="utf-8") as f:
            deck = json.load(f)
        target_dir = ch_dir if ch_dir.exists() else job_dir
        paths = render_deck_code(job_id=job_id, deck_data=deck, channel=ch, target_dir=target_dir)
        rendered_files.extend(paths)
    else:
        ch_dirs = [d for d in job_dir.iterdir() if d.is_dir() and d.name.startswith("carousel_")]
        if ch_dirs:
            for d in ch_dirs:
                ch = d.name.replace("carousel_", "")
                json_file = d / "carousel.json"
                if json_file.exists():
                    with open(json_file, "r", encoding="utf-8") as f:
                        deck = json.load(f)
                    paths = render_deck_code(job_id=job_id, deck_data=deck, channel=ch, target_dir=d)
                    rendered_files.extend(paths)
        else:
            json_file = job_dir / "carousel.json"
            if json_file.exists():
                with open(json_file, "r", encoding="utf-8") as f:
                    deck = json.load(f)
                paths = render_deck_code(job_id=job_id, deck_data=deck, channel="instagram", target_dir=job_dir)
                rendered_files.extend(paths)

    return {
        "status": "rendered",
        "job_id": job_id,
        "channel": channel,
        "rendered_count": len(rendered_files),
        "files": rendered_files,
    }
