"""Unit and integration tests for Phase 50: Deterministic Multi-Format FFmpeg Video Compositor
and Export Engine.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from services.gateway.main import app
from services.svc_video.compositor import (
    build_filtergraph_and_command,
    composite_video_with_overlays,
    compute_overlay_coordinates,
    render_overlay_graphic_image,
)
from shared.queries_jobs import create_job
from shared.queries_video import save_video_overlays_batch, save_video_recording


@pytest.fixture
def client():
    return TestClient(app)


def test_render_overlay_graphic_image(tmp_path):
    cue = {
        "title": "Decoupled Knowledge Graph Architecture",
        "archetype": "topology",
        "layout_archetype": "fullscreen_focus",
    }
    out_png = tmp_path / "test_cue.png"
    rendered_path, w, h = render_overlay_graphic_image(cue, out_png, canvas_w=1920, canvas_h=1080)

    assert rendered_path.exists()
    assert w > 0 and h > 0
    assert w % 2 == 0 and h % 2 == 0  # Even dimensions for FFmpeg


def test_compute_overlay_coordinates():
    # 1. Fullscreen centered
    x, y = compute_overlay_coordinates("fullscreen_focus", canvas_w=1920, canvas_h=1080, card_w=1000, card_h=600)
    assert x == (1920 - 1000) // 2
    assert y == (1080 - 600) // 2

    # 2. Dock bottom
    x, y = compute_overlay_coordinates("dock_bottom", canvas_w=1920, canvas_h=1080, card_w=1200, card_h=300)
    assert x == (1920 - 1200) // 2
    assert y > 1080 - 400


def test_build_filtergraph_and_command(tmp_path):
    recording = {
        "video_path": str(tmp_path / "mock.mp4"),
    }
    overlays = [
        {"title": "Test Diagram 1", "start_time": 2.0, "duration": 5.0, "layout_archetype": "dock_bottom"},
    ]
    overlay_meta = [
        (tmp_path / "ov1.png", 800, 250),
    ]
    out_video = tmp_path / "out.mp4"

    cmd_16x9 = build_filtergraph_and_command(recording, overlays, overlay_meta, out_video, aspect_ratio="16:9")
    cmd_str = " ".join(cmd_16x9)
    assert "-filter_complex" in cmd_str
    assert "fade=t=in:st=2.0" in cmd_str
    assert "between(t,2.0,7.0)" in cmd_str
    assert "yuv420p" in cmd_str

    cmd_9x16 = build_filtergraph_and_command(recording, overlays, overlay_meta, out_video, aspect_ratio="9:16")
    cmd_9x16_str = " ".join(cmd_9x16)
    assert "boxblur=25:5" in cmd_9x16_str
    assert "1080:1920" in cmd_9x16_str


def test_video_export_api_endpoints(client):
    opts = {"infographics": [{"title": "API Gateway Topology", "archetype": "topology"}]}
    job = create_job("https://example.com", "text", opts)
    job_id = job["id"]

    # Use the existing recording uploaded earlier if available
    rec_file = Path("data/recordings/d54efd70bed04e33b0a85e8b3ecfd0f8_gemini_generated_video_5f6b39ef.mp4")
    if not rec_file.exists():
        pytest.skip("Test video recording not found on disk")

    rec = save_video_recording(
        job_id=job_id,
        filename="test.mp4",
        video_path=str(rec_file),
        duration=10.0,
    )
    save_video_overlays_batch(
        job_id=job_id,
        recording_id=rec["id"],
        overlays=[
            {"title": "API Gateway Topology", "start_time": 1.0, "duration": 4.0, "layout_archetype": "dock_bottom"},
        ],
    )

    # 1. Test POST /export
    res = client.post(f"/api/jobs/{job_id}/video/export?aspect_ratio=16:9")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert "download_url" in data

    # 2. Test GET /download
    dl_res = client.get(f"/api/jobs/{job_id}/video/download?aspect_ratio=16:9")
    assert dl_res.status_code == 200
    assert dl_res.headers["content-type"] == "video/mp4"
    assert len(dl_res.content) > 100000
