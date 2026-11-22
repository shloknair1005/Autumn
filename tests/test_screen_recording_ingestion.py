"""Unit and integration tests for Phase 48: Screen recording ingestion,
audio extraction, local Whisper transcription, and infographic timestamp alignment.
"""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from services.gateway.main import app
from services.svc_video.transcribe_aligner import (
    align_infographics_to_transcript,
    get_video_metadata,
)
from shared.db import connect
from shared.queries_jobs import create_job
from shared.queries_video import (
    delete_video_overlay,
    get_video_recording,
    list_video_overlays,
    save_video_overlays_batch,
    save_video_recording,
)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def test_job():
    opts = {
        "infographics": [
            {
                "title": "Decoupled Knowledge Graph Architecture",
                "archetype": "flowchart",
                "svg": "<svg id='diag-1'></svg>",
            },
            {
                "title": "Event-Driven Worker Topology",
                "archetype": "topology",
                "svg": "<svg id='diag-2'></svg>",
            },
        ]
    }
    job = create_job("https://github.com/example/repo", "github", opts)
    return job["id"]


def test_align_infographics_to_transcript_matching():
    transcript = [
        {"start": 2.5, "end": 6.0, "text": "In this video we look at the decoupled knowledge graph architecture."},
        {"start": 10.0, "end": 14.5, "text": "Notice how the event-driven worker topology processes incoming jobs asynchronously."},
        {"start": 18.0, "end": 22.0, "text": "That summarizes the core concepts."},
    ]
    infographics = [
        {"title": "Decoupled Knowledge Graph Architecture", "archetype": "flowchart"},
        {"title": "Event-Driven Worker Topology", "archetype": "topology"},
    ]

    cues = align_infographics_to_transcript(transcript, infographics, total_duration=25.0)

    assert len(cues) == 2
    assert cues[0]["title"] == "Decoupled Knowledge Graph Architecture"
    assert cues[0]["start_time"] == 2.5
    assert cues[1]["title"] == "Event-Driven Worker Topology"
    assert cues[1]["start_time"] == 10.0


def test_align_infographics_to_transcript_fallback_spacing():
    # Transcript with completely unrelated content
    transcript = [
        {"start": 1.0, "end": 3.0, "text": "Hello world welcome to my demo."},
    ]
    infographics = [
        {"title": "Deep Memory Buffers", "archetype": "matrix"},
        {"title": "Distributed Consensus", "archetype": "flowchart"},
    ]

    cues = align_infographics_to_transcript(transcript, infographics, total_duration=30.0)

    assert len(cues) == 2
    # Verify fallback spacing placed them chronologically
    assert cues[0]["start_time"] < cues[1]["start_time"]
    assert cues[0]["duration"] > 0
    assert cues[1]["duration"] > 0


def test_video_queries_crud(test_job):
    # 1. Save recording
    rec = save_video_recording(
        job_id=test_job,
        filename="screen_rec.mp4",
        video_path="data/recordings/test.mp4",
        duration=45.2,
        width=1920,
        height=1080,
        fps=30.0,
    )
    assert rec["job_id"] == test_job
    assert rec["duration"] == 45.2

    # 2. Retrieve recording
    fetched_rec = get_video_recording(test_job)
    assert fetched_rec is not None
    assert fetched_rec["filename"] == "screen_rec.mp4"

    # 3. Save overlays
    overlays = [
        {
            "infographic_index": 0,
            "title": "System Overview",
            "start_time": 5.0,
            "duration": 7.0,
            "layout_archetype": "fullscreen_focus",
        },
        {
            "infographic_index": 1,
            "title": "Latency Comparison",
            "start_time": 15.0,
            "duration": 6.0,
            "layout_archetype": "dock_bottom",
        },
    ]
    saved_overlays = save_video_overlays_batch(test_job, rec["id"], overlays)
    assert len(saved_overlays) == 2

    # 4. List overlays
    listed = list_video_overlays(test_job)
    assert len(listed) == 2
    assert listed[0]["title"] == "System Overview"

    # 5. Delete single overlay
    deleted = delete_video_overlay(listed[0]["id"])
    assert deleted is True
    assert len(list_video_overlays(test_job)) == 1


def test_gateway_video_endpoints(client, test_job):
    # Test getting timeline before upload
    res = client.get(f"/api/jobs/{test_job}/video/timeline")
    assert res.status_code == 200
    data = res.json()
    assert data["has_recording"] is False
    assert data["overlays"] == []

    # Mock file upload
    fake_content = b"\x00\x00\x00\x20ftypmp42" + b"\x00" * 100
    files = {"file": ("test_screen.mp4", fake_content, "video/mp4")}

    with patch("services.svc_video.transcribe_aligner.get_video_metadata") as mock_meta, \
         patch("services.svc_video.transcribe_aligner.extract_audio_track") as mock_audio, \
         patch("services.svc_video.transcribe_aligner.transcribe_with_timestamps") as mock_transcribe:

        mock_meta.return_value = {"duration": 20.0, "width": 1920, "height": 1080, "fps": 30.0}
        mock_audio.return_value = Path("data/recordings/test.wav")
        mock_transcribe.return_value = [
            {"start": 1.0, "end": 5.0, "text": "Decoupled knowledge graph architecture overview.", "words": []}
        ]

        up_res = client.post(f"/api/jobs/{test_job}/video/upload-recording", files=files)
        assert up_res.status_code == 200
        up_data = up_res.json()
        assert up_data["status"] == "success"
        assert up_data["recording"]["filename"] == "test_screen.mp4"
        assert len(up_data["overlays"]) >= 1

    # Test timeline retrieval after upload
    tl_res = client.get(f"/api/jobs/{test_job}/video/timeline")
    assert tl_res.status_code == 200
    tl_data = tl_res.json()
    assert tl_data["has_recording"] is True
    assert len(tl_data["overlays"]) >= 1

    # Test updating timeline cues via PUT
    updated_cue = tl_data["overlays"][0]
    updated_cue["start_time"] = 8.5
    updated_cue["duration"] = 10.0
    updated_cue["layout_archetype"] = "pip_bottom_right"

    put_res = client.put(
        f"/api/jobs/{test_job}/video/timeline",
        json={"overlays": [updated_cue]},
    )
    assert put_res.status_code == 200
    put_data = put_res.json()
    assert len(put_data["overlays"]) == 1
    assert put_data["overlays"][0]["start_time"] == 8.5
    assert put_data["overlays"][0]["layout_archetype"] == "pip_bottom_right"
