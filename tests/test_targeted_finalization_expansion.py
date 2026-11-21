"""Unit tests for Phase 47: Targeted Single-Pass Finalization & High-Res Copy Expansion Engine."""

import json
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from shared.config import DATA_DIR
from shared.queries_jobs import create_job, get_job, update_job_options
from shared.queries_content import save_template_draft, get_template_draft
from services.orchestrator.graph import execute_finalization_render


def test_llm_rate_limit_backoff_respects_full_duration():
    """Verify shared.llm.generate respects full retry-after duration without capping sleep at 15s."""
    from shared.llm import generate

    mock_resp_429 = MagicMock()
    mock_resp_429.status_code = 429
    mock_resp_429.headers = {"retry-after": "42"}
    mock_resp_429.text = "Rate limit reached. Please try again in 42.0s."

    mock_resp_200 = MagicMock()
    mock_resp_200.status_code = 200
    mock_resp_200.json.return_value = {
        "choices": [{"message": {"content": "Finalized expansion output"}}]
    }

    with patch("httpx.Client") as mock_client_cls, patch("time.sleep") as mock_sleep:
        client_instance = MagicMock()
        client_instance.post.side_effect = [mock_resp_429, mock_resp_200]
        client_instance.__enter__.return_value = client_instance
        mock_client_cls.return_value = client_instance

        res = generate("system", "user")
        assert res == "Finalized expansion output"
        # Assert sleep was called with at least 42.0 seconds (not capped at 15s)
        assert mock_sleep.call_count >= 1
        slept_durations = [call.args[0] for call in mock_sleep.call_args_list]
        assert any(d >= 42.0 for d in slept_durations)


def test_targeted_finalization_invokes_single_llm_call_for_carousel():
    """Verify finalization of a carousel template invokes exactly 1 targeted LLM call and packages zip bundle."""
    job = create_job("url", "https://example.com/test-article", {"topic": "Microservices"})
    job_id = job["id"]

    # Store initial executive summary
    summary_data = {
        "thesis": "Autonomous Microservices Architecture",
        "takeaways": ["Decouple services", "Scale horizontally"],
        "pillars": [{"title": "Decoupling", "details": "Stateless boundaries"}],
        "metrics": ["99.99% uptime"],
        "flow": ["Intake", "Process", "Deliver"],
    }
    update_job_options(job_id, {"summary": summary_data})

    # Save initial code-rendered preview draft
    initial_deck = {
        "title": "Preview Draft",
        "slides": [{"type": "hook", "title": "Hook Slide", "points": ["Initial preview point"]}],
    }
    save_template_draft(
        job_id=job_id,
        format_type="carousel",
        template_id="bold_editorial",
        draft_data=initial_deck,
        preview_html="<div>Preview</div>",
        is_selected=False,
    )

    expanded_llm_json = json.dumps({
        "title": "Expanded Autonomous Microservices",
        "slides": [
            {"type": "hook", "title": "The Decoupling Shift", "badge": "ARCHITECTURE", "points": ["Point A", "Point B"]},
            {"type": "proof_matrix", "title": "Before vs After", "comparisons": [{"left": "Monolith", "right": "Microservice"}]},
            {"type": "takeaway", "title": "Hard ROI", "points": ["Scale to 10M req/sec"]},
        ]
    })

    with patch("services.svc_carousel.pipeline.generate", return_value=expanded_llm_json) as mock_generate, \
         patch("services.svc_carousel.export_video.export_one_pager_video_loop", return_value={"video_path": str((DATA_DIR / "jobs" / job_id / "test_reel.mp4").resolve())}):

        # Touch dummy video file so zip packaging finds it
        job_dir = DATA_DIR / "jobs" / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        (job_dir / "test_reel.mp4").write_text("dummy video")

        res = execute_finalization_render(
            job_id=job_id,
            format_type="carousel",
            template_id="bold_editorial",
            expand_with_ai=True,
        )

        # 1. Exactly 1 targeted LLM call was invoked for bold_editorial
        assert mock_generate.call_count == 1

        # 2. Results returned valid bundle and files
        assert res["format"] == "carousel"
        assert res["template_id"] == "bold_editorial"
        bundle_path = Path(res["bundle"])
        assert bundle_path.exists()
        assert bundle_path.suffix == ".zip"

        # 3. Verify zip bundle contents
        with zipfile.ZipFile(bundle_path, "r") as zf:
            namelist = zf.namelist()
            assert any("carousel.json" in name for name in namelist)
            assert any("carousel.html" in name for name in namelist)
            assert any("slide_01.png" in name for name in namelist)

        # 4. Updated draft in database has expanded content
        updated_draft = get_template_draft(job_id, "carousel", "bold_editorial")
        assert updated_draft is not None
        assert updated_draft["is_selected"] is True
        assert updated_draft["draft_data"]["title"] == "Expanded Autonomous Microservices"


