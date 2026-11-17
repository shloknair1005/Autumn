"""Tests for the provocative hook engine and minimalist visual_infographic carousel template."""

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
from services.svc_carousel.templates.classic import HOOK_ENGINE_INSTRUCTION, ClassicCarouselTemplate
from services.svc_carousel.templates.listicle import ListicleCarouselTemplate
from services.svc_carousel.templates.story import StoryCarouselTemplate
from services.svc_carousel.templates.visual_infographic import (
    VisualInfographicCarouselTemplate,
    validate_and_normalize_visual_deck,
)
from services.svc_carousel.html_generator import generate_carousel_html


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


def test_hook_engine_instruction_presence():
    """Verify that all carousel templates include provocative hook rules and ban bland cliches."""
    templates = [
        ClassicCarouselTemplate(),
        ListicleCarouselTemplate(),
        StoryCarouselTemplate(),
        VisualInfographicCarouselTemplate(),
    ]
    for tmpl in templates:
        system, user = tmpl.build_prompt("Sample transcript about context memory", {"channel": "instagram"})
        assert "PROVOCATIVE HOOK ENGINE" in system
        assert "Banned Bland Cliches" in system
        assert "Contrarian Thesis" in system
        assert "kicker" in system


def test_visual_infographic_prompt_topic_targeting():
    """Verify topic-directed prompt construction for visual_infographic."""
    tmpl = VisualInfographicCarouselTemplate()
    system, user = tmpl.build_prompt(
        "Raw notes on LLM context windows",
        {"channel": "linkedin", "topic": "Context Window Memory Management"},
    )
    assert "TARGET CHANNEL: LINKEDIN" in system
    assert "TARGET TOPIC: Context Window Memory Management" in user
    assert "diagram_card" in system
    assert "comparison_boxes" in system
    assert "step_flow" in system


def test_visual_infographic_validation_and_normalization():
    """Verify slide count checks (5-7) and normalization of diagrams and 1-2 line summaries."""
    # 1. Reject invalid slide count (< 5 or > 7)
    too_short = {"slides": [{"title": "S1"}, {"title": "S2"}]}
    errors = validate_and_normalize_visual_deck(too_short)
    assert any("between 5 and 7" in e for e in errors)

    too_long = {"slides": [{"title": f"S{i}"} for i in range(8)]}
    errors = validate_and_normalize_visual_deck(too_long)
    assert any("between 5 and 7" in e for e in errors)

    # 2. Normalize 6 slides with various diagram types and summaries
    deck = {
        "title": "Context is Working Memory",
        "slides": [
            {
                "archetype": "hook_circuit",
                "title": "Why 90% of Teams Waste LLM Context",
                "summary": "Context windows are CPU cache lines, not storage drives.",
            },
            {
                "title": "Storage vs Processor Mindset",
                "bullets": ["Dumping entire files burns attention.", "Keep only immediate working set."],
            },
            {
                "title": "Distillation Pipeline",
                "summary": "A" * 200,  # exceeds 140 chars
                "diagram": {
                    "type": "step_flow",
                    "nodes": [
                        {"step": "01", "label": "Ingest"},
                        {"step": "02", "label": "Filter"},
                    ],
                },
            },
            {
                "title": "Memory Topology",
                "diagram": {
                    "type": "matrix_grid",
                    "quadrants": [
                        {"label": "RAM", "badge": "Active"},
                        {"label": "Disk", "badge": "RAG"},
                    ],
                },
            },
            {
                "title": "Continuous Feedback",
                "diagram": {
                    "type": "loop_cycle",
                    "center_label": "Observation",
                    "nodes": [{"step": "1", "label": "Act"}],
                },
            },
            {
                "archetype": "metric_grid_cta",
                "title": "The Math of High-Signal Context",
                "metrics": [{"val": "10x", "label": "Speed"}],
            },
        ],
    }

    errs = validate_and_normalize_visual_deck(deck)
    assert errs == []
    slides = deck["slides"]

    # Slide 1: hook circuit
    assert slides[0]["archetype"] == "hook_circuit"
    assert len(slides[0]["circuit_nodes"]) == 3

    # Slide 2: normalized to diagram_card and summary extracted from bullets
    assert slides[1]["archetype"] == "diagram_card"
    assert "Dumping entire files" in slides[1]["summary"]
    assert slides[1]["diagram"]["type"] == "comparison_boxes"

    # Slide 3: summary truncated to <= 140 chars
    assert len(slides[2]["summary"]) <= 140
    assert slides[2]["summary"].endswith("...")

    # Slide 6: metric_grid_cta with cta_box
    assert slides[5]["archetype"] == "metric_grid_cta"
    assert "cta_box" in slides[5]


