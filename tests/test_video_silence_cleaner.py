"""Verification suite for automatic silence & filler-word removal (Phases 83-85)."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import imageio_ffmpeg
from fastapi.testclient import TestClient

from services.gateway.main import app
from services.svc_video.compositor import splice_keep_segments_ffmpeg
from services.svc_video.silence_cleaner import (
    build_cleaned_transcript,
    build_cleanup_plan,
    detect_filler_words,
    remap_overlay_cues,
    remap_timestamp,
)
from services.svc_video.transcribe_aligner import get_video_metadata


def _sample_segments():
    return [
        {
            "start": 0.0,
            "end": 1.6,
            "text": "Hello um world like this",
            "words": [
                {"word": "Hello", "start": 0.0, "end": 0.4, "probability": 0.99},
                {"word": "um", "start": 0.45, "end": 0.75, "probability": 0.95},
                {"word": "world", "start": 0.8, "end": 1.1, "probability": 0.99},
                {"word": "like", "start": 1.12, "end": 1.35, "probability": 0.97},
                {"word": "this", "start": 1.38, "end": 1.6, "probability": 0.99},
            ],
        },
        {
            "start": 2.9,
            "end": 4.2,
            "text": "you know uh works",
            "words": [
                {"word": "you", "start": 2.9, "end": 3.1, "probability": 0.98},
                {"word": "know", "start": 3.12, "end": 3.35, "probability": 0.98},
                {"word": "uh", "start": 3.4, "end": 3.7, "probability": 0.96},
                {"word": "works", "start": 3.75, "end": 4.2, "probability": 0.99},
            ],
        },
    ]


def test_strict_vs_soft_filler_detection():
    segs = _sample_segments()
    strict = detect_filler_words(segs, include_soft=False)
    strict_words = [c["word"] for c in strict]
    assert strict_words == ["um", "uh"]

    soft = detect_filler_words(segs, include_soft=True)
    soft_words = [c["word"] for c in soft]
    assert soft_words == ["um", "like", "you know", "uh"]


def test_silence_gap_and_adjacent_cut_merging():
    segs = [
        {
            "start": 0.0,
            "end": 3.0,
            "text": "Hi um uh bye",
            "words": [
                {"word": "Hi", "start": 0.0, "end": 0.4},
                {"word": "um", "start": 0.42, "end": 0.70},
                # 0.05s gap (< 0.12s) -> should merge with "uh"
                {"word": "uh", "start": 0.75, "end": 1.05},
                # 1.25s silence gap (>= 0.7s)
                {"word": "bye", "start": 2.30, "end": 2.80},
            ],
        }
    ]
    plan = build_cleanup_plan(duration_sec=3.0, segments=segs, silence_threshold_sec=0.7, include_soft=False)
    assert plan["cut_count"] >= 1
    assert plan["time_saved_sec"] > 1.0
    assert plan["cleaned_duration_sec"] < 3.0
    # Verify keep_segments are strictly ordered and non-overlapping
    prev_end = 0.0
    for k in plan["keep_segments"]:
        assert k["start"] >= prev_end
        assert k["end"] > k["start"]
        prev_end = k["end"]


def test_transcript_and_overlay_cue_remapping():
    segs = _sample_segments()
    plan = build_cleanup_plan(duration_sec=4.2, segments=segs, silence_threshold_sec=0.7, include_soft=False)
    cleaned = build_cleaned_transcript(segs, plan["keep_segments"], plan["cut_segments"])

    assert "um" not in cleaned["text"].lower().split()
    assert "uh" not in cleaned["text"].lower().split()
    assert "Hello" in cleaned["text"]
    assert "works" in cleaned["text"]

    overlays = [
        {"id": "ov1", "start_time": 2.9, "duration": 1.2, "start_sec": 2.9, "end_sec": 4.1}
    ]
    remapped = remap_overlay_cues(overlays, plan["keep_segments"])
    assert remapped[0]["start_time"] < 2.9
    assert remapped[0]["start_sec"] == remap_timestamp(2.9, plan["keep_segments"])
    assert overlays[0]["start_time"] == 2.9


def test_ffmpeg_crossfade_splicing_preserves_original(tmp_path: Path):
    ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
    src_mp4 = tmp_path / "synthetic.mp4"
    out_mp4 = tmp_path / "spliced.mp4"

    cmd = [
        ffmpeg_bin,
        "-y",
        "-f", "lavfi", "-i", "testsrc=duration=4:size=320x240:rate=24",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest",
        str(src_mp4),
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert res.returncode == 0, res.stderr

    orig_hash = hashlib.sha256(src_mp4.read_bytes()).hexdigest()
    keep_segments = [{"start": 0.0, "end": 1.4}, {"start": 2.6, "end": 4.0}]
    splice_keep_segments_ffmpeg(src_mp4, out_mp4, keep_segments, crossfade_sec=0.04)

    assert out_mp4.exists() and out_mp4.stat().st_size > 1000
    assert hashlib.sha256(src_mp4.read_bytes()).hexdigest() == orig_hash

    meta = get_video_metadata(out_mp4)
    assert 2.4 <= meta["duration"] <= 3.0


def test_gateway_cleanup_endpoint(tmp_path: Path, monkeypatch):
    client = TestClient(app)

    # 404 on unknown job
    resp_missing = client.post("/api/jobs/nonexistent_job_xyz/video/cleanup", json={"enabled": True})
    assert resp_missing.status_code == 404

    fake_vid = tmp_path / "rec.mp4"
    fake_vid.write_bytes(b"fake-video-bytes")
    orig_hash = hashlib.sha256(fake_vid.read_bytes()).hexdigest()

    monkeypatch.setattr("services.gateway.routes_video.get_job", lambda jid: {"id": jid})
    monkeypatch.setattr(
        "services.gateway.routes_video.get_video_recording",
        lambda jid: {"id": "rec1", "video_path": str(fake_vid), "duration": 4.2, "width": 1920, "height": 1080},
    )
    monkeypatch.setattr(
        "services.gateway.routes_video.get_job_transcript_and_waveform",
        lambda jid: {"transcript": _sample_segments(), "waveform": [0.1, 0.5]},
    )

    from services.svc_video import silence_cleaner
    monkeypatch.setattr(silence_cleaner, "RECORDINGS_DIR", tmp_path)

    resp = client.post(
        "/api/jobs/test_cleanup_job/video/cleanup",
        json={"enabled": True, "silence_threshold_sec": 0.7, "include_soft": True},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert data["cleanup_config"]["enabled"] is True
    assert data["cleanup_config"]["include_soft"] is True
    assert data["cleanup_plan"]["time_saved_sec"] > 1.0
    assert "um" not in data["cleaned_transcript"]["text"].lower().split()
    assert hashlib.sha256(fake_vid.read_bytes()).hexdigest() == orig_hash
