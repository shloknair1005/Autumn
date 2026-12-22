"""Integration tests for Gateway focus hashtags job creation and file upload APIs."""

import io
import json
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from services.gateway.main import app as gateway_app
from shared.db import apply_migrations, connect
from shared.queries_jobs import get_job


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM regeneration_events;")
    conn.execute("DELETE FROM scheduled_posts;")
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.commit()
    conn.close()
    yield


@patch("services.gateway.routes_jobs._trigger_orchestrator")
def test_gateway_create_job_with_and_without_focus_hashtags(mock_trigger):
    client = TestClient(gateway_app)

    # 1. With comma-separated focus hashtags string
    resp1 = client.post(
        "/api/jobs",
        json={
            "source_kind": "text",
            "source_value": "AI in art",
            "video_path": "data/recordings/demo.mp4",
            "focus_hashtags": "#creativity, #abstract, #technology",
            "options": {"formats": ["blog", "carousel"]},
        },
    )
    assert resp1.status_code == 201
    job1 = resp1.json()
    assert job1["options"]["focus_hashtags"] == ["creativity", "abstract", "technology"]

    # 2. Without focus hashtags (remains completely optional)
    resp2 = client.post(
        "/api/jobs",
        json={
            "source_kind": "text",
            "source_value": "AI in healthcare",
            "video_path": "data/recordings/demo.mp4",
            "options": {"formats": ["blog"]},
        },
    )
    assert resp2.status_code == 201
    job2 = resp2.json()
    assert "focus_hashtags" not in job2["options"]


@patch("services.gateway.routes_jobs._trigger_orchestrator")
def test_gateway_upload_job_with_focus_hashtags(mock_trigger):
    client = TestClient(gateway_app)
    file_content = b"Long document discussing AI creativity, abstract brushwork, and neural network architectures."

    resp = client.post(
        "/api/jobs/upload",
        files={
            "document_file": ("art_notes.txt", io.BytesIO(file_content), "text/plain"),
            "video_file": ("demo.mp4", io.BytesIO(b"fake-video-bytes"), "video/mp4"),
        },
        data={
            "formats": json.dumps(["blog", "carousel"]),
            "focus_hashtags": json.dumps(["#creativity", "#abstract", "#technology"]),
        },
    )
    assert resp.status_code == 201
    created = resp.json()
    fetched = get_job(created["id"])
    assert fetched["options"]["focus_hashtags"] == ["creativity", "abstract", "technology"]
