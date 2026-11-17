"""Tests for multi-channel editorial carousel templates, HTML generation, and pipeline."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from services.svc_carousel.html_generator import generate_carousel_html, get_channel_specs
from services.svc_carousel.pipeline import run_carousel_pipeline
from services.svc_carousel.templates.classic import (
    ClassicCarouselTemplate,
    validate_and_normalize_deck,
)
from shared.config import DATA_DIR


def test_channel_prompt_specialization():
    """Verify prompts specialize tone, aspect ratios, and CTAs per channel."""
    strategy = ClassicCarouselTemplate()

    # Instagram
    sys_ig, user_ig = strategy.build_prompt("AI in 2026", {"channel": "instagram"})
    assert "TARGET CHANNEL: INSTAGRAM" in sys_ig
    assert "SWIPE ->" in sys_ig or "SHARE DECK" in sys_ig

    # LinkedIn
    sys_li, user_li = strategy.build_prompt("AI in 2026", {"channel": "linkedin"})
    assert "TARGET CHANNEL: LINKEDIN" in sys_li
    assert "thought leadership" in sys_li.lower() or "discussion" in sys_li.lower()

    # X / Twitter
    sys_x, user_x = strategy.build_prompt("AI in 2026", {"channel": "x"})
    assert "TARGET CHANNEL: X" in sys_x
    assert "bookmark" in sys_x.lower() or "concise" in sys_x.lower()


def test_archetype_validation_and_fallback_normalization():
    """Verify legacy bullet slides are safely converted to rich editorial archetypes."""
    legacy_deck = {
        "title": "5 Lessons from AI",
        "template": "classic",
        "slides": [
            {"n": 1, "title": "Hook Slide", "bullets": [], "notes": "Hook"},
            {"n": 2, "title": "Old vs New", "bullets": ["Slow manual work", "High context tax"], "notes": ""},
            {"n": 3, "title": "The Pipeline", "bullets": ["Step 1", "Step 2"], "notes": ""},
            {"n": 4, "title": "Outputs", "bullets": ["Asset 1", "Asset 2"], "notes": ""},
            {"n": 5, "title": "Summary", "bullets": ["Take action"], "notes": "CTA"},
        ],
    }

    errors = validate_and_normalize_deck(legacy_deck)
    assert not errors, f"Validation returned errors: {errors}"

    slides = legacy_deck["slides"]
    assert slides[0]["archetype"] == "hook_circuit"
    assert "circuit_nodes" in slides[0]
    assert len(slides[0]["circuit_nodes"]) >= 3

    assert slides[1]["archetype"] == "comparison"
    assert "old_way" in slides[1]
    assert "new_way" in slides[1]

    assert slides[2]["archetype"] == "pipeline_steps"
    assert "steps" in slides[2]
    assert "warning_box" in slides[2]

    assert slides[3]["archetype"] == "multiplier_streams"
    assert "streams" in slides[3]

    assert slides[4]["archetype"] == "metric_grid_cta"
    assert "metrics" in slides[4]
    assert "cta_box" in slides[4]


def test_html_generator_aspect_ratios_and_elements():
    """Verify HTML generation across 4:5, 16:9, and 1:1 channels."""
    deck = {
        "title": "Modern Data Architecture",
        "slides": [
            {"archetype": "hook_circuit", "title": "Hook", "kicker": "KICKER", "circuit_nodes": []},
            {"archetype": "comparison", "title": "Compare", "kicker": "VS", "old_way": {}, "new_way": {}},
            {"archetype": "pipeline_steps", "title": "Steps", "kicker": "STEPS", "steps": []},
            {"archetype": "multiplier_streams", "title": "Assets", "kicker": "STREAMS", "streams": []},
            {"archetype": "metric_grid_cta", "title": "Metrics", "kicker": "ROI", "metrics": []},
        ],
    }
    brand = {"name": "DataAstraa", "handle": "@DataAstraa"}

    # Instagram 4:5
    html_ig = generate_carousel_html(deck, channel="instagram", brand=brand)
    assert "4:5 Ratio" in html_ig
    assert "1080x1350" in html_ig
    assert "html-to-image" in html_ig
    assert "downloadAll()" in html_ig
    assert "DataAstraa" in html_ig

    # X / Twitter 16:9
    html_x = generate_carousel_html(deck, channel="x", brand=brand)
    assert "16:9 Ratio" in html_x
    assert "1200x675" in html_x

    # Facebook 1:1
    html_fb = generate_carousel_html(deck, channel="facebook", brand=brand)
    assert "1:1 Ratio" in html_fb
    assert "1080x1080" in html_fb


def test_multichannel_pipeline_execution():
    """Verify pipeline generates per-channel folders, JSON, and HTML for all selected channels."""
    sample_llm_deck = {
        "title": "Architecting Zero-Friction Systems",
        "template": "classic",
        "slides": [
            {
                "n": 1,
                "archetype": "hook_circuit",
                "kicker": "ARCHITECTURAL BLUEPRINT",
                "title": "Why Engineers Stopped Writing Copy",
                "subtitle": "How async COPE engines eliminate blank-page paralysis.",
                "circuit_nodes": [
                    {"badge": "15m", "title": "Raw Drop", "sub": "Vault"},
                    {"badge": "✓", "title": "CI/CD Gate", "sub": "Audit"},
                    {"badge": "3x", "title": "Shipped", "sub": "Deliverables"},
                ],
                "bullets": [],
                "notes": "Hook",
            },
            {
                "n": 2,
                "archetype": "comparison",
                "kicker": "THE CONTEXT TAX",
                "title": "Context Switching Burns Out Architects",
                "old_way": {"label": "OLD MODEL", "badge": "4-6h", "points": ["P1", "P2"]},
                "new_way": {"label": "NEW MODEL", "badge": "15m", "points": ["P3", "P4"]},
                "bullets": ["P1", "P2"],
                "notes": "Comparison",
            },
            {
                "n": 3,
                "archetype": "pipeline_steps",
                "kicker": "AUTOMATED INTEGRITY",
                "title": "The Guardrail Gate: Zero AI Hallucinations",
                "steps": [
                    {"num": 1, "title": "Extraction", "badge": "$0", "desc": "Whisper", "code": "faster-whisper"},
                    {"num": 2, "title": "Audit Gate", "badge": "Audit", "desc": "Review"},
                ],
                "warning_box": {"title": "Safety Detour", "desc": "Bad code never ships."},
                "bullets": ["Step 1"],
                "notes": "Process",
            },
            {
                "n": 4,
                "archetype": "multiplier_streams",
                "kicker": "MULTIPLIER EFFECT",
                "title": "1 Video Drop -> 3 Verified Streams",
                "streams": [
                    {"color": "teal", "title": "Carousel", "badge": "PDF", "desc": "Deck"},
                    {"color": "sky", "title": "Blog", "badge": "MD", "desc": "Article"},
                    {"color": "pink", "title": "Reel", "badge": "MP4", "desc": "Video"},
                ],
                "bullets": ["Stream 1"],
                "notes": "Outcomes",
            },
            {
                "n": 5,
                "archetype": "metric_grid_cta",
                "kicker": "ENGINEERING ROI",
                "title": "The Hard Numbers of Automation",
                "metrics": [
                    {"val": "15m", "label": "Dev Time", "sub": "90% Saved"},
                    {"val": "< 3m", "label": "CI Run", "sub": "Auto"},
                    {"val": "$0", "label": "Spend", "sub": "Local"},
                    {"val": "100%", "label": "Authentic", "sub": "True"},
                ],
                "cta_box": {"title": "Don't write copy manually.", "sub": "Automate extraction."},
                "bullets": ["Share deck"],
                "notes": "CTA",
            },
        ],
    }

    job_id = "test-multichannel-carousel-01"
    target_channels = ["instagram", "linkedin", "x"]

    with patch("services.svc_carousel.pipeline.generate", return_value=json.dumps(sample_llm_deck)):
        result = run_carousel_pipeline(
            job_id=job_id,
            transcript="Sample technical transcript regarding asynchronous content engines.",
            template_id="classic",
            opts={"target_channels": target_channels},
        )

    assert result["content_id"] is not None
    assert result["channels"] == target_channels
    assert result["slide_count"] == 15  # 5 slides * 3 channels

    job_dir = DATA_DIR / "jobs" / job_id

    # Verify per-channel directories and files
    for ch in target_channels:
        ch_dir = job_dir / f"carousel_{ch}"
        assert ch_dir.exists(), f"Channel directory {ch_dir} does not exist"
        assert (ch_dir / "carousel.json").exists(), f"carousel.json missing in {ch_dir}"
        assert (ch_dir / "carousel.html").exists(), f"carousel.html missing in {ch_dir}"

        # Check that html has channel name
        content = (ch_dir / "carousel.html").read_text(encoding="utf-8")
        ch_spec = get_channel_specs(ch)
        assert ch_spec["name"] in content

    # Verify legacy backward compatibility root files
    assert (job_dir / "carousel.json").exists()
    assert (job_dir / "carousel.html").exists()
