"""Automated unit and integration test suite for multi-infographic density and archetype diversity."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from shared import registry
from shared.config import DATA_DIR
from shared.db import apply_migrations, connect
from services.svc_blog.pipeline import run_blog_pipeline
from services.gateway.main import app as gateway_app


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.execute("DELETE FROM config_presets WHERE name LIKE 'High-Density%';")
    conn.commit()
    conn.close()
    yield


def test_classic_template_prompt_infographic_density_instructions():
    """Verify that classic template prompt requests multi-diagram density and archetype diversity."""
    strategy = registry.create("blog_template", "classic")

    # 1. 2 infographics
    sys2, user2 = strategy.build_prompt("Context", {"infographic_count": "2"})
    assert "INFOGRAPHIC DENSITY REQUIREMENT" in user2
    assert "exactly 2 distinct architectural diagram infographics" in user2
    assert "DIFFERENT archetype" in user2

    # 2. 3 infographics
    sys3, user3 = strategy.build_prompt("Context", {"infographic_count": "3"})
    assert "INFOGRAPHIC DENSITY REQUIREMENT" in user3
    assert "exactly 3 distinct architectural diagram infographics" in user3

    # 3. auto
    sys_auto, user_auto = strategy.build_prompt("Context", {"infographic_count": "auto"})
    assert "2 to 3 distinct architectural diagram infographics" in user_auto


def test_how_to_and_listicle_template_prompts_density_instructions():
    """Verify how-to and listicle templates format density instructions properly."""
    how_to = registry.create("blog_template", "how_to")
    _, user_ht = how_to.build_prompt("Context", {"infographic_count": "2"})
    assert "INFOGRAPHIC DENSITY REQUIREMENT" in user_ht
    assert "exactly 2 distinct architectural diagram infographics" in user_ht

    listicle = registry.create("blog_template", "listicle")
    _, user_list = listicle.build_prompt("Context", {"infographic_count": "3"})
    assert "INFOGRAPHIC DENSITY REQUIREMENT" in user_list
    assert "exactly 3 distinct architectural diagram infographics" in user_list


@patch("services.svc_blog.pipeline.generate")
def test_pipeline_fallback_synthesizes_2_diverse_infographics(mock_generate):
    """When LLM returns no infographics and infographic_count='2', pipeline synthesizes 2 distinct archetypes."""
    mock_generate.return_value = json.dumps({
        "title": "Decoupled Data Platforms",
        "sections": [
            {"heading": "Context Silos and Point Friction", "content": "Silos degrade quality."},
            {"heading": "Unified Semantic Layer", "content": "A shared semantic model resolves drift."},
            {"heading": "Execution Outcomes and Measurable ROI", "content": "Lower latency and zero hallucination."},
        ]
    })

    captured_payloads = []

    def mock_post(url, **kwargs):
        payload = kwargs.get("json", {})
        captured_payloads.append(payload)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        p = DATA_DIR / f"dummy_ig_{len(captured_payloads)}.png"
        p.write_bytes(b"\x89PNG\r\n\x1a\nfakeimage")
        mock_resp.json.return_value = {"infographic_path": str(p.resolve())}
        return mock_resp

    with patch("httpx.Client.post", side_effect=mock_post):
        res = run_blog_pipeline(
            "job_multi_fallback_2",
            "test transcript",
            template_id="classic",
            opts={"infographic_count": "2"}
        )

    assert len(captured_payloads) == 2
    types = [p["type"] for p in captured_payloads]
    assert len(set(types)) == 2  # Archetype diversity: must not be identical
    assert types[0] == "anti_pattern_vs_solution"
    assert types[1] == "pipeline"

    # Verify both infographics are saved in draft and distinct section targets assigned
    infogs = res["infographics"]
    assert len(infogs) == 2
    targets = [ig["section_target"] for ig in infogs]
    assert targets[0] != targets[1]


@patch("services.svc_blog.pipeline.generate")
def test_pipeline_fallback_synthesizes_3_diverse_infographics(mock_generate):
    """When LLM returns no infographics and infographic_count='3', pipeline synthesizes 3 distinct archetypes."""
    mock_generate.return_value = json.dumps({
        "title": "Full System Architecture Arc",
        "sections": [
            {"heading": "Part 1: The Core Dilemma", "content": "Legacy anti-patterns."},
            {"heading": "Part 2: The Unified Pipeline", "content": "Modern architecture."},
            {"heading": "Part 3: Evaluation and Impact", "content": "Metrics and uptime."},
        ]
    })

    captured_payloads = []

    def mock_post(url, **kwargs):
        payload = kwargs.get("json", {})
        captured_payloads.append(payload)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        p = DATA_DIR / f"dummy_ig_3_{len(captured_payloads)}.png"
        p.write_bytes(b"\x89PNG\r\n\x1a\nfakeimage")
        mock_resp.json.return_value = {"infographic_path": str(p.resolve())}
        return mock_resp

    with patch("httpx.Client.post", side_effect=mock_post):
        res = run_blog_pipeline(
            "job_multi_fallback_3",
            "test transcript",
            template_id="classic",
            opts={"infographic_count": "3"}
        )

    assert len(captured_payloads) == 3
    types = [p["type"] for p in captured_payloads]
    assert len(set(types)) == 3  # All 3 must be completely distinct archetypes
    assert "anti_pattern_vs_solution" in types
    assert "pipeline" in types
    assert "metrics_callout" in types

    infogs = res["infographics"]
    assert len(infogs) == 3


@patch("services.svc_blog.pipeline.generate")
def test_pipeline_auto_spaces_colliding_section_targets(mock_generate):
    """When LLM specifies colliding section_targets (e.g. both target section 0), pipeline spaces them out."""
    mock_generate.return_value = json.dumps({
        "title": "Colliding Targets Architecture",
        "sections": [
            {"heading": "Section 1", "content": "Context."},
            {"heading": "Section 2", "content": "Implementation."},
            {"heading": "Section 3", "content": "Outcomes."},
            {"heading": "Section 4", "content": "Future."},
        ],
        "infographics": [
            {
                "type": "layered_architecture",
                "title": "Layered Stack",
                "section_target": 0,
                "tiers": [{"name": "Tier 1", "role": "Data", "badge": "TIER", "components": ["A", "B"]}]
            },
            {
                "type": "metrics_callout",
                "title": "Impact Metrics",
                "section_target": 0,  # COLLISION with first diagram
                "metrics": [{"value": ">2x", "label": "Speed", "desc": "Faster throughput"}]
            }
        ]
    })

    captured_payloads = []

    def mock_post(url, **kwargs):
        payload = kwargs.get("json", {})
        captured_payloads.append(payload)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        p = DATA_DIR / f"dummy_ig_coll_{len(captured_payloads)}.png"
        p.write_bytes(b"\x89PNG\r\n\x1a\nfakeimage")
        mock_resp.json.return_value = {"infographic_path": str(p.resolve())}
        return mock_resp

    with patch("httpx.Client.post", side_effect=mock_post):
        res = run_blog_pipeline(
            "job_collision_test",
            "test transcript",
            template_id="classic",
            opts={"infographic_count": "2"}
        )

    infogs = res["infographics"]
    targets = [ig["section_target"] for ig in infogs]
    # Collision must be resolved: targets must not both be 0
    assert len(set(targets)) == 2
    assert targets[0] == 0
    assert targets[1] > 0


def test_gateway_api_accepts_infographic_count():
    """Verify Gateway jobs API accepts infographic_count and forwards it into job options."""
    client = TestClient(gateway_app)
    with patch("services.gateway.routes_jobs._trigger_orchestrator"):
        resp = client.post(
            "/api/jobs",
            json={
                "source_kind": "text",
                "source_value": "Autonomous Agents in Data Engineering",
                "video_path": "data/recordings/demo.mp4",
                "options": {
                    "formats": ["blog"],
                    "include_infographics": True,
                    "infographic_count": "3"
                }
            }
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["options"]["infographic_count"] == "3"
    assert data["options"]["include_infographics"] is True


def test_gateway_preset_serialization_of_infographic_count():
    """Verify Gateway presets API creates, saves, and updates infographic_count."""
    client = TestClient(gateway_app)
    resp = client.post(
        "/api/presets",
        json={
            "name": "High-Density Architectural Preset",
            "description": "B2B deep dive with 3 diverse infographics",
            "formats": ["blog"],
            "include_infographics": True,
            "infographic_count": "3"
        }
    )
    assert resp.status_code == 201
    preset = resp.json()
    assert preset["infographic_count"] == "3"

    # Retrieve preset
    p_get = client.get(f"/api/presets/{preset['id']}")
    assert p_get.status_code == 200
    assert p_get.json()["infographic_count"] == "3"
