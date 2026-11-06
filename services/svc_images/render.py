"""Code-rendered slide image generator using Pillow."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from PIL import Image, ImageDraw, ImageFont

from shared.config import DATA_DIR
from shared.db import connect

WIDTH = 1080
HEIGHT = 1350

# Color palettes by template
THEMES = {
    "classic": {
        "bg": (15, 23, 42),          # Dark Slate #0f172a
        "card_bg": (30, 41, 59),     # Slate Card #1e293b
        "card_border": (51, 65, 85), # Border #334155
        "accent": (56, 189, 248),    # Sky Blue #38bdf8
        "title": (248, 250, 252),    # White #f8fafc
        "text": (226, 232, 240),     # Light Gray #e2e8f0
        "brand": (148, 163, 184),    # Slate Gray #94a3b8
        "muted": (100, 116, 139),    # Darker Slate #64748b
    },
    "listicle": {
        "bg": (30, 27, 75),          # Deep Indigo #1e1b4b
        "card_bg": (49, 46, 129),    # Indigo Card #312e81
        "card_border": (76, 70, 160),
        "accent": (168, 85, 247),    # Purple #a855f7
        "title": (255, 255, 255),
        "text": (243, 232, 255),
        "brand": (192, 132, 252),
        "muted": (147, 112, 219),
    },
    "story": {
        "bg": (28, 25, 23),          # Warm Charcoal #1c1917
        "card_bg": (44, 40, 37),     # Charcoal Card #2c2825
        "card_border": (68, 64, 60),
        "accent": (251, 146, 60),    # Orange #fb923c
        "title": (250, 250, 249),
        "text": (231, 229, 228),
        "brand": (168, 162, 158),
        "muted": (120, 113, 108),
    },
}


def get_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    """Load system TrueType font or fall back gracefully to PIL default."""
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "segoeuib.ttf", "arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "segoeui.ttf", "arial.ttf"]
    )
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
    """Retrieve brand_name, brand_handle, and brand_hashtags from settings table."""
    conn = connect()
    try:
        cur = conn.execute("SELECT key, value FROM settings WHERE key IN ('brand_name', 'brand_handle', 'brand_hashtags');")
        rows = {r["key"]: (r["value"] or "").strip() for r in cur.fetchall()}
        return {
            "name": rows.get("brand_name", ""),
            "handle": rows.get("brand_handle", ""),
            "hashtags": rows.get("brand_hashtags", ""),
        }
    finally:
        conn.close()


def wrap_text(text: str, max_chars: int = 38) -> List[str]:
    """Wrap a long string into lines of at most max_chars."""
    words = text.split()
    lines = []
    current_line = []
    current_len = 0

    for word in words:
        if current_len + len(word) + (1 if current_line else 0) <= max_chars:
            current_line.append(word)
            current_len += len(word) + (1 if len(current_line) > 1 else 0)
        else:
            if current_line:
                lines.append(" ".join(current_line))
            current_line = [word]
            current_len = len(word)

    if current_line:
        lines.append(" ".join(current_line))
    return lines


def wrap_text_px(text: str, font: ImageFont.ImageFont, max_width_px: int) -> List[str]:
    """Wrap text so that each line's rendered pixel width fits within max_width_px."""
    words = text.split()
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


