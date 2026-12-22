"""End-to-End Verification & Regression Suite for Automatic Content Crop & Taskbar Removal (Phases 73-75)."""

import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import Image
import pytest
from fastapi.testclient import TestClient

from services.gateway.main import app
from services.svc_video.compositor import composite_video_with_overlays
from services.svc_video.crop_detector import detect_content_crop, save_job_crop
from shared.queries_jobs import create_job
from shared.queries_video import save_video_overlays_batch, save_video_recording


@pytest.fixture
def client():
    return TestClient(app)


def _create_taskbar_video(path: Path, width: int = 640, height: int = 360, taskbar_h: int = 44, duration: float = 3.0) -> Path:
    """Create a synthetic recording with bright green animated content and a static black bottom taskbar."""
    ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
    content_h = height - taskbar_h
    cmd = [
        ffmpeg_bin,
        "-y",
        "-f", "lavfi",
        "-i", f"color=c=green:s={width}x{content_h}:d={duration}:r=24",
        "-f", "lavfi",
        "-i", f"color=c=black:s={width}x{taskbar_h}:d={duration}:r=24",
        "-f", "lavfi",
        "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-filter_complex", "[0:v][1:v]vstack=inputs=2[v]",
        "-map", "[v]",
        "-map", "2:a",
        "-t", str(duration),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        str(path),
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert res.returncode == 0, f"Synthetic taskbar video failed: {res.stderr}"
    return path


def _create_clean_video(path: Path, width: int = 640, height: int = 360, duration: float = 3.0) -> Path:
    ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-f", "lavfi",
        "-i", f"color=c=green:s={width}x{height}:d={duration}:r=24",
        "-f", "lavfi",
        "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-t", str(duration),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        str(path),
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert res.returncode == 0, f"Synthetic clean video failed: {res.stderr}"
    return path


def _extract_frame(video_path: Path, timestamp: float, out_png: Path) -> Image.Image:
    ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-ss", str(timestamp),
        "-i", str(video_path),
        "-frames:v", "1",
        str(out_png),
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert res.returncode == 0
    return Image.open(out_png).convert("RGB")


def test_detect_content_crop_removes_taskbar_and_keeps_clean_video(tmp_path):
    """detect_content_crop detects bottom taskbar and falls back to full frame on clean video."""
    tb_vid = _create_taskbar_video(tmp_path / "with_taskbar.mp4", width=640, height=360, taskbar_h=44)
    crop = detect_content_crop(tb_vid, width=640, height=360, duration=3.0)
    assert crop["is_cropped"] is True
    assert "bottom_taskbar" in crop["detected_regions"]
    assert 306 <= crop["height"] <= 324
    assert crop["width"] % 2 == 0 and crop["height"] % 2 == 0

    clean_vid = _create_clean_video(tmp_path / "clean_full.mp4", width=640, height=360)
    clean_crop = detect_content_crop(clean_vid, width=640, height=360, duration=3.0)
    assert clean_crop["is_cropped"] is False
    assert (clean_crop["x"], clean_crop["y"], clean_crop["width"], clean_crop["height"]) == (0, 0, 640, 360)


def test_crop_api_endpoints_and_ffmpeg_export_parity(client: TestClient, tmp_path):
    """POST /auto-crop, PUT /crop, and FFmpeg export exclude taskbar pixels from final MP4."""
    tb_vid = _create_taskbar_video(tmp_path / "tb_api.mp4", width=640, height=360, taskbar_h=44, duration=3.0)
    job = create_job(source_kind="text", source_value="Crop E2E Test", options={})
    job_id = job["id"]

    rec = save_video_recording(job_id=job_id, filename="tb_api.mp4", video_path=str(tb_vid), duration=3.0, width=640, height=360)
    save_video_overlays_batch(job_id=job_id, recording_id=rec["id"], overlays=[])

    # 1. Auto-crop endpoint
    res = client.post(f"/api/jobs/{job_id}/video/auto-crop")
    assert res.status_code == 200
    auto_crop = res.json()["crop"]
    assert auto_crop["is_cropped"] is True
    assert auto_crop["height"] < 360

    # 2. Manual crop update endpoint
    put_res = client.put(
        f"/api/jobs/{job_id}/video/crop",
        json={"x": 0, "y": 0, "width": 640, "height": 310, "frame_width": 640, "frame_height": 360},
    )
    assert put_res.status_code == 200
    assert put_res.json()["crop"]["height"] == 310

    # 3. FFmpeg export with crop applied -> bottom pixels of 1920x1080 must be green content, not black taskbar
    out_mp4 = composite_video_with_overlays(job_id=job_id, aspect_ratio="16:9", burn_subtitles=False, enable_sfx=False)
    assert out_mp4.exists()
    frame = _extract_frame(out_mp4, 1.5, tmp_path / "cropped_frame.png")
    assert frame.size == (1920, 1080)
    bottom_center_px = frame.getpixel((960, 1000))
    assert bottom_center_px[1] > 100 and bottom_center_px[0] < 60, f"Expected green cropped content near bottom, got {bottom_center_px}"


def test_video_studio_crop_ui_controls():
    """Verify index.html, video_studio.css, and video_studio.js define Crop Box & Auto-Crop controls."""
    index_html = Path("services/gateway/static/index.html").read_text(encoding="utf-8")
    studio_css = Path("services/gateway/static/video_studio.css").read_text(encoding="utf-8")
    studio_js = Path("services/gateway/static/video_studio.js").read_text(encoding="utf-8")

    assert 'id="btn-auto-crop-video"' in index_html
    assert 'id="btn-toggle-crop-box"' in index_html
    assert 'id="video-crop-overlay"' in index_html
    assert ".crop-box-rect" in studio_css
    assert "applyLiveCropPreview" in studio_js
    assert "/video/auto-crop" in studio_js
