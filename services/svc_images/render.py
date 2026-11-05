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
        "bg": (15, 23, 42),       # Dark Slate #0f172a
        "accent": (56, 189, 248),  # Sky Blue #38bdf8
        "title": (248, 250, 252),  # White
        "text": (226, 232, 240),   # Light Gray
        "brand": (148, 163, 184),  # Slate Gray
    },
    "listicle": {
        "bg": (30, 27, 75),       # Deep Indigo #1e1b4b
        "accent": (168, 85, 247),  # Purple #a855f7
        "title": (255, 255, 255),
        "text": (243, 232, 255),
        "brand": (192, 132, 252),
    },
    "story": {
        "bg": (28, 25, 23),       # Warm Charcoal #1c1917
        "accent": (251, 146, 60),  # Orange #fb923c
        "title": (250, 250, 249),
        "text": (231, 229, 228),
        "brand": (168, 162, 158),
    },
}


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


def render_slide_image(
    slide: Dict[str, Any],
    slide_index: int,
    total_slides: int,
    template: str,
    brand: Dict[str, str],
    output_path: Path,
) -> Path:
    """Draw a single slide onto a 1080x1350 PNG image."""
    theme = THEMES.get(template, THEMES["classic"])
    img = Image.new("RGB", (WIDTH, HEIGHT), color=theme["bg"])
    draw = ImageDraw.Draw(img)

    font_large = ImageFont.load_default()

    # 1. Slide counter (top right)
    counter_str = f"{slide_index} / {total_slides}"
    draw.text((WIDTH - 160, 60), counter_str, fill=theme["accent"], font=font_large)

    # 2. Slide Title
    title = slide.get("title", f"Slide {slide_index}")
    title_lines = wrap_text(title, max_chars=28)
    y_pos = 180
    for line in title_lines:
        draw.text((80, y_pos), line, fill=theme["title"], font=font_large)
        y_pos += 45

    # Decorative accent line
    y_pos += 25
    draw.line([(80, y_pos), (300, y_pos)], fill=theme["accent"], width=6)
    y_pos += 60

    # 3. Bullets
    bullets = slide.get("bullets", [])
    for bullet in bullets[:4]:
        bullet_lines = wrap_text(f"• {bullet}", max_chars=34)
        for b_line in bullet_lines:
            draw.text((100, y_pos), b_line, fill=theme["text"], font=font_large)
            y_pos += 40
        y_pos += 25

    # 4. Brand footer
    brand_parts = []
    if brand.get("name"):
        brand_parts.append(brand["name"])
    if brand.get("handle"):
        brand_parts.append(brand["handle"])
    if brand.get("hashtags"):
        brand_parts.append(brand["hashtags"])

    if brand_parts:
        brand_footer = "  |  ".join(brand_parts)
        draw.line([(80, HEIGHT - 100), (WIDTH - 80, HEIGHT - 100)], fill=(51, 65, 85), width=2)
        draw.text((80, HEIGHT - 70), brand_footer, fill=theme["brand"], font=font_large)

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
    """Render a video scene frame (1080x1350) with title at top and caption bar at bottom."""
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    out_file = job_dir / f"frame_{n:02d}.png"

    img = Image.new("RGB", (WIDTH, HEIGHT), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)
    font_large = ImageFont.load_default()

    # Top title
    draw.text((80, 80), f"SCENE {n:02d}", fill=(56, 189, 248), font=font_large)
    title_lines = wrap_text(title, max_chars=28)
    y_pos = 140
    for line in title_lines:
        draw.text((80, y_pos), line, fill=(248, 250, 252), font=font_large)
        y_pos += 45

    # Center card graphic
    draw.rounded_rectangle([(120, 340), (WIDTH - 120, 960)], radius=16, fill=(30, 41, 59), outline=(51, 65, 85), width=2)
    draw.text((WIDTH // 2 - 60, 620), f"★ SCENE {n} ★", fill=(56, 189, 248), font=font_large)

    # Bottom caption bar
    caption_box = [(80, 1020), (WIDTH - 80, 1240)]
    draw.rounded_rectangle(caption_box, radius=12, fill=(15, 23, 42), outline=(56, 189, 248), width=3)
    narration_lines = wrap_text(narration, max_chars=34)
    cy_pos = 1060
    for n_line in narration_lines:
        draw.text((120, cy_pos), n_line, fill=(255, 255, 255), font=font_large)
        cy_pos += 38

    img.save(str(out_file), "PNG")
    return str(out_file.resolve())
