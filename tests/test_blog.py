"""Tests for blog service, template presets, and orchestrator blog node."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from shared.db import apply_migrations, connect
from shared.queries_content import list_templates
from shared.queries_jobs import create_job, get_job
from services.gateway.main import app as gateway_app
from services.svc_blog.main import app as blog_app
from services.orchestrator.graph import run_job


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.execute("DELETE FROM templates WHERE is_custom = 1;")
    conn.commit()
    conn.close()
    yield


def test_list_templates_returns_three_presets():
    client = TestClient(gateway_app)
    resp = client.get("/api/templates/blog")
    assert resp.status_code == 200
    templates = resp.json()["templates"]
    ids = {t["id"] for t in templates}
    assert ids == {"classic", "how_to", "listicle"}


def test_render_unknown_template_returns_422():
    client = TestClient(blog_app)
    resp = client.post(
        "/render",
        json={"job_id": "test-job", "transcript": "Some text", "template_id": "non_existent"},
    )
    assert resp.status_code == 422


@patch("services.svc_blog.pipeline.generate")
def test_render_success_writes_files(mock_generate):
    mock_generate.return_value = json.dumps({
        "title": "Mastering Agentic Workflows",
        "sections": [
            {"heading": "Introduction", "content": "Agents are reshaping software."},
            {"heading": "Implementation", "content": "Use LangGraph and FastAPI."},
        ],
        "tags": ["ai", "agents"],
    })

    job = create_job(source_kind="text", source_value="Transcript for blog test", options={})
    client = TestClient(blog_app)

    resp = client.post(
        "/render",
        json={"job_id": job["id"], "transcript": "Transcript for blog test", "template_id": "classic"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Mastering Agentic Workflows"
    assert len(data["files"]) >= 2

    # Check files exist on disk
    for file_path in data["files"]:
        p = Path(file_path)
        assert p.exists()
        assert p.stat().st_size > 0


@patch("services.svc_blog.pipeline.generate")
def test_orchestrator_blog_failure_isolates_error(mock_generate):
    mock_generate.side_effect = RuntimeError("Missing environment variable: GROQ_API_KEY")

    job = create_job(
        source_kind="text",
        source_value="Some transcript",
        options={"formats": ["blog"]},
    )

    from services.ingestion.main import app as ingestion_app
    from services.svc_blog.main import app as blog_app_local

    import httpx
    ingestion_client = TestClient(ingestion_app)
    blog_client = TestClient(blog_app_local, raise_server_exceptions=False)

    orig_post = httpx.Client.post

    def mock_post(self, url, **kwargs):
        if not str(url).startswith("http"):
            return orig_post(self, url, **kwargs)
        if "/ingest" in str(url):
            return ingestion_client.post("/ingest", **kwargs)
        if "/render" in str(url) and ":8103" in str(url):
            return blog_client.post("/render", **kwargs)
        resp = MagicMock()
        resp.status_code = 200
        return resp

    with patch.object(httpx.Client, "post", mock_post):
        result = run_job(job["id"])
        # The job still finishes complete because error is isolated per format
        assert result["status"] == "complete"

    updated = get_job(job["id"])
    assert updated["status"] == "complete"
    assert updated["format_status"]["blog"] == "error"
    assert updated["format_status"]["carousel"] == "pending"
    assert updated["format_status"]["video"] == "pending"

    logs = [l["message"] for l in updated["logs"]]
    assert any("Blog generation" in m for m in logs)
