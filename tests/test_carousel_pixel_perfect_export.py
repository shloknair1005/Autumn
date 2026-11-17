"""Tests for Phase 36: High-Fidelity HTML-to-Image Slide Export and Font Metric Stabilization."""

import os
from pathlib import Path
from PIL import Image

from services.svc_carousel.html_generator import (
    generate_carousel_html,
    generate_single_slide_html,
    get_channel_specs,
)
from services.svc_images.render import (
    find_headless_browser,
    render_slide_image,
)


def test_html_generator_uses_html_to_image_and_font_preloader():
    deck = {
        "title": "Pixel Perfect Export Test",
        "slides": [
            {
                "archetype": "hook_circuit",
                "kicker": "EXECUTIVE TEST",
                "title": "Zero Misalignment Deck",
                "subtitle": "Testing native SVG foreignObject rasterization.",
                "circuit_nodes": [
                    {"badge": "01", "title": "Node 1", "sub": "Sub 1"},
                    {"badge": "02", "title": "Node 2", "sub": "Sub 2"},
                ],
            }
        ],
    }

    html = generate_carousel_html(deck, channel="instagram")

    # 1. Must use html-to-image 1.11.11
    assert "html-to-image/1.11.11/html-to-image.min.js" in html
    # 2. Must not use html2canvas
    assert "html2canvas" not in html
    # 3. Must check document.fonts.ready
    assert "document.fonts.ready" in html
    # 4. Must expose download functions for parent iframe communication
    assert "window.downloadAll = downloadAll;" in html
    assert "window.downloadSlide = downloadSlide;" in html
    # 5. Must have per-slide download buttons with no-export class
    assert "slide-download-btn no-export" in html
    assert "no-export" in html
    # 6. Must have stabilization styles
    assert "geometricPrecision" in html
    assert "box-sizing: border-box" in html


def test_generate_single_slide_html_dimensions():
    slide = {
        "archetype": "one_pager_dual",
        "kicker": "BLUEPRINT",
        "title": "Single Slide Standalone",
        "subtitle": "Test standalone rendering for headless browser.",
        "left_paradigm": {"name": "L", "tag": "LT", "nodes": ["A", "B"]},
        "right_paradigm": {"name": "R", "tag": "RT", "nodes": ["C", "D"]},
        "artifact_chain": [{"label": "Step 1", "badge": "01"}],
        "breakdown_cards": [{"kicker": "K", "title": "T", "desc": "D"}],
    }

    # Instagram 4:5
    html_ig = generate_single_slide_html(slide, 1, 1, channel="instagram")
    assert "width: 1080px;" in html_ig
    assert "height: 1350px;" in html_ig
    assert "scale(2.5)" in html_ig

    # X / Twitter 16:9
    html_x = generate_single_slide_html(slide, 1, 1, channel="x")
    assert "width: 1200px;" in html_x
    assert "height: 675px;" in html_x
    assert "scale(2.0)" in html_x

    # Facebook 1:1
    html_fb = generate_single_slide_html(slide, 1, 1, channel="facebook")
    assert "width: 1080px;" in html_fb
    assert "height: 1080px;" in html_fb


def test_find_headless_browser_detection():
    browser = find_headless_browser()
    # On this machine, either Chrome or Edge is installed
    assert browser is not None
    assert os.path.exists(browser)
    assert "chrome.exe" in browser.lower() or "msedge.exe" in browser.lower()


def test_render_slide_image_produces_pixel_perfect_dimensions(tmp_path):
    slide = {
        "archetype": "hook_circuit",
        "kicker": "HIGH FIDELITY",
        "title": "Pixel Perfect Instagram Slide",
        "subtitle": "Verifying slide dimensions and file generation.",
        "circuit_nodes": [
            {"badge": "01", "title": "Intake", "sub": "Raw"},
            {"badge": "02", "title": "Process", "sub": "Audit"},
            {"badge": "03", "title": "Shipped", "sub": "Prod"},
        ],
    }

    out_file = tmp_path / "slide_01_test.png"
    result = render_slide_image(
        slide=slide,
        slide_index=1,
        total_slides=1,
        template="classic",
        brand={"name": "AUTUMN", "handle": "@autumn"},
        output_path=out_file,
        channel="instagram",
    )

    assert result.exists()
    assert result.stat().st_size > 5000
    with Image.open(result) as img:
        assert img.size == (1080, 1350)


def test_render_slide_image_x_channel(tmp_path):
    slide = {
        "archetype": "diagram_card",
        "diagram_type": "step_flow",
        "kicker": "WORKFLOW",
        "title": "X Horizontal Slide",
        "summary": "16:9 layout verification",
        "diagram": {
            "nodes": [
                {"step": "01", "label": "Start", "sub": "Init"},
                {"step": "02", "label": "Finish", "sub": "Done"},
            ]
        },
    }

    out_file = tmp_path / "slide_x_test.png"
    result = render_slide_image(
        slide=slide,
        slide_index=1,
        total_slides=1,
        template="visual_infographic",
        brand={"name": "AUTUMN", "handle": "@autumn"},
        output_path=out_file,
        channel="x",
    )

    assert result.exists()
    assert result.stat().st_size > 5000
    with Image.open(result) as img:
        assert img.size == (1200, 675)
