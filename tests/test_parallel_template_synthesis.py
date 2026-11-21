"""Tests for eager parallel multi-template orchestration engine (Phase 43)."""

from fastapi.testclient import TestClient
import pytest

from services.gateway.main import app as gateway_app
from services.orchestrator.graph import synthesize_all_templates_parallel
from shared.queries_content import (
    get_template_draft,
    list_template_drafts,
    save_template_draft,
    select_template_draft,
)
from shared.queries_jobs import create_job, get_job


@pytest.fixture
def gateway_client():
    return TestClient(gateway_app)


def test_template_drafts_db_crud():
    """Verify database CRUD operations and conflict handling for template_drafts."""
    job = create_job(
        source_kind="text",
        source_value="Kafka vs RabbitMQ architecture comparison",
        options={"topic": "Message Queues"},
    )
    job_id = job["id"]

    # 1. Save candidate draft
    saved = save_template_draft(
        job_id=job_id,
        format_type="carousel",
        template_id="bold_editorial",
        draft_data={"title": "Why Kafka Outscales RabbitMQ", "slides": [{"title": "Scale", "bullets": ["1M msg/sec"]}]},
        preview_html="<div class='slide'>Scale</div>",
        is_selected=False,
    )
    assert saved["job_id"] == job_id
    assert saved["format"] == "carousel"
    assert saved["template_id"] == "bold_editorial"

    # 2. Get candidate draft
    fetched = get_template_draft(job_id, "carousel", "bold_editorial")
    assert fetched is not None
    assert fetched["draft_data"]["title"] == "Why Kafka Outscales RabbitMQ"
    assert "Scale" in fetched["preview_html"]
    assert fetched["is_selected"] is False

    # 3. Update existing draft on conflict
    save_template_draft(
        job_id=job_id,
        format_type="carousel",
        template_id="bold_editorial",
        draft_data={"title": "Updated Title", "slides": []},
        preview_html="<div class='slide'>Updated</div>",
    )
    updated = get_template_draft(job_id, "carousel", "bold_editorial")
    assert updated["draft_data"]["title"] == "Updated Title"

    # 4. Select draft
    select_template_draft(job_id, "carousel", "bold_editorial")
    selected = get_template_draft(job_id, "carousel", "bold_editorial")
    assert selected["is_selected"] is True

    # 5. List drafts
    drafts = list_template_drafts(job_id)
    assert len(drafts) >= 1
    assert drafts[0]["template_id"] == "bold_editorial"


def test_gateway_drafts_api(gateway_client: TestClient):
    """Verify Gateway GET /api/jobs/{job_id}/drafts endpoint."""
    job = create_job(
        source_kind="text",
        source_value="Understanding Zero-Knowledge Proofs in 2026",
        options={"topic": "ZKP"},
    )
    job_id = job["id"]

    # Save a blog and a carousel draft
    save_template_draft(
        job_id=job_id,
        format_type="blog",
        template_id="classic",
        draft_data={"title": "ZKP Explained"},
        preview_html="<article>ZKP Explained</article>",
    )
    save_template_draft(
        job_id=job_id,
        format_type="carousel",
        template_id="one_pager",
        draft_data={"title": "ZKP Architecture One-Pager"},
        preview_html="<div class='one-pager'>ZKP</div>",
    )

    resp = gateway_client.get(f"/api/jobs/{job_id}/drafts")
    assert resp.status_code == 200
    data = resp.json()
    assert data["job_id"] == job_id
    drafts = data["drafts"]
    assert len(drafts) == 2
    templates = {d["template_id"] for d in drafts}
    assert "classic" in templates
    assert "one_pager" in templates


def test_gateway_precompute_trigger(gateway_client: TestClient):
    """Verify Gateway POST /api/jobs/{job_id}/precompute endpoint."""
    job = create_job(
        source_kind="text",
        source_value="High-Performance Microservices Design",
        options={"topic": "Microservices"},
    )
    job_id = job["id"]

    resp = gateway_client.post(f"/api/jobs/{job_id}/precompute")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "precomputing"


def test_parallel_orchestrator_synthesis_flow():
    """Verify orchestrator parallel fan-out and draft database population."""
    job = create_job(
        source_kind="text",
        source_value=(
            "Autonomous Agents in Distributed Computing.\n"
            "Key architectures include consensus engines, state machines, and RPC meshes.\n"
            "Performance targets: 10k ops/sec and 99.99% uptime."
        ),
        options={"topic": "Autonomous Agents"},
    )
    job_id = job["id"]

    # Run parallel synthesis
    summary = synthesize_all_templates_parallel(job_id)
    assert summary["saved_count"] > 0
    assert summary["blog_count"] > 0
    assert summary["carousel_count"] > 0

    # Verify drafts in DB
    drafts = list_template_drafts(job_id)
    assert len(drafts) >= summary["saved_count"]

    # Verify preview HTML is present and non-empty for all drafts
    for d in drafts:
        assert isinstance(d["preview_html"], str)
        assert len(d["preview_html"]) > 0

    # Verify job options reflect drafts_ready
    updated_job = get_job(job_id)
    assert updated_job["options"].get("drafts_ready") is True
