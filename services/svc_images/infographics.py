"""High-resolution code-rendered and hybrid infographic generator for Autumn blogs matching Anthropic aesthetic."""

import json
import logging
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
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
# Modern Data 101 Systems Archetype 1: Layered Architecture Stack
# ---------------------------------------------------------------------------
def render_layered_architecture_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> None:
    """Render multi-tier decoupled systems architecture stack (inspired by Modern Data 101)."""
    tiers = data.get("tiers") or data.get("layers") or data.get("items") or []
    if not tiers:
        tiers = [
            {
                "name": "Cognitive & Context Layer",
                "role": "Where meaning is defined & capabilities are typed",
                "badge": "SEMANTIC PLANE",
                "components": ["Typed Tools", "Ground-Truth Resources", "Prompt Templates", "Schema Contracts"],
            },
            {
                "name": "Protocol & Orchestration Boundary",
                "role": "Standardized interaction surface & dynamic discovery",
                "badge": "INTEROP INTERFACE",
                "components": ["JSON-RPC Handshake", "Capability Negotiation", "State Synchronizer"],
            },
            {
                "name": "Transport & Infrastructure Layer",
                "role": "Where authentication, network channels, and security reside",
                "badge": "PHYSICAL PIPE",
                "components": ["HTTP / SSE", "Stdio Pipes", "TLS / OAuth2", "Audit Logging"],
            },
        ]
    n = min(len(tiers), 4)
    box_x = 70
    box_w = canvas_width - 140
    avail_h = canvas_height - start_y - 65
    gap = 14
    card_h = (avail_h - (n - 1) * gap) // n

    f_badge = get_font(12, bold=True)
    f_name = get_font(18, bold=True)
    f_role = get_font(13, bold=False)
    f_chip = get_font(12, bold=True)

    cur_y = start_y
    for i in range(n):
        tier = tiers[i]
        name = str(tier.get("name") or tier.get("title") or f"Tier {i+1}")
        role = str(tier.get("role") or tier.get("desc") or tier.get("description") or "")
        badge = str(tier.get("badge") or f"PLANE {i+1}").upper()
        raw_components = tier.get("components") or tier.get("items") or []
        components = [str(c.get("name") if isinstance(c, dict) else c) for c in raw_components]
        if not components:
            components = ["Core Contracts", "Typed Interfaces", "Security Perimeter"]

        # Main tier card container
        draw.rounded_rectangle(
            [(box_x, cur_y), (box_x + box_w, cur_y + card_h)],
            radius=8,
            fill=theme.get("card_bg", (255, 255, 255)),
            outline=theme.get("card_border", (229, 226, 220)),
            width=1,
        )
        # Left accent stripe
        stripe_color = theme.get("accent", (200, 90, 50)) if i == 0 else (theme.get("solution_border", (74, 144, 226)) if i == 1 else theme.get("brand", (140, 149, 160)))
        draw.rounded_rectangle([(box_x, cur_y), (box_x + 6, cur_y + card_h)], radius=3, fill=stripe_color)

        # Left identity: badge
        badge_w = len(badge) * 7 + 18
        badge_bg = theme.get("highlight_badge", (250, 238, 230)) if i == 0 else theme.get("solution_bg", (238, 244, 255))
        draw.rounded_rectangle(
            [(box_x + 20, cur_y + 12), (box_x + 20 + badge_w, cur_y + 32)],
            radius=10,
            fill=badge_bg,
            outline=stripe_color,
            width=1,
        )
        draw.text((box_x + 29, cur_y + 15), badge, fill=stripe_color, font=f_badge)

        # Tier title
        draw.text((box_x + 20, cur_y + 38), name, fill=theme.get("title", (26, 26, 26)), font=f_name)
        # Tier role
        if role:
            role_lines = wrap_text_px(role, f_role, max_width_px=380)
            draw.text((box_x + 20, cur_y + 64), role_lines[0], fill=theme.get("text", (90, 96, 106)), font=f_role)

        # Right side: Component Chips
        chips_area_x = box_x + 430
        chip_x = chips_area_x
        chip_y = cur_y + (card_h - 30) // 2
        for comp in components[:4]:
            comp_w = len(comp) * 8 + 24
            if chip_x + comp_w > box_x + box_w - 16:
                break
            draw.rounded_rectangle(
                [(chip_x, chip_y), (chip_x + comp_w, chip_y + 30)],
                radius=15,
                fill=theme.get("bg", (251, 249, 245)),
                outline=theme.get("card_border", (229, 226, 220)),
                width=1,
            )
            draw.text((chip_x + 12, chip_y + 7), comp, fill=theme.get("title", (26, 26, 26)), font=f_chip)
            chip_x += comp_w + 10

        # Vertical connector to next tier below
        if i < n - 1:
            arrow_cx = box_x + box_w // 2
            line_y1 = cur_y + card_h
            line_y2 = cur_y + card_h + gap
            draw.line([(arrow_cx, line_y1), (arrow_cx, line_y2)], fill=theme.get("accent", (200, 90, 50)), width=2)
            draw.polygon([
                (arrow_cx - 4, line_y2 - 5),
                (arrow_cx + 4, line_y2 - 5),
                (arrow_cx, line_y2)
            ], fill=theme.get("accent", (200, 90, 50)))

        cur_y += card_h + gap


