"""Tests for Gateway content editing, rollback, and slide image sync endpoints."""

from unittest.mock import AsyncMock, MagicMock, patch
import httpx
import pytest
from fastapi.testclient import TestClient

from shared.db import apply_migrations, connect
from shared.queries_jobs import create_job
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


def test_gateway_update_blog_content_success():
    job = create_job("blog", "topic", "Architecture")
    job_id = job["id"]
    client = TestClient(gateway_app)

    with patch("httpx.AsyncClient.patch", new_callable=AsyncMock) as mock_patch:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"status": "updated", "job_id": job_id, "title": "New Title"}
        mock_patch.return_value = mock_resp

        payload = {"title": "New Title", "sections": [{"heading": "Sec 1", "content": "Text"}]}
        resp = client.patch(f"/api/jobs/{job_id}/content/blog", json=payload)
        assert resp.status_code == 200
        assert resp.json()["status"] == "updated"
        assert resp.json()["title"] == "New Title"


def test_gateway_update_carousel_with_image_rerender():
    job = create_job("carousel", "topic", "Systems")
    job_id = job["id"]
    client = TestClient(gateway_app)

    with patch("httpx.AsyncClient.patch", new_callable=AsyncMock) as mock_patch, \
         patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        # svc_carousel response
        carousel_resp = MagicMock()
        carousel_resp.status_code = 200
        carousel_resp.json.return_value = {"status": "updated", "job_id": job_id, "title": "New Deck"}
        mock_patch.return_value = carousel_resp

        # svc_images re-render response
        img_resp = MagicMock()
        img_resp.status_code = 200
        img_resp.json.return_value = {"status": "rendered", "rendered_count": 5}
        mock_post.return_value = img_resp

        payload = {
            "channel": "instagram",
            "sync_all": False,
            "rerender_images": True,
            "deck": {"title": "New Deck", "slides": [{"headline": "Slide 1"}]},
        }
        resp = client.patch(f"/api/jobs/{job_id}/content/carousel", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "updated"
        assert data["images_rerendered"] is True
        assert data["image_sync"]["rendered_count"] == 5


def test_gateway_revert_content():
    job = create_job("blog", "topic", "Systems")
    job_id = job["id"]
    client = TestClient(gateway_app)

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"status": "reverted", "job_id": job_id}
        mock_post.return_value = mock_resp

        resp = client.post(f"/api/jobs/{job_id}/content/blog/revert")
        assert resp.status_code == 200
        assert resp.json()["status"] == "reverted"


def test_gateway_revert_invalid_format_returns_422():
    job = create_job("video", "topic", "Video")
    job_id = job["id"]
    client = TestClient(gateway_app)

    resp = client.post(f"/api/jobs/{job_id}/content/video/revert")
    assert resp.status_code == 422


def test_gateway_trim_ai():
    job = create_job("blog", "topic", "AI")
    job_id = job["id"]
    client = TestClient(gateway_app)

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"trimmed_text": "Tightened text", "original_length": 50, "trimmed_length": 14}
        mock_post.return_value = mock_resp

        resp = client.post(f"/api/jobs/{job_id}/content/trim-ai", json={"text": "A long text to tighten", "target_reduction_pct": 20})
        assert resp.status_code == 200
        assert resp.json()["trimmed_text"] == "Tightened text"


def test_gateway_job_not_found_returns_404():
    client = TestClient(gateway_app)
    resp = client.patch("/api/jobs/non-existent-job/content/blog", json={"title": "Test"})
    assert resp.status_code == 404
