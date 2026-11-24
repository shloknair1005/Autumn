"""Tests for Universal Carousel Template Editability across all 6 templates."""

import json
import pytest
from pathlib import Path
from starlette.testclient import TestClient

from shared.config import DATA_DIR
from shared.queries_jobs import create_job
from shared.queries_content import create_content, save_template_draft
from services.svc_carousel.main import app as carousel_app
from services.svc_carousel.html_generator import generate_carousel_html
from services.svc_carousel.pipeline import (
    update_carousel_content,
    revert_carousel_content,
    extract_slide_fields_from_html,
)
from services.gateway.main import app as gateway_app


def test_html_generator_annotates_data_fields_across_all_archetypes():
    """Verify that generate_carousel_html emits data-slide-idx and data-field attributes."""
    sample_deck = {
        "title": "Universal Editability Test Deck",
        "template": "bold_editorial",
        "slides": [
            {
                "n": 1,
                "archetype": "editorial_hook",
                "headline_pre": "HOW TO",
                "headline_accent": "MASTER",
                "boxed_keyword": "SYSTEM ARCHITECTURE",
                "kicker": "EXECUTIVE BLUEPRINT",
                "anchor_stat": {"label": "IMPACT:", "value": "10X VELOCITY"},
            },
            {
                "n": 2,
                "archetype": "vertical_journey",
                "headline_black": "DISTRIBUTED WORKFLOWS",
                "boxed_keyword": "PROCESS FLOW",
                "milestones": [
                    {"num": "01", "title": "Intake Queue", "desc": "Event stream buffering"},
                    {"num": "02", "title": "Worker Pool", "desc": "Async execution gate"},
                ],
                "final_milestone": {"title": "Verified Output", "desc": "Audit trail generated"},
            },
            {
                "n": 3,
                "archetype": "comparison",
                "kicker": "THE BOTTLENECK",
                "title": "Traditional vs Reactive",
                "old_way": {
                    "label": "OLD WAY",
                    "badge": "High Friction",
                    "points": ["Manual handoffs", "Context switching", "Brittle scripts"],
                },
                "new_way": {
                    "label": "NEW MODEL",
                    "badge": "Automated",
                    "points": ["Zero human delay", "Full provenance", "Instant deploy"],
                },
            },
            {
                "n": 4,
                "archetype": "metric_grid_cta",
                "kicker": "EFFICIENCY GAINS",
                "title": "By The Numbers",
                "metrics": [
                    {"val": "99.9%", "label": "Reliability", "sub": "Zero downtime"},
                    {"val": "10x", "label": "Speed", "sub": "Autonomous"},
                ],
                "cta_box": {"title": "Start Building Today", "sub": "Follow the blueprint"},
            },
        ],
    }

    html_out = generate_carousel_html(sample_deck, channel="instagram")

    # 1. Slide wrapper index checks
    assert 'data-slide-idx="0"' in html_out
    assert 'data-slide-idx="1"' in html_out
    assert 'data-slide-idx="2"' in html_out
    assert 'data-slide-idx="3"' in html_out

    # 2. Editorial hook fields
    assert 'data-field="headline_pre"' in html_out
    assert 'data-field="headline_accent"' in html_out
    assert 'data-field="boxed_keyword"' in html_out
    assert 'data-field="anchor_stat_label"' in html_out
    assert 'data-field="anchor_stat_value"' in html_out

    # 3. Vertical journey fields
    assert 'data-field="milestone_title"' in html_out
    assert 'data-field="milestone_desc"' in html_out
    assert 'data-field="final_milestone_title"' in html_out

    # 4. Comparison fields
    assert 'data-field="old_way_label"' in html_out
    assert 'data-field="old_way_badge"' in html_out
    assert 'data-field="old_way_point"' in html_out
    assert 'data-field="new_way_label"' in html_out
    assert 'data-field="new_way_point"' in html_out

    # 5. Metrics fields
    assert 'data-field="metric_val"' in html_out
    assert 'data-field="metric_label"' in html_out
    assert 'data-field="cta_title"' in html_out


