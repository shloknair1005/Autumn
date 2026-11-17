"""Unit tests for URL template extractor, custom template CRUD, and custom pipeline/theme execution."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from shared.config import DATA_DIR
from shared.db import apply_migrations, connect
from shared.queries_content import (
    create_custom_template,
    delete_custom_template,
    get_template,
    list_templates,
    update_custom_template,
)
from shared.queries_jobs import create_job
from shared.template_extractor import (
    BlockedSourceError,
    UnsafeURLError,
    extract_template_from_post,
    fetch_post_content,
    parse_html_post,
    validate_public_url,
)
from services.svc_blog.pipeline import run_blog_pipeline
from services.svc_carousel.pipeline import run_carousel_pipeline


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM templates WHERE is_custom = 1;")
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM jobs;")
    conn.commit()
    conn.close()
    yield


def test_validate_public_url_blocks_ssrf_and_invalid_schemes():
    with pytest.raises(UnsafeURLError):
        validate_public_url("file:///etc/passwd")
    with pytest.raises(UnsafeURLError):
        validate_public_url("http://localhost:8000/admin")
    with pytest.raises(UnsafeURLError):
        validate_public_url("http://127.0.0.1:8101/health")
    with pytest.raises(UnsafeURLError):
        validate_public_url("http://192.168.1.50/secret")
    with pytest.raises(UnsafeURLError):
        validate_public_url("http://169.254.169.254/latest/meta-data/")

    assert validate_public_url("https://example.com/blog/ai-art") == "https://example.com/blog/ai-art"


def test_parse_html_post_extracts_structure_and_css_clues():
    sample_html = """<!DOCTYPE html>
    <html>
      <head>
        <title>Why Small Systems Scale</title>
        <meta name="theme-color" content="#112233">
        <style>
          body { font-family: 'Georgia', serif; background: #FFFDF7; color: #1A1A1A; }
          .accent { color: #FF5500; }
        </style>
      </head>
      <body>
        <h1>Why Small Systems Scale</h1>
        <p>Most teams over-engineer distributed pipelines before hitting real load thresholds.</p>
        <h2>1. Keep State Simple</h2>
        <p>Single-node storage often beats complex microservices by an order of magnitude.</p>
        <pre><code>sqlite3.connect("app.db")</code></pre>
        <blockquote>Simplicity is prerequisite for reliability.</blockquote>
      </body>
    </html>"""

    parsed = parse_html_post(sample_html)
    assert parsed["title"] == "Why Small Systems Scale"
    assert parsed["code_block_count"] == 1
    assert parsed["blockquote_count"] == 1
    assert "#112233" in parsed["css_colors"]
    assert "#FF5500" in parsed["css_colors"]
    assert "Georgia" in parsed["css_fonts"]
    assert len(parsed["headings"]) == 2


@patch("shared.template_extractor.socket.getaddrinfo")
@patch("shared.template_extractor.httpx.Client.get")
def test_fetch_post_content_raises_blocked_error_on_403_or_empty_shell(mock_get, mock_dns):
    mock_dns.return_value = [(2, 1, 6, "", ("93.184.216.34", 0))]

    resp_403 = MagicMock()
    resp_403.status_code = 403
    mock_get.return_value = resp_403
    with pytest.raises(BlockedSourceError, match="blocked automated access"):
        fetch_post_content("https://example.com/locked-post")

    resp_js_shell = MagicMock()
    resp_js_shell.status_code = 200
    resp_js_shell.text = "<html><body><div id='root'></div></body></html>"
    mock_get.return_value = resp_js_shell
    with pytest.raises(BlockedSourceError, match="Not enough readable post text"):
        fetch_post_content("https://example.com/spa-only")


@patch("shared.template_extractor.generate")
def test_extract_template_from_post_raw_text_and_save_crud(mock_generate):
    mock_generate.return_value = json.dumps({
        "suggested_name": "Contrarian Engineering Memo",
        "base_template_id": "classic",
        "body": "Open with a bold myth-busting hook, contrast old vs new thinking, include one minimal code sample, and close with a pragmatic rule.",
        "structure_spec": {
            "tone": "Direct and pragmatic",
            "hook_style": "Contrarian claim",
            "section_count": 3,
            "uses_tldr": True,
            "uses_code": True,
            "uses_tables": False,
            "uses_callouts": True,
            "cta_style": "Pragmatic rule",
        },
        "theme_config": {
            "bg_color": "#FFFDF7",
            "card_color": "#FFFFFF",
            "accent_color": "#D97706",
            "text_color": "#111827",
            "heading_font": "Georgia",
            "body_font": "Inter",
        },
    })

    preview = extract_template_from_post(
        target_format="blog",
        raw_text="Title: Stop Over-Engineering\n\nLong detailed essay arguing for simplicity in software systems with examples and code.",
    )
    assert preview["suggested_name"] == "Contrarian Engineering Memo"
    assert preview["base_template_id"] == "classic"
    assert preview["theme_config"]["accent_color"] == "#D97706"

    created = create_custom_template(
        format_type="blog",
        name=preview["suggested_name"],
        body=preview["body"],
        base_template_id=preview["base_template_id"],
        source_url="https://example.com/memo",
        structure_spec=preview["structure_spec"],
        theme_config=preview["theme_config"],
    )
    assert created["id"].startswith("custom_")
    assert created["is_custom"] is True
    assert created["theme_config"]["accent_color"] == "#D97706"

    # Built-in template cannot be deleted via delete_custom_template
    assert delete_custom_template("blog", "classic") is False
    assert get_template("classic", "blog") is not None

    # Update & delete custom template
    updated = update_custom_template("blog", created["id"], {"name": "Updated Memo"})
    assert updated["name"] == "Updated Memo"
    assert delete_custom_template("blog", created["id"]) is True
    assert get_template(created["id"], "blog") is None


@patch("services.svc_blog.pipeline.generate")
def test_blog_pipeline_runs_custom_template_with_theme_override(mock_generate):
    custom = create_custom_template(
        format_type="blog",
        name="Amber Essay",
        body="Write a tight 3-section narrative with an amber editorial vibe.",
        base_template_id="classic",
        structure_spec={"tone": "Crisp narrative", "section_count": 3},
        theme_config={"bg_color": "#FFFBEB", "card_color": "#FFFFFF", "accent_color": "#D97706", "text_color": "#1F2937"},
    )

    mock_generate.return_value = json.dumps({
        "title": "Custom Styled Post",
        "subtitle": "Testing custom theme injection",
        "reading_time": "4 min read",
        "tldr": "Short executive takeaway.",
        "sections": [
            {"kicker": "PART 1", "heading": "Core Insight", "content": "Detailed analysis paragraph."}
        ],
        "tags": ["Design"],
    })

    job = create_job("topic", "Custom Template Test", options={"formats": ["blog"], "include_infographics": False})
    res = run_blog_pipeline(
        job_id=job["id"],
        transcript="Context about writing styles.",
        template_id=custom["id"],
        opts={"include_infographics": False},
    )
    assert res["title"] == "Custom Styled Post"
    html_out = (DATA_DIR / "jobs" / job["id"] / "blog.html").read_text(encoding="utf-8")
    assert "--brand-blue: #D97706" in html_out
    assert "--bg-stone: #FFFBEB" in html_out
    # Verify custom template prompt body was sent to LLM
    assert "amber editorial vibe" in mock_generate.call_args[0][1]


@patch("services.svc_carousel.pipeline.generate")
def test_carousel_pipeline_runs_custom_template_with_theme_override(mock_generate):
    custom = create_custom_template(
        format_type="carousel",
        name="Emerald Deck",
        body="Punchy 5-slide carousel with clear contrast.",
        base_template_id="classic",
        theme_config={"card_color": "#ECFDF5", "accent_color": "#059669", "text_color": "#064E3B"},
    )

    mock_generate.return_value = json.dumps({
        "title": "Emerald Carousel",
        "slides": [
            {"n": 1, "title": "Hook", "bullets": []},
            {"n": 2, "title": "Problem", "bullets": ["Point A"]},
            {"n": 3, "title": "Method", "bullets": ["Point B"]},
            {"n": 4, "title": "Proof", "bullets": ["Point C"]},
            {"n": 5, "title": "CTA", "bullets": ["Follow"]},
        ],
    })

    job = create_job("topic", "Carousel Theme Test", options={"formats": ["carousel"]})
    res = run_carousel_pipeline(
        job_id=job["id"],
        transcript="Context about slides.",
        template_id=custom["id"],
        opts={"target_channels": ["instagram"]},
    )
    assert res["slide_count"] == 5
    html_out = (DATA_DIR / "jobs" / job["id"] / "carousel_instagram" / "carousel.html").read_text(encoding="utf-8")
    assert "#ECFDF5" in html_out
    assert "#059669" in html_out
