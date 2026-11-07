"""Unit tests for multi-ratio editorial carousel slide rendering in svc_images."""

import json
from pathlib import Path
from PIL import Image
import pytest
from fastapi.testclient import TestClient

from services.svc_images.main import app as images_app
from services.svc_images.render import (
    CHANNEL_DIMENSIONS,
    render_deck_code,
    render_slide_image,
)
from shared.config import DATA_DIR
from shared.queries_jobs import create_job


SAMPLE_DECK = {
    "title": "Architecting Zero-Friction Systems",
    "template": "classic",
    "slides": [
        {
            "n": 1,
            "archetype": "hook_circuit",
            "kicker": "ENGINEERING BOTTLENECK SOLVED",
            "title": "Why Our Engineers Stopped Writing Marketing Blogs",
            "subtitle": "And how we replaced the blank-page syndrome with an asynchronous COPE engine.",
            "circuit_nodes": [
                {"badge": "15m", "title": "Raw Drop", "sub": "Obsidian Vault"},
                {"badge": "✓", "title": "CI/CD Gate", "sub": "Whisper + Audit"},
                {"badge": "3x", "title": "Shipped", "sub": "Blog / Reel / Deck"},
            ],
            "bullets": [],
            "notes": "Hook",
        },
        {
            "n": 2,
            "archetype": "comparison",
            "kicker": "THE CONTEXT TAX",
            "title": "Developers Should Solve Problems, Not Write Copy",
            "old_way": {
                "label": "THE OLD AGENCY MODEL",
                "badge": "4-6 Hrs / Post",
                "points": ["Engineers suffer blank-page paralysis", "Marketers lack technical depth", "Context switching burns time"],
            },
            "new_way": {
                "label": "THE COPE ASYNC MODEL",
                "badge": "15 Mins Total",
                "points": ["Dev records a 10m raw demo", "Drops code into repository", "Git push: developer involvement done"],
            },
            "bullets": ["P1", "P2"],
            "notes": "Comparison",
        },
        {
            "n": 3,
            "archetype": "pipeline_steps",
            "kicker": "AUTOMATED INTEGRITY",
            "title": "The Guardrail Gate: Zero AI Hallucinations",
            "steps": [
                {"num": 1, "title": "Deterministic Extraction", "badge": "$0 Compute", "desc": "Local whisper with exact timestamps.", "code": "faster-whisper"},
                {"num": 2, "title": "Guardrail Audit Gate", "badge": "Claude / Gemini", "desc": "Audits logic against company standards."},
            ],
            "warning_box": {"title": "The Safety Detour", "desc": "If bad code is found, the run blocks and opens an issue."},
            "bullets": ["Step 1", "Step 2"],
            "notes": "Process",
        },
        {
            "n": 4,
            "archetype": "multiplier_streams",
            "kicker": "MULTIPLIER EFFECT",
            "title": "1 Video Drop -> 3 Verified Asset Streams",
            "streams": [
                {"color": "teal", "title": "LinkedIn & IG Carousel", "badge": "1080x1350 PDF/PNG", "desc": "Structured 5-slide breakdown."},
                {"color": "sky", "title": "Substack Tech Blog", "badge": "Markdown + SVG", "desc": "Deep technical article with diagrams."},
                {"color": "pink", "title": "60-Second Vertical Reel", "badge": "9:16 Video MP4", "desc": "Narration + synchronized scene cards."},
            ],
            "bullets": ["Stream 1", "Stream 2"],
            "notes": "Outcomes",
        },
        {
            "n": 5,
            "archetype": "metric_grid_cta",
            "kicker": "ENGINEERING ROI",
            "title": "The Math of Zero-Friction Content Engine",
            "metrics": [
                {"val": "15m", "label": "Dev Screen Time", "sub": "90% Time Saved"},
                {"val": "< 3m", "label": "CI/CD Run", "sub": "Fully Autonomous"},
                {"val": "50 cr", "label": "Flow Credits", "sub": "Free Daily Reset"},
                {"val": "100%", "label": "First-Party Truth", "sub": "Zero Plagiarism"},
            ],
            "cta_box": {
                "title": "Don't ask engineers to become copywriters.",
                "sub": "Automate the extraction. Guardrail the output.",
            },
            "bullets": ["Save and follow"],
            "notes": "CTA",
        },
    ],
}


