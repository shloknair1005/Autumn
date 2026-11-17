"""Tests for the Bold Editorial Playbook carousel template (Neel Sikdar style)."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from shared import registry
from shared.db import apply_migrations, connect
from shared.queries_jobs import create_job
from services.gateway.main import app as gateway_app
from services.svc_carousel.main import app as carousel_app
from services.svc_carousel.templates.bold_editorial import (
    BoldEditorialCarouselTemplate,
    SUPPORTED_EDITORIAL_ARCHETYPES,
    validate_and_normalize_bold_editorial_deck,
)
from services.svc_carousel.html_generator import (
    generate_carousel_html,
    generate_single_slide_html,
)
from services.svc_images.render import render_slide_image


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    try:
        conn.execute("DELETE FROM templates WHERE is_custom = 1;")
    except Exception:
        pass
    conn.commit()
    conn.close()
    yield


def test_bold_editorial_prompt_generation():
    """Verify prompt instructions and topic targeting for bold_editorial template."""
    tmpl = BoldEditorialCarouselTemplate()
    system, user = tmpl.build_prompt(
        "Transcript discussing product management interviews and case studies",
        {"channel": "instagram", "topic": "How to Get Hired at Razorpay as a Product Manager"},
    )
    assert "editorial_hook" in system
    assert "vertical_journey" in system
    assert "proof_matrix" in system
    assert "playbook_framework" in system
    assert "editorial_cta" in system
    assert "TARGET TOPIC: How to Get Hired at Razorpay as a Product Manager" in user


def test_bold_editorial_validation_and_normalization():
    """Verify schema normalization and fallback generation across all archetypes."""
    deck = {
        "title": "Razorpay PM Interview Cheat Sheet",
        "slides": [
            {"archetype": "editorial_hook"},
            {"archetype": "vertical_journey"},
            {"archetype": "proof_matrix"},
            {"archetype": "playbook_framework"},
            {"archetype": "editorial_cta"},
        ],
    }
    errors = validate_and_normalize_bold_editorial_deck(deck)
    assert len(errors) == 0

    slides = deck["slides"]
    assert slides[0]["headline_pre"] == "HOW TO"
    assert slides[0]["boxed_keyword"] == "SYSTEM DESIGN"
    assert len(slides[1]["milestones"]) >= 4
    assert slides[2]["headline_pre"] == "SHOW"
    assert len(slides[2]["rows"]) >= 4
    assert len(slides[3]["pillars"]) >= 3
    assert len(slides[4]["summary_points"]) >= 3


def test_bold_editorial_html_rendering_all_5_archetypes():
    """Verify HTML generation of the 5 Neel Sikdar style archetypes."""
    deck = {
        "title": "How to Get Hired at Razorpay as a Product Manager",
        "template": "bold_editorial",
        "slides": [
            {
                "archetype": "editorial_hook",
                "headline_pre": "HOW TO",
                "headline_accent": "GET HIRED",
                "brand_badge": {"name": "Razorpay", "color": "navy"},
                "boxed_keyword": "PRODUCT MANAGER",
                "kicker": "INTERVIEW CHEAT SHEET",
                "anchor_stat": {"label": "AVERAGE SALARY:", "value": "₹29–45 LPA"},
                "brand_handle": "@neelsikdar.ai",
            },
            {
                "archetype": "vertical_journey",
                "headline_black": "RAZORPAY",
                "headline_boxed_red": "INTERVIEW PROCESS",
                "milestones": [
                    {"num": "01", "title": "Exploratory HR call", "desc": "Your background, motivation and role fit."},
                    {"num": "02", "title": "Problem solving / Product thinking", "desc": "Structure an ambiguous problem."},
                    {"num": "03", "title": "Take-home assignment", "desc": "Turn your thinking into a clear recommendation."},
                    {"num": "04", "title": "Technical round", "desc": "Explain systems, constraints and trade-offs."},
                    {"num": "05", "title": "Hiring manager & leadership", "desc": "Discuss your decisions, ownership and impact."},
                    {"num": "06", "title": "Culture fit", "desc": "How you collaborate and work with others."},
                ],
                "final_milestone": {"title": "Final offer", "badge": "check"},
                "brand_handle": "@neelsikdar.ai",
            },
            {
                "archetype": "proof_matrix",
                "headline_black_1": "SHOW",
                "headline_boxed_red": "PROOF,",
                "headline_black_2": "NOT TRAITS.",
                "left_col_title": "SKILL",
                "right_col_title": "WHAT TO SHOW",
                "rows": [
                    {"left": "Product sense", "right": "A user problem you prioritised"},
                    {"left": "Product strategy", "right": "A bet you chose and what you left out"},
                    {"left": "Business acumen", "right": "A decision balancing customer value and cost"},
                    {"left": "Technical grounding", "right": "A system and its constraints you understand"},
                    {"left": "AI proficiency", "right": "A use case you tested and evaluated"},
                ],
                "bottom_punchline": "BRING ONE REAL EXAMPLE FOR EACH.",
                "brand_handle": "@neelsikdar.ai",
            },
            {
                "archetype": "playbook_framework",
                "kicker": "EXECUTION BLUEPRINT",
                "title": "The 3 Evaluation Gates",
                "boxed_keyword": "FRAMEWORK",
                "pillars": [
                    {"num": "01", "title": "Artifact-Driven Reasoning", "desc": "Never pitch hypotheses without metrics or user telemetry."},
                    {"num": "02", "title": "Friction Auditing", "desc": "Isolate the bottleneck before proposing feature expansion."},
                    {"num": "03", "title": "Boundary Contracts", "desc": "Define explicit inputs, outputs, and fallback policies."},
                ],
                "brand_handle": "@neelsikdar.ai",
            },
            {
                "archetype": "editorial_cta",
                "headline_pre": "SAVE THIS",
                "boxed_keyword": "CHEAT SHEET",
                "summary_points": [
                    "Focus on proof and artifacts, never vague assertions.",
                    "Build structured processes with clear terminal gates.",
                    "Document trade-offs clearly before executing changes.",
                ],
                "call_to_action": "Follow @neelsikdar.ai for weekly interview breakdowns.",
                "brand_handle": "@neelsikdar.ai",
            },
        ],
    }

    html = generate_carousel_html(deck_data=deck, channel="instagram")
    
    # 1. Fonts & Styles
    assert "Anton" in html
    assert "font-editorial-condensed" in html
    assert "#FAF7F2" in html
    assert "editorial-red-box" in html

    # 2. Cover / Hook verification
    assert "HOW TO" in html
    assert "GET HIRED" in html
    assert "Razorpay" in html
    assert "PRODUCT MANAGER" in html
    assert "₹29–45 LPA" in html

    # 3. Vertical journey verification
    assert "RAZORPAY" in html
    assert "INTERVIEW PROCESS" in html
    assert "Exploratory HR call" in html
    assert "Final offer" in html
    assert "bg-[#4A6B53]" in html

    # 4. Proof matrix verification
    assert "SHOW" in html
    assert "PROOF," in html
    assert "NOT TRAITS." in html
    assert "Product sense" in html
    assert "A user problem you prioritised" in html
    assert "BRING ONE REAL EXAMPLE FOR EACH." in html

    # 5. Author Attribution footer
    assert "@neelsikdar.ai" in html


def test_bold_editorial_single_slide_rendering():
    """Verify generate_single_slide_html generates isolated full-res slide markup."""
    slide = {
        "archetype": "vertical_journey",
        "headline_black": "STRIPE",
        "headline_boxed_red": "STAFF INTERVIEW",
        "milestones": [
            {"num": "01", "title": "System Architecture", "desc": "Design payment idempotency engine under partitions."},
            {"num": "02", "title": "Production Hardening", "desc": "Zero-downtime ledger migration strategies."},
        ],
        "final_milestone": {"title": "Staff Offer", "badge": "check"},
        "brand_handle": "@staffeng.ai",
    }
    single_html = generate_single_slide_html(
        slide=slide,
        slide_index=2,
        total_slides=5,
        channel="instagram",
    )
    assert "STRIPE" in single_html
    assert "STAFF INTERVIEW" in single_html
    assert "System Architecture" in single_html
    assert "Staff Offer" in single_html
    assert "@staffeng.ai" in single_html
    assert "export-freeze" in single_html
