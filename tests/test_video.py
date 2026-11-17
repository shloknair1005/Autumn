"""Tests for svc-video: template validation, frame rendering, TTS, assembly, and error isolation."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
from PIL import Image
import pytest
from fastapi.testclient import TestClient

from shared.config import DATA_DIR
from shared.db import apply_migrations, connect
from shared.queries_jobs import create_job, get_job
from shared import registry
import services.svc_video.templates.explainer
import services.svc_video.templates.tips
import services.svc_video.templates.story
from services.svc_video.main import app as video_app
from services.svc_images.main import app as images_app
from services.svc_video.tts import speak
from services.svc_video.assemble import concatenate_scenes
from services.orchestrator.graph import run_job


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


def test_video_strategy_validation():
    strategy = registry.create("video_template", "explainer")

    # Valid: 5 scenes, narration <= 120 chars
    valid_scenes = [
        {"n": i, "title": f"Scene {i}", "narration": f"Short narration text for scene {i}."}
        for i in range(1, 6)
    ]
    assert strategy.validate(valid_scenes) == []

    # Invalid: fewer than 5 scenes
    too_few = valid_scenes[:4]
    errors = strategy.validate(too_few)
    assert any("between 5 and 10" in e for e in errors)

    # Invalid: more than 10 scenes
    too_many = [
        {"n": i, "title": f"Scene {i}", "narration": f"Short narration text {i}."}
        for i in range(1, 12)
    ]
    errors = strategy.validate(too_many)
    assert any("between 5 and 10" in e for e in errors)

    # Invalid: narration > 120 characters
    long_narration_scenes = [
        {"n": i, "title": f"Scene {i}", "narration": f"Narration {i}"}
        for i in range(1, 6)
    ]
    long_narration_scenes[2]["narration"] = "A" * 121
    errors = strategy.validate(long_narration_scenes)
    assert any("exceeds 120 characters" in e for e in errors)


def test_images_service_post_frame_dimensions():
    job = create_job(source_kind="text", source_value="Video frame test", options={})
    client = TestClient(images_app)

    resp = client.post(
        "/frame",
        json={
            "job_id": job["id"],
            "n": 1,
            "title": "Introduction to AI",
            "narration": "Artificial intelligence is changing the way we create content every single day.",
        },
    )
    assert resp.status_code == 200
    frame_path = resp.json()["frame_path"]
    assert Path(frame_path).exists()

    with Image.open(frame_path) as img:
        assert img.size == (1080, 1350)


@patch("services.svc_video.tts.asyncio.run")
def test_tts_speak_error_handling(mock_asyncio_run):
    mock_asyncio_run.side_effect = RuntimeError("TTS connection failed")
    with pytest.raises(RuntimeError) as exc_info:
        speak("Hello world", "dummy.wav")
    assert "TTS connection failed" in str(exc_info.value)


def test_concatenate_scenes_removes_intermediate_clips(tmp_path):
    clip1 = tmp_path / "scene_01.mp4"
    clip2 = tmp_path / "scene_02.mp4"
    clip1.write_bytes(b"dummy clip 1")
    clip2.write_bytes(b"dummy clip 2")
    final_video = tmp_path / "video.mp4"

    with patch("subprocess.run") as mock_subproc:
        mock_subproc.return_value = MagicMock(returncode=0)
        concatenate_scenes([str(clip1), str(clip2)], str(final_video))

    # Assert intermediate clips were removed
    assert not clip1.exists()
    assert not clip2.exists()


@patch("services.svc_video.pipeline.generate")
@patch("services.svc_video.pipeline.speak")
@patch("services.svc_video.pipeline.assemble_scene_clip")
@patch("services.svc_video.pipeline.concatenate_scenes")
def test_video_render_api_success(
    mock_concat,
    mock_assemble,
    mock_speak,
    mock_generate,
):
    import httpx
    job = create_job(source_kind="text", source_value="Source transcript", options={})

    mock_generate.return_value = json.dumps({
        "title": "Generated Explainer Video",
        "scenes": [
            {"n": i, "title": f"Scene {i}", "narration": f"Narration text for scene {i}."}
            for i in range(1, 6)
        ],
    })

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"frame_path": str(DATA_DIR / "dummy_frame.png")}

    orig_post = httpx.Client.post
    def custom_post(self, url, **kwargs):
        if not str(url).startswith("http"):
            return orig_post(self, url, **kwargs)
        return mock_resp

    with patch.object(httpx.Client, "post", custom_post):
        client = TestClient(video_app)
        resp = client.post(
            "/render",
            json={
                "job_id": job["id"],
                "transcript": "Source transcript",
                "template_id": "explainer",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["title"] == "Generated Explainer Video"
        assert data["scene_count"] == 5
        assert len(data["files"]) == 1
        assert "video.mp4" in data["files"][0]


@patch("services.svc_video.pipeline.generate")
def test_video_render_validation_failure_gives_502(mock_generate):
    mock_generate.return_value = json.dumps({
        "title": "Invalid Video",
        "scenes": [
            {"n": 1, "title": "Too few scenes", "narration": "Only one scene."}
        ],
    })
    client = TestClient(video_app)
    resp = client.post(
        "/render",
        json={
            "job_id": "test-job-invalid",
            "transcript": "Some text",
            "template_id": "explainer",
        },
    )
    assert resp.status_code == 502
    assert "Video scene validation failed" in resp.json()["detail"]


@patch("services.orchestrator.graph.httpx.Client.post")
def test_video_model_failure_leaves_blog_carousel_intact(mock_post):
    """When video generation fails, the job ends complete and format_status.video is error."""
    job = create_job(
        source_kind="text",
        source_value="Full multi-format test transcript",
        options={"formats": ["blog", "carousel", "video"]},
    )

    def route_mock(url, **kwargs):
        resp = MagicMock()
        if ":8102/ingest" in url:
            resp.status_code = 200
            resp.json.return_value = {"transcript": "Full multi-format test transcript", "sources": []}
            return resp
        if ":8103/render" in url:
            resp.status_code = 200
            resp.json.return_value = {"content_id": "blog-1", "title": "Blog", "markdown": "# Title\nContent"}
            return resp
        if ":8104/render" in url:
            resp.status_code = 200
            resp.json.return_value = {"content_id": "car-1", "title": "Deck", "slide_count": 5}
            return resp
        if ":8108/render" in url:
            resp.status_code = 200
            resp.json.return_value = {"files": ["/data/slide_1.png"]}
            return resp
        if ":8105/render" in url:
            resp.status_code = 502
            resp.text = "Video generation model key missing"
            return resp
        resp.status_code = 404
        return resp

    mock_post.side_effect = route_mock

    run_job(job["id"])

    updated = get_job(job["id"])
    assert updated["status"] == "complete"
    format_status = updated["format_status"]
    assert format_status["blog"] == "complete"
    assert format_status["carousel"] == "complete"
    assert format_status["video"] == "error"
