"""Tests for carousel service, template presets, slide validation, and orchestrator integration."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from shared.db import apply_migrations, connect
from shared.queries_jobs import create_job, get_job
from services.gateway.main import app as gateway_app
from services.svc_carousel.main import app as carousel_app
from services.svc_carousel.templates.classic import validate_and_normalize_deck
from services.orchestrator.graph import run_job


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


def test_list_carousel_templates():
    client = TestClient(gateway_app)
    resp = client.get("/api/templates/carousel")
    assert resp.status_code == 200
    templates = resp.json()["templates"]
    ids = {t["id"] for t in templates}
    assert ids == {"classic", "listicle", "story", "visual_infographic", "one_pager", "bold_editorial"}


def test_deck_validation_rules():
    # 1. Too few slides (< 5)
    too_few = {"slides": [{"title": "1"}, {"title": "2"}]}
    errors = validate_and_normalize_deck(too_few)
    assert any("between 5 and 10" in e for e in errors)

    # 2. Slide 1 bullets are stripped to empty list
    deck = {
        "slides": [
            {"title": "Hook", "bullets": ["Should be removed"]},
            {"title": "Slide 2", "bullets": ["A" * 150]},  # > 100 chars
            {"title": "Slide 3", "bullets": ["1", "2", "3", "4", "5"]},  # > 4 bullets
            {"title": "Slide 4", "bullets": ["Point"]},
            {"title": "CTA Slide", "bullets": ["Follow me"]},
        ]
    }
    errors = validate_and_normalize_deck(deck)
    assert errors == []

    slides = deck["slides"]
    assert slides[0]["bullets"] == []  # Hook has 0 bullets
    assert len(slides[1]["bullets"][0]) <= 100  # Truncated to 100
    assert slides[1]["bullets"][0].endswith("...")
    assert len(slides[2]["bullets"]) == 4  # Truncated to max 4


@patch("services.svc_carousel.pipeline.generate")
def test_carousel_render_success_writes_file(mock_generate):
    mock_generate.return_value = json.dumps({
        "title": "5 Productivity Hacks",
        "template": "classic",
        "slides": [
            {"n": 1, "title": "Hook Slide", "bullets": []},
            {"n": 2, "title": "Hack 1", "bullets": ["Deep work mornings"]},
            {"n": 3, "title": "Hack 2", "bullets": ["Time boxing"]},
            {"n": 4, "title": "Hack 3", "bullets": ["Async first"]},
            {"n": 5, "title": "Call To Action", "bullets": ["Save for later"]},
        ],
    })

    job = create_job(source_kind="text", source_value="Transcript for carousel test", options={})
    client = TestClient(carousel_app)

    resp = client.post(
        "/render",
        json={"job_id": job["id"], "transcript": "Transcript for carousel test", "template_id": "classic"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["slide_count"] == 5
    assert len(data["files"]) == 1

    file_path = Path(data["files"][0])
    assert file_path.exists()
    assert file_path.name == "carousel.json"

    with open(file_path, "r", encoding="utf-8") as f:
        saved_deck = json.load(f)
    assert saved_deck["title"] == "5 Productivity Hacks"
    assert len(saved_deck["slides"]) == 5


@patch("services.svc_carousel.pipeline.generate")
def test_orchestrator_carousel_failure_isolation(mock_generate):
    mock_generate.side_effect = RuntimeError("Rate limit or model error")

    job = create_job(
        source_kind="text",
        source_value="Some transcript",
        options={"formats": ["blog", "carousel"]},
    )

    from services.ingestion.main import app as ingestion_app
    from services.svc_blog.main import app as blog_app_local
    from services.svc_carousel.main import app as carousel_app_local

    import httpx
    ingestion_client = TestClient(ingestion_app)
    blog_client = TestClient(blog_app_local)
    carousel_client = TestClient(carousel_app_local, raise_server_exceptions=False)

    orig_post = httpx.Client.post

    def mock_post(self, url, **kwargs):
        if not str(url).startswith("http"):
            return orig_post(self, url, **kwargs)
        if "/ingest" in str(url):
            return ingestion_client.post("/ingest", **kwargs)
        if "/render" in str(url) and ":8103" in str(url):
            # Blog succeeds
            with patch("services.svc_blog.pipeline.generate", return_value='{"title": "Blog Title", "sections": []}'):
                return blog_client.post("/render", **kwargs)
        if "/render" in str(url) and ":8104" in str(url):
            # Carousel fails
            return carousel_client.post("/render", **kwargs)
        resp = MagicMock()
        resp.status_code = 200
        return resp

    with patch.object(httpx.Client, "post", mock_post):
        result = run_job(job["id"])
        assert result["status"] == "complete"

    updated = get_job(job["id"])
    assert updated["status"] == "complete"
    assert updated["format_status"]["blog"] == "complete"
    assert updated["format_status"]["carousel"] == "error"
    assert updated["format_status"]["video"] == "pending"
