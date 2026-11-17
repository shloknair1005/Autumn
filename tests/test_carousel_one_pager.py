"""Tests for the Architectural One-Pager carousel template (Cheat Sheet / Executive One-Pager)."""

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
from services.svc_carousel.templates.one_pager import (
    OnePagerCarouselTemplate,
    SUPPORTED_ONE_PAGER_ARCHETYPES,
    detect_one_pager_archetype,
    validate_and_normalize_one_pager_deck,
)
from services.svc_carousel.html_generator import generate_carousel_html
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


def test_one_pager_prompt_generation():
    """Verify prompt instructions and topic targeting for one_pager template across archetypes."""
    tmpl = OnePagerCarouselTemplate()
    system, user = tmpl.build_prompt(
        "Transcript on modern engineering cycles",
        {"channel": "linkedin", "topic": "SDLC to ADLC Evolution"},
    )
    assert "EXACTLY 1 MASTER SLIDE" in system
    assert "system_topology" in system
    assert "dual_paradigm" in system
    assert "stack_architecture" in system
    assert "decision_matrix" in system
    assert "anti_pattern_playbook" in system
    assert "TARGET TOPIC: SDLC to ADLC Evolution" in user


def test_detect_one_pager_archetype_semantics():
    """Verify semantic topic matching to archetypes."""
    assert detect_one_pager_archetype("System Design of Netflix Feed") == "system_topology"
    assert detect_one_pager_archetype("SDLC vs ADLC: The Shift") == "dual_paradigm"
    assert detect_one_pager_archetype("Legacy to Autonomous Transition") == "dual_paradigm"
    assert detect_one_pager_archetype("Modern Agentic AI Stack Architecture") == "stack_architecture"
    assert detect_one_pager_archetype("Database Selection: Trade-off Matrix") == "decision_matrix"
    assert detect_one_pager_archetype("Distributed Systems Anti-Patterns and Pitfalls") == "anti_pattern_playbook"
    # Forced override
    assert detect_one_pager_archetype("Any topic", override="stack_architecture") == "stack_architecture"


def test_one_pager_validation_and_normalization_all_5_archetypes():
    """Verify normalization for all 5 archetypes."""
    for arch in SUPPORTED_ONE_PAGER_ARCHETYPES:
        deck = {
            "title": f"Test {arch}",
            "slides": [{"archetype": arch, "title": f"Master {arch}"}, {"title": "Extra"}],
        }
        errs = validate_and_normalize_one_pager_deck(deck)
        assert errs == []
        assert len(deck["slides"]) == 1
        slide = deck["slides"][0]
        assert slide["archetype"] == arch
        assert slide["footer_takeaway"] != ""

        if arch == "system_topology":
            assert len(slide["scale_kpis"]) == 4
            assert len(slide["topology_steps"]) == 4
            assert len(slide["bottlenecks_and_fixes"]) == 3
        elif arch == "dual_paradigm":
            assert "left_paradigm" in slide
            assert "right_paradigm" in slide
            assert "artifact_chain" in slide
            assert len(slide["breakdown_cards"]) == 6
            assert "impact_multiplier" in slide
        elif arch == "stack_architecture":
            assert len(slide["tiers"]) == 4
            assert "side_summary" in slide
        elif arch == "decision_matrix":
            assert "quadrant" in slide
            assert len(slide["comparison_table"]) == 3
            assert "rule_box" in slide
        elif arch == "anti_pattern_playbook":
            assert len(slide["anti_patterns"]) == 3
            assert len(slide["best_practices"]) == 3
            assert "code_snippet" in slide


def test_one_pager_html_generation_all_5_archetypes():
    """Verify HTML rendering across all 5 archetypes."""
    for arch in SUPPORTED_ONE_PAGER_ARCHETYPES:
        deck = {
            "title": f"Master {arch}",
            "template": "one_pager",
            "slides": [{"archetype": arch, "title": f"Deep Dive {arch}"}],
        }
        validate_and_normalize_one_pager_deck(deck)
        html = generate_carousel_html(deck_data=deck, channel="instagram")

        assert f"Deep Dive {arch}" in html
        assert "html-to-image" in html
        assert "4:5" in html

        if arch == "system_topology":
            assert "SYSTEM TOPOLOGY CHEAT SHEET" in html
            assert "BOTTLENECK" in html
        elif arch == "dual_paradigm":
            assert "ONE-PAGER CHEAT SHEET" in html
            assert "Traditional SDLC" in html
        elif arch == "stack_architecture":
            assert "STACK REFERENCE BLUEPRINT" in html
            assert "Experience Tier" in html
        elif arch == "decision_matrix":
            assert "DECISION & TRADE-OFF GUIDE" in html
            assert "DECISION HEURISTIC" in html
        elif arch == "anti_pattern_playbook":
            assert "PRODUCTION RELIABILITY PLAYBOOK" in html
            assert "3 CRITICAL ANTI-PATTERNS" in html