def test_extract_slide_fields_from_html_utility():
    """Verify HTML parsing utility correctly extracts scalar and indexed data-field values."""
    mock_html = """
    <div id="slide-1" data-slide-idx="0" class="editorial-slide">
        <h2 data-field="headline">Modern Data Stack</h2>
        <div data-field="kicker">EXECUTIVE GUIDE</div>
        <div data-field="boxed_keyword">REACTIVE LOOPS</div>
        <div data-field="anchor_stat_value">100X SCALE</div>
    </div>
    <div id="slide-2" data-slide-idx="1" class="editorial-slide">
        <h2 data-field="headline">Execution Journey</h2>
        <div data-field="milestone_title" data-sub-idx="0">Step One Ingestion</div>
        <div data-field="milestone_desc" data-sub-idx="0">Streaming source events</div>
        <div data-field="milestone_title" data-sub-idx="1">Step Two Processing</div>
        <div data-field="milestone_desc" data-sub-idx="1">Windowed aggregation</div>
    </div>
    """

    fields_map = extract_slide_fields_from_html(mock_html)
    assert 0 in fields_map
    assert 1 in fields_map

    s0 = fields_map[0]
    assert s0["headline"] == "Modern Data Stack"
    assert s0["kicker"] == "EXECUTIVE GUIDE"
    assert s0["boxed_keyword"] == "REACTIVE LOOPS"
    assert s0["anchor_stat_value"] == "100X SCALE"

    s1 = fields_map[1]
    assert s1["headline"] == "Execution Journey"
    assert isinstance(s1["milestone_title"], list)
    assert s1["milestone_title"][0] == "Step One Ingestion"
    assert s1["milestone_title"][1] == "Step Two Processing"
    assert s1["milestone_desc"][0] == "Streaming source events"
    assert s1["milestone_desc"][1] == "Windowed aggregation"


def test_bidirectional_archetype_sync_in_update_carousel_content():
    """Verify that editing rich visual archetypes updates both HTML and structured carousel.json."""
    job = create_job("carousel", "topic", "Archetype Sync Verification")
    job_id = job["id"]
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    root_json = job_dir / "carousel.json"
    root_html = job_dir / "carousel.html"

    initial_deck = {
        "title": "Initial Strategic Deck",
        "template": "bold_editorial",
        "slides": [
            {
                "n": 1,
                "archetype": "editorial_hook",
                "headline_pre": "HOW TO",
                "headline_accent": "SCALE",
                "boxed_keyword": "MICROSERVICES",
                "anchor_stat": {"label": "VELOCITY:", "value": "5X"},
            },
            {
                "n": 2,
                "archetype": "vertical_journey",
                "milestones": [
                    {"num": "01", "title": "Old Ingestion", "desc": "Old description"},
                ],
                "final_milestone": {"title": "Old Offer", "desc": "Old terms"},
            },
            {
                "n": 3,
                "archetype": "comparison",
                "old_way": {
                    "label": "OLD ARCHITECTURE",
                    "badge": "Legacy",
                    "points": ["Monolithic database", "Synchronous RPC"],
                },
                "new_way": {
                    "label": "EVENT DRIVEN",
                    "badge": "Modern",
                    "points": ["Decoupled topics", "Independent workers"],
                },
            },
        ],
    }

    with open(root_json, "w", encoding="utf-8") as f:
        json.dump(initial_deck, f)
    root_html.write_text("<html><body>Initial HTML</body></html>", encoding="utf-8")

    create_content(job_id=job_id, format_type="carousel", template="bold_editorial", title="Initial Strategic Deck", files=[])

    # Simulate client submitting edits with custom_fields
    payload = {
        "channel": "instagram",
        "sync_all": False,
        "deck": {
            "title": "Updated Production Architecture",
            "slides": [
                {
                    "n": 1,
                    "custom_fields": {
                        "headline_pre": "HOW TO",
                        "headline_accent": "ACCELERATE",
                        "boxed_keyword": "EVENT MESH",
                        "anchor_stat_value": "50X VELOCITY",
                    },
                },
                {
                    "n": 2,
                    "custom_fields": {
                        "milestone_title": ["Decoupled Ingestion Pipeline"],
                        "milestone_desc": ["Zero backpressure buffering"],
                        "final_milestone_title": ["Audited Production Release"],
                    },
                },
                {
                    "n": 3,
                    "custom_fields": {
                        "old_way_label": "FRAGILE MONOLITH",
                        "old_way_point": ["Single point of failure", "Chained blocking HTTP"],
                        "new_way_label": "REACTIVE EVENT MESH",
                        "new_way_point": ["Kafka commit log", "Ephemeral lambda processors"],
                    },
                },
            ],
        },
    }

    result = update_carousel_content(job_id, payload)
    assert result["status"] == "updated"

    # Verify root and channel carousel.json updated with high-fidelity archetype values
    with open(root_json, "r", encoding="utf-8") as f:
        updated_deck = json.load(f)

    # 1. Slide 1 editorial hook checks
    s1 = updated_deck["slides"][0]
    assert s1["headline_accent"] == "ACCELERATE"
    assert s1["boxed_keyword"] == "EVENT MESH"
    assert s1["anchor_stat"]["value"] == "50X VELOCITY"

    # 2. Slide 2 journey milestone checks
    s2 = updated_deck["slides"][1]
    assert s2["milestones"][0]["title"] == "Decoupled Ingestion Pipeline"
    assert s2["milestones"][0]["desc"] == "Zero backpressure buffering"
    assert s2["final_milestone"]["title"] == "Audited Production Release"

    # 3. Slide 3 comparison checks
    s3 = updated_deck["slides"][2]
    assert s3["old_way"]["label"] == "FRAGILE MONOLITH"
    assert "Single point of failure" in s3["old_way"]["points"]
    assert s3["new_way"]["label"] == "REACTIVE EVENT MESH"
    assert "Kafka commit log" in s3["new_way"]["points"]

    # 4. Non-text structural metadata preserved
    assert s1["archetype"] == "editorial_hook"
    assert s2["archetype"] == "vertical_journey"
    assert s3["archetype"] == "comparison"


