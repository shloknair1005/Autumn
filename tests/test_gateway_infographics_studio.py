"""Integration tests for Gateway Infographics Studio endpoints and Web UI wiring (Phase 31)."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from shared.db import apply_migrations, connect
from services.gateway.main import app as gateway_app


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


def test_gateway_showcase_endpoint():
    """Verify GET /api/infographics/showcase returns curated gallery with all 12 archetypes."""
    client = TestClient(gateway_app)
    resp = client.get("/api/infographics/showcase")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert data["total"] >= 12

    items = data["items"]
    categories = {x["category"] for x in items}
    assert "architecture" in categories
    assert "flowchart" in categories
    assert "story" in categories
    assert "decision" in categories

    archetypes = {x["archetype"] for x in items}
    assert "layered_architecture" in archetypes
    assert "hub_and_spoke" in archetypes
    assert "primitives_grid" in archetypes
    assert "flowchart" in archetypes
    assert "pipeline" in archetypes
    assert "flywheel_loop" in archetypes
    assert "narrative_story" in archetypes
    assert "evolution_roadmap" in archetypes
    assert "anti_pattern_vs_solution" in archetypes
    assert "decision_matrix" in archetypes
    assert "quadrant_matrix" in archetypes
    assert "metrics_callout" in archetypes

    for item in items:
        assert item["data_uri"].startswith("data:image/png;base64,")
        assert "spec" in item
        assert "title" in item


def test_gateway_showcase_image_serve():
    """Verify GET /api/infographics/showcase/image/{item_id} serves image/png."""
    client = TestClient(gateway_app)
    resp = client.get("/api/infographics/showcase/image/showcase-arch-01")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert len(resp.content) > 10000


def test_gateway_showcase_image_not_found():
    """Verify GET /api/infographics/showcase/image/{item_id} returns 404 for unknown image."""
    client = TestClient(gateway_app)
    resp = client.get("/api/infographics/showcase/image/unknown-diagram-id")
    assert resp.status_code == 404


def test_gateway_generate_standalone_diagram():
    """Verify POST /api/infographics/generate synthesizes and renders diagram on demand."""
    client = TestClient(gateway_app)
    payload = {
        "topic": "Autonomous Microservice Mesh",
        "archetype": "flowchart",
        "title": "Autonomous Microservice Mesh Flow",
        "caption": "Validation gates and direct execution paths",
    }
    resp = client.post("/api/infographics/generate", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["archetype"] == "flowchart"
    assert data["data_uri"].startswith("data:image/png;base64,")
    assert Path(data["image_path"]).exists()
    assert "spec" in data


def test_gateway_generate_standalone_invalid_archetype():
    """Verify POST /api/infographics/generate returns 422 for invalid archetype."""
    client = TestClient(gateway_app)
    resp = client.post(
        "/api/infographics/generate",
        json={"topic": "Test Invalid", "archetype": "bad_archetype"},
    )
    assert resp.status_code == 422


def test_gateway_static_ui_wiring():
    """Verify Gateway Web UI serves Infographics Studio nav, section, and lightbox modal."""
    client = TestClient(gateway_app)

    # index.html
    resp_html = client.get("/")
    assert resp_html.status_code == 200
    html_text = resp_html.text
    assert 'id="nav-studio"' in html_text
    assert 'id="studio-section"' in html_text
    assert 'id="studio-generate-form"' in html_text
    assert 'id="studio-category-filters"' in html_text
    assert 'id="studio-gallery-grid"' in html_text
    assert 'id="studio-lightbox-modal"' in html_text
    assert 'id="lightbox-img"' in html_text

    # app.js
    resp_js = client.get("/app.js")
    assert resp_js.status_code == 200
    js_text = resp_js.text
    assert "loadShowcaseGallery" in js_text
    assert "openStudioLightbox" in js_text
    assert "studio-generate-form" in js_text

    # app.css
    resp_css = client.get("/app.css")
    assert resp_css.status_code == 200
    css_text = resp_css.text
    assert ".studio-card" in css_text
    assert ".studio-card-img-wrap" in css_text