# ---------------------------------------------------------------------------
# Modern Data 101 Systems Archetype 2: Closed Feedback Flywheel Loop
# ---------------------------------------------------------------------------
def render_flywheel_loop_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> None:
    """Render closed continuous feedback flywheel loop (inspired by Modern Data 101)."""
    nodes = data.get("nodes") or data.get("items") or []
    if not nodes or len(nodes) < 4:
        nodes = [
            {"step": "01", "name": "Governed Asset Production", "desc": "Typed data products with versioned contracts and quality gates"},
            {"step": "02", "name": "Contextual Grounding", "desc": "Real-time context, schema catalogs, and resource discovery via MCP"},
            {"step": "03", "name": "Autonomous Execution", "desc": "Agentic tool invocation, bounded mutators, and decision trajectories"},
            {"step": "04", "name": "Evaluation & Telemetry", "desc": "Execution auditing, feedback capture, and continuous platform refinement"},
        ]

    box_x = 70
    box_w = canvas_width - 140
    avail_h = canvas_height - start_y - 65
    center_hub_w = 200
    card_w = (box_w - center_hub_w) // 2
    card_h = (avail_h - 40) // 2

    f_step = get_font(15, bold=True)
    f_name = get_font(18, bold=True)
    f_desc = get_font(13, bold=False)
    f_hub_title = get_font(15, bold=True)
    f_hub_sub = get_font(12, bold=False)

    top_y = start_y
    bot_y = start_y + card_h + 40
    left_x = box_x
    right_x = box_x + card_w + center_hub_w

    positions = [
        (left_x, top_y),     # 01 Top-Left
        (right_x, top_y),    # 02 Top-Right
        (right_x, bot_y),    # 03 Bottom-Right
        (left_x, bot_y),     # 04 Bottom-Left
    ]

    for i in range(4):
        node = nodes[i]
        px, py = positions[i]
        step_num = str(node.get("step") or f"{i+1:02d}")
        name = str(node.get("name") or node.get("title") or f"Step {i+1}")
        desc = str(node.get("desc") or node.get("description") or "")

        # Draw card container
        draw.rounded_rectangle(
            [(px, py), (px + card_w, py + card_h)],
            radius=8,
            fill=theme.get("card_bg", (255, 255, 255)),
            outline=theme.get("card_border", (229, 226, 220)),
            width=1,
        )

        # Step badge pill
        draw.rounded_rectangle(
            [(px + 16, py + 14), (px + 62, py + 38)],
            radius=6,
            fill=theme.get("highlight_badge", (250, 238, 230)),
            outline=theme.get("accent", (200, 90, 50)),
            width=1,
        )
        draw.text((px + 24, py + 17), step_num, fill=theme.get("accent", (200, 90, 50)), font=f_step)

        # Node name
        name_lines = wrap_text_px(name, f_name, max_width_px=card_w - 90)
        draw.text((px + 74, py + 16), name_lines[0], fill=theme.get("title", (26, 26, 26)), font=f_name)

        # Node description
        desc_lines = wrap_text_px(desc, f_desc, max_width_px=card_w - 32)
        dy = py + 50
        for dl in desc_lines[:3]:
            draw.text((px + 16, dy), dl, fill=theme.get("text", (90, 96, 106)), font=f_desc)
            dy += 19

    # Center Hub Badge
    cx = box_x + box_w // 2
    cy = start_y + avail_h // 2
    draw.rounded_rectangle(
        [(cx - 85, cy - 44), (cx + 85, cy + 44)],
        radius=14,
        fill=theme.get("highlight_badge", (250, 238, 230)),
        outline=theme.get("accent", (200, 90, 50)),
        width=2,
    )
    center_label = str(data.get("center_label") or "THE INTERLOCK\nFEEDBACK LOOP")
    c_lines = center_label.split("\n")
    if len(c_lines) == 1:
        draw.text((cx - 70, cy - 10), c_lines[0], fill=theme.get("accent", (200, 90, 50)), font=f_hub_title)
    else:
        draw.text((cx - 68, cy - 18), c_lines[0], fill=theme.get("accent", (200, 90, 50)), font=f_hub_title)
        draw.text((cx - 62, cy + 4), c_lines[1], fill=theme.get("title", (26, 26, 26)), font=f_hub_sub)

    # Connecting directional arrows between nodes
    arrow_color = theme.get("accent", (200, 90, 50))
    # 01 -> 02 (Top arrow rightward)
    t_y = top_y + card_h // 2
    draw.line([(left_x + card_w, t_y), (right_x, t_y)], fill=arrow_color, width=2)
    draw.polygon([(right_x - 8, t_y - 5), (right_x - 8, t_y + 5), (right_x, t_y)], fill=arrow_color)

    # 02 -> 03 (Right arrow downward)
    r_x = right_x + card_w // 2
    draw.line([(r_x, top_y + card_h), (r_x, bot_y)], fill=arrow_color, width=2)
    draw.polygon([(r_x - 5, bot_y - 8), (r_x + 5, bot_y - 8), (r_x, bot_y)], fill=arrow_color)

    # 03 -> 04 (Bottom arrow leftward)
    b_y = bot_y + card_h // 2
    draw.line([(right_x, b_y), (left_x + card_w, b_y)], fill=arrow_color, width=2)
    draw.polygon([(left_x + card_w + 8, b_y - 5), (left_x + card_w + 8, b_y + 5), (left_x + card_w, b_y)], fill=arrow_color)

    # 04 -> 01 (Left arrow upward)
    l_x = left_x + card_w // 2
    draw.line([(l_x, bot_y), (l_x, top_y + card_h)], fill=arrow_color, width=2)
    draw.polygon([(l_x - 5, top_y + card_h + 8), (l_x + 5, top_y + card_h + 8), (l_x, top_y + card_h)], fill=arrow_color)


# ---------------------------------------------------------------------------
# Modern Data 101 Systems Archetype 3: Three Orthogonal Primitives Grid
# ---------------------------------------------------------------------------
def render_primitives_grid_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> None:
    """Render three vertical orthogonal architectural pillars on a unified foundation (Modern Data 101)."""
    pillars = data.get("pillars") or data.get("items") or []
    if not pillars or len(pillars) < 3:
        pillars = [
            {
                "pill": "ACTION SURFACE",
                "title": "1. Tools (Verbs)",
                "subtitle": "Executable capabilities that mutably affect the external world",
                "items": ["Database write mutations", "External API requests", "Subagent task spawning", "File system writes"],
            },
            {
                "pill": "GROUND TRUTH",
                "title": "2. Resources (Nouns)",
                "subtitle": "Passive read-only contextual ground truth for reasoning",
                "items": ["Schema definitions", "System telemetry logs", "Knowledge base vaults", "Live transcript context"],
            },
            {
                "pill": "WORKFLOW TEMPLATES",
                "title": "3. Prompts (Guides)",
                "subtitle": "Structured intent guiding tool and resource composition",
                "items": ["Reflection loops", "Dynamic Skills indexes", "Security policy gates", "Domain heuristics"],
            },
        ]

    box_x = 70
    box_w = canvas_width - 140
    avail_h = canvas_height - start_y - 65
    foundation_h = 42
    pillar_h = avail_h - foundation_h - 14
    gap = 20
    card_w = (box_w - 2 * gap) // 3

    f_badge = get_font(12, bold=True)
    f_title = get_font(18, bold=True)
    f_sub = get_font(13, bold=False)
    f_bullet = get_font(13, bold=False)
    f_found = get_font(14, bold=True)

    colors = [
        theme.get("accent", (200, 90, 50)),
        theme.get("solution_border", (74, 144, 226)),
        theme.get("accent_sage", (46, 125, 50)),
    ]
    bg_tints = [
        theme.get("highlight_badge", (250, 238, 230)),
        theme.get("solution_bg", (238, 244, 255)),
        theme.get("sage_bg", (240, 248, 242)),
    ]

    for i in range(3):
        p = pillars[i]
        pill_text = str(p.get("pill") or f"PRIMITIVE 0{i+1}").upper()
        title = str(p.get("title") or f"Pillar {i+1}")
        sub = str(p.get("subtitle") or p.get("desc") or "")
        raw_items = p.get("items") or []
        items = [str(x) for x in raw_items]

        px = box_x + i * (card_w + gap)

        # Card container
        draw.rounded_rectangle(
            [(px, start_y), (px + card_w, start_y + pillar_h)],
            radius=8,
            fill=theme.get("card_bg", (255, 255, 255)),
            outline=theme.get("card_border", (229, 226, 220)),
            width=1,
        )

        # Top Category Pill
        badge_w = len(pill_text) * 7 + 18
        draw.rounded_rectangle(
            [(px + 16, start_y + 16), (px + 16 + badge_w, start_y + 36)],
            radius=10,
            fill=bg_tints[i],
            outline=colors[i],
            width=1,
        )
        draw.text((px + 25, start_y + 19), pill_text, fill=colors[i], font=f_badge)

        # Pillar Title
        draw.text((px + 16, start_y + 44), title, fill=theme.get("title", (26, 26, 26)), font=f_title)

        # Subtitle
        if sub:
            sub_lines = wrap_text_px(sub, f_sub, max_width_px=card_w - 32)
            sy = start_y + 70
            for sl in sub_lines[:2]:
                draw.text((px + 16, sy), sl, fill=theme.get("text", (90, 96, 106)), font=f_sub)
                sy += 18
        else:
            sy = start_y + 70

        # Separator line
        sy += 8
        draw.line([(px + 16, sy), (px + card_w - 16, sy)], fill=theme.get("card_border", (229, 226, 220)), width=1)
        sy += 12

        # Bullet items
        for itm in items[:4]:
            draw.text((px + 16, sy), "✓", fill=colors[i], font=f_title)
            itm_lines = wrap_text_px(itm, f_bullet, max_width_px=card_w - 44)
            for il in itm_lines[:2]:
                draw.text((px + 34, sy + 1), il, fill=theme.get("title", (26, 26, 26)), font=f_bullet)
                sy += 20
            sy += 6

    # Bottom Foundation Substrate Platform
    found_y = start_y + pillar_h + 14
    draw.rounded_rectangle(
        [(box_x, found_y), (box_x + box_w, found_y + foundation_h)],
        radius=8,
        fill=theme.get("highlight_badge", (250, 238, 230)),
        outline=theme.get("accent", (200, 90, 50)),
        width=1,
    )
    found_text = str(data.get("foundation_label") or "⚡  UNIFIED COMPOSABILITY & PROTOCOL SURFACE  •  SEPARATING CONCERNS TO SCALE INTELLIGENCE")
    draw.text((box_x + 24, found_y + 12), found_text, fill=theme.get("accent", (200, 90, 50)), font=f_found)


