"""End-to-End Verification & Regression Suite for Multi-Backend Knowledge Base & Obsidian Graph (Phases 79-82)."""

import base64
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from services.gateway.main import app
from services.kb.adapters import GitHubKBAdapter, LocalKBAdapter, SharePointKBAdapter
from services.kb.indexer import build_knowledge_graph, retry_pending_kb_syncs, sync_job_to_kb
from shared.config import DATA_DIR
from shared.queries_content import create_content
from shared.queries_jobs import create_job, get_job
from shared.queries_video import save_video_recording


@pytest.fixture
def client():
    return TestClient(app)


def test_settings_masks_and_preserves_kb_secrets(client: TestClient):
    """GET /api/settings masks PAT & client secret, and PUT preserves secrets if masked value is re-sent."""
    resp = client.put(
        "/api/settings",
        json={
            "kb_backend": "github",
            "kb_github_token": "ghp_supersecret1234",
            "kb_github_repo": "shlok/autumn-kb",
            "kb_sharepoint_client_secret": "sp_secret_9876",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["kb_github_token"] == "***1234"
    assert data["kb_sharepoint_client_secret"] == "***9876"

    # Re-saving with masked value preserves the underlying secret
    resp2 = client.put(
        "/api/settings",
        json={
            "kb_backend": "local",
            "kb_github_token": "***1234",
        },
    )
    assert resp2.status_code == 200
    assert resp2.json()["kb_github_token"] == "***1234"


def test_local_kb_sync_graph_and_api_endpoints(client: TestClient, tmp_path):
    """LocalKBAdapter syncs transcript, blog, carousel, video & concepts into an Obsidian graph."""
    kb_dir = tmp_path / "local_vault"
    client.put("/api/settings", json={"kb_backend": "local", "kb_local_path": str(kb_dir)})

    job = create_job(
        source_kind="text",
        source_value="Building deterministic data pipelines with SQLite and FastAPI.",
        options={
            "executive_summary": {
                "thesis": "Deterministic Data Pipelines",
                "pillars": [{"title": "SQLite WAL"}, {"title": "FastAPI Gateway"}],
            },
            "focus_hashtags": ["architecture", "sqlite"],
        },
    )
    job_id = job["id"]
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / "blog.md").write_text("# Deterministic Pipelines\n\nDeep dive content.", encoding="utf-8")
    (job_dir / "carousel.json").write_text(json.dumps({"slides": [{"n": 1, "headline": "Hook", "bullets": ["Fast"]}]}), encoding="utf-8")
    create_content(job_id, "blog", "classic", "Deterministic Pipelines", [str(job_dir / "blog.md")])

    vid_file = tmp_path / "demo.mp4"
    vid_file.write_bytes(b"fake-mp4-video-data")
    save_video_recording(job_id=job_id, filename="demo.mp4", video_path=str(vid_file), duration=5.0)

    # 1. Test connection endpoint
    tc = client.post("/api/kb/test-connection", json={"kb_backend": "local", "kb_local_path": str(kb_dir)})
    assert tc.status_code == 200
    assert tc.json()["ok"] is True

    # 2. Sync job to KB
    sync_resp = client.post(f"/api/kb/sync/{job_id}")
    assert sync_resp.status_code == 200
    sync_data = sync_resp.json()
    assert sync_data["ok"] is True
    assert sync_data["backend"] == "local"

    # Verify files written locally
    adapter = LocalKBAdapter(str(kb_dir))
    files = adapter.list_files()
    assert any(f.endswith("Index.md") for f in files)
    assert any(f.endswith("Transcript.md") for f in files)
    assert any(f.endswith("Blog.md") for f in files)
    assert any(f.endswith("Carousel.md") for f in files)
    assert any(f.endswith("Video.md") for f in files)
    assert any(f.endswith("demo.mp4") for f in files)
    assert any(f.startswith("concepts/") for f in files)

    # 3. Graph & Note endpoints
    graph_resp = client.get("/api/kb/graph")
    assert graph_resp.status_code == 200
    graph = graph_resp.json()
    assert graph["note_count"] >= 6
    assert len(graph["nodes"]) >= 6
    assert len(graph["edges"]) >= 5

    index_rel = next(f for f in files if f.endswith("Index.md"))
    note_resp = client.get("/api/kb/note", params={"path": index_rel})
    assert note_resp.status_code == 200
    assert "Deterministic Data Pipelines" in note_resp.json()["content"]


def test_github_and_sharepoint_adapters_and_failure_retry(tmp_path):
    """Verify GitHub >25MB manifest guard, SharePoint adapter calls, and failed-sync retry recovery."""
    # 1. GitHub adapter mocked httpx + 25MB guard
    gh = GitHubKBAdapter(token="ghp_test", repo="owner/kb", branch="main", base_folder="AutumnKB")
    large_res = gh.write_binary("jobs/test/big.mp4", b"x" * (25 * 1024 * 1024 + 10))
    assert large_res["skipped_large_file"] is True

    with patch("services.kb.adapters.httpx.Client") as mock_http:
        inst = mock_http.return_value.__enter__.return_value
        inst.get.return_value = MagicMock(status_code=200, json=lambda: {"permissions": {"push": True}, "content": base64.b64encode(b"# Note").decode()})
        inst.put.return_value = MagicMock(status_code=201)
        assert gh.test_connection()["ok"] is True
        assert gh.write_text("concepts/Test.md", "# Test")["ok"] is True
        assert gh.read_text("concepts/Test.md") == "# Note"

    # 2. SharePoint adapter mocked Graph API
    sp = SharePointKBAdapter("t1", "c1", "sec", "https://contoso.sharepoint.com/sites/KB", "AutumnKB")
    with patch("services.kb.adapters.httpx.Client") as mock_http:
        inst = mock_http.return_value.__enter__.return_value
        inst.post.return_value = MagicMock(status_code=200, json=lambda: {"access_token": "tok123"})
        inst.get.return_value = MagicMock(status_code=200, json=lambda: {"id": "site-123"}, text="# SP Note")
        inst.put.return_value = MagicMock(status_code=201)
        assert sp.test_connection()["ok"] is True
        assert sp.write_text("Index.md", "# SP Note")["ok"] is True
        assert sp.read_text("Index.md") == "# SP Note"

    # 3. Sync failure fallback + retry recovery
    job = create_job(source_kind="text", source_value="Retry queue verification", options={})
    failing_adapter = MagicMock()
    failing_adapter.backend_name = "github"
    failing_adapter.write_text.side_effect = RuntimeError("Network timeout")
    res_fail = sync_job_to_kb(job["id"], adapter=failing_adapter)
    assert res_fail["ok"] is False
    assert res_fail["cached_fallback"] is True
    assert get_job(job["id"])["options"]["kb_sync_status"]["state"] == "failed"

    # Recover using LocalKBAdapter
    retry_res = retry_pending_kb_syncs(adapter=LocalKBAdapter(str(tmp_path / "recovered_kb")))
    assert retry_res["succeeded"] >= 1
    assert get_job(job["id"])["options"]["kb_sync_status"]["state"] == "synced"


def test_kb_ui_assets_present():
    index_html = Path("services/gateway/static/index.html").read_text(encoding="utf-8")
    app_js = Path("services/gateway/static/app.js").read_text(encoding="utf-8")
    kb_js = Path("services/gateway/static/kb_graph.js").read_text(encoding="utf-8")

    assert 'id="nav-kb"' in index_html
    assert 'id="kb-section"' in index_html
    assert 'id="kb-graph-canvas"' in index_html
    assert 'id="btn-test-kb-connection"' in index_html
    assert "openKnowledgeBase" in app_js
    assert "openKnowledgeBase" in kb_js
