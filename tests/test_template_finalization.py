"""Tests for Automated High-Res Asset Finalization & Presentation Hub (Phase 45)."""

import zipfile
from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from services.gateway.main import app
from shared.queries_content import get_template_draft, list_content, save_template_draft
from shared.queries_jobs import create_job, get_job


@pytest.fixture
def client():
    return TestClient(app)


def test_carousel_finalization_flow(client: TestClient):
    """Verify that finalizing a carousel candidate draft generates deliverables and zip bundle."""
    job = create_job(
        source_kind="text",
        source_value="High-Performance Microservice Playbook",
        options={"topic": "Microservices"},
    )
    job_id = job["id"]

    # Seed bold editorial carousel draft
    save_template_draft(
        job_id=job_id,
        format_type="carousel",
        template_id="bold_editorial",
        draft_data={
            "title": "Microservices Playbook",
            "slides": [
                {"title": "Hook", "bullets": ["Decouple services"]},
                {"title": "Architecture", "bullets": ["Event-driven streaming"]},
            ],
        },
        preview_html="<div class='bold-editorial'>Microservices Playbook</div>",
    )

    # Call finalize endpoint
    resp = client.post(
        f"/api/jobs/{job_id}/finalize",
        json={"format": "carousel", "template_id": "bold_editorial"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["job_id"] == job_id
    assert data["status"] == "completed"

    # Verify job record updated
    updated_job = get_job(job_id)
    assert updated_job["status"] == "complete"
    assert updated_job["options"]["finalized_template"] == "bold_editorial"
    assert updated_job["format_status"]["carousel"] == "complete"

    # Verify content_items was populated
    items = list_content(job_id)
    carousel_items = [it for it in items if it["format"] == "carousel"]
    assert len(carousel_items) >= 1
    assert carousel_items[0]["template"] == "bold_editorial"

    # Verify draft is marked selected
    draft = get_template_draft(job_id, "carousel", "bold_editorial")
    assert draft["is_selected"] is True

    # Verify download zip bundle endpoint
    bundle_resp = client.get(f"/api/jobs/{job_id}/bundle")
    assert bundle_resp.status_code == 200
    assert bundle_resp.headers["content-type"] == "application/zip"
    assert len(bundle_resp.content) > 100


def test_blog_finalization_flow(client: TestClient):
    """Verify that finalizing a blog candidate draft compiles markdown, html, and deliverables."""
    job = create_job(
        source_kind="text",
        source_value="Modern Data Architecture and Streaming Fundamentals",
        options={"topic": "Data Architecture"},
    )
    job_id = job["id"]

    # Seed classic blog draft
    save_template_draft(
        job_id=job_id,
        format_type="blog",
        template_id="classic",
        draft_data={
            "title": "Modern Data Architecture Essay",
            "subtitle": "Engineering resilient platforms",
            "tldr": "Decouple compute from storage.",
            "sections": [
                {"heading": "Pillar 1", "content": "Lakehouse storage formats."},
                {"heading": "Pillar 2", "content": "Real-time streaming engines."},
            ],
        },
        preview_html="<article>Modern Data Architecture Essay</article>",
    )

    # Call finalize endpoint
    resp = client.post(
        f"/api/jobs/{job_id}/finalize",
        json={"format": "blog", "template_id": "classic"},
    )
    assert resp.status_code == 200

    # Verify content_items was populated
    items = list_content(job_id)
    blog_items = [it for it in items if it["format"] == "blog"]
    assert len(blog_items) >= 1
    assert blog_items[0]["template"] == "classic"

    # Verify draft is marked selected
    draft = get_template_draft(job_id, "blog", "classic")
    assert draft["is_selected"] is True

    # Verify download zip bundle endpoint
    bundle_resp = client.get(f"/api/jobs/{job_id}/bundle")
    assert bundle_resp.status_code == 200
    assert bundle_resp.headers["content-type"] == "application/zip"


def test_blog_finalization_with_custom_code_snippet_draft(client: TestClient):
    """Verify that custom code snippet edits from Template Studio are preserved in final blog deliverables."""
    job = create_job(
        source_kind="text",
        source_value="Kafka Streaming Architecture",
        options={"topic": "Kafka"},
    )
    job_id = job["id"]

    custom_code = "def process_events(stream):\n    for event in stream:\n        yield transform(event)"
    custom_draft = {
        "preview_html": f"<article><h1>Kafka Essay</h1><pre><code class='language-python'>{custom_code}</code></pre></article>",
        "draft_data": {
            "title": "Kafka Real-Time Streaming Architecture",
            "subtitle": "Processing high-throughput events",
            "sections": [
                {
                    "heading": "Stream Processing Core",
                    "content": "Low latency stream transformation loop.",
                    "code_snippet": {
                        "code": custom_code,
                        "language": "python",
                        "filename": "stream_processor.py",
                    },
                }
            ],
        },
    }

    # Finalize with custom edited draft payload
    resp = client.post(
        f"/api/jobs/{job_id}/finalize",
        json={
            "format": "blog",
            "template_id": "classic",
            "custom_draft": custom_draft,
        },
    )
    assert resp.status_code == 200

    # Verify draft data persisted the edited code
    draft = get_template_draft(job_id, "blog", "classic")
    assert draft["is_selected"] is True
    assert draft["draft_data"]["sections"][0]["code_snippet"]["code"] == custom_code

    # Verify files created in job directory contain the custom code
    from shared.config import DATA_DIR
    job_dir = DATA_DIR / "jobs" / job_id
    md_file = job_dir / "blog.md"
    assert md_file.exists()
    md_content = md_file.read_text(encoding="utf-8")
    assert "def process_events(stream):" in md_content
    assert "stream_processor.py" in md_content

    html_file = job_dir / "blog.html"
    assert html_file.exists()
    html_content = html_file.read_text(encoding="utf-8")
    assert "process_events" in html_content

