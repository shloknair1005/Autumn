"""Tests for Phase 39: 1-Click Looping MP4 Video Reel Export."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from starlette.testclient import TestClient
from PIL import Image

from services.svc_carousel.main import app as carousel_app
from services.svc_carousel.export_video import export_one_pager_video_loop
from shared.config import DATA_DIR


@pytest.fixture
def mock_carousel_job(tmp_path, monkeypatch):
    """Set up a mock job directory with carousel.json and a slide_01.png."""
    job_id = "test_loop_video_job_001"
    jobs_root = tmp_path / "jobs"
    job_dir = jobs_root / job_id
    ch_dir = job_dir / "carousel_instagram"
    ch_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr("services.svc_carousel.export_video.DATA_DIR", tmp_path)

    # Write dummy carousel.json
    deck = {
        "title": "System Topology Masterclass",
        "template": "one_pager",
        "slides": [
            {
                "archetype": "system_topology",
                "title": "High Scale Ingest Blueprint",
                "scale_kpis": [{"metric": "1.2M", "label": "QPS", "badge": "PEAK"}],
            }
        ],
    }
    with open(ch_dir / "carousel.json", "w", encoding="utf-8") as f:
        json.dump(deck, f)

    # Create dummy 1080x1350 slide image
    img = Image.new("RGB", (1080, 1350), (250, 248, 245))
    img.save(ch_dir / "slide_01.png")

    return job_id, ch_dir


def test_export_one_pager_video_loop_creates_valid_mp4(mock_carousel_job):
    job_id, ch_dir = mock_carousel_job

    result = export_one_pager_video_loop(
        job_id=job_id,
        channel="instagram",
        duration=2.0,
        fps=15,
    )

    assert result["status"] == "success"
    assert result["job_id"] == job_id
    assert result["channel"] == "instagram"
    assert result["resolution"] == "1080x1350"

    video_path = Path(result["video_path"])
    assert video_path.exists()
    assert video_path.name == "one_pager_loop.mp4"
    assert video_path.stat().st_size > 1000


def test_svc_carousel_export_video_endpoint(mock_carousel_job):
    job_id, ch_dir = mock_carousel_job
    client = TestClient(carousel_app)

    response = client.post(
        f"/carousel/export-video/{job_id}",
        json={"channel": "instagram", "duration": 2.0, "fps": 15},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "video_path" in data
    assert Path(data["video_path"]).exists()


@patch("services.gateway.routes_content.get_job")
def test_gateway_export_video_route(mock_get_job):
    from services.gateway.main import app as gateway_app
    mock_get_job.return_value = {"id": "test_job_123", "status": "done"}

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "status": "success",
        "video_path": "C:/dummy/one_pager_loop.mp4",
        "duration": 6.0,
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp

        client = TestClient(gateway_app)
        res = client.post(
            "/api/jobs/test_job_123/content/carousel/export-video",
            json={"channel": "instagram", "duration": 6.0},
        )
        assert res.status_code == 200
        assert res.json()["status"] == "success"
        assert res.json()["video_path"] == "C:/dummy/one_pager_loop.mp4"


def test_export_video_loop_synthesizes_motion_on_detected_elements(tmp_path, monkeypatch):
    """Verify that when motion elements (arrows & dots) are drawn, motion is synthesized across frames."""
    av = pytest.importorskip("av")
    import numpy as np
    from PIL import ImageDraw

    job_id = "test_motion_loop_002"
    job_dir = tmp_path / "jobs" / job_id / "carousel_instagram"
    job_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr("services.svc_carousel.export_video.DATA_DIR", tmp_path)

    # Create slide with blue arrow and green dot
    img = Image.new("RGB", (1080, 1350), (250, 248, 245))
    draw = ImageDraw.Draw(img)
    # Draw arrow in band 1 (x: 270..310, y: 580..600) with color #0284c7 (2, 132, 199)
    draw.rectangle([270, 585, 305, 595], fill=(2, 132, 199))
    # Draw green dot (x: 105..120, y: 515..530) with color #10b981 (16, 185, 129)
    draw.ellipse([105, 515, 120, 530], fill=(16, 185, 129))
    img.save(job_dir / "slide_01.png")

    deck = {
        "title": "Motion Test",
        "slides": [{"archetype": "system_topology"}]
    }
    with open(job_dir / "carousel.json", "w", encoding="utf-8") as f:
        json.dump(deck, f)

    res = export_one_pager_video_loop(
        job_id=job_id,
        channel="instagram",
        duration=2.0,
        fps=15,
    )
    assert res["status"] == "success"
    v_path = Path(res["video_path"])
    assert v_path.exists()
    assert v_path.stat().st_size > 1000

    # Read video frames and ensure frame 0 and frame 5 differ (motion detected)
    c = av.open(str(v_path.resolve()))
    stream = c.streams.video[0]
    decoded_frames = []
    for idx, f in enumerate(c.decode(stream)):
        if idx in (0, 5):
            decoded_frames.append(f.to_ndarray(format="rgb24"))
        if idx > 8:
            break

    assert len(decoded_frames) == 2
    diff = np.abs(decoded_frames[1] - decoded_frames[0]).sum()
    assert diff > 0, "Video frames should exhibit motion on detected arrow/dot elements"

