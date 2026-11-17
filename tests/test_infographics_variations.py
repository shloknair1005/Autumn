"""Unit and API tests for Modern Data 101 systems infographic variations (Phase 23)."""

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


def test_render_layered_architecture_infographic():
    """Verify layered architecture stack renders high-res diagram with component chips."""
    job = create_job(source_kind="text", source_value="Architecture stack test", options={})
    tiers = [
        {
            "name": "Cognitive & Context Layer",
            "role": "Where meaning is defined & capabilities are typed",
            "badge": "SEMANTIC PLANE",
            "components": ["Typed Tools", "Ground-Truth Resources", "Prompt Templates", "Schema Contracts"],
        },
        {
            "name": "Protocol & Orchestration Boundary",
            "role": "Standardized interaction surface & dynamic discovery",
            "badge": "INTEROP INTERFACE",
            "components": ["JSON-RPC Handshake", "Capability Negotiation", "State Synchronizer"],
        },
        {
            "name": "Transport & Infrastructure Layer",
            "role": "Where authentication, network channels, and security reside",
            "badge": "PHYSICAL PIPE",
            "components": ["HTTP / SSE", "Stdio Pipes", "TLS / OAuth2", "Audit Logging"],
        },
    ]

    out_path = render_infographic(
        job_id=job["id"],
        index=1,
        infog_type="layered_architecture",
        title="Decoupling Semantics from Transport in Modern AI Systems",
        caption="Context meaning is typed and discoverable; transport pipes are interchangeable.",
        tiers=tiers,
    )

    p = Path(out_path)
    assert p.exists()
    assert p.stat().st_size > 1000
    with Image.open(str(p)) as img:
        img.verify()
        assert img.size[0] == 1200
        assert img.size[1] == 675


def test_render_layered_architecture_dynamic_height_4_tiers():
    """Verify layered architecture with 4 tiers dynamically expands to 800px."""
    job = create_job(source_kind="text", source_value="4 tier test", options={})
    tiers = [
        {"name": "Layer 1", "role": "Interaction", "badge": "PLANE 1", "components": ["A", "B"]},
        {"name": "Layer 2", "role": "Semantic", "badge": "PLANE 2", "components": ["C", "D"]},
        {"name": "Layer 3", "role": "Storage", "badge": "PLANE 3", "components": ["E", "F"]},
        {"name": "Layer 4", "role": "Compute", "badge": "PLANE 4", "components": ["G", "H"]},
    ]
    out_path = render_infographic(
        job_id=job["id"],
        index=2,
        infog_type="layered_architecture",
        title="4-Tier Full Platform Stack",
        tiers=tiers,
    )
    p = Path(out_path)
    assert p.exists()
    with Image.open(str(p)) as img:
        assert img.size == (1200, 800)


def test_render_flywheel_loop_infographic():
    """Verify closed continuous feedback flywheel loop renders correctly."""
    job = create_job(source_kind="text", source_value="Flywheel test", options={})
    nodes = [
        {"step": "01", "name": "Governed Asset Production", "desc": "Typed data products with versioned contracts"},
        {"step": "02", "name": "Contextual Grounding", "desc": "Real-time context and resource discovery via MCP"},
        {"step": "03", "name": "Autonomous Execution", "desc": "Agentic tool invocation and decision trajectories"},
        {"step": "04", "name": "Evaluation & Telemetry", "desc": "Execution auditing, feedback capture, and continuous platform refinement"},
    ]

    out_path = render_infographic(
        job_id=job["id"],
        index=3,
        infog_type="flywheel_loop",
        title="The Architectural Interlock: MCP + DDP",
        caption="Closing the loop between governed production and intelligence-driven operations.",
        nodes=nodes,
        center_label="THE INTERLOCK\nFEEDBACK LOOP",
    )

    p = Path(out_path)
    assert p.exists()
    assert p.stat().st_size > 1000
    with Image.open(str(p)) as img:
        img.verify()
        assert img.size == (1200, 675)


def test_render_primitives_grid_infographic():
    """Verify 3 orthogonal architectural pillars with foundation substrate render correctly."""
    job = create_job(source_kind="text", source_value="Pillars test", options={})
    pillars = [
        {
            "pill": "ACTION SURFACE",
            "title": "1. Tools (Verbs)",
            "subtitle": "Executable capabilities that affect the external world",
            "items": ["Database mutations", "External API requests", "Subagent task spawning"],
        },
        {
            "pill": "GROUND TRUTH",
            "title": "2. Resources (Nouns)",
            "subtitle": "Passive read-only contextual ground truth",
            "items": ["Schema definitions", "System telemetry logs", "Knowledge base vaults"],
        },
        {
            "pill": "WORKFLOWS",
            "title": "3. Prompts (Guides)",
            "subtitle": "Structured intent guiding tool composition",
            "items": ["Reflection loops", "Dynamic Skills indexes", "Security policy constraints"],
        },
    ]

    out_path = render_infographic(
        job_id=job["id"],
        index=4,
        infog_type="primitives_grid",
        title="The Three Primitives of AI Interaction",
        caption="AI systems can only read, act, or be guided.",
        pillars=pillars,
        foundation_label="⚡  UNIFIED COMPOSABILITY & PROTOCOL SURFACE",
    )

    p = Path(out_path)
    assert p.exists()
    assert p.stat().st_size > 1000
    with Image.open(str(p)) as img:
        img.verify()
        assert img.size == (1200, 675)


