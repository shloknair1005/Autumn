"""Unit tests for optional focus hashtags parsing, proportional weighting, ingestion, and prompt injection."""

import json
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from shared.db import apply_migrations, connect
from shared.focus_hashtags import (
    analyze_focus_weights,
    apply_focus_to_prompt,
    build_focus_prompt_block,
    compute_proportional_fallback,
    parse_focus_hashtags,
)
from shared.queries_jobs import create_job, get_job
from services.ingestion.main import app as ingestion_app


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


def test_parse_focus_hashtags_normalizes_and_dedupes():
    assert parse_focus_hashtags(None) == []
    assert parse_focus_hashtags("") == []
    assert parse_focus_hashtags("   ") == []

    parsed = parse_focus_hashtags("#creativity, #abstract; #Technology, creativity  #ai-art!")
    assert parsed == ["creativity", "abstract", "Technology", "ai-art"]

    from_list = parse_focus_hashtags(["#Creativity", "abstract", "#creativity"])
    assert from_list == ["Creativity", "abstract"]


@patch("shared.focus_hashtags.generate")
def test_analyze_focus_weights_proportional_clustering(mock_generate):
    mock_generate.return_value = json.dumps({
        "clusters": [
            {
                "theme": "Artistic Creativity & Abstract Aesthetics",
                "hashtags": ["creativity", "abstract"],
                "guidance": "Emphasize creative workflows and abstract expression.",
            },
            {
                "theme": "Technical Foundations",
                "hashtags": ["technology"],
                "guidance": "Explain underlying AI models and tooling.",
            },
        ]
    })

    plan = analyze_focus_weights(["creativity", "abstract", "technology"], "AI in art")
    assert plan["hashtags"] == ["creativity", "abstract", "technology"]
    assert len(plan["clusters"]) == 2
    assert plan["clusters"][0]["theme"] == "Artistic Creativity & Abstract Aesthetics"
    assert plan["clusters"][0]["weight_pct"] == 67
    assert plan["clusters"][1]["theme"] == "Technical Foundations"
    assert plan["clusters"][1]["weight_pct"] == 33
    assert sum(c["weight_pct"] for c in plan["clusters"]) == 100


@patch("shared.focus_hashtags.generate", side_effect=RuntimeError("LLM down"))
def test_analyze_focus_weights_falls_back_deterministically(mock_generate):
    plan = analyze_focus_weights(["creativity", "abstract", "technology"], "AI in art")
    assert len(plan["clusters"]) == 3
    assert sum(c["weight_pct"] for c in plan["clusters"]) == 100


def test_build_focus_prompt_block_and_apply_focus_to_prompt():
    base = "Write an article about AI in art."
    assert apply_focus_to_prompt(base, {}, "blog") == base

    plan = {
        "hashtags": ["creativity", "abstract", "technology"],
        "clusters": [
            {
                "theme": "Artistic Creativity",
                "hashtags": ["creativity", "abstract"],
                "weight_pct": 67,
                "guidance": "Focus heavily on artistic expression.",
            },
            {
                "theme": "AI Technology",
                "hashtags": ["technology"],
                "weight_pct": 33,
                "guidance": "Cover supporting technical mechanisms.",
            },
        ],
    }

    blog_prompt = apply_focus_to_prompt(base, {"focus_plan": plan}, "blog")
    assert "67%" in blog_prompt
    assert "33%" in blog_prompt
    assert "#creativity, #abstract" in blog_prompt
    assert "#technology" in blog_prompt
    assert "BLOG ALLOCATION RULE" in blog_prompt

    carousel_block = build_focus_prompt_block(plan, "carousel")
    assert "CAROUSEL ALLOCATION RULE" in carousel_block

    video_block = build_focus_prompt_block(plan, "video")
    assert "VIDEO ALLOCATION RULE" in video_block


@patch("services.ingestion.main.search")
@patch("services.ingestion.main.analyze_focus_weights")
def test_ingestion_applies_focus_hashtags_to_topic_and_text(mock_analyze, mock_search):
    mock_analyze.return_value = {
        "hashtags": ["creativity", "abstract", "technology"],
        "clusters": [
            {"theme": "Art & Creativity", "hashtags": ["creativity", "abstract"], "weight_pct": 67, "guidance": "Focus on art."},
            {"theme": "Technology", "hashtags": ["technology"], "weight_pct": 33, "guidance": "Include tech."},
        ],
    }
    mock_search.return_value = {"text": "### AI Art Research\nGenerative canvas tools.", "sources": ["https://example.com/art"]}

    client = TestClient(ingestion_app)

    # 1. Topic job with focus_hashtags
    topic_job = create_job(
        "topic",
        "AI in art",
        options={"formats": ["blog"], "focus_hashtags": ["creativity", "abstract", "technology"]},
    )
    resp = client.post("/ingest", json={"job_id": topic_job["id"]})
    assert resp.status_code == 200
    mock_search.assert_called_once()
    assert mock_search.call_args.kwargs["focus_plan"]["clusters"][0]["weight_pct"] == 67

    updated_topic = get_job(topic_job["id"])
    assert updated_topic["options"]["focus_plan"]["clusters"][0]["weight_pct"] == 67
    assert "USER FOCUS HASHTAGS & PROPORTIONAL CONCENTRATION" in updated_topic["transcript"]
    assert "#creativity, #abstract" in updated_topic["transcript"]

    # 2. Text job with focus_hashtags
    text_job = create_job(
        "text",
        "AI helps painters explore abstract color palettes while diffusion transformers run underneath.",
        options={"formats": ["blog"], "focus_hashtags": ["creativity", "abstract", "technology"]},
    )
    resp2 = client.post("/ingest", json={"job_id": text_job["id"]})
    assert resp2.status_code == 200
    updated_text = get_job(text_job["id"])
    assert "USER FOCUS HASHTAGS & PROPORTIONAL CONCENTRATION" in updated_text["transcript"]
