"""End-to-End Verification & Regression Suite for Automatic Transcript-Driven Infographic Placement (Phases 70-72)."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from services.gateway.main import app
from services.svc_video.transcribe_aligner import (
    align_infographics_to_transcript,
    align_infographics_with_ai,
    get_job_infographics,
)
from shared.queries_jobs import create_job
from shared.queries_video import list_video_overlays, save_video_recording


@pytest.fixture
def client():
    return TestClient(app)


def test_auto_source_infographics_from_ir_and_transcript(tmp_path):
    """When options.infographics is empty, get_job_infographics synthesizes 2-4 diagrams from IR/input/transcript."""
    job = create_job(
        source_kind="text",
        source_value="Event-driven Kafka ingestion with Flink stream processing and Lakehouse sink.",
        options={
            "executive_summary": {
                "thesis": "Decoupled Streaming Lakehouse",
                "pillars": [
                    {"title": "Kafka Ingestion"},
                    {"title": "Flink State Engine"},
                ],
                "takeaways": ["Sub-second freshness via Iceberg compaction"],
            }
        },
    )
    job_id = job["id"]
    transcript = [
        {"start": 0.0, "end": 4.0, "text": "First we ingest events through Kafka."},
        {"start": 5.0, "end": 9.0, "text": "Next Flink processes stateful windows."},
    ]

    diagrams = get_job_infographics(job_id, transcript_segments=transcript)
    assert 2 <= len(diagrams) <= 4
    assert all(d.get("title") for d in diagrams)
    assert any(d.get("image_path") and Path(d["image_path"]).exists() for d in diagrams)


def test_concept_alignment_non_overlapping_and_spotlight_default():
    """Aligned cues match concept keywords, avoid overlaps, default to spotlight_pip_left, and store voice_cue."""
    transcript = [
        {"start": 1.0, "end": 5.0, "text": "Our Kafka ingestion gateway handles 100k messages per second."},
        {"start": 2.5, "end": 6.0, "text": "Then the Kafka ingestion pipeline writes to the Iceberg lakehouse."},
        {"start": 12.0, "end": 16.0, "text": "Finally query latency drops under 10 milliseconds."},
    ]
    infographics = [
        {
            "title": "Kafka Ingestion Topology",
            "archetype": "topology",
            "nodes": [{"title": "Gateway"}, {"title": "Broker"}],
        },
        {
            "title": "Iceberg Lakehouse Storage",
            "archetype": "architecture_stack",
            "caption": "Compacted parquet tables",
        },
        {
            "title": "Query Latency Benchmark",
            "archetype": "flowchart",
        },
    ]

    cues = align_infographics_to_transcript(transcript, infographics, total_duration=24.0)
    assert len(cues) == 3

    for i, cue in enumerate(cues):
        assert cue["layout_archetype"] == "spotlight_pip_left"
        assert "voice_cue" in cue["custom_props"]
        if i > 0:
            prev_end = cues[i - 1]["start_time"] + cues[i - 1]["duration"]
            assert cue["start_time"] >= prev_end, f"Overlap detected between cue {i-1} and {i}"


def test_auto_align_api_endpoint_and_ai_fallback(client: TestClient, tmp_path):
    """POST /api/jobs/{job_id}/video/auto-align works in 0-token mode and AI mode with fallback."""
    job = create_job(
        source_kind="text",
        source_value="Zero-token video pipeline with Whisper transcription and FFmpeg.",
        options={},
    )
    job_id = job["id"]
    save_video_recording(job_id=job_id, filename="demo.mp4", video_path=str(tmp_path / "demo.mp4"), duration=20.0)

    rec_dir = Path("data/recordings")
    rec_dir.mkdir(parents=True, exist_ok=True)
    t_file = rec_dir / f"{job_id}_transcript.json"
    t_file.write_text(
        json.dumps([
            {"start": 1.0, "end": 4.5, "text": "Whisper transcribes the screen recording locally."},
            {"start": 8.0, "end": 12.0, "text": "FFmpeg composites the infographic overlays cleanly."},
        ]),
        encoding="utf-8",
    )

    try:
        # 1. Deterministic 0-token auto-align
        resp = client.post(f"/api/jobs/{job_id}/video/auto-align", json={"use_ai": False})
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "success"
        assert data["used_ai"] is False
        assert len(data["overlays"]) >= 2
        assert all(ov["layout_archetype"] == "spotlight_pip_left" for ov in data["overlays"])

        persisted = list_video_overlays(job_id)
        assert len(persisted) == len(data["overlays"])

        # 2. Smart AI align with mocked LLM response
        with patch("shared.llm.generate", return_value='[{"index": 0, "start_time": 1.2, "duration": 4.0, "voice_cue": "Whisper transcribes locally"}]'):
            resp_ai = client.post(f"/api/jobs/{job_id}/video/auto-align", json={"use_ai": True})
            assert resp_ai.status_code == 200
            ai_data = resp_ai.json()
            assert ai_data["used_ai"] is True
            assert ai_data["overlays"][0]["custom_props"]["voice_cue"] == "Whisper transcribes locally"

        # 3. AI fallback on LLM error
        with patch("shared.llm.generate", side_effect=RuntimeError("LLM unavailable")):
            fallback_cues = align_infographics_with_ai(
                [{"start": 1.0, "end": 4.0, "text": "Whisper transcribes"}],
                [{"title": "Whisper Engine", "archetype": "topology"}],
                total_duration=15.0,
            )
            assert len(fallback_cues) == 1
            assert fallback_cues[0]["layout_archetype"] == "spotlight_pip_left"
    finally:
        if t_file.exists():
            t_file.unlink()


def test_video_studio_auto_place_ui_controls():
    """Verify index.html, video_studio.css, and video_studio.js define auto-place & voice_cue controls."""
    index_html = Path("services/gateway/static/index.html").read_text(encoding="utf-8")
    studio_css = Path("services/gateway/static/video_studio.css").read_text(encoding="utf-8")
    studio_js = Path("services/gateway/static/video_studio.js").read_text(encoding="utf-8")

    assert 'id="btn-auto-place-cues"' in index_html
    assert 'id="btn-ai-align-cues"' in index_html
    assert 'id="video-auto-align-confirm"' in index_html
    assert 'id="cue-voice-match-box"' in index_html
    assert ".auto-align-confirm-bar" in studio_css
    assert ".cue-voice-quote" in studio_css
    assert "requestAutoAlign" in studio_js
    assert "executeAutoAlign" in studio_js
    assert "/video/auto-align" in studio_js
