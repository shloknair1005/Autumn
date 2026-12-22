"""Verification suite for Timeline Section-to-Infographic & Full-Width Studio (Phases 96-98)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from services.gateway.main import app
from services.svc_video.transcribe_aligner import extract_transcript_for_range, infer_archetype_from_text


def _sample_segments():
    return [
        {
            "start": 0.0,
            "end": 2.0,
            "text": "First we upload the recording",
            "words": [
                {"word": "First", "start": 0.1, "end": 0.4},
                {"word": "we", "start": 0.45, "end": 0.6},
                {"word": "upload", "start": 0.65, "end": 1.1},
                {"word": "the", "start": 1.15, "end": 1.3},
                {"word": "recording", "start": 1.35, "end": 1.9},
            ],
        },
        {
            "start": 2.2,
            "end": 4.5,
            "text": "Latency dropped by 40 percent",
            "words": [
                {"word": "Latency", "start": 2.2, "end": 2.7},
                {"word": "dropped", "start": 2.75, "end": 3.2},
                {"word": "by", "start": 3.25, "end": 3.5},
                {"word": "40", "start": 3.55, "end": 3.9},
                {"word": "percent", "start": 3.95, "end": 4.4},
            ],
        },
    ]


def test_extract_transcript_for_range_and_archetype():
    segs = _sample_segments()
    text_a = extract_transcript_for_range(segs, 0.0, 1.2)
    assert "First" in text_a and "upload" in text_a
    assert "Latency" not in text_a

    text_b = extract_transcript_for_range(segs, 2.1, 4.5)
    assert "Latency" in text_b and "40" in text_b and "percent" in text_b
    assert infer_archetype_from_text(text_b) == "stats"


def test_section_infographic_endpoint(monkeypatch):
    client = TestClient(app)

    # 404 for unknown job
    r404 = client.post(
        "/api/jobs/unknown_job_xyz/video/section-infographic",
        json={"start_time": 0.0, "end_time": 2.0},
    )
    assert r404.status_code == 404

    monkeypatch.setattr("services.gateway.routes_video.get_job", lambda jid: {"id": jid})
    monkeypatch.setattr("services.gateway.routes_video.get_video_recording", lambda jid: {"id": "rec1"})
    monkeypatch.setattr(
        "services.gateway.routes_video.get_job_transcript_and_waveform",
        lambda jid: {"transcript": _sample_segments(), "waveform": [0.2]},
    )

    # 400 for invalid time range
    r400 = client.post(
        "/api/jobs/job1/video/section-infographic",
        json={"start_time": 3.0, "end_time": 1.0},
    )
    assert r400.status_code == 400

    # 400 for empty speech range
    r_empty = client.post(
        "/api/jobs/job1/video/section-infographic",
        json={"start_time": 10.0, "end_time": 12.0},
    )
    assert r_empty.status_code == 400

    # Mock httpx.AsyncClient + overlay persistence
    class _FakeResp:
        status_code = 200
        text = "ok"

        def json(self):
            return {
                "ok": True,
                "title": "Latency Dropped 40%",
                "archetype": "stats",
                "image_path": "data/images/section_stats.png",
            }

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json=None):
            assert "40 percent" in json["topic"]
            assert json["archetype"] == "stats"
            return _FakeResp()

    import httpx
    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    monkeypatch.setattr("services.gateway.routes_video.list_video_overlays", lambda jid: [])
    monkeypatch.setattr(
        "services.gateway.routes_video.save_video_overlays_batch",
        lambda job_id, recording_id, overlays, replace_all=True: [{**ov, "id": "ov_new"} for ov in overlays],
    )

    r200 = client.post(
        "/api/jobs/job1/video/section-infographic",
        json={"start_time": 2.1, "end_time": 4.5, "archetype": "auto"},
    )
    assert r200.status_code == 200
    data = r200.json()
    assert data["status"] == "success"
    assert "Latency" in data["section_text"]
    assert data["overlay"]["id"] == "ov_new"
    assert data["overlay"]["start_time"] == 2.1
    assert data["overlay"]["duration"] == 2.4


def test_full_width_and_in_out_marker_ui_present():
    root = Path(__file__).resolve().parent.parent
    html = (root / "services" / "gateway" / "static" / "index.html").read_text(encoding="utf-8")
    css = (root / "services" / "gateway" / "static" / "video_studio.css").read_text(encoding="utf-8")
    js = (root / "services" / "gateway" / "static" / "video_studio.js").read_text(encoding="utf-8")

    for elem_id in [
        "nle-in-marker",
        "nle-out-marker",
        "nle-range-highlight",
        "nle-range-readout",
        "btn-set-in",
        "btn-set-out",
        "section-archetype-select",
        "btn-make-section-infographic",
    ]:
        assert elem_id in html, f"Missing {elem_id} in index.html"

    assert "max-width: none" in css
    assert "video-studio-fullwidth" in css
    assert "/video/section-infographic" in js
    assert "setupRangeMarkers" in js