@patch("services.svc_carousel.pipeline.generate")
def test_carousel_pipeline_one_pager_single_slide(mock_generate, tmp_path):
    """Verify execution of svc_carousel pipeline with template_id='one_pager'."""
    sample_deck = {
        "title": "System Design of Instagram",
        "template": "one_pager",
        "slides": [
            {
                "n": 1,
                "archetype": "system_topology",
                "kicker": "SYSTEM TOPOLOGY BLUEPRINT",
                "title": "High-Scale Ingest & Fanout Architecture",
                "subtitle": "How modern systems handle billions of operations.",
                "scale_kpis": [{"metric": "2B+", "label": "Active Users", "badge": "SCALE"}],
                "topology_steps": [{"step": "01", "tier": "CLIENT", "name": "Ingest", "desc": "S3 direct", "protocol": "HTTP/3"}],
                "bottlenecks_and_fixes": [{"bottleneck": "Fanout", "fix": "Hybrid push/pull"}],
                "footer_takeaway": "Decouple write ingest from timeline read generation.",
                "bullets": [],
            }
        ],
    }
    mock_generate.return_value = json.dumps(sample_deck)

    job = create_job(source_kind="text", source_value="Transcript for one pager test", options={})
    client = TestClient(carousel_app)

    resp = client.post(
        "/render",
        json={
            "job_id": job["id"],
            "transcript": "Transcript for one pager test",
            "template_id": "one_pager",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["slide_count"] == 1

    file_path = Path(data["files"][0])
    assert file_path.exists()
    with open(file_path, "r", encoding="utf-8") as f:
        saved_deck = json.load(f)
    assert saved_deck["title"] == "System Design of Instagram"
    assert len(saved_deck["slides"]) == 1
    assert saved_deck["slides"][0]["archetype"] == "system_topology"


def test_one_pager_pillow_image_rendering(tmp_path):
    """Verify PIL slide rendering produces valid PNG image for one_pager."""
    slide = {
        "n": 1,
        "archetype": "system_topology",
        "kicker": "SYSTEM TOPOLOGY BLUEPRINT",
        "title": "System Design of Instagram",
        "subtitle": "How modern systems handle billions of operations.",
        "scale_kpis": [{"metric": "2B+", "label": "Active Users", "badge": "SCALE"}],
        "topology_steps": [{"step": "01", "tier": "CLIENT", "name": "Ingest", "desc": "S3 direct", "protocol": "HTTP/3"}],
        "bottlenecks_and_fixes": [{"bottleneck": "Fanout", "fix": "Hybrid push/pull"}],
        "footer_takeaway": "Decouple write ingest from timeline read generation.",
        "bullets": [],
    }

    out_file = tmp_path / "slide_01.png"
    result = render_slide_image(
        slide=slide,
        slide_index=1,
        total_slides=1,
        template="one_pager",
        brand={"name": "Autumn", "handle": "@AutumnRepurpose"},
        output_path=out_file,
        channel="linkedin",
    )
    assert result.exists()
    assert result.stat().st_size > 1000


def test_one_pager_dual_paradigm_string_node_normalization():
    """Verify that dual paradigm HTML rendering supports plain string nodes, string artifact chains, and dict badges."""
    deck = {
        "title": "Netflix Evolution: From Mail to Cloud",
        "channel": "linkedin",
        "template": "one_pager",
        "slides": [
            {
                "n": 1,
                "archetype": "dual_paradigm",
                "kicker": "THE INVISIBLE TAX",
                "title": "Netflix: From DVD Mail to Cloud Native Streaming",
                "subtitle": "How Netflix transformed its stack and culture to become the world's streaming titan.",
                "left_paradigm": {
                    "name": "DVD Rental & Mail",
                    "tag": "Legacy",
                    "center_label": "Monolithic, Batch",
                    "nodes": [
                        "DVD Inventory",
                        "Mailing Logistics",
                        "Physical Storage",
                    ],
                },
                "right_paradigm": {
                    "name": "Cloud Native Streaming",
                    "tag": "Modern",
                    "center_label": "Microservices, AI, CDN",
                    "nodes": [
                        "Encoding Service",
                        "CDN Edge",
                        "Recommendation Engine",
                    ],
                },
                "artifact_chain": [
                    "Input: User Request",
                    "Contract: Auth & Rate Limit",
                    "Gate: Content Delivery",
                    "Production: Playback",
                ],
                "breakdown_cards": [
                    {
                        "kicker": "SCALABILITY",
                        "title": "Massive Subscriber Growth",
                        "desc": "From 1M to 200M+ users via auto-scaling microservices and global CDN.",
                    },
                ],
                "impact_multiplier": {
                    "badge": "10x Faster Time-to-Feature",
                },
                "footer_takeaway": "Relentless architectural evolution.",
                "bullets": ["Relentless architectural evolution."],
            }
        ],
    }

    html = generate_carousel_html(deck_data=deck, channel="linkedin")
    assert "DVD Rental &amp; Mail" in html or "DVD Rental & Mail" in html
    assert "DVD Inventory" in html
    assert "Encoding Service" in html
    assert "10x Faster Time-to-Feature" in html
    assert "User Request" in html

