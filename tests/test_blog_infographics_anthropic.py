"""Unit and integration tests for Anthropic diagram prompt synthesis and integration in svc_blog (Phase 23)."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from shared import registry
from shared.config import DATA_DIR
from shared.db import apply_migrations, connect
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


def test_classic_template_prompt_contains_anthropic_archetypes():
    """Verify classic template prompt includes all 4 Anthropic diagram schemas."""
    strategy = registry.create("blog_template", "classic")
    sys_prompt, user_prompt = strategy.build_prompt("Transcript about AI OS", {})
    assert "anti_pattern_vs_solution" in sys_prompt
    assert "pipeline" in sys_prompt
    assert "decision_matrix" in sys_prompt
    assert "metrics_callout" in sys_prompt
    assert "Multi-Agent Org Chart Trap" in sys_prompt
    assert "Single Main Loop + Progressive Disclosure" in sys_prompt


def test_how_to_template_prompt_contains_pipeline_and_decision_matrix():
    """Verify how-to template prompt includes pipeline and decision matrix archetypes."""
    strategy = registry.create("blog_template", "how_to")
    sys_prompt, user_prompt = strategy.build_prompt("Transcript about agent loops", {})
    assert "pipeline" in sys_prompt
    assert "decision_matrix" in sys_prompt
    assert "7 Layers of Continuous Validation" in sys_prompt
    assert "Pre-PR Verification" in sys_prompt


def test_listicle_template_prompt_contains_metrics_and_anti_pattern():
    """Verify listicle template prompt includes metrics callout and anti-pattern archetypes."""
    strategy = registry.create("blog_template", "listicle")
    sys_prompt, user_prompt = strategy.build_prompt("Transcript about enterprise pillars", {})
    assert "metrics_callout" in sys_prompt
    assert "anti_pattern_vs_solution" in sys_prompt
    assert "Architectural Impact Metrics" in sys_prompt
    assert "Fragmented Point Wrappers" in sys_prompt


@patch("services.svc_blog.pipeline.generate")
def test_pipeline_fallback_synthesizes_anthropic_archetypes(mock_generate):
    """When LLM omits infographics, pipeline synthesizes archetype matching the template."""
    # 1. Test how_to fallback -> pipeline
    mock_generate.return_value = json.dumps({
        "title": "How to Build an Agent Loop",
        "sections": [
            {"heading": "Context Initialization", "content": "Init."},
            {"heading": "Tool Dispatch", "content": "Tools."},
            {"heading": "Error Recovery", "content": "Recovery."},
        ]
    })

    captured_payloads = []

    def mock_post(url, **kwargs):
        payload = kwargs.get("json", {})
        captured_payloads.append(payload)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        # Create a dummy image
        p = DATA_DIR / "dummy_pipeline.png"
        p.write_bytes(b"\x89PNG\r\n\x1a\nfakeimage")
        mock_resp.json.return_value = {"infographic_path": str(p.resolve())}
        return mock_resp

    with patch("httpx.Client.post", side_effect=mock_post):
        res = run_blog_pipeline("job_fallback_howto", "test transcript", template_id="how_to")

    assert len(captured_payloads) == 1
    assert captured_payloads[0]["type"] == "pipeline"
    assert len(captured_payloads[0]["layers"]) == 3
    assert captured_payloads[0]["layers"][0]["status"] == "VERIFIED"

    # 2. Test listicle fallback -> metrics_callout
    captured_payloads.clear()
    with patch("httpx.Client.post", side_effect=mock_post):
        res2 = run_blog_pipeline("job_fallback_listicle", "test transcript", template_id="listicle")

    assert len(captured_payloads) == 1
    assert captured_payloads[0]["type"] == "metrics_callout"
    assert len(captured_payloads[0]["metrics"]) == 3
    assert captured_payloads[0]["metrics"][0]["value"] == ">2x"

    # 3. Test classic fallback -> anti_pattern_vs_solution
    captured_payloads.clear()
    with patch("httpx.Client.post", side_effect=mock_post):
        res3 = run_blog_pipeline("job_fallback_classic", "test transcript", template_id="classic")

    assert len(captured_payloads) == 1
    assert captured_payloads[0]["type"] == "anti_pattern_vs_solution"
    assert "anti_pattern" in captured_payloads[0]
    assert "solution" in captured_payloads[0]


@patch("services.svc_blog.pipeline.generate")
def test_pipeline_forwards_llm_anthropic_diagram_and_embeds(mock_generate):
    """Verify that LLM generated Anthropic diagram specs are forwarded to svc_images and embedded in markdown/HTML."""
    mock_generate.return_value = json.dumps({
        "title": "When to Fold Subagents into Your Main Agent Loop",
        "subtitle": "Eliminating multi-agent org-chart chaos with unified progressive disclosure",
        "reading_time": "6 min read",
        "tldr": "Multi-agent systems suffer from context drift. Folding subagents into a unified loop with on-demand skills slashes latency and error rates.",
        "sections": [
            {
                "kicker": "SECTION 01 // ARCHITECTURE",
                "heading": "The Multi-Agent Trap",
                "content": "Why passing context between disparate autonomous agents degrades quality.",
            }
        ],
        "infographics": [
            {
                "type": "anti_pattern_vs_solution",
                "title": "Multi-Agent Org Chart vs. Single Unified Loop",
                "caption": "Context window preservation through on-demand skills",
                "section_target": 0,
                "anti_pattern": {
                    "title": "Multi-Agent Anti-Pattern",
                    "points": ["Telephone game degradation", "Fragmented trajectories", "High token waste"]
                },
                "solution": {
                    "title": "Unified Agent Loop",
                    "points": ["Single shared trajectory", "Progressive skill loading", "Predictable rollback"]
                }
            }
        ]
    })

    captured_payloads = []

    # Write a real 1-pixel PNG to test base64 encoding
    png_path = DATA_DIR / "dummy_anthropic_anti.png"
    # Smallest valid 1x1 PNG bytes
    png_path.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4"
        b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    def mock_post(url, **kwargs):
        payload = kwargs.get("json", {})
        captured_payloads.append(payload)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"infographic_path": str(png_path.resolve())}
        return mock_resp

    with patch("httpx.Client.post", side_effect=mock_post):
        result = run_blog_pipeline("job_anthropic_e2e", "subagent architecture discussion", template_id="classic")

    assert len(captured_payloads) == 1
    req = captured_payloads[0]
    assert req["type"] == "anti_pattern_vs_solution"
    assert req["anti_pattern"]["title"] == "Multi-Agent Anti-Pattern"
    assert req["solution"]["title"] == "Unified Agent Loop"

    # Verify embedded files
    files = result["files"]
    md_file = next(f for f in files if f.endswith(".md"))
    html_file = next(f for f in files if f.endswith(".html"))

    md_text = Path(md_file).read_text(encoding="utf-8")
    assert "data:image/png;base64," in md_text
    assert "Figure 1:" in md_text
    assert "Context window preservation through on-demand skills" in md_text

    html_text = Path(html_file).read_text(encoding="utf-8")
    assert "data:image/png;base64," in html_text
    assert '<figure class="blog-infographic">' in html_text
    assert "Figure 1:" in html_text
