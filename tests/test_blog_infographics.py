"""Tests for blog pipeline infographic integration, templates, and service isolation."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from shared.config import DATA_DIR
from shared.db import apply_migrations, connect
from shared.queries_jobs import create_job
from services.svc_blog.pipeline import run_blog_pipeline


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


@patch("services.svc_blog.pipeline.generate")
@patch("services.svc_blog.pipeline.httpx.Client.post")
def test_blog_pipeline_embeds_infographics_and_files(mock_post, mock_generate):
    job = create_job(source_kind="text", source_value="Infographic blog test", options={})
    job_dir = DATA_DIR / "jobs" / job["id"]
    job_dir.mkdir(parents=True, exist_ok=True)
    fake_png = job_dir / "infographic_01.png"
    fake_png.write_bytes(b"dummy png bytes")

    mock_generate.return_value = json.dumps({
        "title": "Future of Content",
        "sections": [
            {"heading": "Section 1", "content": "Visuals drive engagement."},
            {"heading": "Section 2", "content": "Automation scales delivery."},
        ],
        "infographics": [
            {
                "type": "comparison",
                "title": "Manual vs Automated",
                "caption": "Efficiency comparison across pipelines",
                "section_target": 0,
                "items": [
                    {"label": "Manual", "value": "Slow"},
                    {"label": "Autumn", "value": "Instant"},
                ],
            }
        ],
        "tags": ["content", "ai"],
    })

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "infographic_path": str(fake_png.resolve()),
        "type": "comparison",
        "index": 1,
    }
    mock_post.return_value = mock_resp

    result = run_blog_pipeline(job["id"], transcript="Some transcript", template_id="classic")

    assert result["title"] == "Future of Content"
    assert len(result["files"]) == 3  # blog.md, blog.html, infographic_01.png
    assert any("infographic_01.png" in f for f in result["files"])

    md_content = (job_dir / "blog.md").read_text(encoding="utf-8")
    assert "![Infographic: Manual vs Automated](data:image/png;base64," in md_content

    html_content = (job_dir / "blog.html").read_text(encoding="utf-8")
    assert '<figure class="blog-infographic"' in html_content
    assert 'src="data:image/png;base64,' in html_content


@patch("services.svc_blog.pipeline.generate")
@patch("services.svc_blog.pipeline.httpx.Client.post")
def test_blog_pipeline_fallback_synthesis_when_llm_omits_infographics(mock_post, mock_generate):
    job = create_job(source_kind="text", source_value="Fallback synthesis test", options={})
    job_dir = DATA_DIR / "jobs" / job["id"]
    job_dir.mkdir(parents=True, exist_ok=True)
    fake_png = job_dir / "infographic_01.png"
    fake_png.write_bytes(b"dummy png bytes")

    # Draft with NO infographics key
    mock_generate.return_value = json.dumps({
        "title": "Autonomous Systems",
        "sections": [
            {"heading": "The Rise of Agents", "content": "Agents execute end-to-end tasks."},
        ],
        "tags": ["agents"],
    })

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "infographic_path": str(fake_png.resolve()),
        "type": "takeaway",
        "index": 1,
    }
    mock_post.return_value = mock_resp

    result = run_blog_pipeline(job["id"], transcript="Some transcript", template_id="classic")

    assert mock_post.called
    assert len(result["files"]) == 3
    assert any("infographic_01.png" in f for f in result["files"])


@patch("services.svc_blog.pipeline.generate")
@patch("services.svc_blog.pipeline.httpx.Client.post")
def test_blog_pipeline_service_isolation_on_images_failure(mock_post, mock_generate):
    mock_post.side_effect = RuntimeError("svc_images connection refused")

    job = create_job(source_kind="text", source_value="Service isolation test", options={})
    job_dir = DATA_DIR / "jobs" / job["id"]
    job_dir.mkdir(parents=True, exist_ok=True)

    mock_generate.return_value = json.dumps({
        "title": "Resilient Systems",
        "sections": [
            {"heading": "High Availability", "content": "Isolate failures gracefully."},
        ],
        "tags": ["architecture"],
    })

    # Should NOT raise, must complete gracefully
    result = run_blog_pipeline(job["id"], transcript="Some transcript", template_id="classic")

    assert result["title"] == "Resilient Systems"
    # Fallback to pure text files when image service is offline
    assert len(result["files"]) == 2
    assert (job_dir / "blog.md").exists()
    assert (job_dir / "blog.html").exists()


@patch("services.svc_blog.pipeline.generate")
@patch("services.svc_blog.pipeline.httpx.Client.post")
def test_blog_pipeline_skips_infographics_when_option_disabled(mock_post, mock_generate):
    job = create_job(source_kind="text", source_value="Option disabled test", options={})
    mock_generate.return_value = json.dumps({
        "title": "Text Only Blog",
        "sections": [{"heading": "Plain Text", "content": "No visuals requested."}],
    })

    result = run_blog_pipeline(
        job["id"],
        transcript="Some transcript",
        template_id="classic",
        opts={"include_infographics": False},
    )

    assert not mock_post.called
    assert len(result["files"]) == 2