# ---------------------------------------------------------------------------
# Modern Data 101 Systems Archetype 4: Hub-and-Spoke Topology
# ---------------------------------------------------------------------------
def render_hub_and_spoke_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> None:
    """Render hub-and-spoke topology eliminating point-to-point chaos (Modern Data 101)."""
    raw_inputs = data.get("inputs") or [
        {"name": "Production Databases", "type": "SQL / Warehouses"},
        {"name": "REST & Microservice APIs", "type": "Network Services"},
        {"name": "Local Files & Vaults", "type": "Knowledge Repos"},
    ]
    raw_outputs = data.get("outputs") or [
        {"name": "Autonomous Agents", "type": "Execution Trajectories"},
        {"name": "BI & Analytics Panels", "type": "Human Decision Panels"},
        {"name": "Scheduled Pipelines", "type": "Automation Jobs"},
    ]
    hub_data = data.get("hub") or {
        "title": "MODEL CONTEXT PROTOCOL (MCP)",
        "subtitle": "Decoupled Semantic Surface",
        "badge": "UNIFIED PROTOCOL HUB",
    }

    box_x = 70
    box_w = canvas_width - 140
    avail_h = canvas_height - start_y - 65

    col_w = 260
    hub_w = 380
    gap = (box_w - 2 * col_w - hub_w) // 2

    left_x = box_x
    hub_x = left_x + col_w + gap
    right_x = hub_x + hub_w + gap

    f_badge = get_font(12, bold=True)
    f_card_title = get_font(15, bold=True)
    f_card_sub = get_font(12, bold=False)
    f_hub_title = get_font(18, bold=True)
    f_hub_sub = get_font(13, bold=False)
    f_hub_bullet = get_font(13, bold=True)

    n_items = 3
    card_gap = 14
    side_card_h = (avail_h - (n_items - 1) * card_gap) // n_items

    # 1. Left Input Cards
    for i in range(min(len(raw_inputs), 3)):
        inp = raw_inputs[i]
        cy = start_y + i * (side_card_h + card_gap)
        draw.rounded_rectangle(
            [(left_x, cy), (left_x + col_w, cy + side_card_h)],
            radius=8,
            fill=theme.get("card_bg", (255, 255, 255)),
            outline=theme.get("card_border", (229, 226, 220)),
            width=1,
        )
        draw.text((left_x + 14, cy + 12), str(inp.get("name")), fill=theme.get("title", (26, 26, 26)), font=f_card_title)
        draw.text((left_x + 14, cy + 34), str(inp.get("type")), fill=theme.get("text", (90, 96, 106)), font=f_card_sub)

        # Connector to center hub
        line_y = cy + side_card_h // 2
        draw.line([(left_x + col_w, line_y), (hub_x, line_y)], fill=theme.get("accent", (200, 90, 50)), width=2)
        draw.polygon([(hub_x - 6, line_y - 4), (hub_x - 6, line_y + 4), (hub_x, line_y)], fill=theme.get("accent", (200, 90, 50)))

    # 2. Center Standard Hub Card
    draw.rounded_rectangle(
        [(hub_x, start_y), (hub_x + hub_w, start_y + avail_h)],
        radius=12,
        fill=theme.get("highlight_badge", (250, 238, 230)),
        outline=theme.get("accent", (200, 90, 50)),
        width=2,
    )
    # Hub Badge
    hub_badge = str(hub_data.get("badge") or "UNIFIED PROTOCOL HUB").upper()
    badge_w = len(hub_badge) * 7 + 20
    draw.rounded_rectangle(
        [(hub_x + 20, start_y + 20), (hub_x + 20 + badge_w, start_y + 42)],
        radius=11,
        fill=(255, 255, 255),
        outline=theme.get("accent", (200, 90, 50)),
        width=1,
    )
    draw.text((hub_x + 30, start_y + 24), hub_badge, fill=theme.get("accent", (200, 90, 50)), font=f_badge)

    # Hub Title & Subtitle
    draw.text((hub_x + 20, start_y + 54), str(hub_data.get("title")), fill=theme.get("title", (26, 26, 26)), font=f_hub_title)
    draw.text((hub_x + 20, start_y + 82), str(hub_data.get("subtitle")), fill=theme.get("text", (90, 96, 106)), font=f_hub_sub)
    draw.line([(hub_x + 20, start_y + 106), (hub_x + hub_w - 20, start_y + 106)], fill=theme.get("accent", (200, 90, 50)), width=1)

    # Hub Capabilities
    hub_bullets = [
        "✓  Typed Tool Schemas & Verbs",
        "✓  Ground-Truth Resource Nouns",
        "✓  Dynamic Capability Discovery",
        "✓  Transport-Agnostic Isolation",
        "✓  Granular Security Boundaries",
    ]
    hy = start_y + 120
    for hb in hub_bullets:
        draw.text((hub_x + 20, hy), hb, fill=theme.get("title", (26, 26, 26)), font=f_hub_bullet)
        hy += 34

    # 3. Right Output Cards
    for i in range(min(len(raw_outputs), 3)):
        outp = raw_outputs[i]
        cy = start_y + i * (side_card_h + card_gap)
        draw.rounded_rectangle(
            [(right_x, cy), (right_x + col_w, cy + side_card_h)],
            radius=8,
            fill=theme.get("card_bg", (255, 255, 255)),
            outline=theme.get("solution_border", (74, 144, 226)),
            width=1,
        )
        draw.text((right_x + 14, cy + 12), str(outp.get("name")), fill=theme.get("title", (26, 26, 26)), font=f_card_title)
        draw.text((right_x + 14, cy + 34), str(outp.get("type")), fill=theme.get("text", (90, 96, 106)), font=f_card_sub)

        # Connector from center hub to right card
        line_y = cy + side_card_h // 2
        draw.line([(hub_x + hub_w, line_y), (right_x, line_y)], fill=theme.get("solution_border", (74, 144, 226)), width=2)
        draw.polygon([(right_x - 6, line_y - 4), (right_x - 6, line_y + 4), (right_x, line_y)], fill=theme.get("solution_border", (74, 144, 226)))


