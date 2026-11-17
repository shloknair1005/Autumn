"""Unit tests for Phase 32: Full-Spectrum Infographic Payload Forwarding & Topic-Aware Diversity."""

import json
from unittest.mock import MagicMock, patch
import pytest

from shared.config import DATA_DIR
from shared.db import apply_migrations, connect
from services.svc_blog.pipeline import (
    ARCHETYPE_CATEGORIES,
    ARCHETYPE_PAYLOAD_KEYS,
    CATEGORY_FOR_ARCHETYPE,
    get_diverse_fallback_candidates,
    run_blog_pipeline,
)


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


def test_archetype_categories_coverage():
    """Verify that all major visual categories exist and map expected archetypes."""
    assert "architecture" in ARCHETYPE_CATEGORIES
    assert "flowchart" in ARCHETYPE_CATEGORIES
    assert "story" in ARCHETYPE_CATEGORIES
    assert "decision" in ARCHETYPE_CATEGORIES

    # Check key archetypes
    assert CATEGORY_FOR_ARCHETYPE["layered_architecture"] == "architecture"
    assert CATEGORY_FOR_ARCHETYPE["hub_and_spoke"] == "architecture"
    assert CATEGORY_FOR_ARCHETYPE["primitives_grid"] == "architecture"
    assert CATEGORY_FOR_ARCHETYPE["flowchart"] == "flowchart"
    assert CATEGORY_FOR_ARCHETYPE["pipeline"] == "flowchart"
    assert CATEGORY_FOR_ARCHETYPE["narrative_story"] == "story"
    assert CATEGORY_FOR_ARCHETYPE["anti_pattern_vs_solution"] == "story"
    assert CATEGORY_FOR_ARCHETYPE["decision_matrix"] == "decision"
    assert CATEGORY_FOR_ARCHETYPE["quadrant_matrix"] == "decision"
    assert CATEGORY_FOR_ARCHETYPE["metrics_callout"] == "decision"


def test_fallback_synthesizer_multi_category_diversity():
    """Ensure dynamic fallback synthesis chooses archetypes from distinct visual categories."""
    fallbacks = get_diverse_fallback_candidates(
        topic="Modern Data Architecture and Autonomous Pipelines",
        template_id="classic",
        target_count=3,
        existing_types=set(),
    )
    assert len(fallbacks) == 3
    types = [f["type"] for f in fallbacks]
    cats = [CATEGORY_FOR_ARCHETYPE[t] for t in types]
    # All 3 must come from distinct categories
    assert len(set(cats)) == 3


def test_fallback_synthesizer_respects_existing_categories():
    """If an architecture diagram already exists, fallback picks from unused categories."""
    fallbacks = get_diverse_fallback_candidates(
        topic="Modern Streaming Systems",
        template_id="classic",
        target_count=2,
        existing_types={"layered_architecture"},
    )
    assert len(fallbacks) == 2
    types = [f["type"] for f in fallbacks]
    cats = [CATEGORY_FOR_ARCHETYPE[t] for t in types]
    assert "architecture" not in cats  # Architecture already present, must not duplicate


@patch("services.svc_blog.pipeline.generate")
def test_full_spectrum_payload_forwarding_to_images_service(mock_generate):
    """Verify that all 20+ archetype fields are forwarded to svc_images/infographic without stripping."""
    mock_generate.return_value = json.dumps({
        "title": "Decoupled Semantic Mesh Architecture",
        "sections": [
            {"heading": "Context Fabrics", "content": "Unified interfaces."},
            {"heading": "Autonomous Execution", "content": "Deterministic agents."},
        ],
        "infographics": [
            {
                "type": "flowchart",
                "title": "Autonomous Execution Flow",
                "caption": "Step-by-step gate traversal",
                "section_target": 0,
                "stages": [{"title": "Stage 1", "description": "Ingest"}],
                "steps": [{"name": "Step 1", "desc": "Validate"}],
                "decision_gate": {"question": "Schema valid?", "yes": "Proceed", "no": "Repair"},
                "paths": {"fast": "Execute", "recovery": "Escalate"},
            },
            {
                "type": "hub_and_spoke",
                "title": "Protocol Semantic Hub",
                "caption": "Decoupled bus connectivity",
                "section_target": 1,
                "inputs": [{"name": "SQL DB", "type": "Database"}],
                "hub": {"title": "MCP HUB", "subtitle": "Decoupled", "badge": "CORE"},
                "outputs": [{"name": "Agent Trajectory", "type": "Autonomous"}],
                "center_label": "UNIFIED FABRIC",
            },
        ]
    })

    captured_payloads = []

    def mock_post(url, **kwargs):
        payload = kwargs.get("json", {})
        captured_payloads.append(payload)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        p = DATA_DIR / f"dummy_forward_{len(captured_payloads)}.png"
        p.write_bytes(b"\x89PNG\r\n\x1a\nfakeimage")
        mock_resp.json.return_value = {"infographic_path": str(p.resolve())}
        return mock_resp

    with patch("httpx.Client.post", side_effect=mock_post):
        res = run_blog_pipeline(
            "job_payload_forwarding_test",
            "test transcript",
            template_id="classic",
            opts={"infographic_count": "2"}
        )

    assert len(captured_payloads) == 2

    # Check Diagram 1: Flowchart fields preserved
    p1 = captured_payloads[0]
    assert p1["type"] == "flowchart"
    assert "stages" in p1 and len(p1["stages"]) == 1
    assert "steps" in p1 and len(p1["steps"]) == 1
    assert "decision_gate" in p1 and p1["decision_gate"]["question"] == "Schema valid?"
    assert "paths" in p1 and p1["paths"]["fast"] == "Execute"

    # Check Diagram 2: Hub & Spoke fields preserved
    p2 = captured_payloads[1]
    assert p2["type"] == "hub_and_spoke"
    assert "inputs" in p2 and len(p2["inputs"]) == 1
    assert "hub" in p2 and p2["hub"]["title"] == "MCP HUB"
    assert "outputs" in p2 and len(p2["outputs"]) == 1
    assert p2.get("center_label") == "UNIFIED FABRIC"