def test_targeted_finalization_invokes_single_llm_call_for_blog():
    """Verify finalization of a blog template invokes exactly 1 targeted LLM call and packages zip bundle."""
    job = create_job("url", "https://example.com/test-blog", {"topic": "Data Ingestion"})
    job_id = job["id"]

    summary_data = {
        "thesis": "High-Throughput Data Ingestion",
        "takeaways": ["Kafka partitions", "Backpressure handling"],
        "pillars": [{"title": "Streaming", "details": "Zero-drop pipelines"}],
        "metrics": ["5M events/sec"],
        "flow": ["Produce", "Buffer", "Consume"],
    }
    update_job_options(job_id, {"summary": summary_data})

    # Initial code-mapped draft
    initial_blog = {
        "title": "Preview Blog",
        "subtitle": "Fast Code Preview",
        "sections": [{"heading": "Introduction", "body": "Initial preview content"}],
    }
    save_template_draft(
        job_id=job_id,
        format_type="blog",
        template_id="classic",
        draft_data=initial_blog,
        preview_html="<div>Blog Preview</div>",
        is_selected=False,
    )

    expanded_blog_json = json.dumps({
        "title": "Deep Dive: High-Throughput Data Ingestion at Scale",
        "subtitle": "Architecting Zero-Drop Distributed Pipelines",
        "sections": [
            {"heading": "1. Pipeline Topology", "body": "Detailed technical analysis of ingestion streaming architectures..."},
            {"heading": "2. Failure Recovery", "body": "Addressing partition rebalancing and consumer lag..."},
        ],
        "infographics": [],
    })

    with patch("services.svc_blog.pipeline.generate", return_value=expanded_blog_json) as mock_generate:
        res = execute_finalization_render(
            job_id=job_id,
            format_type="blog",
            template_id="classic",
            expand_with_ai=True,
        )

        # 1. Exactly 1 targeted LLM call was invoked for classic blog
        assert mock_generate.call_count == 1

        # 2. Check bundle and files
        bundle_path = Path(res["bundle"])
        assert bundle_path.exists()
        with zipfile.ZipFile(bundle_path, "r") as zf:
            namelist = zf.namelist()
            assert any("blog.draft.json" in name for name in namelist)
            assert any("blog.html" in name for name in namelist)
            assert any("blog.md" in name for name in namelist)

        # 3. Database record reflects expanded content
        updated_draft = get_template_draft(job_id, "blog", "classic")
        assert updated_draft["draft_data"]["title"] == "Deep Dive: High-Throughput Data Ingestion at Scale"


def test_finalization_without_ai_expansion_makes_zero_llm_calls():
    """Verify finalization with expand_with_ai=False makes 0 LLM calls and uses existing draft."""
    job = create_job("url", "https://example.com/test-no-ai", {"topic": "Instant"})
    job_id = job["id"]

    initial_deck = {
        "title": "Zero AI Expansion Deck",
        "slides": [{"type": "hook", "title": "Instant Deck", "points": ["Pre-existing slide"]}],
    }
    save_template_draft(
        job_id=job_id,
        format_type="carousel",
        template_id="classic",
        draft_data=initial_deck,
        preview_html="<div>Instant</div>",
        is_selected=True,
    )

    with patch("services.svc_carousel.pipeline.generate") as mock_gen_c, \
         patch("services.svc_blog.pipeline.generate") as mock_gen_b:
        res = execute_finalization_render(
            job_id=job_id,
            format_type="carousel",
            template_id="classic",
            expand_with_ai=False,
        )
        assert mock_gen_c.call_count == 0
        assert mock_gen_b.call_count == 0
        assert res["format"] == "carousel"
        assert Path(res["bundle"]).exists()
