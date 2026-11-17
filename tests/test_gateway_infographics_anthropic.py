"""End-to-End integration tests for Anthropic Infographics in Gateway Web UI (Phase 24)."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from shared.config import DATA_DIR
from shared.db import apply_migrations, connect
from shared.queries_content import list_content
from services.gateway.main import app as gateway_app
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


def test_gateway_static_assets_contain_anthropic_diagram_ui():
    """Verify Gateway static assets contain Anthropic diagram badges, styling, and logic."""
    client = TestClient(gateway_app)

    css_res = client.get("/app.css")
    assert css_res.status_code == 200
    css_text = css_res.text
    assert ".anthropic-figure-card" in css_text
    assert ".anthropic-diagram-badge" in css_text
    assert ".badge-pipeline" in css_text
    assert ".badge-contrast" in css_text
    assert ".badge-decision" in css_text
    assert ".badge-metrics" in css_text
    assert ".figure-thumb-caption" in css_text

    js_res = client.get("/app.js")
    assert js_res.status_code == 200
    js_text = js_res.text
    assert "anthropic-figure-card" in js_text
    assert "anthropic-diagram-badge" in js_text
    assert "PIPELINE" in js_text
    assert "CONTRAST" in js_text
    assert "DECISION MATRIX" in js_text
    assert "METRICS" in js_text
    assert "getArchetypeBadge" in js_text


@patch("services.svc_blog.pipeline.generate")
def test_gateway_anthropic_infographics_orchestrator_e2e(mock_generate):
    """End-to-end verification of Anthropic diagram generation, orchestrator flow, and file serving."""
    client = TestClient(gateway_app)

    from services.ingestion.main import app as ingestion_app
    from services.svc_blog.main import app as blog_app
    from services.svc_images.main import app as images_app

    ingestion_client = TestClient(ingestion_app)
    blog_client = TestClient(blog_app)
    images_client = TestClient(images_app)

    # Mock LLM to return blog with Anthropic pipeline diagram spec
    mock_generate.return_value = json.dumps({
        "title": "Solving Code Review at Scale",
        "subtitle": "How multi-layer progressive validation funnels eliminate production regressions",
        "reading_time": "7 min read",
        "tldr": "Static rules catch syntax errors. Dynamic agent loops catch logical edge cases.",
        "sections": [
            {
                "kicker": "PHASE 01 // ARCHITECTURE",
                "heading": "The 7 Layers of Code Review",
                "content": "Progressive validation gates ensure minimal latency while guaranteeing zero-defect deployments.",
                "callout": {
                    "type": "insight",
                    "quote": "Every pull request is a validation funnel, not a rubber stamp."
                }
            }
        ],
        "infographics": [
            {
                "type": "pipeline",
                "title": "7 Layers of Continuous Validation",
                "caption": "Information flow and progressive verification gates",
                "section_target": 0,
                "layers": [
                    {"name": "Pre-PR Verification", "desc": "Linters and diff-checks", "status": "VERIFIED"},
                    {"name": "Multi-Agent AI Review", "desc": "Contextual analysis panel", "status": "GATE"},
                    {"name": "Dynamic Approvals", "desc": "Low risk auto-merge, high risk human", "status": "AUTO-MERGE"}
                ]
            }
        ],
        "tags": ["Engineering", "DevOps", "AI Review"]
    })

    import httpx
    orig_post = httpx.Client.post

    def mock_httpx_post(self, url, **kwargs):
        if not str(url).startswith("http"):
            return orig_post(self, url, **kwargs)
        if "/ingest" in str(url):
            return ingestion_client.post("/ingest", **kwargs)
        if "/render" in str(url) and ":8103" in str(url):
            return blog_client.post("/render", **kwargs)
        if "/infographic" in str(url):
            return images_client.post("/infographic", **kwargs)
        resp = MagicMock()
        resp.status_code = 200
        return resp

    # 1. Create Job via Gateway API (mocking background task orchestrator trigger)
    with patch("services.gateway.routes_jobs._trigger_orchestrator"):
        create_resp = client.post(
            "/api/jobs",
            json={
                "source_kind": "text",
                "source_value": "Deep breakdown of continuous code review validation funnels.",
                "options": {
                    "formats": ["blog"],
                    "blog_template": "classic",
                    "include_infographics": True,
                }
            }
        )
    assert create_resp.status_code == 201
    job_id = create_resp.json()["id"]

    # 2. Run orchestrator with real svc_blog and svc_images pipelines (under test clients)
    with patch.object(httpx.Client, "post", mock_httpx_post):
        result = run_job(job_id)
        assert result["status"] == "complete"

    # 3. Verify content item in database
    items = list_content(job_id)
    assert len(items) == 1
    blog_item = items[0]
    assert blog_item["format"] == "blog"
    assert "Solving Code Review" in blog_item["title"]

    files = blog_item["files"]
    md_file = next(f for f in files if f.endswith(".md"))
    html_file = next(f for f in files if f.endswith(".html"))
    png_files = [f for f in files if f.endswith(".png")]

    assert len(png_files) >= 1
    png_file = png_files[0]
    assert Path(png_file).exists()

    # 4. Verify Gateway file serving endpoint serves the infographic PNG
    view_resp = client.get(f"/api/files/view?path={png_file}")
    assert view_resp.status_code == 200
    assert view_resp.headers["content-type"] == "image/png"
    assert len(view_resp.content) > 1000

    # 5. Verify inline base64 embedding in blog.html and blog.md
    md_text = Path(md_file).read_text(encoding="utf-8")
    assert "data:image/png;base64," in md_text
    assert "*Figure 1: Information flow and progressive verification gates*" in md_text

    html_text = Path(html_file).read_text(encoding="utf-8")
    assert "data:image/png;base64," in html_text
    assert '<figure class="blog-infographic">' in html_text
    assert "Figure 1:" in html_text
