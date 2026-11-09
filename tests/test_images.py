"""Tests for images service, code-rendered graphics, AI generation with fallback, and brand drawing."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
from PIL import Image
import pytest
from fastapi.testclient import TestClient

from shared.config import DATA_DIR
from shared.db import apply_migrations, connect
from shared.queries_content import create_content
from shared.queries_jobs import create_job
from services.svc_images.main import app as images_app
from services.svc_images.render import render_deck_code


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.execute("DELETE FROM settings;")
    conn.commit()
    conn.close()
    yield


def test_code_rendered_slide_dimensions_and_files():
    job = create_job(source_kind="text", source_value="Deck text", options={})
    job_dir = DATA_DIR / "jobs" / job["id"]
    job_dir.mkdir(parents=True, exist_ok=True)

    deck_data = {
        "title": "Test Dimensions Deck",
        "template": "classic",
        "slides": [
            {"n": 1, "title": "Hook Slide", "bullets": []},
            {"n": 2, "title": "Slide Two", "bullets": ["First point", "Second point"]},
        ],
    }
    json_path = job_dir / "carousel.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(deck_data, f)

    png_paths = render_deck_code(job["id"], deck_data, template="classic")
    assert len(png_paths) == 2

    for p in png_paths:
        with Image.open(p) as img:
            assert img.size == (1080, 1350)


def test_brand_drawing_logic():
    job = create_job(source_kind="text", source_value="Brand text", options={})
    job_dir = DATA_DIR / "jobs" / job["id"]
    job_dir.mkdir(parents=True, exist_ok=True)

    deck_data = {
        "title": "Brand Deck",
        "template": "classic",
        "slides": [{"n": 1, "title": "Slide", "bullets": []}],
    }

    # 1. Empty brand settings
    paths_empty = render_deck_code(job["id"], deck_data, template="classic")
    assert Path(paths_empty[0]).exists()

    # 2. Non-empty brand settings
    conn = connect()
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('brand_name', 'Autumn AI'), ('brand_handle', '@autumn_test');")
    conn.commit()
    conn.close()

    paths_branded = render_deck_code(job["id"], deck_data, template="classic")
    assert Path(paths_branded[0]).exists()


def test_render_api_unknown_method_returns_422():
    client = TestClient(images_app)
    resp = client.post("/render", json={"job_id": "test-id", "method": "banana"})
    assert resp.status_code == 422
    assert "Invalid image rendering method" in resp.json()["detail"]


@patch("services.svc_images.ai.httpx.Client.get")
def test_ai_method_fallback_to_code_rendering_on_network_failure(mock_get):
    mock_get.side_effect = Exception("Network connection refused")

    job = create_job(source_kind="text", source_value="Deck", options={})
    job_dir = DATA_DIR / "jobs" / job["id"]
    job_dir.mkdir(parents=True, exist_ok=True)

    deck_data = {
        "title": "AI Fallback Deck",
        "template": "classic",
        "slides": [{"n": 1, "title": "Slide 1", "bullets": []}],
    }
    with open(job_dir / "carousel.json", "w", encoding="utf-8") as f:
        json.dump(deck_data, f)

    content_item = create_content(
        job_id=job["id"],
        format_type="carousel",
        template="classic",
        title="AI Fallback Deck",
        files=[str(job_dir / "carousel.json")],
    )

    client = TestClient(images_app)
    resp = client.post(
        "/render",
        json={"job_id": job["id"], "content_id": content_item["id"], "method": "ai"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["files"]) == 1
    # Check that file was rendered via fallback
    assert Path(data["files"][0]).exists()


def test_rerender_carousel_endpoint():
    job = create_job(source_kind="text", source_value="Deck text", options={})
    job_id = job["id"]
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    deck_data = {
        "title": "Rerender Deck",
        "slides": [
            {"n": 1, "title": "Updated Hook", "bullets": []},
            {"n": 2, "title": "Updated Body", "bullets": ["Point 1"]},
        ],
    }
    with open(job_dir / "carousel.json", "w", encoding="utf-8") as f:
        json.dump(deck_data, f)

    client = TestClient(images_app)
    resp = client.post(f"/images/carousel/{job_id}/re-render")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "rendered"
    assert data["rendered_count"] == 2
    for f in data["files"]:
        assert Path(f).exists()
