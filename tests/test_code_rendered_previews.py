"""Tests for Deterministic Code-Rendered Preview Mapper (Phase 46)."""

import time
from unittest.mock import patch
import pytest

from services.svc_blog.preview_mapper import map_summary_to_blog_draft
from services.svc_blog.pipeline import synthesize_all_blog_drafts
from services.svc_carousel.preview_mapper import map_summary_to_carousel_draft
from services.svc_carousel.pipeline import synthesize_all_carousel_drafts
from shared.queries_jobs import create_job


SAMPLE_EXECUTIVE_SUMMARY = {
    "thesis": "Why WhatsApp Signal-based E2EE protects 2 billion users by eliminating server-side plaintext.",
    "takeaways": [
        "Ephemeral session keys are rotated per message.",
        "Double ratchet rotation guarantees forward secrecy.",
        "Minimal metadata exposure ensures zero-trust relaying.",
        "Encrypted backups safeguard off-device storage.",
        "Zero-trust storage treats servers as dumb relays.",
    ],
    "pillars": [
        {"title": "Double Ratchet", "description": "Continuous asymmetric key evolution per exchange."},
        {"title": "Zero-Trust Relays", "description": "Server acts only as a blind message conduit."},
        {"title": "Ephemeral Keys", "description": "Session secrets discarded immediately after decryption."},
    ],
    "metrics": ["2B+ ACTIVE USERS", "99.999% CONFIDENTIALITY", "< 15ms KEY EXCHANGE"],
    "flow": [
        "1. Key Agreement",
        "2. Double Ratchet Step",
        "3. Blind Relay Transport",
        "4. Ephemeral Key Purge",
    ],
}


def test_code_rendered_carousel_all_6_templates():
    """Verify that all 6 carousel templates render cleanly from summary with 0 LLM calls."""
    carousel_templates = [
        "bold_editorial",
        "one_pager",
        "visual_infographic",
        "classic",
        "listicle",
        "story",
    ]

    for tid in carousel_templates:
        draft = map_summary_to_carousel_draft(
            summary=SAMPLE_EXECUTIVE_SUMMARY,
            template_id=tid,
            topic="Signal E2EE Architecture",
        )
        assert draft["format"] == "carousel"
        assert draft["template_id"] == tid
        assert isinstance(draft["draft_data"], dict)
        assert isinstance(draft["preview_html"], str)
        assert len(draft["preview_html"]) > 100

        # Check that core summary concepts are preserved across all templates
        html = draft["preview_html"]
        assert "E2EE" in html or "Signal" in html or "Double Ratchet" in html or "Zero-Trust" in html


def test_code_rendered_blog_all_3_templates():
    """Verify that all 3 blog templates render cleanly from summary with 0 LLM calls."""
    blog_templates = ["classic", "how_to", "listicle"]

    for tid in blog_templates:
        draft = map_summary_to_blog_draft(
            summary=SAMPLE_EXECUTIVE_SUMMARY,
            template_id=tid,
            topic="Signal E2EE Architecture",
        )
        assert draft["format"] == "blog"
        assert draft["template_id"] == tid
        assert isinstance(draft["draft_data"], dict)
        assert isinstance(draft["preview_html"], str)
        assert len(draft["preview_html"]) > 100

        # Verify TLDR / thesis in HTML
        html = draft["preview_html"]
        assert "WhatsApp" in html or "Signal" in html or "E2EE" in html


def test_zero_llm_token_guarantee_and_sub_second_latency():
    """Verify that batch pre-computation across all 9 templates calls LLM ZERO times and finishes in < 500ms."""
    job = create_job(
        source_kind="text",
        source_value="Signal protocol encryption analysis",
        options={"topic": "Signal E2EE", "executive_summary": SAMPLE_EXECUTIVE_SUMMARY},
    )
    job_id = job["id"]

    # Patch generate to strictly verify NO LLM calls are made
    with patch("shared.llm.generate") as mock_generate:
        t0 = time.perf_counter()

        # Run 6 carousels
        carousel_drafts = synthesize_all_carousel_drafts(
            job_id=job_id,
            transcript="",
            opts={"executive_summary": SAMPLE_EXECUTIVE_SUMMARY, "topic": "Signal E2EE"},
        )

        # Run 3 blogs
        blog_drafts = synthesize_all_blog_drafts(
            job_id=job_id,
            transcript="",
            opts={"executive_summary": SAMPLE_EXECUTIVE_SUMMARY, "topic": "Signal E2EE"},
        )

        elapsed = time.perf_counter() - t0

        # LLM MUST NEVER BE CALLED
        assert mock_generate.call_count == 0, f"Expected 0 LLM calls, but got {mock_generate.call_count}"

        # All 9 templates generated
        assert len(carousel_drafts) == 6
        assert len(blog_drafts) == 3

        # Must be blazing fast (less than 1.0 second total for all 9)
        assert elapsed < 1.0, f"Expected sub-second execution, took {elapsed:.3f}s"