def test_render_hub_and_spoke_infographic():
    """Verify hub-and-spoke topology eliminating point-to-point chaos renders correctly."""
    job = create_job(source_kind="text", source_value="Topology test", options={})
    inputs = [
        {"name": "Production Databases", "type": "SQL / Warehouses"},
        {"name": "REST & Microservice APIs", "type": "Network Services"},
        {"name": "Local Files & Vaults", "type": "Knowledge Repos"},
    ]
    hub = {
        "title": "MODEL CONTEXT PROTOCOL (MCP)",
        "subtitle": "Decoupled Semantic Surface",
        "badge": "UNIFIED PROTOCOL HUB",
    }
    outputs = [
        {"name": "Autonomous Agents", "type": "Execution Trajectories"},
        {"name": "BI & Analytics Panels", "type": "Human Decision Panels"},
        {"name": "Scheduled Pipelines", "type": "Automation Jobs"},
    ]

    out_path = render_infographic(
        job_id=job["id"],
        index=5,
        infog_type="hub_and_spoke",
        title="Removing Complexity: Central Protocol vs. Point-to-Point Chaos",
        caption="Standardizing interfaces reduces integration complexity.",
        inputs=inputs,
        hub=hub,
        outputs=outputs,
    )

    p = Path(out_path)
    assert p.exists()
    assert p.stat().st_size > 1000
    with Image.open(str(p)) as img:
        img.verify()
        assert img.size == (1200, 675)


def test_render_evolution_roadmap_infographic():
    """Verify linear organizational shift roadmap renders correctly."""
    job = create_job(source_kind="text", source_value="Evolution test", options={})
    stages = [
        {"phase": "PHASE 01", "title": "Fragile Pipelines", "desc": "Brittle point-to-point ETL with unmanaged context drift", "tag": "LEGACY", "status": "warning"},
        {"phase": "PHASE 02", "title": "Data Products", "desc": "Bounded, reusable economic units unified by outcome", "tag": "PURPOSE UNITS", "status": "neutral"},
        {"phase": "PHASE 03", "title": "Developer Platform", "desc": "Industrialized production, cataloging, and security gates", "tag": "GOVERNED", "status": "neutral"},
        {"phase": "PHASE 04", "title": "Programmable Surfaces", "desc": "Autonomous agents reasoning over standardized protocols", "tag": "AUTONOMOUS", "status": "success"},
    ]

    out_path = render_infographic(
        job_id=job["id"],
        index=6,
        infog_type="evolution_roadmap",
        title="The Organizational Shift to Composable Intelligence",
        caption="How enterprise architectures evolve from point-to-point pipelines to programmable intelligence.",
        stages=stages,
    )

    p = Path(out_path)
    assert p.exists()
    assert p.stat().st_size > 1000
    with Image.open(str(p)) as img:
        img.verify()
        assert img.size == (1200, 675)


def test_render_quadrant_matrix_infographic():
    """Verify 2x2 positioning matrix comparing autonomy vs governance renders correctly."""
    job = create_job(source_kind="text", source_value="Quadrant test", options={})
    quadrants = {
        "top_right": {"title": "Composable Intelligence", "desc": "Typed MCP contracts, bounded agent execution, continuous feedback", "recommended": True},
        "top_left": {"title": "Rigid Automation", "desc": "Hardcoded rules, deterministic scripts, low runtime flexibility"},
        "bottom_right": {"title": "Point-to-Point Chaos", "desc": "Unbounded subagent sprawl, context degradation, security risks"},
        "bottom_left": {"title": "Fragile Ad-hoc Work", "desc": "Manual copy-paste, siloed spreadsheets, high human toil"},
    }
    x_axis = {"low": "Static / Deterministic", "high": "Autonomous / Agentic"}
    y_axis = {"low": "Ungoverned / Ad-hoc", "high": "Strictly Governed & Typed"}

    out_path = render_infographic(
        job_id=job["id"],
        index=7,
        infog_type="quadrant_matrix",
        title="Architectural Positioning: Governance vs. Autonomy",
        caption="True scale requires high governance coupled with high autonomy.",
        quadrants=quadrants,
        x_axis=x_axis,
        y_axis=y_axis,
    )

    p = Path(out_path)
    assert p.exists()
    assert p.stat().st_size > 1000
    with Image.open(str(p)) as img:
        img.verify()
        assert img.size == (1200, 675)


def test_api_endpoint_all_new_variations():
    """Verify POST /infographic endpoint accepts and renders all 6 new archetypes."""
    job = create_job(source_kind="text", source_value="API test", options={})
    client = TestClient(images_app)

    new_archetypes = [
        "layered_architecture",
        "flywheel_loop",
        "primitives_grid",
        "hub_and_spoke",
        "evolution_roadmap",
        "quadrant_matrix",
    ]

    for idx, infog_type in enumerate(new_archetypes, start=10):
        resp = client.post(
            "/infographic",
            json={
                "job_id": job["id"],
                "index": idx,
                "type": infog_type,
                "title": f"Test {infog_type.replace('_', ' ').title()}",
                "caption": "Verification via API client",
            },
        )
        assert resp.status_code == 200, f"Failed for {infog_type}: {resp.text}"
        data = resp.json()
        assert data["type"] == infog_type
        assert Path(data["infographic_path"]).exists()


def test_fallback_rendering_with_empty_data():
    """Verify all 6 new archetypes cleanly render fallback defaults when fields are omitted."""
    job = create_job(source_kind="text", source_value="Fallback test", options={})

    new_archetypes = [
        "layered_architecture",
        "flywheel_loop",
        "primitives_grid",
        "hub_and_spoke",
        "evolution_roadmap",
        "quadrant_matrix",
    ]

    for idx, infog_type in enumerate(new_archetypes, start=20):
        # Pass minimal arguments with no specialized fields
        out_path = render_infographic(
            job_id=job["id"],
            index=idx,
            infog_type=infog_type,
            title=f"Minimal {infog_type}",
            caption="Testing fallback synthesis",
        )
        assert Path(out_path).exists()
        with Image.open(out_path) as img:
            img.verify()
