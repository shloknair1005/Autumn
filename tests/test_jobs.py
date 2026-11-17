"""Tests for job lifecycle, database queries, and API endpoints."""

import pytest
from fastapi.testclient import TestClient

from shared.db import apply_migrations, connect
from shared.queries_jobs import (
    create_job,
    delete_job,
    get_job,
    list_jobs,
)
from unittest.mock import MagicMock, patch
import httpx
from services.gateway.main import app as gateway_app
from services.orchestrator.main import app as orchestrator_app
from services.orchestrator.graph import run_job
from services.ingestion.main import app as ingestion_app
from services.svc_blog.main import app as blog_app
from services.svc_carousel.main import app as carousel_app


@pytest.fixture(autouse=True)
def setup_db():
    """Ensure database migrations are applied before running tests."""
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.commit()
    conn.close()
    yield


def test_create_and_get_job():
    job = create_job(
        source_kind="text",
        source_value="Building an AI content repurposing engine.",
        options={"formats": ["blog", "carousel", "video"]},
    )
    assert job["id"] is not None
    assert job["status"] == "queued"
    assert job["format_status"]["blog"] == "pending"
    assert job["format_status"]["carousel"] == "pending"
    assert job["format_status"]["video"] == "pending"

    fetched = get_job(job["id"])
    assert fetched is not None
    assert fetched["id"] == job["id"]
    assert fetched["source_value"] == "Building an AI content repurposing engine."
    assert "logs" in fetched


def test_orchestrator_graph_execution():
    job = create_job(
        source_kind="text",
        source_value="Sample text for orchestrator.",
        options={"formats": ["blog", "carousel"]},
    )
    import httpx
    ingestion_client = TestClient(ingestion_app)
    blog_client = TestClient(blog_app)
    carousel_client = TestClient(carousel_app)

    orig_post = httpx.Client.post

    def mock_post(self, url, **kwargs):
        if not str(url).startswith("http"):
            return orig_post(self, url, **kwargs)
        if "/ingest" in str(url):
            return ingestion_client.post("/ingest", **kwargs)
        if "/render" in str(url) and ":8103" in str(url):
            with patch("services.svc_blog.pipeline.generate", return_value='{"title": "Test Title", "sections": []}'):
                return blog_client.post("/render", **kwargs)
        if "/render" in str(url) and ":8104" in str(url):
            with patch(
                "services.svc_carousel.pipeline.generate",
                return_value='{"title": "Test Deck", "slides": [{"title":"1"},{"title":"2"},{"title":"3"},{"title":"4"},{"title":"5"}]}',
            ):
                return carousel_client.post("/render", **kwargs)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"ok": True}
        return mock_resp

    with patch.object(httpx.Client, "post", mock_post):
        result = run_job(job["id"])
        assert result["status"] == "complete"

    completed_job = get_job(job["id"])
    assert completed_job["status"] == "complete"
    log_messages = [log["message"] for log in completed_job["logs"]]
    assert any("orchestration started" in msg for msg in log_messages)
    assert any("blog" in msg for msg in log_messages)
    assert any("carousel" in msg for msg in log_messages)
    assert any("complete" in msg for msg in log_messages)


def test_gateway_api_job_lifecycle():
    client = TestClient(gateway_app)

    # 1. Validation error on missing source_value
    resp = client.post("/api/jobs", json={"source_kind": "text", "source_value": ""})
    assert resp.status_code == 422

    # 2. Create job
    resp = client.post(
        "/api/jobs",
        json={
            "source_kind": "text",
            "source_value": "Real API post test",
            "options": {"formats": ["blog", "carousel", "video"]},
        },
    )
    assert resp.status_code == 201
    created_job = resp.json()
    job_id = created_job["id"]
    assert created_job["status"] == "queued"

    # 3. Get job by ID
    resp = client.get(f"/api/jobs/{job_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == job_id

    # 4. List jobs
    resp = client.get("/api/jobs")
    assert resp.status_code == 200
    jobs = resp.json()["jobs"]
    assert len(jobs) >= 1
    assert jobs[0]["id"] == job_id

    # 5. Delete job
    resp = client.delete(f"/api/jobs/{job_id}")
    assert resp.status_code == 200
    assert resp.json()["ok"] is True

    # 6. Get deleted job returns 404
    resp = client.get(f"/api/jobs/{job_id}")
    assert resp.status_code == 404

    # 7. Delete non-existent job returns 404
    resp = client.delete("/api/jobs/non-existent-id")
    assert resp.status_code == 404


def test_orchestrator_api_run():
    job = create_job(
        source_kind="text",
        source_value="Testing /run endpoint",
        options={"formats": ["blog"]},
    )
    orch_client = TestClient(orchestrator_app)

    # Unknown job -> 404
    resp = orch_client.post("/run", json={"job_id": "unknown-uuid"})
    assert resp.status_code == 404

    # Real job -> runs graph and returns status
    ingestion_client = TestClient(ingestion_app)
    blog_client = TestClient(blog_app)
    carousel_client = TestClient(carousel_app)

    orig_post = httpx.Client.post

    def mock_post(self, url, **kwargs):
        if not str(url).startswith("http"):
            return orig_post(self, url, **kwargs)
        if "/ingest" in str(url):
            return ingestion_client.post("/ingest", **kwargs)
        if "/render" in str(url) and ":8103" in str(url):
            with patch("services.svc_blog.pipeline.generate", return_value='{"title": "Test Title", "sections": []}'):
                return blog_client.post("/render", **kwargs)
        if "/render" in str(url) and ":8104" in str(url):
            with patch(
                "services.svc_carousel.pipeline.generate",
                return_value='{"title": "Test Deck", "slides": [{"title":"1"},{"title":"2"},{"title":"3"},{"title":"4"},{"title":"5"}]}',
            ):
                return carousel_client.post("/render", **kwargs)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"ok": True}
        return mock_resp

    with patch.object(httpx.Client, "post", mock_post):
        resp = orch_client.post("/run", json={"job_id": job["id"]})
        assert resp.status_code == 200
        assert resp.json()["status"] == "complete"

    updated = get_job(job["id"])
    assert updated["status"] == "complete"
