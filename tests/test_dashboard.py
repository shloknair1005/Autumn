"""Tests for dashboard stats API, error caps, and per-format retry."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from shared.config import DATA_DIR
from shared.db import apply_migrations, connect
from shared.queries_content import create_content, get_content, list_content
from shared.queries_jobs import (
    add_log,
    create_job,
    get_job,
    update_format_status,
    update_job_status,
)
from shared.queries_schedule import create_posts
from services.gateway.main import app as gateway_app
from services.orchestrator.main import app as orchestrator_app


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM scheduled_posts;")
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.commit()
    conn.close()
    yield


def test_stats_api_structure_and_error_capping():
    # 1. Create a job with format statuses
    job = create_job("text", "Stats test", options={"formats": ["blog", "carousel"]})
    update_job_status(job["id"], "complete")
    update_format_status(job["id"], "blog", "complete")
    update_format_status(job["id"], "carousel", "error")

    # 2. Create content item
    content = create_content(job["id"], "blog", "classic", "Blog", [])

    # 3. Create scheduled posts (1 pending, 1 posted, 1 failed)
    create_posts(content["id"], ["mastodon"], "2026-11-06T00:00:00Z")
    with connect() as conn:
        conn.execute("UPDATE scheduled_posts SET status = 'posted' WHERE platform = 'mastodon';")
        conn.commit()

    # 4. Insert 15 error logs
    for i in range(15):
        add_log(job["id"], f"Simulated error line {i}")

    client = TestClient(gateway_app)
    resp = client.get("/api/stats")
    assert resp.status_code == 200
    data = resp.json()

    # Check top-level keys
    assert "jobs" in data
    assert "formats" in data
    assert "posts" in data
    assert "recent_errors" in data

    # Check jobs counts
    assert data["jobs"]["total"] == 1
    assert data["jobs"]["complete"] == 1
    assert data["jobs"]["error"] == 0

    # Check format counts
    assert data["formats"]["blog"]["complete"] == 1
    assert data["formats"]["blog"]["error"] == 0
    assert data["formats"]["carousel"]["complete"] == 0
    assert data["formats"]["carousel"]["error"] == 1
    assert data["formats"]["video"]["complete"] == 0

    # Check post counts
    assert data["posts"]["posted"] == 1

    # Check recent_errors is capped at 10 and ordered newest first
    assert len(data["recent_errors"]) == 10
    assert "error line 14" in data["recent_errors"][0]["message"]


def test_retry_format_validation_and_conflict():
    job = create_job("text", "Validation test", options={"formats": ["blog"]})
    update_job_status(job["id"], "complete")
    update_format_status(job["id"], "blog", "complete")

    client = TestClient(gateway_app)

    # 1. Unknown format -> 422
    resp_unsupported = client.post(f"/api/jobs/{job['id']}/retry", json={"format": "hologram"})
    assert resp_unsupported.status_code == 422
    assert "Unsupported format" in resp_unsupported.json()["detail"]

    # 2. Unknown job -> 404
    resp_notfound = client.post("/api/jobs/missing-job-id/retry", json={"format": "blog"})
    assert resp_notfound.status_code == 404

    # 3. Retrying a succeeded format -> 409
    resp_conflict = client.post(f"/api/jobs/{job['id']}/retry", json={"format": "blog"})
    assert resp_conflict.status_code == 409
    assert "Only failed formats" in resp_conflict.json()["detail"]


def test_retry_failed_blog_success():
    import httpx
    job = create_job("text", "Retry blog test", options={"formats": ["blog"]})
    update_job_status(job["id"], "complete")
    update_format_status(job["id"], "blog", "error")

    # Add old dummy content item that should be deleted on retry
    old_content = create_content(job["id"], "blog", "classic", "Old Blog", [])
    assert get_content(old_content["id"]) is not None

    # Mock blog render response
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"content_id": "new-blog-123", "title": "New Blog"}

    orig_post = httpx.Client.post
    def custom_post(self, url, **kwargs):
        if not str(url).startswith("http"):
            return orig_post(self, url, **kwargs)
        return mock_resp

    with patch.object(httpx.Client, "post", custom_post):
        orch_client = TestClient(orchestrator_app)
        resp = orch_client.post("/rerun", json={"job_id": job["id"], "format": "blog"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "complete"

    # Verify old content was removed
    assert get_content(old_content["id"]) is None

    # Verify updated job status
    updated_job = get_job(job["id"])
    assert updated_job["format_status"]["blog"] == "complete"
    assert updated_job["status"] == "complete"


def test_retry_failure_leaves_job_complete_and_format_error():
    import httpx
    job = create_job("text", "Retry failure test", options={"formats": ["video"]})
    update_job_status(job["id"], "complete")
    update_format_status(job["id"], "video", "error")

    mock_resp = MagicMock()
    mock_resp.status_code = 502
    mock_resp.text = "Video render service down"

    orig_post = httpx.Client.post
    def custom_post(self, url, **kwargs):
        if not str(url).startswith("http"):
            return orig_post(self, url, **kwargs)
        return mock_resp

    with patch.object(httpx.Client, "post", custom_post):
        orch_client = TestClient(orchestrator_app)
        resp = orch_client.post("/rerun", json={"job_id": job["id"], "format": "video"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "error"

    updated_job = get_job(job["id"])
    assert updated_job["format_status"]["video"] == "error"
    # Job status remains complete (D2)
    assert updated_job["status"] == "complete"
