"""End-to-End Verification & Regression Suite for Infographic Spotlight Video Mode (Phases 67-69)."""

import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import Image
import pytest
from fastapi.testclient import TestClient

from services.gateway.main import app
from services.svc_video.compositor import _merge_spotlight_windows, composite_video_with_overlays
from shared.queries_jobs import create_job
from shared.queries_video import list_video_overlays, save_video_overlays_batch, save_video_recording


@pytest.fixture
def client():
    return TestClient(app)


def _create_synthetic_video(path: Path, duration: float = 4.0, color: str = "red") -> Path:
    """Create a tiny solid-color MP4 with silent audio using FFmpeg for deterministic testing."""
    ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-f", "lavfi",
        "-i", f"color=c={color}:s=640x360:d={duration}:r=24",
        "-f", "lavfi",
        "-i", f"anullsrc=channel_layout=stereo:sample_rate=44100",
        "-t", str(duration),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        str(path),
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert res.returncode == 0, f"Synthetic video creation failed: {res.stderr}"
    return path


def _extract_frame(video_path: Path, timestamp: float, out_png: Path) -> Image.Image:
    """Extract a single frame at `timestamp` seconds from `video_path`."""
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
    assert res.returncode == 0, f"Frame extraction failed: {res.stderr}"
    return Image.open(out_png).convert("RGB")


def test_default_spotlight_layout_and_backward_compatibility(client: TestClient):
    """New cues default to spotlight_pip_left; existing saved fullscreen_focus cues stay untouched."""
    job = create_job(source_kind="text", source_value="Spotlight Test", options={})
    job_id = job["id"]

    # 1. API route defaults omitted layout_archetype to spotlight_pip_left
    resp = client.put(
        f"/api/jobs/{job_id}/video/timeline",
        json={
            "overlays": [
                {"title": "New Spotlight Cue", "start_time": 1.0, "duration": 2.0},
            ]
        },
    )
    assert resp.status_code == 200
    saved = resp.json()["overlays"]
    assert len(saved) == 1
    assert saved[0]["layout_archetype"] == "spotlight_pip_left"

    # 2. Existing saved fullscreen_focus cue remains fullscreen_focus
    legacy_job = create_job(source_kind="text", source_value="Legacy Test", options={})
    save_video_overlays_batch(
        job_id=legacy_job["id"],
        recording_id="rec_legacy",
        overlays=[{"title": "Legacy Cue", "start_time": 0.5, "duration": 2.0, "placement": "fullscreen_focus"}],
    )
    fetched = list_video_overlays(legacy_job["id"])
    assert len(fetched) == 1
    assert fetched[0]["layout_archetype"] == "fullscreen_focus"


def test_spotlight_continuity_merging():
    """Consecutive spotlight cues with < 0.7s gap merge into one continuous minimized window."""
    cues = [
        {"start_time": 1.0, "duration": 2.0, "layout_archetype": "spotlight_pip_left"},
        {"start_time": 3.4, "duration": 2.0, "layout_archetype": "spotlight_pip_left"},  # 0.4s gap -> merge
        {"start_time": 6.5, "duration": 2.0, "layout_archetype": "spotlight_pip_left"},  # 1.1s gap -> separate
        {"start_time": 9.0, "duration": 2.0, "layout_archetype": "dock_bottom"},         # non-spotlight -> ignored
    ]
    assert _merge_spotlight_windows(cues, gap_threshold=0.7) == [(1.0, 5.4), (6.5, 8.5)]


@pytest.mark.parametrize("aspect_ratio,expected_size", [("16:9", (1920, 1080)), ("9:16", (1080, 1920))])
def test_ffmpeg_spotlight_16x9_and_9x16_frame_verification(tmp_path, aspect_ratio, expected_size):
    """Render real MP4s with spotlight_pip_left and verify frame layout during & after cue."""
    src_vid = _create_synthetic_video(tmp_path / "src_red.mp4", duration=4.0, color="red")
    job = create_job(source_kind="text", source_value="FFmpeg Spotlight E2E", options={})
    job_id = job["id"]

    rec = save_video_recording(job_id=job_id, filename="src_red.mp4", video_path=str(src_vid), duration=4.0)
    save_video_overlays_batch(
        job_id=job_id,
        recording_id=rec["id"],
        overlays=[
            {
                "title": "Spotlight Diagram",
                "archetype": "topology",
                "start_time": 0.8,
                "duration": 2.0,
                "layout_archetype": "spotlight_pip_left",
            }
        ],
    )

    out_mp4 = composite_video_with_overlays(
        job_id=job_id,
        aspect_ratio=aspect_ratio,
        burn_subtitles=False,
        enable_sfx=False,
    )
    assert out_mp4.exists() and out_mp4.stat().st_size > 10000

    # Frame at t=1.8s (middle of spotlight cue): top-right should be slate infographic, bottom-left has red PiP
    mid_frame = _extract_frame(out_mp4, 1.8, tmp_path / f"mid_{aspect_ratio.replace(':', 'x')}.png")
    assert mid_frame.size == expected_size
    w, h = expected_size
    top_right_px = mid_frame.getpixel((int(w * 0.85), int(h * 0.15)))
    assert top_right_px[0] < 80 and top_right_px[2] < 100, f"Expected dark slate infographic at top-right, got {top_right_px}"

    pip_y = h - int(h * 0.125) - (430 if aspect_ratio == "9:16" else int(h * 0.04))
    pip_center_px = mid_frame.getpixel((int(w * 0.15), pip_y))
    assert pip_center_px[0] > 150 and pip_center_px[1] < 80, f"Expected red video PiP in bottom-left, got {pip_center_px}"

    # Frame at t=3.4s (after cue ended at 2.8s): center of frame should be restored full-screen red video
    end_frame = _extract_frame(out_mp4, 3.4, tmp_path / f"end_{aspect_ratio.replace(':', 'x')}.png")
    center_px = end_frame.getpixel((w // 2, h // 2))
    assert center_px[0] > 150 and center_px[1] < 80, f"Expected full-screen red video restored at center, got {center_px}"


def test_video_studio_static_assets_contain_spotlight():
    """Verify index.html, video_studio.css, and video_studio.js define spotlight_pip_left & .pip-left."""
    index_html = Path("services/gateway/static/index.html").read_text(encoding="utf-8")
    studio_css = Path("services/gateway/static/video_studio.css").read_text(encoding="utf-8")
    studio_js = Path("services/gateway/static/video_studio.js").read_text(encoding="utf-8")

    assert 'value="spotlight_pip_left"' in index_html
    assert ".video-element.pip-left" in studio_css
    assert ".video-overlay-layer.spotlight_pip_left" in studio_css
    assert "isInSpotlightContinuityGap" in studio_js
    assert 'classList.toggle("pip-left"' in studio_js
