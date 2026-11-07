"""Unit and integration tests for Gateway and Orchestrator multi-channel carousel integration."""

import io
import json
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
import pytest

from shared.config import DATA_DIR, PORTS
from shared.db import apply_migrations, connect
from shared.queries_jobs import create_job, get_job
from shared.queries_content import create_content
from services.gateway.main import app as gateway_app
from services.orchestrator.graph import run_format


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


def test_gateway_create_job_with_target_channels():
    client = TestClient(gateway_app)
    resp = client.post(
        "/api/jobs",
        json={
            "source_kind": "text",
            "source_value": "Multi-channel test topic",
            "target_channels": ["instagram", "x"],
            "options": {
                "formats": ["carousel"],
                "carousel_template": "classic",
            },
        },
    )
    assert resp.status_code == 201
    job_id = resp.json()["id"]
    job = get_job(job_id)
    assert job["options"].get("target_channels") == ["instagram", "x"]


def test_gateway_create_job_default_target_channels():
    client = TestClient(gateway_app)
    resp = client.post(
        "/api/jobs",
        json={
            "source_kind": "text",
            "source_value": "Default channel topic",
        },
    )
    assert resp.status_code == 201
    job_id = resp.json()["id"]
    job = get_job(job_id)
    assert job["options"].get("target_channels") == ["instagram", "linkedin"]


def test_gateway_upload_job_target_channels():
    client = TestClient(gateway_app)
    file_bytes = io.BytesIO(b"Transcript content for multichannel upload test")
    resp = client.post(
        "/api/jobs/upload",
        files={"file": ("transcript.txt", file_bytes, "text/plain")},
        data={"target_channels": "instagram,facebook,x"},
    )
    assert resp.status_code == 201
    job_id = resp.json()["id"]
    job = get_job(job_id)
    assert job["options"].get("target_channels") == ["instagram", "facebook", "x"]


def test_orchestrator_carousel_passes_target_channels_and_renders():
    job = create_job(
        source_kind="text",
        source_value="Orchestrator multi-channel test",
        options={
            "formats": ["carousel"],
            "target_channels": ["instagram", "x"],
            "image_method": "code_rendered",
        },
    )
    job_id = job["id"]

    mock_carousel_resp = MagicMock()
    mock_carousel_resp.status_code = 200

    mock_images_resp = MagicMock()
    mock_images_resp.status_code = 200

    def mock_post(url, **kwargs):
        if str(PORTS["svc_carousel"]) in url:  # svc_carousel (8104)
            req_json = kwargs.get("json", {})
            assert req_json.get("target_channels") == ["instagram", "x"]
            # Simulate svc_carousel saving content item
            create_content(
                job_id=job_id,
                format_type="carousel",
                template="classic",
                title="Multi-channel Test",
                files=["carousel_instagram/carousel.json", "carousel_x/carousel.json"],
            )
            return mock_carousel_resp
        elif str(PORTS["svc_images"]) in url:  # svc_images (8108)
            return mock_images_resp
        return MagicMock(status_code=404)

    with patch("httpx.Client.post", side_effect=mock_post):
        success = run_format(job_id, "carousel")
        assert success is True

    updated_job = get_job(job_id)
    assert updated_job["format_status"]["carousel"] == "complete"


def test_static_ui_contains_multichannel_elements():
    client = TestClient(gateway_app)
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.text

    assert 'name="target_channel"' in html
    assert 'value="instagram"' in html
    assert 'value="linkedin"' in html
    assert 'value="x"' in html
    assert 'value="facebook"' in html

    app_css = client.get("/app.css").text
    assert ".channel-tabs" in app_css
    assert ".channel-tab-btn" in app_css
    assert ".ratio-badge" in app_css

    app_js = client.get("/app.js").text
    assert "channel-tab-btn" in app_js
    assert "btn-download-deck" in app_js
