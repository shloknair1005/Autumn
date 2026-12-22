"""Tests for the Proof-of-Work Evidence Guardrail (Transcript/Document AND Video required)."""

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from services.gateway.main import app
from shared.queries_video import get_video_recording


@pytest.fixture
def client():
    return TestClient(app)


@patch("services.gateway.routes_jobs._trigger_orchestrator")
def test_json_job_requires_both_transcript_and_video(mock_trigger, client: TestClient):
    # Missing video_path -> blocked with 400
    resp_no_video = client.post(
        "/api/jobs",
        json={"source_kind": "text", "source_value": "My engineering walkthrough"},
    )
    assert resp_no_video.status_code == 400
    assert "both" in resp_no_video.json()["detail"].lower()

    # With both transcript and video_path -> 201
    resp_ok = client.post(
        "/api/jobs",
        json={
            "source_kind": "text",
            "source_value": "My engineering walkthrough",
            "video_path": "data/recordings/demo.mp4",
        },
    )
    assert resp_ok.status_code == 201
    assert resp_ok.json()["options"]["evidence_verified"] is True


@patch("services.gateway.routes_jobs._trigger_orchestrator")
def test_upload_job_blocks_when_either_evidence_missing(mock_trigger, client: TestClient):
    # 1. Only video, no transcript/document -> 400
    resp_video_only = client.post(
        "/api/jobs/upload",
        files={"video_file": ("demo.mp4", b"fake-mp4-bytes", "video/mp4")},
    )
    assert resp_video_only.status_code == 400

    # 2. Only document, no video -> 400
    resp_doc_only = client.post(
        "/api/jobs/upload",
        files={"document_file": ("notes.md", b"# Architecture notes", "text/markdown")},
    )
    assert resp_doc_only.status_code == 400

    # 3. Only transcript_text, no video -> 400
    resp_text_only = client.post(
        "/api/jobs/upload",
        data={"transcript_text": "My spoken transcript"},
    )
    assert resp_text_only.status_code == 400

    # 4. Both transcript_text AND video_file -> 201
    resp_both_text = client.post(
        "/api/jobs/upload",
        data={"transcript_text": "My spoken transcript"},
        files={"video_file": ("demo.mp4", b"fake-mp4-bytes", "video/mp4")},
    )
    assert resp_both_text.status_code == 201
    job_data = resp_both_text.json()
    assert job_data["source_kind"] == "text"
    assert job_data["options"]["evidence_verified"] is True
    assert get_video_recording(job_data["id"]) is not None

    # 5. Both document_file AND video_file -> 201
    resp_both_doc = client.post(
        "/api/jobs/upload",
        files={
            "document_file": ("notes.md", b"# Architecture notes", "text/markdown"),
            "video_file": ("demo.mp4", b"fake-mp4-bytes", "video/mp4"),
        },
    )
    assert resp_both_doc.status_code == 201
    assert resp_both_doc.json()["source_kind"] == "document"
    assert resp_both_doc.json()["options"]["evidence_verified"] is True


def test_ui_has_evidence_guardrail_controls():
    index_html = Path("services/gateway/static/index.html").read_text(encoding="utf-8")
    app_js = Path("services/gateway/static/app.js").read_text(encoding="utf-8")

    assert 'id="evidence-guardrail-banner"' in index_html
    assert 'id="source-doc-file"' in index_html
    assert 'id="source-video-file"' in index_html
    assert 'id="start-btn" class="btn btn-primary" disabled' in index_html
    assert "updateEvidenceGuardrailState" in app_js
    assert "submitEvidenceJob" in app_js