def test_backup_and_revert_carousel_content():
    """Verify carousel backup is preserved and can be reverted cleanly."""
    job = create_job("carousel", "topic", "Revert Verification")
    job_id = job["id"]
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    root_json = job_dir / "carousel.json"
    root_html = job_dir / "carousel.html"
    initial_deck = {
        "title": "Original Immutable Deck",
        "slides": [{"n": 1, "headline": "Original Headline", "bullets": ["Point A"]}],
    }
    with open(root_json, "w", encoding="utf-8") as f:
        json.dump(initial_deck, f)
    root_html.write_text("<html>Original Content</html>", encoding="utf-8")

    # First update creates backup
    update_carousel_content(job_id, {
        "channel": "instagram",
        "deck": {
            "title": "Mutated Deck Title",
            "slides": [{"n": 1, "headline": "Mutated Headline", "bullets": ["Mutated Point"]}],
        },
    })

    assert (job_dir / "carousel.orig.json").exists()
    assert (job_dir / "carousel.orig.html").exists()

    # Revert back
    revert_result = revert_carousel_content(job_id)
    assert revert_result["status"] == "reverted"

    with open(root_json, "r", encoding="utf-8") as f:
        reverted_deck = json.load(f)
    assert reverted_deck["title"] == "Original Immutable Deck"
    assert reverted_deck["slides"][0]["headline"] == "Original Headline"


def test_gateway_finalize_job_with_custom_studio_draft():
    """Verify POST /api/jobs/{job_id}/finalize promotes in-studio custom edits."""
    job = create_job("carousel", "topic", "Studio Draft Finalization")
    job_id = job["id"]

    # Save initial precomputed candidate draft
    initial_preview = "<html><body>Initial Studio Preview</body></html>"
    save_template_draft(
        job_id=job_id,
        format_type="carousel",
        template_id="bold_editorial",
        draft_data={"title": "Draft Initial", "slides": [{"n": 1, "headline": "Draft Initial"}]},
        preview_html=initial_preview,
    )

    client = TestClient(gateway_app)

    # User customized the draft inside Template Studio
    custom_preview = "<!DOCTYPE html><html><body><h1>Custom Studio Customized Headline</h1></body></html>"
    custom_deck = {
        "title": "Custom Studio Edited Deck",
        "slides": [
            {
                "n": 1,
                "headline": "Custom Studio Customized Headline",
                "bullets": ["Point 1 from Studio", "Point 2 from Studio"],
            }
        ],
    }

    req_body = {
        "format": "carousel",
        "template_id": "bold_editorial",
        "expand_with_ai": True,
        "custom_draft": {
            "preview_html": custom_preview,
            "draft_data": custom_deck,
        },
    }

    resp = client.post(f"/api/jobs/{job_id}/finalize", json=req_body)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completed"

    # Confirm carousel.json in job directory holds the custom in-studio edits
    job_dir = DATA_DIR / "jobs" / job_id
    with open(job_dir / "carousel.json", "r", encoding="utf-8") as f:
        final_deck = json.load(f)

    assert final_deck["title"] == "Custom Studio Edited Deck"
    assert final_deck["slides"][0]["headline"] == "Custom Studio Customized Headline"