# ---------------------------------------------------------------------------
# Modern Data 101 Systems Archetype 5: Evolution & Maturity Roadmap
# ---------------------------------------------------------------------------
def render_evolution_roadmap_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> None:
    """Render linear maturity progression roadmap (inspired by Modern Data 101)."""
    stages = data.get("stages") or data.get("items") or []
    if not stages or len(stages) < 4:
        stages = [
            {"phase": "PHASE 01", "title": "Fragile Pipelines", "desc": "Brittle point-to-point ETL with unmanaged context drift", "tag": "LEGACY", "status": "warning"},
            {"phase": "PHASE 02", "title": "Data Products", "desc": "Bounded, reusable economic units unified by outcome", "tag": "PURPOSE UNITS", "status": "neutral"},
            {"phase": "PHASE 03", "title": "Developer Platform", "desc": "Industrialized production, cataloging, and security gates", "tag": "GOVERNED", "status": "neutral"},
            {"phase": "PHASE 04", "title": "Programmable Surfaces", "desc": "Autonomous agents reasoning over standardized protocols", "tag": "AUTONOMOUS", "status": "success"},
        ]

    n = min(len(stages), 4)
    box_x = 70
    box_w = canvas_width - 140
    avail_h = canvas_height - start_y - 65
    banner_h = 42
    card_h = avail_h - banner_h - 14
    arrow_w = 26
    card_w = (box_w - (n - 1) * arrow_w) // n

    f_phase = get_font(12, bold=True)
    f_tag = get_font(11, bold=True)
    f_title = get_font(17, bold=True)
    f_desc = get_font(13, bold=False)
    f_arrow = get_font(22, bold=True)
    f_banner = get_font(14, bold=True)

    cur_x = box_x
    for i in range(n):
        stg = stages[i]
        phase = str(stg.get("phase") or f"PHASE {i+1:02d}").upper()
        title = str(stg.get("title") or f"Stage {i+1}")
        desc = str(stg.get("desc") or stg.get("description") or "")
        tag = str(stg.get("tag") or "STEP").upper()
        status = str(stg.get("status") or ("warning" if i == 0 else ("success" if i == n-1 else "neutral"))).lower()

        if status == "warning":
            bg_col = theme.get("anti_pattern_bg", (255, 240, 238))
            border_col = theme.get("anti_pattern_border", (224, 122, 95))
            text_col = theme.get("anti_pattern_text", (180, 50, 30))
        elif status == "success":
            bg_col = theme.get("sage_bg", (240, 248, 242))
            border_col = theme.get("sage_border", (180, 215, 185))
            text_col = theme.get("accent_sage", (46, 125, 50))
        else:
            bg_col = theme.get("card_bg", (255, 255, 255))
            border_col = theme.get("card_border", (229, 226, 220))
            text_col = theme.get("accent", (200, 90, 50))

        # Card container
        draw.rounded_rectangle(
            [(cur_x, start_y), (cur_x + card_w, start_y + card_h)],
            radius=8,
            fill=bg_col,
            outline=border_col,
            width=2 if status == "success" else 1,
        )

        # Phase badge pill
        draw.rounded_rectangle(
            [(cur_x + 14, start_y + 14), (cur_x + 90, start_y + 34)],
            radius=10,
            fill=(255, 255, 255),
            outline=border_col,
            width=1,
        )
        draw.text((cur_x + 22, start_y + 17), phase, fill=text_col, font=f_phase)

        # Status Tag pill
        tag_w = len(tag) * 7 + 16
        draw.rounded_rectangle(
            [(cur_x + card_w - tag_w - 14, start_y + 14), (cur_x + card_w - 14, start_y + 34)],
            radius=10,
            fill=border_col,
        )
        draw.text((cur_x + card_w - tag_w - 6, start_y + 17), tag, fill=(255, 255, 255), font=f_tag)

        # Title
        title_lines = wrap_text_px(title, f_title, max_width_px=card_w - 28)
        ty = start_y + 46
        for tl in title_lines[:2]:
            draw.text((cur_x + 14, ty), tl, fill=theme.get("title", (26, 26, 26)), font=f_title)
            ty += 22

        # Desc
        desc_lines = wrap_text_px(desc, f_desc, max_width_px=card_w - 28)
        dy = ty + 8
        for dl in desc_lines[:4]:
            draw.text((cur_x + 14, dy), dl, fill=theme.get("text", (90, 96, 106)), font=f_desc)
            dy += 19

        # Arrow to next stage
        if i < n - 1:
            arrow_cx = cur_x + card_w + arrow_w // 2
            draw.text((arrow_cx - 8, start_y + card_h // 2 - 14), "➔", fill=theme.get("accent", (200, 90, 50)), font=f_arrow)

        cur_x += card_w + arrow_w

    # Bottom summary banner
    banner_y = start_y + card_h + 14
    draw.rounded_rectangle(
        [(box_x, banner_y), (box_x + box_w, banner_y + banner_h)],
        radius=8,
        fill=theme.get("highlight_badge", (250, 238, 230)),
        outline=theme.get("accent", (200, 90, 50)),
        width=1,
    )
    draw.text(
        (box_x + 20, banner_y + 12),
        "ORGANIZATIONAL SHIFT: Point-to-Point Pipelines  ➔  Data Products  ➔  Developer Platform  ➔  Autonomous Intelligence",
        fill=theme.get("accent", (200, 90, 50)),
        font=f_banner,
    )


# ---------------------------------------------------------------------------
# Modern Data 101 Systems Archetype 6: Strategic Quadrant Matrix
# ---------------------------------------------------------------------------
def render_quadrant_matrix_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> None:
    """Render 2x2 positioning matrix comparing autonomy vs governance (Modern Data 101)."""
    quads = data.get("quadrants") or {}
    top_right = quads.get("top_right") or {"title": "Composable Intelligence", "desc": "Typed MCP contracts, bounded agent execution, continuous feedback", "recommended": True}
    top_left = quads.get("top_left") or {"title": "Rigid Automation", "desc": "Hardcoded rules, deterministic scripts, low runtime flexibility"}
    bottom_right = quads.get("bottom_right") or {"title": "Point-to-Point Chaos", "desc": "Unbounded subagent sprawl, context degradation, security risks"}
    bottom_left = quads.get("bottom_left") or {"title": "Fragile Ad-hoc Work", "desc": "Manual copy-paste, siloed spreadsheets, high human toil"}

    x_axis = data.get("x_axis") or {"low": "Static / Deterministic", "high": "Autonomous / Agentic"}
    y_axis = data.get("y_axis") or {"low": "Ungoverned / Ad-hoc", "high": "Strictly Governed & Typed"}

    box_x = 90
    box_w = canvas_width - 160
    avail_h = canvas_height - start_y - 65
    axis_margin_b = 36
    grid_h = avail_h - axis_margin_b
    gap = 14
    q_w = (box_w - gap) // 2
    q_h = (grid_h - gap) // 2

    f_badge = get_font(12, bold=True)
    f_title = get_font(17, bold=True)
    f_desc = get_font(13, bold=False)
    f_axis = get_font(13, bold=True)

    # Coordinates for the 4 quadrants
    quad_coords = {
        "top_left": (box_x, start_y, top_left, theme.get("solution_bg", (238, 244, 255)), theme.get("solution_border", (74, 144, 226)), "DETERMINISTIC"),
        "top_right": (box_x + q_w + gap, start_y, top_right, theme.get("sage_bg", (240, 248, 242)), theme.get("accent_sage", (46, 125, 50)), "TARGET ARCHITECTURE"),
        "bottom_left": (box_x, start_y + q_h + gap, bottom_left, theme.get("anti_pattern_bg", (255, 240, 238)), theme.get("anti_pattern_border", (224, 122, 95)), "LEGACY TOIL"),
        "bottom_right": (box_x + q_w + gap, start_y + q_h + gap, bottom_right, theme.get("card_bg", (255, 255, 255)), theme.get("accent", (200, 90, 50)), "UNMANAGED SPRAWL"),
    }

    for key, (qx, qy, qdata, qbg, qborder, qbadge) in quad_coords.items():
        is_rec = qdata.get("recommended", False) or key == "top_right"
        draw.rounded_rectangle(
            [(qx, qy), (qx + q_w, qy + q_h)],
            radius=8,
            fill=qbg,
            outline=qborder,
            width=2 if is_rec else 1,
        )

        # Badge pill
        badge_w = len(qbadge) * 7 + 18
        draw.rounded_rectangle(
            [(qx + 16, qy + 14), (qx + 16 + badge_w, qy + 34)],
            radius=10,
            fill=(255, 255, 255),
            outline=qborder,
            width=1,
        )
        draw.text((qx + 24, qy + 17), qbadge, fill=qborder, font=f_badge)

        # Title
        t_text = str(qdata.get("title") or "Quadrant")
        draw.text((qx + 16, qy + 42), t_text, fill=theme.get("title", (26, 26, 26)), font=f_title)

        # Description
        d_text = str(qdata.get("desc") or qdata.get("description") or "")
        d_lines = wrap_text_px(d_text, f_desc, max_width_px=q_w - 32)
        dy = qy + 68
        for dl in d_lines[:3]:
            draw.text((qx + 16, dy), dl, fill=theme.get("text", (90, 96, 106)), font=f_desc)
            dy += 19

    # Bottom X-Axis Indicator
    ax_y = start_y + grid_h + 10
    draw.line([(box_x, ax_y), (box_x + box_w, ax_y)], fill=theme.get("brand", (140, 149, 160)), width=2)
    draw.polygon([(box_x + box_w - 6, ax_y - 4), (box_x + box_w - 6, ax_y + 4), (box_x + box_w, ax_y)], fill=theme.get("brand", (140, 149, 160)))
    x_low = str(x_axis.get("low") or "Deterministic")
    x_high = str(x_axis.get("high") or "Autonomous")
    draw.text((box_x, ax_y + 6), f"◄ {x_low}", fill=theme.get("brand", (140, 149, 160)), font=f_axis)
    draw.text((box_x + box_w - 180, ax_y + 6), f"{x_high} ►", fill=theme.get("accent", (200, 90, 50)), font=f_axis)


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
# Anthropic Archetype: Branching Architecture & Decision Flowchart
# ---------------------------------------------------------------------------
def _draw_elbow_arrow(
    draw: ImageDraw.ImageDraw,
    start_pt: Tuple[int, int],
    end_pt: Tuple[int, int],
    color: Tuple[int, int, int],
    label: Optional[str] = None,
    label_color: Optional[Tuple[int, int, int]] = None,
    label_bg: Optional[Tuple[int, int, int]] = None,
    font: Optional[Any] = None,
) -> None:
    """Draw clean elbow connector line with arrowhead and optional label badge."""
    sx, sy = start_pt
    ex, ey = end_pt
    mid_x = (sx + ex) // 2

    # Draw horizontal-vertical-horizontal elbow
    draw.line([(sx, sy), (mid_x, sy), (mid_x, ey), (ex, ey)], fill=color, width=2)

    # Arrowhead at end_pt (pointing right)
    arrow_sz = 6
    draw.polygon(
        [(ex, ey), (ex - arrow_sz, ey - arrow_sz), (ex - arrow_sz, ey + arrow_sz)],
        fill=color,
    )

    # Optional label pill at elbow junction
    if label and font:
        lw = int(font.getlength(label)) if hasattr(font, "getlength") else len(label) * 7
        lh = 16
        lx = mid_x - lw // 2 - 4
        ly = (sy + ey) // 2 - lh // 2
        bg = label_bg or (255, 255, 255)
        fg = label_color or color
        draw.rounded_rectangle([(lx, ly), (lx + lw + 8, ly + lh + 4)], radius=4, fill=bg, outline=color, width=1)
        draw.text((lx + 4, ly + 2), label, fill=fg, font=font)


def render_flowchart_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> None:
    """Render branching architecture flowchart with decision gates and multi-path routing."""
    stages = data.get("stages") or data.get("steps") or data.get("items") or []
    decision_gate = data.get("decision_gate") or {}
    paths = data.get("paths") or {}

    stage1 = stages[0] if len(stages) > 0 else {
        "title": "Trigger & Context Ingestion",
        "description": "Capture intent payload, parameters & grounding resources",
        "badge": "STAGE 01: INPUT",
        "chip": "● Live Event Stream",
    }

    gate = decision_gate or (stages[1] if len(stages) > 1 and "gate" in str(stages[1]).lower() else {
        "title": "Contract & Validation Gate",
        "question": "Schema & Guardrails Satisfied?",
        "description": "Verify structural types, safety constraints & token budget",
        "badge": "DECISION GATE",
    })

    fast_path = paths.get("fast_path") or paths.get("success") or (stages[2] if len(stages) > 2 else {
        "title": "Direct Synthesis Engine",
        "description": "Zero-shot autonomous tool execution with verified contracts",
        "badge": "FAST PATH  •  DETERMINISTIC",
        "metric": "Latency < 250ms  •  Auto-Passed",
    })

    fallback_path = paths.get("fallback_path") or paths.get("fallback") or paths.get("review") or (stages[3] if len(stages) > 3 else {
        "title": "Escalation & Repair Loop",
        "description": "Reflective diagnosis, self-correction & HITL intervention",
        "badge": "REVIEW GATE  •  ESCALATION",
        "metric": "Feedback Repair  •  Audit Logged",
    })

    terminal_stage = (stages[4] if len(stages) > 4 else (stages[-1] if len(stages) >= 3 and stages[-1] not in (fast_path, fallback_path) else {
        "title": "Verified Delivery State",
        "description": "Published artifact with cryptographic trace provenance",
        "badge": "TERMINAL STATE",
        "chip": "✓ Production Ready",
    }))

    # Fonts
    f_badge = get_font(11, bold=True)
    f_title = get_font(15, bold=True)
    f_desc = get_font(12, bold=False)
    f_chip = get_font(11, bold=True)
    f_gate_q = get_font(13, bold=True)

    # Palette
    c_accent = theme.get("accent", (200, 90, 50))
    c_card_bg = theme.get("card_bg", (255, 255, 255))
    c_card_border = theme.get("card_border", (229, 226, 220))
    c_title = theme.get("title", (26, 26, 26))
    c_text = theme.get("text", (90, 96, 106))
    c_sage_text = theme.get("sage_text", (46, 125, 50))
    c_sage_bg = theme.get("sage_bg", (240, 248, 242))
    c_sage_border = theme.get("sage_border", (180, 215, 185))
    c_anti_bg = theme.get("anti_pattern_bg", (255, 240, 238))
    c_anti_border = theme.get("anti_pattern_border", (224, 122, 95))
    c_anti_text = theme.get("anti_pattern_text", (180, 50, 30))

    # Layout geometry (4 columns)
    col1_x = 70
    col1_w = 210
    col2_x = 330
    col2_w = 230
    col3_x = 610
    col3_w = 270
    col4_x = 930
    col4_w = 200

    mid_y = start_y + 160
    card1_y = mid_y - 75
    card1_h = 150

    # 1. Column 1: Input Stage Card
    draw.rounded_rectangle([(col1_x, card1_y), (col1_x + col1_w, card1_y + card1_h)], radius=10, fill=c_card_bg, outline=c_card_border, width=1)
    b1_text = str(stage1.get("badge") or "STAGE 01: INPUT").upper()
    draw.rounded_rectangle([(col1_x + 14, card1_y + 12), (col1_x + 14 + len(b1_text) * 7 + 10, card1_y + 30)], radius=4, fill=theme.get("highlight_badge", (250, 238, 230)))
    draw.text((col1_x + 19, card1_y + 15), b1_text, fill=c_accent, font=f_badge)

    draw.text((col1_x + 14, card1_y + 40), str(stage1.get("title") or "Input"), fill=c_title, font=f_title)
    d1_lines = wrap_text_px(str(stage1.get("description") or ""), f_desc, max_width_px=col1_w - 28)
    d1_y = card1_y + 66
    for dl in d1_lines[:3]:
        draw.text((col1_x + 14, d1_y), dl, fill=c_text, font=f_desc)
        d1_y += 18

    c1_chip = str(stage1.get("chip") or "● Active Stream")
    draw.text((col1_x + 14, card1_y + card1_h - 24), c1_chip, fill=theme.get("brand", (140, 149, 160)), font=f_chip)

    # Arrow Col 1 -> Col 2
    draw.line([(col1_x + col1_w, mid_y), (col2_x, mid_y)], fill=c_accent, width=2)
    draw.polygon([(col2_x, mid_y), (col2_x - 6, mid_y - 5), (col2_x - 6, mid_y + 5)], fill=c_accent)

    # 2. Column 2: Decision / Validation Gate Card
    gate_y = mid_y - 85
    gate_h = 170
    draw.rounded_rectangle([(col2_x, gate_y), (col2_x + col2_w, gate_y + gate_h)], radius=10, fill=c_card_bg, outline=c_accent, width=2)
    gb_text = str(gate.get("badge") or "◆ VALIDATION GATE").upper()
    draw.text((col2_x + 14, gate_y + 14), gb_text, fill=c_accent, font=f_badge)
    draw.text((col2_x + 14, gate_y + 36), str(gate.get("title") or "Validation Gate"), fill=c_title, font=f_title)

    q_text = str(gate.get("question") or "Schema Validated?")
    draw.rounded_rectangle([(col2_x + 12, gate_y + 64), (col2_x + col2_w - 12, gate_y + 106)], radius=6, fill=theme.get("highlight_badge", (250, 238, 230)))
    q_lines = wrap_text_px(q_text, f_gate_q, max_width_px=col2_w - 32)
    qy = gate_y + 70
    for ql in q_lines[:2]:
        draw.text((col2_x + 18, qy), ql, fill=c_accent, font=f_gate_q)
        qy += 18

    gdesc_lines = wrap_text_px(str(gate.get("description") or ""), f_desc, max_width_px=col2_w - 28)
    gy = gate_y + 114
    for gdl in gdesc_lines[:2]:
        draw.text((col2_x + 14, gy), gdl, fill=c_text, font=f_desc)
        gy += 17

    # 3. Column 3: Branch Paths
    # Branch A: Fast Path (Top)
    bA_y = start_y + 15
    bA_h = 135
    draw.rounded_rectangle([(col3_x, bA_y), (col3_x + col3_w, bA_y + bA_h)], radius=10, fill=c_sage_bg, outline=c_sage_border, width=2)
    bA_badge = str(fast_path.get("badge") or "✓ FAST PATH  •  DETERMINISTIC").upper()
    draw.text((col3_x + 14, bA_y + 12), bA_badge, fill=c_sage_text, font=f_badge)
    draw.text((col3_x + 14, bA_y + 34), str(fast_path.get("title") or "Fast Path"), fill=c_title, font=f_title)
    bA_lines = wrap_text_px(str(fast_path.get("description") or ""), f_desc, max_width_px=col3_w - 28)
    bay = bA_y + 58
    for bal in bA_lines[:3]:
        draw.text((col3_x + 14, bay), bal, fill=c_text, font=f_desc)
        bay += 18
    bA_metric = str(fast_path.get("metric") or "✓ Validated & Auto-Routed")
    draw.text((col3_x + 14, bA_y + bA_h - 22), bA_metric, fill=c_sage_text, font=f_chip)

    # Branch B: Fallback / Review Path (Bottom)
    bB_y = start_y + 175
    bB_h = 135
    draw.rounded_rectangle([(col3_x, bB_y), (col3_x + col3_w, bB_y + bB_h)], radius=10, fill=c_anti_bg, outline=c_anti_border, width=2)
    bB_badge = str(fallback_path.get("badge") or "↺ REVIEW GATE  •  ESCALATION").upper()
    draw.text((col3_x + 14, bB_y + 12), bB_badge, fill=c_anti_text, font=f_badge)
    draw.text((col3_x + 14, bB_y + 34), str(fallback_path.get("title") or "Review Path"), fill=c_title, font=f_title)
    bB_lines = wrap_text_px(str(fallback_path.get("description") or ""), f_desc, max_width_px=col3_w - 28)
    bby = bB_y + 58
    for bbl in bB_lines[:3]:
        draw.text((col3_x + 14, bby), bbl, fill=c_text, font=f_desc)
        bby += 18
    bB_metric = str(fallback_path.get("metric") or "↺ Reflection Loop  •  Audit Logged")
    draw.text((col3_x + 14, bB_y + bB_h - 22), bB_metric, fill=c_anti_text, font=f_chip)

    # Elbow arrows from Gate to Branch A and Branch B
    gate_exit_x = col2_x + col2_w
    gate_exit_y_up = gate_y + 45
    gate_exit_y_down = gate_y + gate_h - 45
    bA_entry_y = bA_y + bA_h // 2
    bB_entry_y = bB_y + bB_h // 2

    _draw_elbow_arrow(draw, (gate_exit_x, gate_exit_y_up), (col3_x, bA_entry_y), c_sage_text, label="✓ PASS", label_color=c_sage_text, label_bg=c_sage_bg, font=f_badge)
    _draw_elbow_arrow(draw, (gate_exit_x, gate_exit_y_down), (col3_x, bB_entry_y), c_anti_text, label="↺ REVISE", label_color=c_anti_text, label_bg=c_anti_bg, font=f_badge)

    # 4. Column 4: Terminal Delivery Node
    card4_y = mid_y - 75
    card4_h = 150
    draw.rounded_rectangle([(col4_x, card4_y), (col4_x + col4_w, card4_y + card4_h)], radius=10, fill=c_card_bg, outline=c_accent, width=2)
    b4_text = str(terminal_stage.get("badge") or "TERMINAL STATE").upper()
    draw.rounded_rectangle([(col4_x + 14, card4_y + 12), (col4_x + 14 + len(b4_text) * 7 + 10, card4_y + 30)], radius=4, fill=theme.get("highlight_badge", (250, 238, 230)))
    draw.text((col4_x + 19, card4_y + 15), b4_text, fill=c_accent, font=f_badge)

    draw.text((col4_x + 14, card4_y + 40), str(terminal_stage.get("title") or "Delivery"), fill=c_title, font=f_title)
    d4_lines = wrap_text_px(str(terminal_stage.get("description") or ""), f_desc, max_width_px=col4_w - 28)
    d4_y = card4_y + 66
    for d4l in d4_lines[:3]:
        draw.text((col4_x + 14, d4_y), d4l, fill=c_text, font=f_desc)
        d4_y += 18

    c4_chip = str(terminal_stage.get("chip") or "✓ Verified Release")
    draw.text((col4_x + 14, card4_y + card4_h - 24), c4_chip, fill=c_sage_text, font=f_chip)

    # Reconvergence elbow arrows from Branch A and B to Column 4
    _draw_elbow_arrow(draw, (col3_x + col3_w, bA_entry_y), (col4_x, card4_y + 35), c_sage_text, font=f_badge)
    _draw_elbow_arrow(draw, (col3_x + col3_w, bB_entry_y), (col4_x, card4_y + card4_h - 35), c_accent, font=f_badge)


# ---------------------------------------------------------------------------
# Anthropic Archetype: Narrative Story & Chapter Progression
# ---------------------------------------------------------------------------
def render_narrative_story_infographic(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    theme: Dict[str, Any],
    start_y: int,
    canvas_width: int = 1200,
    canvas_height: int = 675,
) -> None:
    """Render multi-chapter story infographic with chronological timeline progression and quote callout."""
    chapters = data.get("chapters") or data.get("milestones") or data.get("stages") or data.get("items") or []
    if not chapters:
        chapters = [
            {
                "chapter": "01",
                "phase": "The Catalyst",
                "title": "Legacy Sprawl",
                "description": "Fragmented ad-hoc scripts created brittle point-to-point maintenance traps.",
                "chip": "STATUS: HIGH FRICTION",
            },
            {
                "chapter": "02",
                "phase": "The Friction",
                "title": "Silent Drift",
                "description": "Unannounced upstream changes broke downstream analytics without telemetry.",
                "chip": "RISK: BLIND REGRESSIONS",
            },
            {
                "chapter": "03",
                "phase": "The Shift",
                "title": "Decoupled Contracts",
                "description": "Standardized semantic interfaces established clear protocol boundaries across teams.",
                "chip": "PARADIGM SHIFT",
                "pivotal": True,
            },
            {
                "chapter": "04",
                "phase": "The Breakthrough",
                "title": "Self-Healing Mesh",
                "description": "Autonomous agents self-reconcile schema shifts with deterministic validation.",
                "chip": "SPEED: 10X VELOCITY",
            },
            {
                "chapter": "05",
                "phase": "The Horizon",
                "title": "Compounding Flywheel",
                "description": "Continuous self-refinement and 99.9% verifiable reliability in production.",
                "chip": "OUTCOME: 99.9% UPTIME",
            },
        ]

    quote = str(data.get("quote") or "The shift from brittle ad-hoc pipelines to decoupled semantic contracts turned our data platform into an autonomous flywheel.")

    # Fonts
    f_quote = get_font(14, bold=True)
    f_badge = get_font(11, bold=True)
    f_phase = get_font(12, bold=True)
    f_title = get_font(15, bold=True)
    f_desc = get_font(11, bold=False)
    f_chip = get_font(10, bold=True)
    f_num = get_font(12, bold=True)

    # Palette
    c_accent = theme.get("accent", (200, 90, 50))
    c_card_bg = theme.get("card_bg", (255, 255, 255))
    c_card_border = theme.get("card_border", (229, 226, 220))
    c_title = theme.get("title", (26, 26, 26))
    c_text = theme.get("text", (90, 96, 106))
    c_sage_text = theme.get("sage_text", (46, 125, 50))
    c_highlight = theme.get("highlight_badge", (250, 238, 230))

    # 1. Top Quote Callout Bar
    quote_x = 70
    quote_w = canvas_width - 140
    quote_y = start_y + 4
    quote_h = 48
    draw.rounded_rectangle([(quote_x, quote_y), (quote_x + quote_w, quote_y + quote_h)], radius=6, fill=c_highlight, outline=c_card_border, width=1)
    draw.line([(quote_x, quote_y), (quote_x, quote_y + quote_h)], fill=c_accent, width=4)

    q_display = f'“{quote}”'
    q_lines = wrap_text_px(q_display, f_quote, max_width_px=quote_w - 40)
    draw.text((quote_x + 18, quote_y + 14), q_lines[0] if q_lines else q_display, fill=c_accent, font=f_quote)

    # 2. Horizontal Timeline Track & Milestone Beads
    track_y = quote_y + quote_h + 36
    draw.line([(quote_x + 30, track_y), (quote_x + quote_w - 30, track_y)], fill=(215, 210, 202), width=2)

    # 3. Chapter Cards
    n = min(len(chapters), 5)
    gap = 16
    avail_w = quote_w
    card_w = (avail_w - (n - 1) * gap) // n
    card_y = track_y + 24
    card_h = canvas_height - card_y - 60

    for i in range(n):
        ch = chapters[i]
        cx = quote_x + i * (card_w + gap)
        center_x = cx + card_w // 2

        is_pivotal = bool(ch.get("pivotal")) or ("shift" in str(ch.get("phase", "")).lower() or "breakthrough" in str(ch.get("phase", "")).lower())

        # Timeline Node Bead
        bead_r = 13
        draw.ellipse([(center_x - bead_r, track_y - bead_r), (center_x + bead_r, track_y + bead_r)], fill=(255, 255, 255), outline=c_accent if is_pivotal else (180, 175, 168), width=2)
        num_str = str(i + 1)
        draw.text((center_x - 4, track_y - 8), num_str, fill=c_accent if is_pivotal else c_title, font=f_num)

        # Vertical connector stem from bead to card
        draw.line([(center_x, track_y + bead_r), (center_x, card_y)], fill=c_accent if is_pivotal else (215, 210, 202), width=2)

        # Card
        bg_color = (255, 252, 250) if is_pivotal else c_card_bg
        border_color = c_accent if is_pivotal else c_card_border
        border_w = 2 if is_pivotal else 1
        draw.rounded_rectangle([(cx, card_y), (cx + card_w, card_y + card_h)], radius=8, fill=bg_color, outline=border_color, width=border_w)

        # Header Badge
        badge_str = str(ch.get("phase") or f"PHASE {i+1}").upper()
        draw.text((cx + 12, card_y + 12), badge_str, fill=c_accent if is_pivotal else theme.get("brand", (140, 149, 160)), font=f_phase)

        # Chapter Title
        ch_title = str(ch.get("title") or f"Chapter {i+1}")
        t_lines = wrap_text_px(ch_title, f_title, max_width_px=card_w - 24)
        ty = card_y + 34
        for tl in t_lines[:2]:
            draw.text((cx + 12, ty), tl, fill=c_title, font=f_title)
            ty += 18

        # Narrative Body
        ch_desc = str(ch.get("description") or "")
        d_lines = wrap_text_px(ch_desc, f_desc, max_width_px=card_w - 24)
        dy = card_y + 78
        for dl in d_lines[:5]:
            draw.text((cx + 12, dy), dl, fill=c_text, font=f_desc)
            dy += 16

        # Bottom Impact Chip
        chip_str = str(ch.get("chip") or ("★ TURNING POINT" if is_pivotal else f"MILESTONE {i+1}"))
        chip_y = card_y + card_h - 26
        draw.rounded_rectangle([(cx + 10, chip_y), (cx + card_w - 10, chip_y + 18)], radius=4, fill=c_highlight if is_pivotal else (245, 243, 239))
        draw.text((cx + 14, chip_y + 2), chip_str, fill=c_accent if is_pivotal else c_text, font=f_chip)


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
    tiers: Optional[List[Dict[str, Any]]] = None,
    pillars: Optional[List[Dict[str, Any]]] = None,
    inputs: Optional[List[Dict[str, Any]]] = None,
    hub: Optional[Dict[str, Any]] = None,
    outputs: Optional[List[Dict[str, Any]]] = None,
    stages: Optional[List[Dict[str, Any]]] = None,
    steps: Optional[List[Dict[str, Any]]] = None,
    decision_gate: Optional[Dict[str, Any]] = None,
    paths: Optional[Dict[str, Any]] = None,
    chapters: Optional[List[Dict[str, Any]]] = None,
    milestones: Optional[List[Dict[str, Any]]] = None,
    quote: Optional[str] = None,
    quadrants: Optional[Dict[str, Any]] = None,
    x_axis: Optional[Dict[str, str]] = None,
    y_axis: Optional[Dict[str, str]] = None,
    center_label: Optional[str] = None,
    foundation_label: Optional[str] = None,
    **kwargs: Any,
) -> str:
    """Render a landscape infographic image matching Anthropic research and Modern Data 101 systems aesthetics."""
    infog_type = (infog_type or "takeaway").lower().strip()
    valid_types = {
        "pipeline", "anti_pattern_vs_solution", "decision_matrix", "metrics_callout",
        "layered_architecture", "flywheel_loop", "primitives_grid", "hub_and_spoke",
        "evolution_roadmap", "quadrant_matrix",
        "flowchart", "narrative_story",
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

    # Dynamic Height: Multi-layer pipelines or multi-tier stacks with >3 layers expand to 800px
    canvas_w = WIDTH
    canvas_h = HEIGHT
    active_layers = layers or items or []
    active_tiers = tiers or layers or items or []
    if infog_type == "pipeline" and len(active_layers) > 4:
        canvas_h = 800
    elif infog_type == "layered_architecture" and len(active_tiers) > 3:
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
        "tiers": tiers or items or [],
        "pillars": pillars or items or [],
        "inputs": inputs or [],
        "hub": hub or {},
        "outputs": outputs or [],
        "stages": stages or items or [],
        "steps": steps or stages or items or [],
        "decision_gate": decision_gate or {},
        "paths": paths or {},
        "chapters": chapters or milestones or items or [],
        "milestones": milestones or chapters or items or [],
        "quote": quote or "",
        "quadrants": quadrants or {},
        "x_axis": x_axis or {},
        "y_axis": y_axis or {},
        "center_label": center_label,
        "foundation_label": foundation_label,
    }

    # Dispatch to archetype
    if infog_type == "pipeline":
        render_pipeline_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "flowchart":
        render_flowchart_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "narrative_story":
        render_narrative_story_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "anti_pattern_vs_solution":
        render_anti_pattern_vs_solution_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "decision_matrix":
        render_decision_matrix_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "metrics_callout":
        render_metrics_callout_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    # Modern Data 101 Systems Archetypes
    elif infog_type == "layered_architecture":
        render_layered_architecture_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "flywheel_loop":
        render_flywheel_loop_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "primitives_grid":
        render_primitives_grid_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "hub_and_spoke":
        render_hub_and_spoke_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "evolution_roadmap":
        render_evolution_roadmap_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
    elif infog_type == "quadrant_matrix":
        render_quadrant_matrix_infographic(draw, data, theme, start_y, canvas_width=canvas_w, canvas_height=canvas_h)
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
