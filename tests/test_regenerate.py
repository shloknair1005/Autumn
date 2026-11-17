"""Unit tests for 2-pass Reflection & Refinement loop and orchestrator selective regeneration."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from shared.config import DATA_DIR
from shared.db import apply_migrations, connect
from shared.queries_content import create_content, get_content, list_content
from shared.queries_jobs import (
    create_job,
    create_regeneration_event,
    get_job,
    list_regeneration_events,
    update_format_status,
    update_job_status,
)
from shared.reflection import reflect_and_refine, sanitize_existing_content
from services.orchestrator.graph import run_formats_regenerate


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM regeneration_events;")
    conn.execute("DELETE FROM scheduled_posts;")
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.commit()
    conn.close()
    yield


def test_sanitize_existing_content_strips_heavy_blog_data_uris():
    raw_blog = {
        "title": "Existing AI Film Blog",
        "sections": [{"heading": "Intro", "content": "Paragraph 1"}],
        "infographics": [{"type": "pipeline", "title": "Diagram"}],
        "rendered_infographics": [
            {"filename": "infographic_1.png", "data_uri": "data:image/png;base64," + ("A" * 5000)}
        ],
    }
    cleaned = sanitize_existing_content("blog", raw_blog)
    assert "rendered_infographics" not in cleaned
    assert cleaned["title"] == "Existing AI Film Blog"
    assert cleaned["infographics"][0]["title"] == "Diagram"
    # Original dict should not be mutated
    assert "rendered_infographics" in raw_blog


@patch("shared.reflection.generate")
def test_reflect_and_refine_with_user_comment(mock_generate):
    existing_deck = {
        "title": "Old Film Deck",
        "slides": [{"n": 1, "title": "Old Hook", "bullets": []}],
    }
    critique_json = json.dumps({
        "summary": "Replaced generic hook with film budget angle per user feedback.",
        "keep": ["Slide 2 cost breakdown"],
        "improvements": ["Update Slide 1 hook to highlight 40% VFX cost reduction"],
    })
    refined_deck_json = json.dumps({
        "title": "Refined Film Deck",
        "slides": [{"n": 1, "title": "Cut VFX Costs by 40%", "bullets": []}],
    })
    mock_generate.side_effect = [critique_json, refined_deck_json]

    refined_raw, summary = reflect_and_refine(
        format_type="carousel",
        existing_data=existing_deck,
        system_schema_prompt="Return carousel JSON.",
        feedback="Focus the hook on VFX budget savings",
        topic="AI in Film Making",
        transcript="Research context about AI VFX tools.",
    )

    assert "Replaced generic hook" in summary
    assert json.loads(refined_raw)["title"] == "Refined Film Deck"
    assert mock_generate.call_count == 2

    # Pass 1 critique prompt must include user comment AND existing content
    pass1_user_prompt = mock_generate.call_args_list[0][0][1]
    assert "Focus the hook on VFX budget savings" in pass1_user_prompt
    assert "Old Film Deck" in pass1_user_prompt

    # Pass 2 refine prompt must include existing JSON AND Pass-1 critique
    pass2_user_prompt = mock_generate.call_args_list[1][0][1]
    assert "Old Film Deck" in pass2_user_prompt
    assert "Update Slide 1 hook to highlight 40% VFX cost reduction" in pass2_user_prompt


@patch("shared.reflection.generate")
def test_reflect_and_refine_without_comment_uses_autonomous_critique(mock_generate):
    existing_script = {
        "title": "AI Film Explainer",
        "scenes": [{"n": 1, "title": "Hook", "narration": "AI is changing movies."}],
    }
    critique_json = json.dumps({
        "summary": "Sharpened Scene 1 hook and tightened spoken cadence.",
        "keep": ["Scene 2 structure"],
        "improvements": ["Replace weak Scene 1 opening with concrete stat"],
    })
    refined_script_json = json.dumps({
        "title": "AI Film Explainer",
        "scenes": [{"n": 1, "title": "Hook", "narration": "AI cuts pre-vis timelines in half."}],
    })
    mock_generate.side_effect = [critique_json, refined_script_json]

    refined_raw, summary = reflect_and_refine(
        format_type="video",
        existing_data=existing_script,
        system_schema_prompt="Return video JSON.",
        feedback="",
        topic="AI in Film Making",
    )

    assert "Sharpened Scene 1 hook" in summary
    assert "pre-vis timelines" in refined_raw
    pass1_user_prompt = mock_generate.call_args_list[0][0][1]
    assert "AUTONOMOUS ENHANCEMENT REVIEW" in pass1_user_prompt
    assert "AI is changing movies." in pass1_user_prompt


@patch("services.svc_blog.pipeline.httpx.Client.post")
@patch("services.svc_blog.pipeline.reflect_and_refine")
def test_blog_pipeline_uses_reflection_loop_on_existing_draft(mock_reflect, mock_img_post, tmp_path):
    from services.svc_blog.pipeline import run_blog_pipeline

    job = create_job("topic", "AI in Film Making", options={"formats": ["blog"], "include_infographics": False})
    job_dir = DATA_DIR / "jobs" / job["id"]
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / "blog.draft.json").write_text(
        json.dumps({"title": "Initial Film Draft", "sections": [{"heading": "One", "content": "Old body"}]}),
        encoding="utf-8",
    )

    refined_draft = {
        "title": "Upgraded AI in Film Making Blueprint",
        "subtitle": "Refined technical architecture",
        "reading_time": "6 min read",
        "tldr": "Refined summary.",
        "sections": [{"kicker": "PART 01", "heading": "Refined Pipeline", "content": "Enhanced narrative content."}],
        "tags": ["Film", "AI"],
    }
    mock_reflect.return_value = (json.dumps(refined_draft), "Deepened technical pipeline details.")

    res = run_blog_pipeline(
        job_id=job["id"],
        transcript="AI in film making context",
        template_id="classic",
        opts={"is_regeneration": True, "regeneration_feedback": "Make section 1 deeper", "include_infographics": False, "topic": "AI in Film Making"},
    )

    mock_reflect.assert_called_once()
    assert mock_reflect.call_args.kwargs["existing_data"]["title"] == "Initial Film Draft"
    assert mock_reflect.call_args.kwargs["feedback"] == "Make section 1 deeper"
    assert res["reflection_summary"] == "Deepened technical pipeline details."
    assert "Upgraded AI in Film Making" in (job_dir / "blog.md").read_text(encoding="utf-8")


@patch("services.orchestrator.graph.httpx.Client.post")
def test_orchestrator_selective_regeneration_and_rollback(mock_post):
    job = create_job(
        "topic",
        "AI in Film Making",
        options={"formats": ["blog", "carousel", "video"], "templates": {"blog": "classic", "carousel": "classic", "video": "explainer"}},
    )
    update_job_status(job["id"], "complete")
    update_format_status(job["id"], "blog", "complete")
    update_format_status(job["id"], "carousel", "complete")
    update_format_status(job["id"], "video", "complete")

    job_dir = DATA_DIR / "jobs" / job["id"]
    job_dir.mkdir(parents=True, exist_ok=True)
    blog_md = job_dir / "blog.md"
    blog_md.write_text("# Old Blog Content", encoding="utf-8")
    (job_dir / "blog.draft.json").write_text(json.dumps({"title": "Old Blog"}), encoding="utf-8")

    old_blog = create_content(job["id"], "blog", "classic", "Old Blog", [str(blog_md.resolve())])
    old_carousel = create_content(job["id"], "carousel", "classic", "Old Carousel", [])

    ev = create_regeneration_event(job["id"], ["blog"], feedback="Shorten intro")

    # 1. Successful selective blog regeneration leaves carousel untouched
    mock_ok = MagicMock()
    mock_ok.status_code = 200
    mock_ok.json.return_value = {
        "content_id": "new-blog-id",
        "title": "Refined Blog",
        "reflection_summary": "Shortened introduction by 35%.",
    }
    mock_post.return_value = mock_ok

    results = run_formats_regenerate(job["id"], ["blog"], feedback="Shorten intro", event_id=ev["id"])
    assert results == {"blog": True}
    assert get_content(old_blog["id"]) is None
    assert get_content(old_carousel["id"]) is not None

    events = list_regeneration_events(job["id"])
    assert len(events) == 1
    assert events[0]["reflection_notes"]["blog"] == "Shortened introduction by 35%."

    # 2. Failed regeneration rolls back existing carousel content & keeps it complete
    mock_fail = MagicMock()
    mock_fail.status_code = 502
    mock_fail.text = "Upstream LLM outage"
    mock_post.return_value = mock_fail

    fail_results = run_formats_regenerate(job["id"], ["carousel"], feedback="Try again")
    assert fail_results == {"carousel": False}
    assert get_content(old_carousel["id"]) is not None
    latest_job = get_job(job["id"])
    assert latest_job["format_status"]["carousel"] == "complete"
