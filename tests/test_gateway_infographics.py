"""Unit tests for Gateway API infographic toggle plumbing and static UI."""

import io
from fastapi.testclient import TestClient
import pytest

from shared.db import apply_migrations, connect
from shared.queries_jobs import get_job
from services.gateway.main import app as gateway_app


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.commit()
    conn.close()
    yield


def test_gateway_api_create_job_default_include_infographics():
    client = TestClient(gateway_app)
    resp = client.post(
        "/api/jobs",
        json={"source_kind": "text", "source_value": "Infographic toggle test"},
    )
    assert resp.status_code == 201
    job_id = resp.json()["id"]
    job = get_job(job_id)
    assert job["options"].get("include_infographics") is True


def test_gateway_api_create_job_explicit_include_infographics_false():
    client = TestClient(gateway_app)
    resp = client.post(
        "/api/jobs",
        json={
            "source_kind": "text",
            "source_value": "Infographics disabled test",
            "options": {"include_infographics": False, "formats": ["blog"]},
        },
    )
    assert resp.status_code == 201
    job_id = resp.json()["id"]
    job = get_job(job_id)
    assert job["options"].get("include_infographics") is False


def test_gateway_upload_job_include_infographics_form():
    client = TestClient(gateway_app)
    file_bytes = io.BytesIO(b"Sample upload transcript for infographics test")
    resp = client.post(
        "/api/jobs/upload",
        files={"file": ("transcript.txt", file_bytes, "text/plain")},
        data={"include_infographics": "false"},
    )
    assert resp.status_code == 201
    job_id = resp.json()["id"]
    job = get_job(job_id)
    assert job["options"].get("include_infographics") is False


def test_gateway_static_index_contains_infographic_toggle():
    client = TestClient(gateway_app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "include-infographics-toggle" in resp.text
