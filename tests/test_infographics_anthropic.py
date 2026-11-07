"""Unit and integration tests for Anthropic-style infographic design system and archetypes in svc_images (Phase 22)."""

from pathlib import Path
from PIL import Image
import pytest
from fastapi.testclient import TestClient

from shared.db import apply_migrations, connect
from shared.queries_jobs import create_job
from services.svc_images.main import app as images_app
from services.svc_images.render import ANTHROPIC_THEME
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


def test_anthropic_theme_tokens():
    """Verify Anthropic research & engineering design tokens."""
    assert ANTHROPIC_THEME["bg"] == (251, 249, 245)               # Soft Warm Sand #FBF9F5
    assert ANTHROPIC_THEME["card_bg"] == (255, 255, 255)          # Clean White #FFFFFF
    assert ANTHROPIC_THEME["card_border"] == (229, 226, 220)      # Stone Border #E5E2DC
    assert ANTHROPIC_THEME["accent"] == (200, 90, 50)             # Terracotta #C85A32
    assert ANTHROPIC_THEME["title"] == (26, 26, 26)               # Charcoal #1A1A1A
    assert ANTHROPIC_THEME["anti_pattern_bg"] == (255, 240, 238)  # Coral Tint #FFF0EE
    assert ANTHROPIC_THEME["anti_pattern_border"] == (224, 122, 95)
    assert ANTHROPIC_THEME["solution_bg"] == (238, 244, 255)      # Soft Blue #EEF4FF
    assert ANTHROPIC_THEME["solution_border"] == (74, 144, 226)


