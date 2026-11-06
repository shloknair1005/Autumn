"""Unit and API tests for svc_images infographic engine."""

from pathlib import Path
from unittest.mock import patch
from PIL import Image
import pytest
from fastapi.testclient import TestClient

from shared.db import apply_migrations, connect
from shared.queries_jobs import create_job
from services.svc_images.main import app as images_app
from services.svc_images.infographics import render_infographic


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.execute("DELETE FROM settings;")
    conn.commit()
    conn.close()
    yield


def test_infographic_endpoint_all_four_types():
    job = create_job(source_kind="text", source_value="Infographic test", options={})
    client = TestClient(images_app)

    types = ["stats", "process", "comparison", "takeaway"]
    for idx, infog_type in enumerate(types, start=1):
        resp = client.post(
            "/infographic",
            json={
                "job_id": job["id"],
                "index": idx,
                "type": infog_type,
                "title": f"Key {infog_type.capitalize()} Overview",
                "caption": "Demonstrating high resolution visual card",
                "items": [
                    {"label": "Alpha", "value": "95%", "description": "High performance"},
                    {"label": "Beta", "value": "10x", "description": "Throughput increase"},
                ],
                "template": "classic",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == infog_type
        assert data["index"] == idx
        file_path = data["infographic_path"]
        assert Path(file_path).exists()

        with Image.open(file_path) as img:
            assert img.size == (1200, 675)


def test_infographic_invalid_type_returns_422():
    job = create_job(source_kind="text", source_value="Infographic test", options={})
    client = TestClient(images_app)

    resp = client.post(
        "/infographic",
        json={
            "job_id": job["id"],
            "index": 1,
            "type": "unsupported_diagram",
            "title": "Invalid Test",
        },
    )
    assert resp.status_code == 422
    assert "Invalid infographic type" in resp.json()["detail"]


def test_infographic_brand_settings_applied():
    job = create_job(source_kind="text", source_value="Infographic brand test", options={})
    conn = connect()
    conn.execute(
        "INSERT INTO settings (key, value) VALUES ('brand_name', 'TechCorp'), ('brand_handle', '@techcorp');"
    )
    conn.commit()
    conn.close()

    path = render_infographic(
        job_id=job["id"],
        index=1,
        infog_type="takeaway",
        title="Branded Executive Summary",
        template="classic",
    )
    assert Path(path).exists()
    with Image.open(path) as img:
        assert img.size == (1200, 675)


@patch("httpx.Client.get")
def test_infographic_ai_fallback_on_network_failure(mock_get):
    mock_get.side_effect = Exception("Connection refused")
    job = create_job(source_kind="text", source_value="AI fallback test", options={})

    path = render_infographic(
        job_id=job["id"],
        index=1,
        infog_type="stats",
        title="AI Fallback Test",
        method="ai",
    )
    assert Path(path).exists()
    with Image.open(path) as img:
        assert img.size == (1200, 675)