def render_slide_image(
    slide: Dict[str, Any],
    slide_index: int,
    total_slides: int,
    template: str,
    brand: Dict[str, str],
    output_path: Path,
) -> Path:
    """Draw a single high-resolution, professionally styled slide onto a 1080x1350 PNG image."""
    theme = THEMES.get(template, THEMES["classic"])
    img = Image.new("RGB", (WIDTH, HEIGHT), color=theme["bg"])
    draw = ImageDraw.Draw(img)

    # Scaled typography fonts
    f_title_large = get_font(56, bold=True)
    f_title = get_font(48, bold=True)
    f_badge = get_font(26, bold=True)
    f_bullet = get_font(34, bold=False)
    f_card_sub = get_font(32, bold=False)
    f_footer = get_font(24, bold=False)

    # 1. Top Header Bar
    # Slide category pill on top left
    cat_text = brand.get("name") or "AUTUMN INSIGHTS"
    draw.text((80, 68), cat_text.upper(), fill=theme["muted"], font=f_badge)

    # Slide counter pill on top right
    counter_str = f"{slide_index:02d} / {total_slides:02d}"
    pill_box = [(WIDTH - 240, 52), (WIDTH - 80, 108)]
    draw.rounded_rectangle(pill_box, radius=28, fill=theme["card_bg"], outline=theme["accent"], width=2)
    draw.text((WIDTH - 200, 68), counter_str, fill=theme["accent"], font=f_badge)

    # 2. Main Body Content
    title = slide.get("title", f"Slide {slide_index}")
    bullets = slide.get("bullets", [])
    is_cover = (slide_index == 1) or (not bullets and slide_index < total_slides)
    is_cta = (slide_index == total_slides) and (not bullets or len(bullets) <= 1)

    if is_cover:
        # Cover / Hook Slide Layout
        draw.rounded_rectangle([(80, 160), (320, 210)], radius=16, fill=theme["card_bg"], outline=theme["accent"], width=2)
        draw.text((105, 172), "✦ FEATURE GUIDE", fill=theme["accent"], font=f_badge)

        title_lines = wrap_text_px(title, f_title_large, max_width_px=920)
        y_pos = 240
        for line in title_lines[:4]:
            draw.text((80, y_pos), line, fill=theme["title"], font=f_title_large)
            y_pos += 72

        # Accent separator
        y_pos += 15
        draw.line([(80, y_pos), (360, y_pos)], fill=theme["accent"], width=8)
        y_pos += 45

        # Feature Hero Card
        hero_box = [(80, y_pos), (WIDTH - 80, HEIGHT - 200)]
        draw.rounded_rectangle(hero_box, radius=24, fill=theme["card_bg"], outline=theme["card_border"], width=3)

        # Highlight tag inside hero card
        card_y = y_pos + 50
        draw.text((130, card_y), "WHAT YOU WILL LEARN", fill=theme["accent"], font=f_badge)
        card_y += 50

        teaser_text = slide.get("notes") or "Swipe through to explore the essential shifts, practical strategies, and actionable takeaways on this topic."
        teaser_lines = wrap_text_px(teaser_text, f_card_sub, max_width_px=820)
        for t_line in teaser_lines[:4]:
            draw.text((130, card_y), t_line, fill=theme["text"], font=f_card_sub)
            card_y += 48

        # Swipe indicator pill button inside card
        btn_box = [(130, HEIGHT - 300), (WIDTH - 130, HEIGHT - 220)]
        draw.rounded_rectangle(btn_box, radius=20, fill=theme["accent"])
        btn_text = "SWIPE TO EXPLORE  ➔"
        draw.text((WIDTH // 2 - 160, HEIGHT - 275), btn_text, fill=(15, 23, 42), font=f_badge)

    elif is_cta:
        # Final Call to Action Slide
        draw.rounded_rectangle([(80, 160), (340, 210)], radius=16, fill=theme["card_bg"], outline=theme["accent"], width=2)
        draw.text((105, 172), "✦ KEY TAKEAWAY", fill=theme["accent"], font=f_badge)

        title_lines = wrap_text_px(title, f_title, max_width_px=920)
        y_pos = 240
        for line in title_lines[:3]:
            draw.text((80, y_pos), line, fill=theme["title"], font=f_title)
            y_pos += 64

        y_pos += 15
        draw.line([(80, y_pos), (360, y_pos)], fill=theme["accent"], width=6)
        y_pos += 40

        # Big CTA Box
        cta_box = [(80, y_pos), (WIDTH - 80, HEIGHT - 200)]
        draw.rounded_rectangle(cta_box, radius=24, fill=theme["card_bg"], outline=theme["accent"], width=3)

        card_y = y_pos + 60
        draw.text((140, card_y), "SAVE & SHARE THIS POST", fill=theme["accent"], font=f_badge)
        card_y += 60

        if bullets:
            b_lines = wrap_text_px(bullets[0], f_bullet, max_width_px=800)
            for bl in b_lines[:3]:
                draw.text((140, card_y), bl, fill=theme["text"], font=f_bullet)
                card_y += 48
            card_y += 30

        cta_summary = "Drop your thoughts below and share this with someone who needs to see it."
        for cl in wrap_text_px(cta_summary, f_card_sub, max_width_px=800):
            draw.text((140, card_y), cl, fill=theme["muted"], font=f_card_sub)
            card_y += 44

        handle = brand.get("handle") or "@AutumnRepurpose"
        handle_pill = [(140, HEIGHT - 300), (WIDTH - 140, HEIGHT - 225)]
        draw.rounded_rectangle(handle_pill, radius=20, fill=theme["accent"])
        draw.text((WIDTH // 2 - 130, HEIGHT - 275), f"Follow {handle}", fill=(15, 23, 42), font=f_badge)

    else:
        # Content Slide with Bullet Cards
        title_lines = wrap_text_px(title, f_title, max_width_px=920)
        y_pos = 150
        for line in title_lines[:3]:
            draw.text((80, y_pos), line, fill=theme["title"], font=f_title)
            y_pos += 62

        # Accent underline
        y_pos += 15
        draw.line([(80, y_pos), (300, y_pos)], fill=theme["accent"], width=6)
        y_pos += 45

        # Draw up to 4 structured bullet cards
        available_height = (HEIGHT - 170) - y_pos
        card_spacing = 20
        count = min(len(bullets), 4) or 1
        card_height = max(110, (available_height - (count * card_spacing)) // max(count, 1))
        card_height = min(card_height, 190)

        for b_idx, bullet in enumerate(bullets[:4], start=1):
            b_box = [(80, y_pos), (WIDTH - 80, y_pos + card_height)]
            draw.rounded_rectangle(b_box, radius=18, fill=theme["card_bg"], outline=theme["card_border"], width=2)

            # Bullet number circle badge
            circle_box = [(110, y_pos + 25), (160, y_pos + 75)]
            draw.ellipse(circle_box, fill=theme["accent"])
            draw.text((126, y_pos + 36), str(b_idx), fill=(15, 23, 42), font=f_badge)

            # Bullet text lines
            b_lines = wrap_text_px(bullet, f_bullet, max_width_px=780)
            text_y = y_pos + 26
            for bline in b_lines[:3]:
                draw.text((185, text_y), bline, fill=theme["text"], font=f_bullet)
                text_y += 46

            y_pos += card_height + card_spacing

    # 3. Brand Footer (Bottom of every slide)
    draw.line([(80, HEIGHT - 110), (WIDTH - 80, HEIGHT - 110)], fill=theme["card_border"], width=2)
    brand_parts = []
    if brand.get("name"):
        brand_parts.append(brand["name"])
    if brand.get("handle"):
        brand_parts.append(brand["handle"])
    if brand.get("hashtags"):
        brand_parts.append(brand["hashtags"])

    footer_text = "  •  ".join(brand_parts) if brand_parts else "Autumn Content Repurposing"
    draw.text((80, HEIGHT - 78), footer_text, fill=theme["brand"], font=f_footer)

    swipe_cta = "Swipe Next  ➔" if slide_index < total_slides else "End of Guide  ✔"
    draw.text((WIDTH - 240, HEIGHT - 78), swipe_cta, fill=theme["muted"], font=f_footer)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(output_path), "PNG")
    return output_path


def render_deck_code(job_id: str, deck_data: Dict[str, Any], template: str = "classic") -> List[str]:
    """Render all slides in a deck into slide_NN.png files using Pillow."""
    slides = deck_data.get("slides", [])
    brand = get_brand_settings()
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    png_paths: List[str] = []
    for idx, slide in enumerate(slides, start=1):
        filename = f"slide_{idx:02d}.png"
        out_file = job_dir / filename
        render_slide_image(
            slide=slide,
            slide_index=idx,
            total_slides=len(slides),
            template=template,
            brand=brand,
            output_path=out_file,
        )
        png_paths.append(str(out_file.resolve()))

    return png_paths


def render_video_frame(job_id: str, n: int, title: str, narration: str) -> str:
    """Render a video scene frame (1080x1350) with high-contrast titles, visuals, and clear narration captions."""
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    out_file = job_dir / f"frame_{n:02d}.png"

    img = Image.new("RGB", (WIDTH, HEIGHT), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)

    f_badge = get_font(26, bold=True)
    f_title = get_font(48, bold=True)
    f_card_title = get_font(40, bold=True)
    f_card_body = get_font(32, bold=False)
    f_caption = get_font(34, bold=True)

    # 1. Top Header (Scene Badge + Scene Title)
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

    # Card Tag
    draw.text((130, card_top + 45), "★ KEY FOCUS & TAKEAWAY", fill=(56, 189, 248), font=f_badge)

    # Main Concept Text in the card
    concept_lines = wrap_text_px(title, f_card_title, max_width_px=820)
    c_y = card_top + 105
    for cline in concept_lines[:3]:
        draw.text((130, c_y), cline, fill=(255, 255, 255), font=f_card_title)
        c_y += 54

    # Visual Accent Divider inside card
    c_y += 15
    draw.line([(130, c_y), (420, c_y)], fill=(51, 65, 85), width=3)
    c_y += 35

    # Decorative bullet/subtext inside card
    card_desc = f"Exploring scene {n} insights with dynamic speech synthesis and synced frames."
    for dline in wrap_text_px(card_desc, f_card_body, max_width_px=820)[:2]:
        draw.text((130, c_y), dline, fill=(203, 213, 225), font=f_card_body)
        c_y += 44

    # Card bottom footer
    draw.text((130, card_bottom - 55), f"Autumn Video Engine  •  Scene {n}", fill=(148, 163, 184), font=f_badge)

    # 3. Bottom Subtitle / Captions Bar
    caption_box = [(80, 930), (WIDTH - 80, HEIGHT - 70)]
    draw.rounded_rectangle(caption_box, radius=20, fill=(15, 23, 42), outline=(56, 189, 248), width=3)

    # Caption Header Label
    draw.text((120, 955), "❝ NARRATION AUDIO ❞", fill=(56, 189, 248), font=f_badge)

    # Full Narration Text
    narration_lines = wrap_text_px(narration, f_caption, max_width_px=840)
    cy_pos = 1015
    for n_line in narration_lines[:6]:
        draw.text((120, cy_pos), n_line, fill=(255, 255, 255), font=f_caption)
        cy_pos += 48

    img.save(str(out_file), "PNG")
    return str(out_file.resolve())
