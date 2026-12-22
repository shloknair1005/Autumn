"""Verification suite for Unified Studio Video in Job Pipeline (Phases 90-92)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from services.gateway.main import app as gateway_app
from services.svc_video import main as svc_video_main


def test_svc_video_render_uses_uploaded_recording(tmp_path: Path, monkeypatch):
    uploads_dir = tmp_path / "uploads"
    recordings_dir = tmp_path / "recordings"
    jobs_dir = tmp_path / "jobs"
    job_id = "job_studio_123"
    (uploads_dir / job_id).mkdir(parents=True)
    evidence_mp4 = uploads_dir / job_id / "evidence.mp4"
    evidence_mp4.write_bytes(b"real-screen-recording-bytes")

    exported_mp4 = tmp_path / "autumn_job_stud_16x9.mp4"
    exported_mp4.write_bytes(b"composited-studio-video-bytes")

    monkeypatch.setattr(svc_video_main, "UPLOADS_DIR", uploads_dir)
    monkeypatch.setattr(svc_video_main, "RECORDINGS_DIR", recordings_dir)
    monkeypatch.setattr(svc_video_main, "JOBS_DIR", jobs_dir)
    monkeypatch.setattr(svc_video_main, "get_video_recording", lambda jid: None)

    ingested = {}
    def fake_ingest(job_id, uploaded_video_path, original_filename):
        ingested["job_id"] = job_id
        ingested["filename"] = original_filename
        return {"recording": {"id": "rec1"}}

    monkeypatch.setattr(svc_video_main, "process_screen_recording_ingestion", fake_ingest)
    monkeypatch.setattr(svc_video_main, "composite_video_with_overlays", lambda jid, **kw: exported_mp4)
    monkeypatch.setattr(
        svc_video_main,
        "run_video_pipeline",
        lambda **kw: (_ for _ in ()).throw(AssertionError("Should not call AI TTS pipeline when recording exists")),
    )

    client = TestClient(svc_video_main.app)
    resp = client.post("/render", json={"job_id": job_id, "transcript": "hello world", "template_id": "explainer"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "studio_recording"
    assert ingested == {"job_id": job_id, "filename": "evidence.mp4"}
    assert (jobs_dir / job_id / "video.mp4").read_bytes() == b"composited-studio-video-bytes"


def test_svc_video_render_falls_back_when_no_recording(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(svc_video_main, "UPLOADS_DIR", tmp_path / "uploads")
    monkeypatch.setattr(svc_video_main, "get_video_recording", lambda jid: None)
    monkeypatch.setattr(
        svc_video_main,
        "run_video_pipeline",
        lambda **kw: {"status": "complete", "mode": "ai_fallback", "job_id": kw["job_id"]},
    )

    client = TestClient(svc_video_main.app)
    resp = client.post("/render", json={"job_id": "legacy_no_rec", "transcript": "hello", "template_id": "explainer"})
    assert resp.status_code == 200
    assert resp.json()["mode"] == "ai_fallback"


def test_gateway_export_syncs_job_video_mp4(tmp_path: Path, monkeypatch):
    exported = tmp_path / "autumn_export.mp4"
    exported.write_bytes(b"new-studio-export-bytes")

    monkeypatch.setattr("services.gateway.routes_video.get_job", lambda jid: {"id": jid})
    monkeypatch.setattr("services.gateway.routes_video.get_video_recording", lambda jid: {"id": "rec1"})
    monkeypatch.setattr("services.gateway.routes_video.composite_video_with_overlays", lambda jid, **kw: exported)

    client = TestClient(gateway_app)
    job_id = "test_sync_export_job"
    resp = client.post(f"/api/jobs/{job_id}/video/export?aspect_ratio=9:16")
    assert resp.status_code == 200

    root = Path(__file__).resolve().parent.parent
    synced_path = root / "data" / "jobs" / job_id / "video.mp4"
    try:
        assert synced_path.exists()
        assert synced_path.read_bytes() == b"new-studio-export-bytes"
    finally:
        synced_path.unlink(missing_ok=True)
        if synced_path.parent.exists():
            try:
                synced_path.parent.rmdir()
            except OSError:
                pass


def test_job_results_ui_has_open_in_video_studio_button():
    root = Path(__file__).resolve().parent.parent
    app_js = (root / "services" / "gateway" / "static" / "app.js").read_text(encoding="utf-8")
    assert "btn-open-in-video-studio" in app_js
    assert "btn-open-video-studio" in app_js
    assert "nav-video-studio" in app_js