def test_instagram_4_5_slide_dimensions_and_rendering():
    """Verify Instagram 4:5 slides render to exactly 1080x1350 with all 5 archetypes."""
    brand = {"name": "DataAstraa", "handle": "@DataAstraa"}
    job_id = "test-render-instagram"
    out_dir = DATA_DIR / "jobs" / job_id / "carousel_instagram"

    paths = render_deck_code(job_id=job_id, deck_data=SAMPLE_DECK, channel="instagram", target_dir=out_dir)
    assert len(paths) == 5

    for idx, path_str in enumerate(paths, start=1):
        p = Path(path_str)
        assert p.exists()
        assert p.stat().st_size > 0

        with Image.open(p) as img:
            assert img.size == (1080, 1350), f"Slide {idx} wrong dimensions: {img.size}"
            # Check light background: upper-left pixel should be close to #FAF8F5 (250, 248, 245)
            r, g, b = img.getpixel((10, 10))[:3]
            assert r > 240 and g > 240 and b > 235, f"Slide {idx} background not light stone: ({r},{g},{b})"


def test_x_16_9_slide_dimensions_and_rendering():
    """Verify X/Twitter 16:9 slides render to exactly 1200x675."""
    job_id = "test-render-x"
    out_dir = DATA_DIR / "jobs" / job_id / "carousel_x"

    paths = render_deck_code(job_id=job_id, deck_data=SAMPLE_DECK, channel="x", target_dir=out_dir)
    assert len(paths) == 5

    for idx, path_str in enumerate(paths, start=1):
        p = Path(path_str)
        assert p.exists()
        with Image.open(p) as img:
            assert img.size == (1200, 675), f"Slide {idx} wrong dimensions: {img.size}"


def test_facebook_1_1_slide_dimensions_and_rendering():
    """Verify Facebook 1:1 slides render to exactly 1080x1080."""
    job_id = "test-render-facebook"
    out_dir = DATA_DIR / "jobs" / job_id / "carousel_facebook"

    paths = render_deck_code(job_id=job_id, deck_data=SAMPLE_DECK, channel="facebook", target_dir=out_dir)
    assert len(paths) == 5

    for idx, path_str in enumerate(paths, start=1):
        p = Path(path_str)
        assert p.exists()
        with Image.open(p) as img:
            assert img.size == (1080, 1080), f"Slide {idx} wrong dimensions: {img.size}"


def test_images_render_api_multi_channel_directories():
    """Verify POST /render processes multi-channel directories and saves slides."""
    job = create_job(source_kind="text", source_value="Multi-channel test", options={})
    job_id = job["id"]
    job_dir = DATA_DIR / "jobs" / job_id

    # Create channel subdirectories with carousel.json
    ig_dir = job_dir / "carousel_instagram"
    ig_dir.mkdir(parents=True, exist_ok=True)
    with open(ig_dir / "carousel.json", "w", encoding="utf-8") as f:
        json.dump(SAMPLE_DECK, f)

    x_dir = job_dir / "carousel_x"
    x_dir.mkdir(parents=True, exist_ok=True)
    with open(x_dir / "carousel.json", "w", encoding="utf-8") as f:
        json.dump(SAMPLE_DECK, f)

    # Also root carousel.json
    with open(job_dir / "carousel.json", "w", encoding="utf-8") as f:
        json.dump(SAMPLE_DECK, f)

    client = TestClient(images_app)
    resp = client.post("/render", json={"job_id": job_id, "method": "code_rendered"})
    assert resp.status_code == 200

    data = resp.json()
    files = data["files"]
    assert len(files) >= 10  # 5 for Instagram + 5 for X (+ optional 5 root)

    # Verify files on disk in channel subdirectories
    for i in range(1, 6):
        assert (ig_dir / f"slide_{i:02d}.png").exists()
        assert (x_dir / f"slide_{i:02d}.png").exists()
