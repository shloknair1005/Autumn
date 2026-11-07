"""High-resolution code-rendered and hybrid infographic generator for Autumn blogs matching Anthropic aesthetic."""

import json
import logging
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional
from PIL import Image, ImageDraw, ImageFont

from shared.config import DATA_DIR
from shared.db import connect
from services.svc_images.render import (
    ANTHROPIC_THEME,
    EDITORIAL_THEME,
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
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> int:
    """Draw common Anthropic header (category pill, type badge, title, caption) and footer. Returns content start Y."""
    f_badge = get_font(18, bold=True)
    f_title = get_font(34, bold=True)
    f_caption = get_font(21, bold=False)
    f_footer = get_font(16, bold=False)

    # 1. Top Header Row
    brand_title = (brand.get("name") or "ANTHROPIC EDITORIAL").upper()
    draw.text((60, 42), brand_title, fill=theme.get("brand", (140, 149, 160)), font=f_badge)

    # Top right type badge pill in terracotta
    type_label = f"DIAGRAM  •  {infog_type.upper().replace('_', ' ')}"
    draw.rounded_rectangle(
        [(canvas_width - 340, 32), (canvas_width - 60, 72)],
        radius=20,
        fill=theme.get("card_bg", (255, 255, 255)),
        outline=theme.get("accent", (200, 90, 50)),
        width=2,
    )
    draw.text((canvas_width - 320, 42), type_label, fill=theme.get("accent", (200, 90, 50)), font=f_badge)

    # 2. Title & Caption
    title_lines = wrap_text_px(title, f_title, max_width_px=canvas_width - 120)
    y_pos = 90
    for line in title_lines[:2]:
        draw.text((60, y_pos), line, fill=theme.get("title", (26, 26, 26)), font=f_title)
        y_pos += 42

    if caption:
        cap_lines = wrap_text_px(caption, f_caption, max_width_px=canvas_width - 120)
        for cline in cap_lines[:1]:
            draw.text((60, y_pos + 4), cline, fill=theme.get("text", (90, 96, 106)), font=f_caption)
            y_pos += 32

    # Terracotta Header accent line
    y_pos += 10
    draw.line([(60, y_pos), (360, y_pos)], fill=theme.get("accent", (200, 90, 50)), width=4)
    content_start_y = y_pos + 22

    # 3. Bottom Footer
    footer_y = canvas_height - 50
    draw.line([(60, footer_y), (canvas_width - 60, footer_y)], fill=theme.get("card_border", (229, 226, 220)), width=1)

    brand_parts = []
    if brand.get("name"):
        brand_parts.append(brand["name"])
    if brand.get("handle"):
        brand_parts.append(brand["handle"])

    footer_text = "  •  ".join(brand_parts) if brand_parts else "Autumn Visual Architecture"
    draw.text((60, footer_y + 14), footer_text, fill=theme.get("brand", (140, 149, 160)), font=f_footer)
    draw.text((canvas_width - 280, footer_y + 14), "Autumn Architecture Diagram", fill=theme.get("muted", (110, 119, 129)), font=f_footer)

    return content_start_y


# ---------------------------------------------------------------------------
# Anthropic Archetype 1: Progressive Validation Pipeline Funnel
# ---------------------------------------------------------------------------
def render_pipeline_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> None:
    """Render progressive multi-layer validation funnel (inspired by Anthropic's 7 Layers of Code Review)."""
    layers = data.get("layers") or data.get("items") or []
    if not layers:
        layers = [
            {"name": "Pre-PR Verification", "desc": "Secondary subagent diff-checks, test suites, and automated linters", "status": "VERIFIED"},
            {"name": "Multi-Agent AI Review Panel", "desc": "Parallel domain verification panels scan global codebase context", "status": "GATE"},
            {"name": "Automated Security CI Gates", "desc": "Hard invariant checks and deterministic security scans", "status": "GATE"},
            {"name": "Risk-Based Dynamic Approvals", "desc": "Low-risk changes auto-merge, high-risk flagged for human review", "status": "AUTO-MERGE"},
            {"name": "Human-in-the-Loop Architecture", "desc": "Focused human oversight strictly reserved for architectural patterns", "status": "CRITICAL"},
        ]

    n = min(len(layers), 6)
    box_x = 70
    box_w = canvas_width - 140
    avail_h = canvas_height - start_y - 65
    card_h = min(72, (avail_h - (n - 1) * 16) // n)
    gap = (avail_h - (n * card_h)) // (n - 1) if n > 1 else 16

    f_num = get_font(18, bold=True)
    f_title = get_font(19, bold=True)
    f_desc = get_font(14, bold=False)
    f_status = get_font(13, bold=True)

    cur_y = start_y
    for i in range(n):
        lyr = layers[i]
        name = str(lyr.get("name") or lyr.get("title") or lyr.get("label") or f"Layer {i+1}")
        desc = str(lyr.get("desc") or lyr.get("description") or lyr.get("value") or "")
        status_txt = str(lyr.get("status") or "ACTIVE").upper()

        # Draw card container
        draw.rounded_rectangle(
            [(box_x, cur_y), (box_x + box_w, cur_y + card_h)],
            radius=8,
            fill=theme.get("card_bg", (255, 255, 255)),
            outline=theme.get("card_border", (229, 226, 220)),
            width=1,
        )

        # Left step number pill in terracotta tint
        pill_x = box_x + 14
        pill_w = 46
        pill_h = card_h - 24
        draw.rounded_rectangle(
            [(pill_x, cur_y + 12), (pill_x + pill_w, cur_y + 12 + pill_h)],
            radius=6,
            fill=theme.get("highlight_badge", (250, 238, 230)),
            outline=theme.get("accent", (200, 90, 50)),
            width=1,
        )
        draw.text((pill_x + 11, cur_y + 18), f"{i+1:02d}", fill=theme.get("accent", (200, 90, 50)), font=f_num)

        # Text
        tx = pill_x + pill_w + 16
        draw.text((tx, cur_y + 13), name, fill=theme.get("title", (26, 26, 26)), font=f_title)
        draw.text((tx, cur_y + 40), desc, fill=theme.get("text", (90, 96, 106)), font=f_desc)

        # Right status tag pill
        if any(w in status_txt for w in ["VERIFIED", "PASS", "AUTO"]):
            tag_fill = theme.get("sage_bg", (240, 248, 242))
            tag_border = theme.get("sage_border", (180, 215, 185))
            tag_color = theme.get("sage_text", (46, 125, 50))
        elif any(w in status_txt for w in ["CRITICAL", "BLOCKED", "FAIL"]):
            tag_fill = theme.get("anti_pattern_bg", (255, 240, 238))
            tag_border = theme.get("anti_pattern_border", (224, 122, 95))
            tag_color = theme.get("anti_pattern_text", (180, 50, 30))
        else:
            tag_fill = theme.get("highlight_badge", (250, 238, 230))
            tag_border = theme.get("accent", (200, 90, 50))
            tag_color = theme.get("accent", (200, 90, 50))

        tag_w = max(110, len(status_txt) * 9 + 20)
        tag_x2 = box_x + box_w - 16
        tag_x1 = tag_x2 - tag_w
        tag_y1 = cur_y + (card_h - 28) // 2
        tag_y2 = tag_y1 + 28
        draw.rounded_rectangle([(tag_x1, tag_y1), (tag_x2, tag_y2)], radius=14, fill=tag_fill, outline=tag_border, width=1)
        draw.text((tag_x1 + 10, tag_y1 + 5), status_txt, fill=tag_color, font=f_status)

        # Connector down arrow to next layer
        if i < n - 1:
            arrow_cx = box_x + box_w // 2
            line_y1 = cur_y + card_h
            line_y2 = cur_y + card_h + gap
            draw.line([(arrow_cx, line_y1), (arrow_cx, line_y2)], fill=theme.get("accent", (200, 90, 50)), width=2)
            draw.polygon([
                (arrow_cx - 5, line_y2 - 6),
                (arrow_cx + 5, line_y2 - 6),
                (arrow_cx, line_y2)
            ], fill=theme.get("accent", (200, 90, 50)))

        cur_y += card_h + gap


# ---------------------------------------------------------------------------
# Anthropic Archetype 2: Anti-Pattern vs. Recommended Solution
# ---------------------------------------------------------------------------
def render_anti_pattern_vs_solution_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> None:
    """Render side-by-side comparative contrast: red/coral anti-pattern box vs. clean cream/blue solution loop."""
    anti = data.get("anti_pattern") or {}
    sol = data.get("solution") or {}

    anti_title = anti.get("title") or "Multi-Agent Harness: The Org-Chart Trap"
    anti_points = anti.get("points") or [
        "Telephone Game: Severe context loss and drift between orchestrator handoffs",
        "Frankenprompts: Clashing system instructions fighting for control in shared state",
        "Unmanaged Sprawl: Complex subagent loops saturating tokens with 2x slower runtimes",
    ]

    sol_title = sol.get("title") or "Single Main Loop + Progressive Disclosure"
    sol_points = sol.get("points") or [
        "Unified Trajectory: Model writes and revises plan in a single continuous context",
        "Dynamic Skills Library: Domain procedures loaded on-demand via SKILL.md indexes",
        "Proven Velocity: Slashing token overhead & runtime up to 2x with zero handoff drift",
    ]

    col_w = (canvas_width - 120 - 40) // 2
    col_h = canvas_height - start_y - 65
    left_x = 60
    right_x = left_x + col_w + 40

    f_badge = get_font(14, bold=True)
    f_box_title = get_font(21, bold=True)
    f_bullet_title = get_font(16, bold=True)
    f_bullet_desc = get_font(14, bold=False)

    # 1. Left Card: Anti-Pattern (Coral Tint)
    draw.rounded_rectangle(
        [(left_x, start_y), (left_x + col_w, start_y + col_h)],
        radius=10,
        fill=theme.get("anti_pattern_bg", (255, 240, 238)),
        outline=theme.get("anti_pattern_border", (224, 122, 95)),
        width=2,
    )
    # Anti-pattern header pill
    draw.rounded_rectangle(
        [(left_x + 18, start_y + 18), (left_x + 220, start_y + 48)],
        radius=15,
        fill=(255, 225, 220),
        outline=theme.get("anti_pattern_border", (224, 122, 95)),
        width=1,
    )
    draw.text((left_x + 30, start_y + 24), "🛑  THE ANTI-PATTERN", fill=theme.get("anti_pattern_text", (180, 50, 30)), font=f_badge)

    # Anti-pattern title
    title_lines = wrap_text_px(anti_title, f_box_title, max_width_px=col_w - 36)
    ay = start_y + 60
    for l in title_lines[:2]:
        draw.text((left_x + 18, ay), l, fill=theme.get("title", (26, 26, 26)), font=f_box_title)
        ay += 26
    ay += 8

    # Anti-pattern bullet cards
    bullet_card_h = (col_h - (ay - start_y) - 18) // len(anti_points) - 10
    for pt in anti_points[:3]:
        parts = pt.split(":", 1)
        b_hdr = parts[0].strip()
        b_sub = parts[1].strip() if len(parts) > 1 else ""

        draw.rounded_rectangle(
            [(left_x + 18, ay), (left_x + col_w - 18, ay + bullet_card_h)],
            radius=6,
            fill=(255, 255, 255),
            outline=theme.get("anti_pattern_border", (224, 122, 95)),
            width=1,
        )
        draw.text((left_x + 30, ay + 10), f"✕  {b_hdr}", fill=theme.get("anti_pattern_text", (180, 50, 30)), font=f_bullet_title)
        if b_sub:
            sub_lines = wrap_text_px(b_sub, f_bullet_desc, max_width_px=col_w - 60)
            sy = ay + 32
            for sl in sub_lines[:2]:
                draw.text((left_x + 30, sy), sl, fill=theme.get("text", (90, 96, 106)), font=f_bullet_desc)
                sy += 18
        ay += bullet_card_h + 10

    # 2. Right Card: Solution Loop (Clean White + Blue/Sage)
    draw.rounded_rectangle(
        [(right_x, start_y), (right_x + col_w, start_y + col_h)],
        radius=10,
        fill=theme.get("card_bg", (255, 255, 255)),
        outline=theme.get("solution_border", (74, 144, 226)),
        width=2,
    )
    # Solution header pill
    draw.rounded_rectangle(
        [(right_x + 18, start_y + 18), (right_x + 280, start_y + 48)],
        radius=15,
        fill=theme.get("solution_bg", (238, 244, 255)),
        outline=theme.get("solution_border", (74, 144, 226)),
        width=1,
    )
    draw.text((right_x + 30, start_y + 24), "⚡  RECOMMENDED ARCHITECTURE", fill=theme.get("solution_text", (20, 80, 160)), font=f_badge)

    # Solution title
    stitle_lines = wrap_text_px(sol_title, f_box_title, max_width_px=col_w - 36)
    sy = start_y + 60
    for l in stitle_lines[:2]:
        draw.text((right_x + 18, sy), l, fill=theme.get("title", (26, 26, 26)), font=f_box_title)
        sy += 26
    sy += 8

    # Solution bullet cards
    for pt in sol_points[:3]:
        parts = pt.split(":", 1)
        b_hdr = parts[0].strip()
        b_sub = parts[1].strip() if len(parts) > 1 else ""

        draw.rounded_rectangle(
            [(right_x + 18, sy), (right_x + col_w - 18, sy + bullet_card_h)],
            radius=6,
            fill=theme.get("solution_bg", (238, 244, 255)),
            outline=theme.get("solution_border", (74, 144, 226)),
            width=1,
        )
        draw.text((right_x + 30, sy + 10), f"✓  {b_hdr}", fill=theme.get("accent_sage", (46, 125, 50)), font=f_bullet_title)
        if b_sub:
            sub_lines = wrap_text_px(b_sub, f_bullet_desc, max_width_px=col_w - 60)
            ssy = sy + 32
            for sl in sub_lines[:2]:
                draw.text((right_x + 30, ssy), sl, fill=theme.get("text", (90, 96, 106)), font=f_bullet_desc)
                ssy += 18
        sy += bullet_card_h + 10

    # Center VS Badge
    cx = left_x + col_w + 20
    cy = start_y + col_h // 2
    draw.ellipse([(cx - 22, cy - 22), (cx + 22, cy + 22)], fill=theme.get("bg", (251, 249, 245)), outline=theme.get("card_border", (229, 226, 220)), width=2)
    draw.text((cx - 10, cy - 10), "VS", fill=theme.get("accent", (200, 90, 50)), font=get_font(15, bold=True))


# ---------------------------------------------------------------------------
# Anthropic Archetype 3: Decision Branch Matrix
# ---------------------------------------------------------------------------
def render_decision_matrix_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> None:
    """Render architectural decision tree with evaluated condition questions and verdicts."""
    nodes = data.get("nodes") or data.get("items") or []
    if not nodes:
        nodes = [
            {
                "question": "1. Fresh-Context Verification",
                "desc": "Does the task require preventing confirmation bias? (e.g. clean slate reviewer)",
                "yes_verdict": "Retain Subagent (Fresh Context)",
                "no_verdict": "Fold into Main Loop (Skill)",
            },
            {
                "question": "2. Genuinely Parallel Async Saturation",
                "desc": "Does the task genuinely saturate concurrent execution with independent timelines?",
                "yes_verdict": "Retain Subagent (Parallel Worker)",
                "no_verdict": "Fold into Main Loop (Tool)",
            },
            {
                "question": "3. Modular Security & Permission Boundaries",
                "desc": "Does the task require strict, isolated tool access or restricted credentials?",
                "yes_verdict": "Retain Subagent (Isolated Sandbox)",
                "no_verdict": "Fold into Main Loop (Inline)",
            },
        ]

    n = min(len(nodes), 4)
    box_x = 70
    box_w = canvas_width - 140
    avail_h = canvas_height - start_y - 65
    card_h = (avail_h - (n - 1) * 16) // n
    gap = 16

    f_q = get_font(18, bold=True)
    f_desc = get_font(14, bold=False)
    f_v = get_font(13, bold=True)

    cur_y = start_y
    for i in range(n):
        node = nodes[i]
        q_text = str(node.get("question") or f"Decision Check {i+1}")
        desc_text = str(node.get("desc") or node.get("description") or "")
        yes_v = str(node.get("yes_verdict") or node.get("yes") or "Retain Subagent")
        no_v = str(node.get("no_verdict") or node.get("no") or "Fold into Main Loop")

        # Outer condition container
        draw.rounded_rectangle(
            [(box_x, cur_y), (box_x + box_w, cur_y + card_h)],
            radius=8,
            fill=theme.get("card_bg", (255, 255, 255)),
            outline=theme.get("card_border", (229, 226, 220)),
            width=1,
        )

        # Left question block
        draw.text((box_x + 20, cur_y + 14), q_text, fill=theme.get("title", (26, 26, 26)), font=f_q)
        draw.text((box_x + 20, cur_y + 40), desc_text, fill=theme.get("text", (90, 96, 106)), font=f_desc)

        # Right verdict pills
        # YES Pill in terracotta
        yes_w = max(190, len(yes_v) * 8 + 30)
        yes_x2 = box_x + box_w - 20
        yes_x1 = yes_x2 - yes_w
        yes_y1 = cur_y + 12
        yes_y2 = yes_y1 + 28
        draw.rounded_rectangle([(yes_x1, yes_y1), (yes_x2, yes_y2)], radius=14, fill=theme.get("highlight_badge", (250, 238, 230)), outline=theme.get("accent", (200, 90, 50)), width=1)
        draw.text((yes_x1 + 10, yes_y1 + 5), f"YES ➔ {yes_v}", fill=theme.get("accent", (200, 90, 50)), font=f_v)

        # NO Pill in sage green
        no_w = max(190, len(no_v) * 8 + 30)
        no_x2 = box_x + box_w - 20
        no_x1 = no_x2 - no_w
        no_y1 = cur_y + 46
        no_y2 = no_y1 + 28
        draw.rounded_rectangle([(no_x1, no_y1), (no_x2, no_y2)], radius=14, fill=theme.get("sage_bg", (240, 248, 242)), outline=theme.get("sage_border", (180, 215, 185)), width=1)
        draw.text((no_x1 + 10, no_y1 + 5), f"NO ➔ {no_v}", fill=theme.get("accent_sage", (46, 125, 50)), font=f_v)

        cur_y += card_h + gap


# ---------------------------------------------------------------------------
# Anthropic Archetype 4: Metrics & Key Takeaways Callout
# ---------------------------------------------------------------------------
def render_metrics_callout_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> None:
    """Render prominent terracotta metric figures with structured architectural takeaway cards."""
    metrics = data.get("metrics") or data.get("items") or []
    if not metrics:
        metrics = [
            {"value": ">2x", "label": "Merged PR Velocity", "desc": "Double delivery throughput with continuous loop validation"},
            {"value": "-40%", "label": "Failure Reverts", "desc": "Reduction in rollbacks despite massive AI code generation scale"},
            {"value": "90%", "label": "AI Code Generation", "desc": "Human review reserved exclusively for architectural patterns"},
        ]

    n = min(max(len(metrics), 2), 3)
    card_gap = 20
    card_w = (canvas_width - 120 - (n - 1) * card_gap) // n
    avail_h = canvas_height - start_y - 65
    metrics_h = avail_h - 96

    f_metric = get_font(52, bold=True)
    f_label = get_font(18, bold=True)
    f_desc = get_font(14, bold=False)

    for i in range(n):
        m = metrics[i]
        val = str(m.get("value") or m.get("val") or "10x")
        lbl = str(m.get("label") or m.get("title") or f"Metric {i+1}")
        desc = str(m.get("desc") or m.get("description") or "")

        cx = 60 + i * (card_w + card_gap)
        draw.rounded_rectangle(
            [(cx, start_y), (cx + card_w, start_y + metrics_h)],
            radius=10,
            fill=theme.get("card_bg", (255, 255, 255)),
            outline=theme.get("card_border", (229, 226, 220)),
            width=1,
        )

        # Huge metric number in terracotta
        draw.text((cx + 20, start_y + 18), val, fill=theme.get("accent", (200, 90, 50)), font=f_metric)

        # Metric label
        draw.text((cx + 20, start_y + 84), lbl, fill=theme.get("title", (26, 26, 26)), font=f_label)

        # Description
        desc_lines = wrap_text_px(desc, f_desc, max_width_px=card_w - 40)
        dy = start_y + 116
        for dl in desc_lines[:3]:
            draw.text((cx + 20, dy), dl, fill=theme.get("text", (90, 96, 106)), font=f_desc)
            dy += 20

    # Bottom takeaway summary banner spanning full width
    banner_y = start_y + metrics_h + 16
    banner_h = avail_h - metrics_h - 16
    draw.rounded_rectangle(
        [(60, banner_y), (canvas_width - 60, banner_y + banner_h)],
        radius=8,
        fill=theme.get("card_bg", (255, 255, 255)),
        outline=theme.get("card_border", (229, 226, 220)),
        width=1,
    )
    # Terracotta accent bar on left of summary banner
    draw.rounded_rectangle([(60, banner_y), (66, banner_y + banner_h)], radius=2, fill=theme.get("accent", (200, 90, 50)))

    draw.text(
        (82, banner_y + 14),
        "💡  ARCHITECTURAL TAKEAWAY: Moving from terminal gates to continuous, integrated loops eliminates handoff drift and accelerates delivery.",
        fill=theme.get("title", (26, 26, 26)),
        font=get_font(15, bold=True),
    )


# ---------------------------------------------------------------------------
# Legacy Renderers (preserved for full backward compatibility)
# ---------------------------------------------------------------------------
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

    count = min(len(items), 4)
    card_gap = 24
    card_w = (WIDTH - 120 - (count - 1) * card_gap) // count
    card_h = HEIGHT - start_y - 72

    f_val = get_font(48, bold=True)
    f_lbl = get_font(20, bold=True)
    f_desc = get_font(15, bold=False)

    for i in range(count):
        item = items[i]
        x1 = 60 + i * (card_w + card_gap)
        x2 = x1 + card_w
        y1 = start_y
        y2 = y1 + card_h

        draw.rounded_rectangle([(x1, y1), (x2, y2)], radius=12, fill=theme["card_bg"], outline=theme["card_border"], width=1)
        val = str(item.get("value") or item.get("val") or "10x")
        draw.text((x1 + 24, y1 + 24), val, fill=theme["accent"], font=f_val)

        lbl = str(item.get("label") or item.get("title") or f"Pillar {i+1}")
        lbl_lines = wrap_text_px(lbl, f_lbl, max_width_px=card_w - 48)
        cur_y = y1 + 92
        for l in lbl_lines[:2]:
            draw.text((x1 + 24, cur_y), l, fill=theme["title"], font=f_lbl)
            cur_y += 26

        desc = str(item.get("description") or item.get("desc") or "")
        if desc:
            desc_lines = wrap_text_px(desc, f_desc, max_width_px=card_w - 48)
            cur_y += 10
            for dl in desc_lines[:3]:
                draw.text((x1 + 24, cur_y), dl, fill=theme["text"], font=f_desc)
                cur_y += 20


def render_process_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
) -> None:
    """Render 3 to 5 progressive step cards with arrows connecting them."""
    items = data.get("items") or []
    if not items:
        items = [
            {"step": "01", "label": "Ingestion", "description": "Extract raw content and audio"},
            {"step": "02", "label": "Repurposing", "description": "Synthesize blogs and carousels"},
            {"step": "03", "label": "Distribution", "description": "Schedule cross-platform posting"},
        ]

    count = min(len(items), 5)
    arrow_w = 28
    total_arrows_w = (count - 1) * arrow_w
    avail_w = WIDTH - 120 - total_arrows_w - 30
    card_w = avail_w // count
    card_h = HEIGHT - start_y - 72

    f_step = get_font(22, bold=True)
    f_lbl = get_font(19, bold=True)
    f_desc = get_font(14, bold=False)
    f_arrow = get_font(26, bold=True)

    cur_x = 60
    for i in range(count):
        item = items[i]
        x1 = cur_x
        x2 = x1 + card_w
        y1 = start_y
        y2 = y1 + card_h

        draw.rounded_rectangle([(x1, y1), (x2, y2)], radius=12, fill=theme["card_bg"], outline=theme["card_border"], width=1)
        step_num = str(item.get("step") or f"{i+1:02d}")
        draw.rounded_rectangle([(x1 + 20, y1 + 20), (x1 + 68, y1 + 56)], radius=8, fill=theme.get("highlight_badge", (250, 238, 230)))
        draw.text((x1 + 28, y1 + 24), step_num, fill=theme["accent"], font=f_step)

        lbl = str(item.get("label") or item.get("title") or f"Phase {i+1}")
        lbl_lines = wrap_text_px(lbl, f_lbl, max_width_px=card_w - 40)
        cy = y1 + 72
        for l in lbl_lines[:2]:
            draw.text((x1 + 20, cy), l, fill=theme["title"], font=f_lbl)
            cy += 24

        desc = str(item.get("description") or item.get("desc") or "")
        if desc:
            desc_lines = wrap_text_px(desc, f_desc, max_width_px=card_w - 40)
            cy += 8
            for dl in desc_lines[:3]:
                draw.text((x1 + 20, cy), dl, fill=theme["text"], font=f_desc)
                cy += 18

        cur_x += card_w
        if i < count - 1:
            arrow_cx = cur_x + arrow_w // 2
            draw.text((arrow_cx - 6, y1 + card_h // 2 - 16), "➔", fill=theme["accent"], font=f_arrow)
            cur_x += arrow_w + 10


def render_comparison_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
) -> None:
    """Render a structured Before vs After or Traditional vs Modern comparison card."""
    items = data.get("items") or []
    if not items:
        items = [
            {"label": "Manual Production", "value": "Fragmented, takes 6+ hours per post"},
            {"label": "Autumn Repurposing", "value": "Unified, multi-platform in 10 minutes"},
        ]

    half_w = (WIDTH - 120 - 32) // 2
    card_h = HEIGHT - start_y - 72

    f_side_title = get_font(22, bold=True)
    f_side_label = get_font(18, bold=True)
    f_side_desc = get_font(15, bold=False)

    # Left card (Traditional / Before)
    x1 = 60
    draw.rounded_rectangle([(x1, start_y), (x1 + half_w, start_y + card_h)], radius=12, fill=theme.get("anti_pattern_bg", (255, 240, 238)), outline=theme.get("anti_pattern_border", (224, 122, 95)), width=1)
    draw.text((x1 + 24, start_y + 24), "TRADITIONAL APPROACH", fill=theme.get("anti_pattern_text", (180, 50, 30)), font=f_side_title)
    draw.line([(x1 + 24, start_y + 58), (x1 + half_w - 24, start_y + 58)], fill=theme.get("anti_pattern_border", (224, 122, 95)), width=1)

    cy = start_y + 76
    for itm in items[:3]:
        lbl = str(itm.get("label") or "Friction Point")
        val = str(itm.get("value") or itm.get("description") or "")
        draw.text((x1 + 24, cy), f"✕  {lbl}", fill=theme["title"], font=f_side_label)
        cy += 26
        for vl in wrap_text_px(val, f_side_desc, max_width_px=half_w - 48)[:2]:
            draw.text((x1 + 44, cy), vl, fill=theme["text"], font=f_side_desc)
            cy += 20
        cy += 14

    # Right card (Autumn Modern Solution)
    x2 = x1 + half_w + 32
    draw.rounded_rectangle([(x2, start_y), (x2 + half_w, start_y + card_h)], radius=12, fill=theme["card_bg"], outline=theme["accent"], width=2)
    draw.text((x2 + 24, start_y + 24), "MODERN ARCHITECTURE", fill=theme["accent"], font=f_side_title)
    draw.line([(x2 + 24, start_y + 58), (x2 + half_w - 24, start_y + 58)], fill=theme["card_border"], width=1)

    cy = start_y + 76
    for itm in (items[1:] + items[:1])[:3]:
        lbl = str(itm.get("label") or "Autonomous System")
        val = str(itm.get("value") or itm.get("description") or "")
        draw.text((x2 + 24, cy), f"✓  {lbl}", fill=theme["accent"], font=f_side_label)
        cy += 26
        for vl in wrap_text_px(val, f_side_desc, max_width_px=half_w - 48)[:2]:
            draw.text((x2 + 44, cy), vl, fill=theme["text"], font=f_side_desc)
            cy += 20
        cy += 14


def render_takeaway_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
) -> None:
    """Render executive summary takeaway card."""
    items = data.get("items") or []
    if not items:
        items = [
            {"label": "Core Mechanism", "description": "Single-loop execution without context degradation."},
            {"label": "Implementation", "description": "Progressive skill loading via filesystem indexes."},
            {"label": "Measurable ROI", "description": "Double output with 40% reduction in review reverts."},
        ]

    card_h = HEIGHT - start_y - 72
    left_w = 400
    right_x = 60 + left_w + 32
    right_w = WIDTH - right_x - 60

    f_core_title = get_font(26, bold=True)
    f_core_desc = get_font(16, bold=False)
    f_item_title = get_font(20, bold=True)
    f_item_desc = get_font(15, bold=False)

    # Left Hero Box
    draw.rounded_rectangle([(60, start_y), (60 + left_w, start_y + card_h)], radius=12, fill=theme.get("highlight_badge", (250, 238, 230)), outline=theme["accent"], width=2)
    draw.text((88, start_y + 36), "EXECUTIVE\nSUMMARY", fill=theme["accent"], font=f_core_title)
    draw.line([(88, start_y + 114), (60 + left_w - 28, start_y + 114)], fill=theme["accent"], width=2)

    t_text = str(data.get("caption") or "Architectural takeaways synthesized from production workload telemetry.")
    ty = start_y + 130
    for tl in wrap_text_px(t_text, f_core_desc, max_width_px=left_w - 56)[:6]:
        draw.text((88, ty), tl, fill=theme["title"], font=f_core_desc)
        ty += 24

    # Right Items
    ry = start_y + 8
    for i, itm in enumerate(items[:3], start=1):
        draw.rounded_rectangle([(right_x, ry), (right_x + 36, ry + 36)], radius=18, fill=theme["accent"])
        draw.text((right_x + 13, ry + 6), str(i), fill=(255, 255, 255), font=get_font(16, bold=True))

        lbl = str(itm.get("label") or itm.get("title") or f"Takeaway {i}")
        desc = str(itm.get("description") or itm.get("value") or "")

        draw.text((right_x + 52, ry + 6), lbl, fill=theme["title"], font=f_item_title)
        ry += 40

        for dline in wrap_text_px(desc, f_item_desc, max_width_px=right_w - 52)[:2]:
            draw.text((right_x + 52, ry), dline, fill=theme["text"], font=f_item_desc)
            ry += 24
        ry += 18


# ---------------------------------------------------------------------------
# Primary Dispatcher
# ---------------------------------------------------------------------------
def render_infographic(
    job_id: str,
    index: int = 1,
    infog_type: str = "takeaway",
    title: str = "Key Concept",
    caption: str = "",
    items: Optional[List[Dict[str, Any]]] = None,
    template: str = "classic",
    method: str = "code_rendered",
    layers: Optional[List[Dict[str, Any]]] = None,
    anti_pattern: Optional[Dict[str, Any]] = None,
    solution: Optional[Dict[str, Any]] = None,
    nodes: Optional[List[Dict[str, Any]]] = None,
    metrics: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """Render a landscape infographic image matching Anthropic research aesthetics."""
    infog_type = (infog_type or "takeaway").lower().strip()
    valid_types = {
        "pipeline", "anti_pattern_vs_solution", "decision_matrix", "metrics_callout",
        "stats", "process", "comparison", "takeaway",
    }
    if infog_type not in valid_types:
        infog_type = "takeaway"

    # Default to Anthropic Theme
    theme = ANTHROPIC_THEME
    brand = get_brand_settings()

    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    out_file = job_dir / f"infographic_{index:02d}.png"

    # Dynamic Height: Multi-layer pipelines with >4 layers expand to 800px
    canvas_w = WIDTH
    canvas_h = HEIGHT
    active_layers = layers or items or []
    if infog_type == "pipeline" and len(active_layers) > 4:
        canvas_h = 800

    # Hybrid AI method
    if method == "ai":
        try:
            import httpx
            prompt = f"Anthropic research diagram for {title}, {caption}, warm sand background, clean technical nodes"
            encoded_prompt = urllib.parse.quote(prompt)
            url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width={canvas_w}&height={canvas_h}&nologo=true"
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
    img = Image.new("RGB", (canvas_w, canvas_h), color=theme["bg"])
    draw = ImageDraw.Draw(img)

    start_y = _draw_header_and_footer(draw, title, caption, infog_type, theme, brand, canvas_width=canvas_w, canvas_height=canvas_h)
    data = {
        "title": title,
        "caption": caption,
        "items": items or [],
        "layers": layers or items or [],
        "anti_pattern": anti_pattern or {},
        "solution": solution or {},
        "nodes": nodes or items or [],
        "metrics": metrics or items or [],
    }

    # Dispatch to archetype
    if infog_type == "pipeline":
        render_pipeline_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "anti_pattern_vs_solution":
        render_anti_pattern_vs_solution_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "decision_matrix":
        render_decision_matrix_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "metrics_callout":
        render_metrics_callout_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    # Legacy types
    elif infog_type == "stats":
        render_stats_infographic(draw, data, theme, start_y)
    elif infog_type == "process":
        render_process_infographic(draw, data, theme, start_y)
    elif infog_type == "comparison":
        render_comparison_infographic(draw, data, theme, start_y)
    else:
        render_takeaway_infographic(draw, data, theme, start_y)

    img.save(str(out_file), "PNG")
    return str(out_file.resolve())
