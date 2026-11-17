"""Integration tests for Gateway and Orchestrator selective regeneration endpoints."""

from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from services.gateway.main import app as gateway_app
from services.orchestrator.main import app as orchestrator_app
from shared.db import apply_migrations, connect
from shared.queries_jobs import create_job, get_job, list_regeneration_events, update_format_status, update_job_status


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


@patch("services.gateway.routes_regenerate._trigger_orchestrator_regenerate")
def test_gateway_regenerate_single_format_and_optional_comment(mock_trigger):
    job = create_job(
        "topic",
        "AI in Film Making",
        options={"formats": ["blog", "carousel", "video"]},
    )
    update_job_status(job["id"], "complete")
    update_format_status(job["id"], "blog", "complete")
    update_format_status(job["id"], "carousel", "complete")
    update_format_status(job["id"], "video", "complete")

    client = TestClient(gateway_app)

    # 1. Regenerate blog only WITH comment
    resp_blog = client.post(
        f"/api/jobs/{job['id']}/regenerate",
        json={"formats": ["blog"], "feedback": "Add real cinema pipeline examples"},
    )
    assert resp_blog.status_code == 202
    data = resp_blog.json()
    assert data["regenerating_formats"] == ["blog"]
    assert data["feedback"] == "Add real cinema pipeline examples"
    assert data["job"]["format_status"]["blog"] == "running"
    assert data["job"]["format_status"]["carousel"] == "complete"
    assert data["job"]["format_status"]["video"] == "complete"
    mock_trigger.assert_called_once()

    # 2. Conflict if attempting to regenerate blog again while still running
    resp_conflict = client.post(
        f"/api/jobs/{job['id']}/regenerate",
        json={"formats": ["blog"]},
    )
    assert resp_conflict.status_code == 409

    # 3. Regenerate carousel only WITHOUT comment
    resp_carousel = client.post(
        f"/api/jobs/{job['id']}/regenerate",
        json={"formats": ["carousel"]},
    )
    assert resp_carousel.status_code == 202
    c_data = resp_carousel.json()
    assert c_data["regenerating_formats"] == ["carousel"]
    assert c_data["feedback"] == ""

    # 4. List regeneration events endpoint
    hist_resp = client.get(f"/api/jobs/{job['id']}/regenerations")
    assert hist_resp.status_code == 200
    events = hist_resp.json()["events"]
    assert len(events) == 2
    assert {tuple(e["formats"]) for e in events} == {("blog",), ("carousel",)}


@patch("services.gateway.routes_regenerate._trigger_orchestrator_regenerate")
def test_gateway_regenerate_all_formats_expands_configured_formats(mock_trigger):
    job = create_job(
        "text",
        "Sample post",
        options={"formats": ["blog", "video"]},
    )
    update_job_status(job["id"], "complete")
    update_format_status(job["id"], "blog", "complete")
    update_format_status(job["id"], "video", "complete")

    client = TestClient(gateway_app)
    resp = client.post(
        f"/api/jobs/{job['id']}/regenerate",
        json={"formats": ["all"], "feedback": "Make both punchier"},
    )
    assert resp.status_code == 202
    body = resp.json()
    assert body["regenerating_formats"] == ["blog", "video"]
    updated = get_job(job["id"])
    assert updated["format_status"]["blog"] == "running"
    assert updated["format_status"]["video"] == "running"
    assert updated["format_status"]["carousel"] == "pending"


def test_gateway_regenerate_validation_errors():
    job = create_job("text", "Validation test", options={"formats": ["blog"]})
    client = TestClient(gateway_app)

    assert client.post("/api/jobs/nonexistent-id/regenerate", json={"formats": ["blog"]}).status_code == 404
    assert client.get("/api/jobs/nonexistent-id/regenerations").status_code == 404
    assert client.post(f"/api/jobs/{job['id']}/regenerate", json={"formats": []}).status_code == 422
    assert client.post(f"/api/jobs/{job['id']}/regenerate", json={"formats": ["podcast"]}).status_code == 422


@patch("services.orchestrator.main.run_formats_regenerate")
def test_orchestrator_regenerate_endpoint_and_conflict_guard(mock_run_regen):
    job = create_job("text", "Orch test", options={"formats": ["blog", "carousel", "video"]})
    update_format_status(job["id"], "blog", "complete")
    update_format_status(job["id"], "carousel", "running")

    client = TestClient(orchestrator_app)

    # Direct call when carousel is running -> 409
    conflict = client.post("/regenerate", json={"job_id": job["id"], "formats": ["carousel"]})
    assert conflict.status_code == 409

    # Pre-marked handoff from Gateway -> 202 Accepted
    ok = client.post(
        "/regenerate",
        json={"job_id": job["id"], "formats": ["carousel"], "feedback": "Tighter slides", "pre_marked": True},
    )
    assert ok.status_code == 202
    assert ok.json()["formats"] == ["carousel"]
    mock_run_regen.assert_called_once()
