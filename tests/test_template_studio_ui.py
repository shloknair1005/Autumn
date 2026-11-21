"""Tests for Split-Screen Interactive Template Studio UI (Phase 44)."""

from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from services.gateway.main import app
from shared.queries_content import save_template_draft
from shared.queries_jobs import create_job


@pytest.fixture
def client():
    return TestClient(app)


def test_static_assets_served(client: TestClient):
    """Verify that template_studio.css and template_studio.js are served properly."""
    css_resp = client.get("/template_studio.css")
    assert css_resp.status_code == 200
    assert "template-studio-wrapper" in css_resp.text
    assert "--studio-navy" in css_resp.text

    js_resp = client.get("/template_studio.js")
    assert js_resp.status_code == 200
    assert "openTemplateStudio" in js_resp.text
    assert "bold_editorial" in js_resp.text


def test_index_html_studio_structure(client: TestClient):
    """Verify that index.html mounts the split-screen studio and document intake elements."""
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.text

    # Navigation link
    assert 'id="nav-template-studio"' in html

    # Studio workspace and iframe
    assert 'id="template-studio-section"' in html
    assert 'id="studio-preview-iframe"' in html
    assert 'id="studio-summary-drawer"' in html
    assert 'id="btn-studio-finalize"' in html

    # Document intake hints
    assert ".pdf" in html
    assert ".docx" in html


def test_studio_draft_hydration_flow(client: TestClient):
    """Verify that a job with pre-computed drafts hydrates cleanly for Template Studio."""
    job = create_job(
        source_kind="document",
        source_value="High-throughput stream processing with distributed state stores.",
        options={
            "topic": "Stream Processing",
            "executive_summary": {
                "thesis": "Distributed stream processing eliminates batch latency.",
                "takeaways": ["Sub-millisecond processing", "Exactly-once semantics"],
                "pillars": [{"title": "State Store", "description": "RocksDB backed"}],
                "metrics": ["10M events/sec", "99.999% SLA"],
                "flow": ["1. Ingestion", "2. State Mapping", "3. Sink"],
            },
        },
    )
    job_id = job["id"]

    # Seed bold editorial carousel draft
    save_template_draft(
        job_id=job_id,
        format_type="carousel",
        template_id="bold_editorial",
        draft_data={"title": "Stream Processing Playbook", "slides": [{"title": "Scale", "bullets": ["10M msg/s"]}]},
        preview_html="<div class='editorial-slide'>Stream Processing Playbook</div>",
    )

    # Fetch via Gateway API (what template_studio.js calls)
    drafts_resp = client.get(f"/api/jobs/{job_id}/drafts")
    assert drafts_resp.status_code == 200
    drafts_data = drafts_resp.json()
    assert len(drafts_data["drafts"]) == 1

    first_draft = drafts_data["drafts"][0]
    assert first_draft["template_id"] == "bold_editorial"
    assert "Stream Processing Playbook" in first_draft["preview_html"]