def test_render_pipeline_infographic():
    """Verify Architectural Pipeline / Funnel archetype."""
    job = create_job(source_kind="text", source_value="Pipeline test", options={})
    client = TestClient(images_app)

    layers = [
        {"name": "Pre-PR Verification", "desc": "Secondary subagent diff-checks and linters", "status": "VERIFIED"},
        {"name": "Multi-Agent AI Review", "desc": "Parallel domain verification panels scan context", "status": "GATE"},
        {"name": "Automated Security CI", "desc": "Hard invariant checks and deterministic scans", "status": "GATE"},
        {"name": "Risk-Based Approvals", "desc": "Low risk auto-merges, high risk flagged", "status": "AUTO-MERGE"},
        {"name": "Human-in-the-Loop Intent", "desc": "Human review reserved for architecture", "status": "CRITICAL"},
    ]

    resp = client.post(
        "/infographic",
        json={
            "job_id": job["id"],
            "index": 1,
            "type": "pipeline",
            "title": "7 Layers of Continuous Validation",
            "caption": "How Anthropic scales code review when AI writes 90% of the code",
            "layers": layers,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["type"] == "pipeline"
    img_path = Path(data["infographic_path"])
    assert img_path.exists()

    with Image.open(img_path) as img:
        assert img.width == 1200
        # Pipeline with 5 layers renders at 1200x675 or 1200x800
        assert img.height in [675, 800]
        # Background pixel should be Anthropic warm sand
        assert img.getpixel((10, 10))[:3] == (251, 249, 245)


def test_render_anti_pattern_vs_solution_infographic():
    """Verify Anti-Pattern vs. Solution comparative archetype."""
    job = create_job(source_kind="text", source_value="Contrast test", options={})
    client = TestClient(images_app)

    payload = {
        "job_id": job["id"],
        "index": 2,
        "type": "anti_pattern_vs_solution",
        "title": "Building Agents: When to Fold Subagents Into Your Main Loop",
        "caption": "Contrasting the multi-agent org-chart trap with a unified single-loop architecture",
        "anti_pattern": {
            "title": "Multi-Agent Harness: The Org-Chart Trap",
            "points": [
                "Telephone Game: Severe context loss across handoffs",
                "Frankenprompts: Conflicting instructions fighting for control",
                "Unmanaged Sprawl: Agent loops saturating tokens with 2x slower runtimes"
            ]
        },
        "solution": {
            "title": "Single Main Loop + Progressive Disclosure",
            "points": [
                "Unified Trajectory: Model writes and revises plan in 1 context",
                "Dynamic Skills Library: Loaded on-demand via SKILL.md",
                "Proven Velocity: Up to 2x faster execution with zero handoff drift"
            ]
        }
    }

    resp = client.post("/infographic", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["type"] == "anti_pattern_vs_solution"
    img_path = Path(data["infographic_path"])
    assert img_path.exists()

    with Image.open(img_path) as img:
        assert img.size == (1200, 675)
        assert img.getpixel((10, 10))[:3] == (251, 249, 245)


def test_render_decision_matrix_infographic():
    """Verify Decision Branch Matrix archetype."""
    job = create_job(source_kind="text", source_value="Decision test", options={})
    client = TestClient(images_app)

    payload = {
        "job_id": job["id"],
        "index": 3,
        "type": "decision_matrix",
        "title": "Decision Matrix: When Do Subagents Still Earn Their Keep?",
        "caption": "Retain separate subagents ONLY if one of these 3 conditions is met",
        "nodes": [
            {
                "question": "1. Fresh-Context Verification",
                "desc": "Does the task require preventing confirmation bias? (e.g. clean slate reviewer)",
                "yes_verdict": "Retain Subagent (Fresh Context)",
                "no_verdict": "Fold into Main Loop (Skill)"
            },
            {
                "question": "2. Genuinely Parallel Async Saturation",
                "desc": "Does the task genuinely saturate concurrent execution with independent timelines?",
                "yes_verdict": "Retain Subagent (Parallel Worker)",
                "no_verdict": "Fold into Main Loop (Tool)"
            },
            {
                "question": "3. Modular Security & Permission Boundaries",
                "desc": "Does the task require strict, isolated tool access or restricted credentials?",
                "yes_verdict": "Retain Subagent (Isolated Sandbox)",
                "no_verdict": "Fold into Main Loop (Inline)"
            }
        ]
    }

    resp = client.post("/infographic", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["type"] == "decision_matrix"
    img_path = Path(data["infographic_path"])
    assert img_path.exists()

    with Image.open(img_path) as img:
        assert img.size == (1200, 675)
        assert img.getpixel((10, 10))[:3] == (251, 249, 245)


def test_render_metrics_callout_infographic():
    """Verify Metrics & Key Takeaways archetype."""
    job = create_job(source_kind="text", source_value="Metrics test", options={})
    client = TestClient(images_app)

    payload = {
        "job_id": job["id"],
        "index": 4,
        "type": "metrics_callout",
        "title": "Scaling Code Review at AI Speed: Empirical Results",
        "caption": "Measuring velocity and quality improvements after automated loop consolidation",
        "metrics": [
            {"value": ">2x", "label": "Merged PR Velocity", "desc": "Double throughput over 4-month span"},
            {"value": "-40%", "label": "Code Reverts", "desc": "Reduction in rollbacks despite massive scale"},
            {"value": "90%", "label": "AI Code Generation", "desc": "Continuous validation for high volume"}
        ]
    }

    resp = client.post("/infographic", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["type"] == "metrics_callout"
    img_path = Path(data["infographic_path"])
    assert img_path.exists()

    with Image.open(img_path) as img:
        assert img.size == (1200, 675)
        assert img.getpixel((10, 10))[:3] == (251, 249, 245)


def test_direct_render_infographic_fallback_handling():
    """Test Python direct calls with empty payloads safely synthesize defaults."""
    job = create_job(source_kind="text", source_value="Direct test", options={})

    for infog_type in ["pipeline", "anti_pattern_vs_solution", "decision_matrix", "metrics_callout"]:
        path = render_infographic(
            job_id=job["id"],
            index=10,
            infog_type=infog_type,
            title="Fallback Architectural Test",
        )
        assert Path(path).exists()
        with Image.open(path) as img:
            assert img.width == 1200
