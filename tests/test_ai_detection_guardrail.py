"""End-to-End Verification & Regression Suite for AI-Generated Proof-of-Work Detection Guardrail (Phases 76-78)."""

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from services.gateway.main import app
from shared.queries_jobs import get_job


@pytest.fixture
def client():
    return TestClient(app)


@patch("services.gateway.routes_jobs._trigger_orchestrator")
def test_ai_video_metadata_hard_blocked_no_override(mock_trigger, client: TestClient):
    """Video containing AI generator metadata (e.g. Sora/HeyGen/C2PA) is hard-blocked even with human_attested=true."""
    fake_sora_mp4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isomSora AI Generated Video\x00\x00"
    resp = client.post(
        "/api/jobs/upload",
        data={
            "transcript_text": "Here is my manual walkthrough of our Kubernetes cluster setup.",
            "human_attested": "true",
        },
        files={"video_file": ("walkthrough.mp4", fake_sora_mp4, "video/mp4")},
    )
    assert resp.status_code == 400
    detail = resp.json()["detail"]
    assert detail["code"] == "AI_GENERATED_CONTENT_DETECTED"
    assert detail["allow_override"] is False
    assert detail["authenticity_report"]["confirmed_ai_metadata"] is True


@patch("services.gateway.routes_jobs._trigger_orchestrator")
def test_high_confidence_ai_text_hard_blocked_no_override(mock_trigger, client: TestClient):
    """High-confidence AI-cliché text (>= 0.80) is strictly blocked with allow_override=False."""
    ai_slop = (
        "In today's fast-paced digital world, it is worth noting that we must delve into the ever-evolving landscape "
        "of microservices. Furthermore, this paradigm shift is a testament to seamless integration and a true game-changer. "
        "Moreover, leveraging a holistic approach will unlock the power of this tapestry of innovation."
    )
    resp = client.post(
        "/api/jobs/upload",
        data={"transcript_text": ai_slop, "human_attested": "true"},
        files={"video_file": ("demo.mp4", b"\x00\x00\x00\x18ftypmp42clean", "video/mp4")},
    )
    assert resp.status_code == 400
    detail = resp.json()["detail"]
    assert detail["code"] == "AI_GENERATED_CONTENT_DETECTED"
    assert detail["allow_override"] is False
    assert detail["authenticity_report"]["overall_score"] >= 0.80


@patch("services.gateway.routes_jobs._trigger_orchestrator")
def test_medium_confidence_override_marks_ai_generated_in_records(mock_trigger, client: TestClient):
    """0.50-0.79 heuristic flag blocks initially with allow_override=True, then succeeds when attested and marks AI in records."""
    med_text = (
        "Let us delve into how our ingestion pipeline works in production. "
        "Furthermore, this design provides seamless integration with SQLite. "
        "Moreover, the worker pool scales cleanly across local cores."
    )
    # 1. Blocked initially with allow_override=True
    resp_blocked = client.post(
        "/api/jobs/upload",
        data={"transcript_text": med_text, "human_attested": "false"},
        files={"video_file": ("demo.mp4", b"\x00\x00\x00\x18ftypmp42clean", "video/mp4")},
    )
    assert resp_blocked.status_code == 400
    detail = resp_blocked.json()["detail"]
    assert detail["allow_override"] is True
    assert 0.50 <= detail["authenticity_report"]["overall_score"] < 0.80

    # 2. Override with human_attested=true -> 201, AND explicitly marked as AI-generated in job records
    resp_ok = client.post(
        "/api/jobs/upload",
        data={"transcript_text": med_text, "human_attested": "true"},
        files={"video_file": ("demo.mp4", b"\x00\x00\x00\x18ftypmp42clean", "video/mp4")},
    )
    assert resp_ok.status_code == 201
    job_id = resp_ok.json()["id"]
    persisted = get_job(job_id)
    auth_report = persisted["options"]["authenticity_report"]
    assert auth_report["flagged_ai_generated"] is True
    assert auth_report["status"] == "ai_flagged_override"
    assert auth_report["human_attested"] is True


@patch("services.gateway.routes_jobs._trigger_orchestrator")
def test_authentic_human_submission_passes_and_stores_report(mock_trigger, client: TestClient):
    """Genuine human technical notes + clean video pass with verified_human status."""
    human_text = (
        "Today I refactored the SQLite connection pool in shared/db.py because PRAGMA busy_timeout "
        "wasn't applied on newly spawned worker threads. After adding WAL mode, p99 write latency "
        "dropped from 42ms to 4ms on my Windows laptop."
    )
    resp = client.post(
        "/api/jobs/upload",
        data={"transcript_text": human_text},
        files={"video_file": ("demo.mp4", b"\x00\x00\x00\x18ftypmp42clean", "video/mp4")},
    )
    assert resp.status_code == 201
    auth_report = resp.json()["options"]["authenticity_report"]
    assert auth_report["flagged_ai_generated"] is False
    assert auth_report["status"] == "verified_human"


def test_ui_contains_authenticity_banner_and_override():
    index_html = Path("services/gateway/static/index.html").read_text(encoding="utf-8")
    app_js = Path("services/gateway/static/app.js").read_text(encoding="utf-8")

    assert 'id="authenticity-error-banner"' in index_html
    assert 'id="human-attestation-checkbox"' in index_html
    assert "human_attested" in app_js
    assert "allow_override" in app_js