def test_visual_infographic_html_rendering():
    """Verify HTML generation with diagrams and minimalist editorial callouts."""
    deck = {
        "title": "Context is Working Memory",
        "slides": [
            {
                "n": 1,
                "archetype": "hook_circuit",
                "kicker": "PARADIGM SHIFT",
                "title": "Why 90% of Teams Waste LLM Context",
                "subtitle": "Treating context windows like hard drives pollutes attention.",
                "circuit_nodes": [
                    {"badge": "01", "title": "Token Intake", "sub": "Raw Context"},
                    {"badge": "✓", "title": "Pruning Gate", "sub": "Signal Filter"},
                    {"badge": "10x", "title": "Precision", "sub": "Low Latency"},
                ],
                "summary": "Treating context windows like hard drives pollutes attention.",
            },
            {
                "n": 2,
                "archetype": "diagram_card",
                "kicker": "COGNITIVE ARCHITECTURE",
                "title": "Storage Mindset vs Processor Mindset",
                "diagram": {
                    "type": "comparison_boxes",
                    "left": {
                        "label": "Storage Mindset",
                        "badge": "High Noise",
                        "points": ["Massive prompt dumps", "Attention dilution"],
                    },
                    "right": {
                        "label": "Processor Mindset",
                        "badge": "Zero Fluff",
                        "points": ["Scoped working set", "Sub-second inference"],
                    },
                },
                "summary": "Context windows behave like CPU RAM. Every superfluous token taxes attention heads.",
            },
            {
                "n": 3,
                "archetype": "diagram_card",
                "kicker": "PIPELINE MECHANISM",
                "title": "The Distillation Flow",
                "diagram": {
                    "type": "step_flow",
                    "nodes": [
                        {"step": "01", "label": "Ingest Intent", "sub": "Raw query"},
                        {"step": "02", "label": "Deterministic Filter", "sub": "Strip boilerplate"},
                        {"step": "03", "label": "Synthesize Output", "sub": "Precise execution"},
                    ],
                },
                "summary": "Filter aggressively before feeding tokens into model attention heads.",
            },
            {
                "n": 4,
                "archetype": "diagram_card",
                "kicker": "MEMORY TOPOLOGY",
                "title": "Working Memory vs Persistent Store",
                "diagram": {
                    "type": "matrix_grid",
                    "quadrants": [
                        {"label": "Active Scratchpad", "badge": "RAM", "desc": "Current reasoning trace."},
                        {"label": "Vector Embedding Index", "badge": "Disk", "desc": "Searchable docs archive."},
                        {"label": "Guardrail Assertions", "badge": "Gate", "desc": "Deterministic validators."},
                        {"label": "Shippable Assets", "badge": "Output", "desc": "Blog, carousel, video."},
                    ],
                },
                "summary": "Keep reasoning traces ephemeral while persisting durable knowledge into indexed stores.",
            },
            {
                "n": 5,
                "archetype": "metric_grid_cta",
                "kicker": "MEASURABLE IMPACT",
                "title": "The Math of High-Signal Context",
                "metrics": [
                    {"val": "85%", "label": "Token Reduction", "sub": "Filtered at gate"},
                    {"val": "3.4x", "label": "Inference Speed", "sub": "Sub-second"},
                    {"val": "$0", "label": "Wasted Compute", "sub": "Zero Fluff"},
                    {"val": "99.2%", "label": "Output Accuracy", "sub": "Verified"},
                ],
                "cta_box": {
                    "title": "Treat context like cache lines, not storage drives.",
                    "sub": "Save this deck and share with your team.",
                },
                "summary": "Optimize for token density over raw capacity.",
            },
        ],
    }

    html = generate_carousel_html(deck_data=deck, channel="instagram", brand={"name": "Autumn", "handle": "@AutumnRepurpose"})
    assert "Why 90% of Teams Waste LLM Context" in html
    assert "Storage Mindset" in html
    assert "Processor Mindset" in html
    assert "Ingest Intent" in html
    assert "Active Scratchpad" in html
    assert "85%" in html
    assert "Treat context like cache lines" in html
    assert "downloadAll()" in html


