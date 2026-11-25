"""Unit and integration tests for Freeform Drag-and-Drop Carousel Canvas (Phases 63-66)."""

import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from services.gateway.main import app as gateway_app
from services.svc_carousel.html_generator import (
    apply_element_positions_to_slide_html,
    generate_carousel_html,
    generate_single_slide_html,
)
from services.svc_carousel.pipeline import (
    extract_slide_fields_from_html,
    update_carousel_content,
)
from shared.config import DATA_DIR
from shared.queries_content import get_template_draft, save_template_draft
from shared.queries_jobs import create_job, get_job


@pytest.fixture
def client():
    return TestClient(gateway_app)


def test_html_generator_renders_custom_positions():
    """Verify that element_positions are converted into absolute positioning styles and data-pos attributes."""
    deck_data = {
        "title": "Drag and Drop Test Deck",
        "template": "bold_editorial",
        "slides": [
            {
                "n": 1,
                "archetype": "editorial_hook",
                "headline_pre": "WHY WE STOPPED",
                "headline_accent": "ETL BATCHES",
                "boxed_keyword": "EVENT STREAMING",
                "element_positions": {
                    "headline_pre": {"x": 14.5, "y": 22.0},
                    "headline_accent": {"x": 14.5, "y": 35.0},
                },
            },
            {
                "n": 2,
                "archetype": "vertical_journey",
                "title": "Execution Journey",
                "bullets": ["Contract Registry", "Partition Routing"],
                "element_positions": {
                    "title": {"x": 20.0, "y": 18.0},
                    "bullets_0": {"x": 25.0, "y": 40.0},
                },
            },
        ],
    }

    # 1. Full deck HTML
    html_deck = generate_carousel_html(deck_data, channel="linkedin")
    assert 'data-pos-x="14.50"' in html_deck
    assert 'data-pos-y="22.00"' in html_deck
    assert 'position: absolute !important' in html_deck
    assert 'left: 14.50%' in html_deck
    assert 'top: 22.00%' in html_deck
    assert 'custom-drag-positioned' in html_deck

    # 2. Single slide HTML (used for high-res PNG export)
    html_slide1 = generate_single_slide_html(deck_data["slides"][0], slide_index=1, total_slides=2)
    assert 'data-pos-x="14.50"' in html_slide1
    assert 'data-pos-y="22.00"' in html_slide1
    assert 'left: 14.50%' in html_slide1


def test_extract_slide_positions_from_html():
    """Verify extract_slide_fields_from_html extracts data-pos coordinates per slide."""
    sample_html = """
    <div id="slide-1" data-slide-idx="0" class="editorial-slide">
        <h2 data-field="title" data-pos-x="12.50" data-pos-y="33.00">Custom Positioned Title</h2>
        <div data-field="bullets" data-sub-idx="0" data-pos-x="22.00" data-pos-y="55.50">Custom Bullet 1</div>
    </div>
    <div id="slide-2" data-slide-idx="1" class="editorial-slide">
        <h2 data-field="title">Default Title</h2>
    </div>
    """
    fields = extract_slide_fields_from_html(sample_html)
    assert 0 in fields
    assert "element_positions" in fields[0]
    pos = fields[0]["element_positions"]
    assert pos["title"] == {"x": 12.5, "y": 33.0}
    assert pos["bullets_0"] == {"x": 22.0, "y": 55.5}

    # Slide 2 should have no element_positions
    assert 1 in fields
    assert "element_positions" not in fields[1]


def test_update_carousel_content_preserves_positions(tmp_path):
    """Verify update_carousel_content preserves element_positions across content edits."""
    job = create_job(source_kind="text", source_value="Position Sync Test", options={})
    job_id = job["id"]
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    initial_deck = {
        "title": "Initial Deck",
        "slides": [
            {
                "n": 1,
                "title": "Slide 1",
                "bullets": ["Point A"],
            }
        ],
    }
    with open(job_dir / "carousel.json", "w", encoding="utf-8") as f:
        json.dump(initial_deck, f)

    # Update with custom positions
    payload = {
        "channel": "instagram",
        "deck": {
            "title": "Updated Deck",
            "slides": [
                {
                    "n": 1,
                    "title": "Edited Slide 1",
                    "element_positions": {
                        "title": {"x": 18.0, "y": 28.5},
                    },
                }
            ],
        },
    }
    res = update_carousel_content(job_id=job_id, payload=payload)
    assert res is not None

    with open(job_dir / "carousel.json", "r", encoding="utf-8") as f:
        saved_deck = json.load(f)

    slide1 = saved_deck["slides"][0]
    assert slide1["title"] == "Edited Slide 1"
    assert "element_positions" in slide1
    assert slide1["element_positions"]["title"] == {"x": 18.0, "y": 28.5}


def test_reset_slide_positions():
    """Verify that clearing element_positions restores default flow without absolute coordinates."""
    slide_with_pos = {
        "n": 1,
        "archetype": "editorial_hook",
        "headline_pre": "WHY WE STOPPED",
        "headline_accent": "BATCH ETL",
        "boxed_keyword": "EVENT STREAMING",
        "element_positions": {"headline_accent": {"x": 50.0, "y": 50.0}},
    }
    html_custom = generate_single_slide_html(slide_with_pos, slide_index=1, total_slides=2)
    assert "custom-drag-positioned" in html_custom
    assert 'data-pos-x="50.00"' in html_custom

    # Reset positions by passing empty or None
    slide_reset = {
        "n": 1,
        "archetype": "editorial_hook",
        "headline_pre": "WHY WE STOPPED",
        "headline_accent": "BATCH ETL",
        "boxed_keyword": "EVENT STREAMING",
        "element_positions": {},
    }
    html_reset = generate_single_slide_html(slide_reset, slide_index=1, total_slides=2)
    assert "custom-drag-positioned" not in html_reset
    assert "data-pos-x" not in html_reset


def test_gateway_save_and_finalize_with_custom_positions(client: TestClient):
    """End-to-end test verifying draft save with element_positions and finalization."""
    job = create_job("carousel", "topic", "Gateway Drag E2E")
    job_id = job["id"]

    # 1. Save draft with element_positions in DB
    save_template_draft(
        job_id=job_id,
        format_type="carousel",
        template_id="bold_editorial",
        draft_data={
            "title": "Custom Drag Positioned Deck",
            "slides": [
                {
                    "n": 1,
                    "archetype": "editorial_hook",
                    "headline_accent": "Slide with Dragged Title",
                    "element_positions": {
                        "headline_accent": {"x": 30.0, "y": 42.0},
                    },
                }
            ],
        },
        preview_html="<html><body>Preview with Dragged Position</body></html>",
    )

    fetched = get_template_draft(job_id, "carousel", "bold_editorial")
    assert fetched is not None
    assert fetched["draft_data"]["slides"][0]["element_positions"]["headline_accent"] == {"x": 30.0, "y": 42.0}

    # 2. Finalize with custom_draft containing element_positions
    fin_resp = client.post(
        f"/api/jobs/{job_id}/finalize",
        json={
            "format": "carousel",
            "template_id": "bold_editorial",
            "custom_draft": fetched["draft_data"],
        },
    )
    assert fin_resp.status_code == 200
