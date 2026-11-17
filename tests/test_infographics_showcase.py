"""Unit and API tests for Flowchart, Narrative Story archetypes, Showcase Gallery, and Standalone Infographics Studio (Phase 30)."""

from pathlib import Path
from PIL import Image
import pytest
from fastapi.testclient import TestClient

from shared.db import apply_migrations, connect
from shared.queries_jobs import create_job
from services.svc_images.main import app as images_app
from services.svc_images.infographics import render_infographic


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.execute("DELETE FROM settings;")
    conn.commit()
    conn.close()
    yield


def test_render_flowchart_infographic():
    """Verify flowchart archetype renders 1200x675 diagram with decision gate and branch paths."""
    job = create_job(source_kind="text", source_value="Flowchart test", options={})

    out_path = render_infographic(
        job_id=job["id"],
        index=1,
        infog_type="flowchart",
        title="Deterministic Guardrails & Multi-Agent Execution Flow",
        caption="Validation gate routing valid payloads directly vs escalating anomalies to review.",
        stages=[
            {
                "title": "Context Ingestion",
                "description": "Capture prompt intent and constraints",
                "badge": "STAGE 01: INPUT",
                "chip": "● Live Stream",
            },
            {
                "title": "Contract & Validation Gate",
                "question": "Schema & Guardrails Satisfied?",
                "description": "Verify structural types and constraints",
                "badge": "DECISION GATE",
            },
            {
                "title": "Direct Synthesis Engine",
                "description": "Autonomous execution with verified contracts",
                "badge": "FAST PATH (PASSED)",
                "metric": "Latency < 250ms",
            },
            {
                "title": "Escalation & Repair Loop",
                "description": "Reflective diagnosis and HITL review",
                "badge": "REVIEW & ESCALATION",
                "metric": "Feedback Repair",
            },
            {
                "title": "Verified Delivery State",
                "description": "Published artifact with audit trace",
                "badge": "TERMINAL STATE",
                "chip": "✓ Production Ready",
            },
        ],
    )

    p = Path(out_path)
    assert p.exists()
    assert p.stat().st_size > 15000
    with Image.open(out_path) as img:
        assert img.size == (1200, 675)
        assert img.format == "PNG"


def test_render_narrative_story_infographic():
    """Verify narrative_story archetype renders 1200x675 diagram with timeline chapters and quote callout."""
    job = create_job(source_kind="text", source_value="Story test", options={})

    out_path = render_infographic(
        job_id=job["id"],
        index=1,
        infog_type="narrative_story",
        title="The Modern Data Product Journey",
        caption="From fragile script spaghetti to an autonomous, contract-driven operational data mesh.",
        quote="Decoupling semantic contracts turned our data platform into an autonomous flywheel.",
        chapters=[
            {
                "chapter": "01",
                "phase": "The Catalyst",
                "title": "Monolith Sprawl",
                "description": "Ad-hoc scripts created brittle maintenance traps across squads.",
                "chip": "STATUS: HIGH FRICTION",
            },
            {
                "chapter": "02",
                "phase": "The Friction",
                "title": "Silent Drift",
                "description": "Unannounced upstream changes broke downstream analytics without alerts.",
                "chip": "RISK: BLIND REGRESSIONS",
            },
            {
                "chapter": "03",
                "phase": "The Shift",
                "title": "Decoupled Contracts",
                "description": "Standardized semantic interfaces established clear protocol boundaries.",
                "chip": "PARADIGM SHIFT",
                "pivotal": True,
            },
            {
                "chapter": "04",
                "phase": "The Breakthrough",
                "title": "Self-Healing Mesh",
                "description": "Autonomous agents self-reconcile schema shifts with deterministic validation.",
                "chip": "SPEED: 10X VELOCITY",
            },
            {
                "chapter": "05",
                "phase": "The Horizon",
                "title": "Compounding Flywheel",
                "description": "Continuous self-refinement and 99.9% verifiable reliability in production.",
                "chip": "OUTCOME: 99.9% UPTIME",
            },
        ],
    )

    p = Path(out_path)
    assert p.exists()
    assert p.stat().st_size > 15000
    with Image.open(out_path) as img:
        assert img.size == (1200, 675)
        assert img.format == "PNG"


def test_api_infographic_flowchart_and_story():
    """Test POST /infographic endpoint accepts flowchart and narrative_story types."""
    client = TestClient(images_app)
    job = create_job(source_kind="text", source_value="API test", options={})

    # Flowchart API test
    resp_flow = client.post(
        "/infographic",
        json={
            "job_id": job["id"],
            "index": 1,
            "type": "flowchart",
            "title": "Branching API Test",
            "caption": "Testing flowchart type endpoint",
        },
    )
    assert resp_flow.status_code == 200
    assert resp_flow.json()["type"] == "flowchart"
    assert Path(resp_flow.json()["infographic_path"]).exists()

    # Narrative story API test
    resp_story = client.post(
        "/infographic",
        json={
            "job_id": job["id"],
            "index": 2,
            "type": "narrative_story",
            "title": "Story API Test",
            "caption": "Testing story type endpoint",
        },
    )
    assert resp_story.status_code == 200
    assert resp_story.json()["type"] == "narrative_story"
    assert Path(resp_story.json()["infographic_path"]).exists()


def test_api_showcase_gallery():
    """Verify GET /infographics/showcase returns curated gallery items across all categories."""
    client = TestClient(images_app)
    resp = client.get("/infographics/showcase")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert data["total"] >= 12

    # Check categories coverage
    categories = {item["category"] for item in data["items"]}
    assert "architecture" in categories
    assert "flowchart" in categories
    assert "story" in categories
    assert "decision" in categories

    # Check archetypes coverage
    archetypes = {item["archetype"] for item in data["items"]}
    assert "layered_architecture" in archetypes
    assert "hub_and_spoke" in archetypes
    assert "primitives_grid" in archetypes
    assert "flowchart" in archetypes
    assert "pipeline" in archetypes
    assert "flywheel_loop" in archetypes
    assert "narrative_story" in archetypes
    assert "evolution_roadmap" in archetypes
    assert "anti_pattern_vs_solution" in archetypes
    assert "decision_matrix" in archetypes
    assert "quadrant_matrix" in archetypes
    assert "metrics_callout" in archetypes

    first_item = data["items"][0]
    assert first_item["data_uri"].startswith("data:image/png;base64,")
    assert "spec" in first_item


def test_api_showcase_image_serve():
    """Verify GET /infographics/showcase/image/{item_id} serves valid PNG."""
    client = TestClient(images_app)
    resp = client.get("/infographics/showcase/image/showcase-flow-01")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert len(resp.content) > 10000


def test_api_generate_standalone():
    """Verify POST /infographics/generate-standalone synthesizes and renders diagram in seconds."""
    client = TestClient(images_app)
    payload = {
        "topic": "Decoupled Knowledge Graph in Multi-Agent Swarms",
        "archetype": "flowchart",
        "title": "Decoupled Knowledge Graph Flow",
        "caption": "Validation gates and autonomous synthesis",
    }
    resp = client.post("/infographics/generate-standalone", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["archetype"] == "flowchart"
    assert data["data_uri"].startswith("data:image/png;base64,")
    assert Path(data["image_path"]).exists()
    assert "spec" in data


def test_api_generate_standalone_invalid_archetype():
    """Verify POST /infographics/generate-standalone returns 422 for invalid archetype."""
    client = TestClient(images_app)
    resp = client.post(
        "/infographics/generate-standalone",
        json={"topic": "Invalid Test", "archetype": "non_existent_archetype"},
    )
    assert resp.status_code == 422