@patch("services.svc_carousel.pipeline.generate")
def test_carousel_pipeline_visual_infographic(mock_generate):
    """Verify execution of svc_carousel pipeline with template_id='visual_infographic'."""
    sample_deck = {
        "title": "High-Signal Context Architecture",
        "template": "visual_infographic",
        "slides": [
            {
                "n": 1,
                "archetype": "hook_circuit",
                "kicker": "PARADIGM SHIFT",
                "title": "Why 90% of Teams Waste LLM Context",
                "subtitle": "Treating context windows like hard drives pollutes attention.",
                "circuit_nodes": [
                    {"badge": "01", "title": "Token Intake", "sub": "Raw Context"},
                    {"badge": "✓", "title": "Pruning Gate", "sub": "Signal Filter"},
                    {"badge": "10x", "title": "Precision", "sub": "Low Latency"},
                ],
                "summary": "Context windows are CPU cache lines.",
                "bullets": [],
            },
            {
                "n": 2,
                "archetype": "diagram_card",
                "kicker": "COGNITIVE ARCHITECTURE",
                "title": "Context is Working Memory",
                "diagram": {
                    "type": "comparison_boxes",
                    "left": {"label": "Old Model", "badge": "High Noise", "points": ["Dumping giant docs"]},
                    "right": {"label": "New Model", "badge": "Zero Fluff", "points": ["Filtered working set"]},
                },
                "summary": "Keep working memory lean and razor-sharp.",
                "bullets": [],
            },
            {
                "n": 3,
                "archetype": "diagram_card",
                "kicker": "PIPELINE MECHANISM",
                "title": "The Distillation Flow",
                "diagram": {
                    "type": "step_flow",
                    "nodes": [{"step": "01", "label": "Ingest"}, {"step": "02", "label": "Filter"}],
                },
                "summary": "Filter aggressively at the gate before synthesis.",
                "bullets": [],
            },
            {
                "n": 4,
                "archetype": "diagram_card",
                "kicker": "MEMORY TOPOLOGY",
                "title": "Memory Quadrants",
                "diagram": {
                    "type": "matrix_grid",
                    "quadrants": [{"label": "RAM", "badge": "Active"}, {"label": "Disk", "badge": "RAG"}],
                },
                "summary": "Keep reasoning traces ephemeral while indexing durable docs.",
                "bullets": [],
            },
            {
                "n": 5,
                "archetype": "metric_grid_cta",
                "kicker": "MEASURABLE IMPACT",
                "title": "The Measurable ROI",
                "metrics": [{"val": "10x", "label": "Speed Gain"}],
                "cta_box": {"title": "Build systems, not checklists.", "sub": "Save this deck."},
                "summary": "Optimize for token density over raw context size.",
                "bullets": [],
            },
        ],
    }
    mock_generate.return_value = json.dumps(sample_deck)

    job = create_job(source_kind="text", source_value="Transcript for visual infographic test", options={})
    client = TestClient(carousel_app)

    resp = client.post(
        "/render",
        json={
            "job_id": job["id"],
            "transcript": "Transcript for visual infographic test",
            "template_id": "visual_infographic",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["slide_count"] == 5
    assert len(data["files"]) >= 1

    file_path = Path(data["files"][0])
    assert file_path.exists()
    with open(file_path, "r", encoding="utf-8") as f:
        saved_deck = json.load(f)
    assert saved_deck["title"] == "High-Signal Context Architecture"
    assert saved_deck["slides"][1]["archetype"] == "diagram_card"
