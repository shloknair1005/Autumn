"""Verification suite for Pro Reels Video Studio Upgrade (Phases 86-89)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import imageio_ffmpeg
from fastapi.testclient import TestClient
from PIL import Image

from services.gateway.main import app
from services.svc_video.compositor import build_filtergraph_and_command, render_overlay_graphic_image
from services.svc_video.pro_reels import (
    build_studio_sound_filter,
    generate_pro_pill_ass_subtitles,
    render_hook_banner_png,
)
from services.svc_video.transcribe_aligner import get_video_metadata


def _sample_transcript():
    return [
        {
            "start": 0.0,
            "end": 2.4,
            "text": "The $0 video editor works fast",
            "words": [
                {"word": "The", "start": 0.0, "end": 0.25},
                {"word": "$0", "start": 0.28, "end": 0.6},
                {"word": "video", "start": 0.65, "end": 1.0},
                {"word": "editor", "start": 1.05, "end": 1.5},
                {"word": "works", "start": 1.55, "end": 1.9},
                {"word": "fast", "start": 1.95, "end": 2.4},
            ],
        }
    ]


def test_pro_pill_ass_subtitles(tmp_path: Path):
    ass_out = tmp_path / "pro_pill.ass"
    res = generate_pro_pill_ass_subtitles(
        _sample_transcript(),
        ass_out,
        aspect_ratio="9:16",
        accent_color="#EA4300",
    )
    assert res is not None and res.exists()
    content = res.read_text(encoding="utf-8")
    assert "Style: ProPill" in content
    assert "&H000043EA" in content  # #EA4300 in ASS BGR
    assert ",5," in content  # Alignment=5 dead-center
    dialogues = [line for line in content.splitlines() if line.startswith("Dialogue:")]
    assert len(dialogues) >= 3
    for d in dialogues:
        spoken = d.split(",,", 1)[1]
        assert len(spoken.split()) <= 2


def test_render_hook_banner_png(tmp_path: Path):
    hook_png = tmp_path / "hook.png"
    render_hook_banner_png(
        hook_top="The $0 video editor",
        hook_bottom="Autumn Studio",
        output_path=hook_png,
        canvas_w=1080,
        canvas_h=1920,
        accent_color="#EA4300",
    )
    assert hook_png.exists()
    with Image.open(hook_png) as im:
        assert im.size == (1080, 1920)
        assert im.mode == "RGBA"
        # Verify non-transparent pixels exist around the center seam
        alpha_extrema = im.getchannel("A").getextrema()
        assert alpha_extrema[1] == 255


def test_studio_sound_filter_and_pro_config_endpoint(tmp_path: Path, monkeypatch):
    filt = build_studio_sound_filter()
    assert "highpass=" in filt
    assert "acompressor=" in filt
    assert "loudnorm=" in filt

    client = TestClient(app)
    resp_missing = client.post("/api/jobs/nonexistent_pro_job/video/pro-config", json={"caption_style": "pro_pill"})
    assert resp_missing.status_code == 404

    from services.svc_video import pro_reels
    monkeypatch.setattr(pro_reels, "RECORDINGS_DIR", tmp_path)
    monkeypatch.setattr("services.gateway.routes_video.get_job", lambda jid: {"id": jid})

    payload = {
        "caption_style": "pro_pill",
        "accent_color": "#EA4300",
        "hook_enabled": True,
        "hook_top": "The $0 editor",
        "hook_bottom": "Autumn",
        "hook_duration_sec": 2.5,
        "studio_sound": True,
        "dynamic_split_50_50": True,
        "smart_zoom": True,
    }
    resp = client.post("/api/jobs/pro_job_1/video/pro-config", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert data["pro_config"]["caption_style"] == "pro_pill"
    assert data["pro_config"]["dynamic_split_50_50"] is True
    assert (tmp_path / "pro_job_1_pro_reels.json").exists()


def test_dynamic_50_50_split_and_pro_reels_ffmpeg_render(tmp_path: Path):
    ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
    src_mp4 = tmp_path / "screen.mp4"
    out_mp4 = tmp_path / "pro_reel_out.mp4"

    cmd = [
        ffmpeg_bin, "-y",
        "-f", "lavfi", "-i", "testsrc=duration=4:size=640x360:rate=24",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest",
        str(src_mp4),
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert res.returncode == 0, res.stderr

    cue = {
        "job_id": "testpro",
        "title": "Architecture Flow",
        "archetype": "flowchart",
        "start_time": 1.5,
        "duration": 1.5,
        "layout_archetype": "spotlight_pip_left",
    }
    ov_png = tmp_path / "ov0.png"
    meta = render_overlay_graphic_image(cue, ov_png, 1080, 960)
    hook_png = render_hook_banner_png("The $0 editor", "Autumn", tmp_path / "hook.png", 1080, 1920)

    ff_cmd = build_filtergraph_and_command(
        recording={"video_path": str(src_mp4), "duration": 4.0},
        overlays=[cue],
        overlay_meta=[meta],
        output_video_path=out_mp4,
        aspect_ratio="9:16",
        burn_subtitles=True,
        enable_sfx=True,
        transcript=_sample_transcript(),
        pro_config={
            "caption_style": "pro_pill",
            "accent_color": "#EA4300",
            "hook_enabled": True,
            "hook_top": "The $0 editor",
            "hook_bottom": "Autumn",
            "hook_duration_sec": 2.0,
            "studio_sound": True,
            "dynamic_split_50_50": True,
            "smart_zoom": True,
        },
        hook_banner_path=hook_png,
    )
    run_res = subprocess.run(ff_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert run_res.returncode == 0, run_res.stderr[-600:]
    assert out_mp4.exists() and out_mp4.stat().st_size > 5000

    out_meta = get_video_metadata(out_mp4)
    assert out_meta["width"] == 1080
    assert out_meta["height"] == 1920


def test_video_studio_ui_contains_pro_reels_and_existing_controls():
    root = Path(__file__).resolve().parent.parent
    html = (root / "services" / "gateway" / "static" / "index.html").read_text(encoding="utf-8")
    js = (root / "services" / "gateway" / "static" / "video_studio.js").read_text(encoding="utf-8")

    for element_id in [
        "btnProReelPreset",
        "captionStyleSelect",
        "chkDynamicSplit",
        "chkSmartZoom",
        "chkStudioSound",
        "chkHookEnabled",
        "cleanupToggle",
        "chk-burn-subtitles",
        "btn-export-video",
    ]:
        assert element_id in html
    assert "/video/pro-config" in js
    assert "/video/cleanup" in js
