"""Integration and End-to-End tests for Modern Data 101 Blog Publication in Gateway (Phase 21)."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from shared.config import DATA_DIR
from shared.db import apply_migrations, connect
from shared.queries_jobs import create_job, get_job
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


def test_static_assets_contain_modern_blog_ui():
    """Verify that Gateway static assets include Modern Data 101 blog publication styles and logic."""
    client = TestClient(gateway_app)

    css_res = client.get("/app.css")
    assert css_res.status_code == 200
    css_text = css_res.text
    assert ".blog-publication-card" in css_text
    assert ".reading-time-pill" in css_text
    assert ".blog-tldr-card" in css_text
    assert ".blog-preview-frame" in css_text
    assert ".blog-kicker-pill" in css_text

    js_res = client.get("/app.js")
    assert js_res.status_code == 200
    js_text = js_res.text
    assert "blog-publication-card" in js_text
    assert "Live Article Preview" in js_text
    assert "MODERN DATA 101" in js_text
    assert "reading-time-pill" in js_text
    assert "Open Full Article" in js_text


@patch("services.svc_blog.pipeline.generate")
def test_gateway_blog_job_orchestrator_e2e(mock_generate):
    """End-to-end verification of blog generation, orchestrator flow, and file serving."""
    client = TestClient(gateway_app)

    from services.ingestion.main import app as ingestion_app
    from services.svc_blog.main import app as blog_app

    ingestion_client = TestClient(ingestion_app)
    blog_client = TestClient(blog_app)

    # Mock LLM to return Modern Data 101 editorial content
    mock_generate.return_value = json.dumps({
        "title": "The Semantic Medallion: Building a Knowledge Graph-Powered Data Catalog",
        "subtitle": "How you can transform raw data sources into a unified knowledge graph in four lines of Python",
        "reading_time": "8 min read",
        "tldr": "Traditional data catalogs decay into passive graveyards. Active semantic layers automate discovery.",
        "sections": [
            {
                "kicker": "PART 01 // FOUNDATIONS",
                "heading": "Why Traditional Data Catalogs Decay",
                "content": "Metadata silos prevent contextual discovery across disparate enterprise pipelines.",
                "callout": {
                    "type": "insight",
                    "quote": "A catalog without an active semantic graph is obsolete upon deployment."
                },
                "code_snippet": {
                    "language": "python",
                    "filename": "graph_catalog.py",
                    "code": "from graph_engine import SemanticCatalog\ncat = SemanticCatalog.load_gold_layer()"
                },
                "comparison_table": {
                    "headers": ["Dimension", "Traditional Catalog", "Semantic Medallion"],
                    "rows": [["Discovery", "Manual tags", "Autonomous ontology graph"]]
                }
            }
        ],
        "tags": ["Architecture", "Data Platform"]
    })

    # Mock infographic call
    import httpx
    fake_png = DATA_DIR / "dummy_fig.png"
    fake_png.write_bytes(b"dummy image data")

    orig_post = httpx.Client.post

    def mock_httpx_post(self, url, **kwargs):
        if not str(url).startswith("http"):
            return orig_post(self, url, **kwargs)
        if "/ingest" in str(url):
            return ingestion_client.post("/ingest", **kwargs)
        if "/render" in str(url) and ":8103" in str(url):
            return blog_client.post("/render", **kwargs)
        if "/infographic" in str(url):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {
                "infographic_path": str(fake_png.resolve()),
                "type": "takeaway",
                "index": 1,
            }
            return mock_resp
        resp = MagicMock()
        resp.status_code = 200
        return resp

    # 1. Create Job via Gateway API (mock background orchestrator trigger)
    with patch("services.gateway.routes_jobs._trigger_orchestrator"):
        create_resp = client.post(
            "/api/jobs",
            json={
                "source_kind": "text",
                "source_value": "Deep architecture explanation of semantic medallion data architecture.",
                "formats": ["blog"],
                "options": {"blog_template": "classic"}
            }
        )
    assert create_resp.status_code == 201
    job_id = create_resp.json()["id"]

    # 2. Run orchestrator with mocked transport
    with patch.object(httpx.Client, "post", mock_httpx_post):
        result = run_job(job_id)
        assert result["status"] == "complete"

    # 3. Verify content item in database
    items = list_content(job_id)
    assert len(items) == 1
    blog_item = items[0]
    assert blog_item["format"] == "blog"
    assert blog_item["template"] == "classic"
    assert "The Semantic Medallion" in blog_item["title"]

    # 4. Verify generated files on disk
    files = blog_item["files"]
    md_file = next(f for f in files if f.endswith(".md"))
    html_file = next(f for f in files if f.endswith(".html"))

    md_content = Path(md_file).read_text(encoding="utf-8")
    assert "# The Semantic Medallion" in md_content
    assert "> [!NOTE]" in md_content
    assert "8 min read" in md_content
    assert "PART 01 // FOUNDATIONS" in md_content

    html_content = Path(html_file).read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in html_content
    assert "#FAF8F5" in html_content  # Warm stone background
    assert "740px" in html_content    # 740px white reading card
    assert "Plus+Jakarta+Sans" in html_content
    assert "Newsreader" in html_content
    assert "JetBrains+Mono" in html_content
    assert "Executive Architectural Summary" in html_content

    # 5. Verify Gateway file serving endpoint
    view_resp = client.get(f"/api/files/view?path={html_file}")
    assert view_resp.status_code == 200
    assert "text/html" in view_resp.headers["content-type"]
    assert "#FAF8F5" in view_resp.text
