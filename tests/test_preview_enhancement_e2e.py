"""End-to-end integration and regression tests for the enriched preview system (Phase 62)."""

import pytest
from fastapi.testclient import TestClient

from services.gateway.main import app as gateway_app
from services.orchestrator.graph import synthesize_all_templates_parallel
from shared.queries_content import (
    get_template_draft,
    list_template_drafts,
    save_template_draft,
    select_template_draft,
)
from shared.queries_jobs import create_job, get_job, update_job_transcript


@pytest.fixture
def gateway_client():
    return TestClient(gateway_app)


def test_preview_enhancement_e2e_intake_to_precompute(gateway_client):
    """Verify that intake of technical text produces 9 fully enriched candidate drafts with 0ms switching."""
    tech_text = """
    Architectural Shift: Modernizing from PostgreSQL Batch ETL to Apache Kafka Real-Time Streaming Mesh.
    
    Nightly batch extraction on PostgreSQL created 4-hour synchronization latency and table lock contention.
    Transitioning to Apache Kafka event logs enables continuous sub-second streaming with < 120ms p99 latency.
    
    ```python
    # Kafka Stream Ingress Consumer
    from kafka import KafkaConsumer
    consumer = KafkaConsumer('telemetry_events', bootstrap_servers=['kafka-broker:9092'])
    for message in consumer:
        process_event(message.value)
    ```

    Key Milestones:
    1. Schema Contract Registry: Enforce Avro contracts across producer boundaries (0 Breaking Changes).
    2. Partition Routing: Deploy consumer groups with backpressure isolation (< 120ms Latency).
    3. Production Verification: Scaled stream ingestion to 10X Throughput with 99.999% SLA.

    Tradeoffs:
    Batch ETL simplicity vs extreme operational latency. Streaming mesh throughput vs operational cluster complexity.
    Decouple stateful sinks to enable replay without side-effects on active producers.
    """

    # 1. Create Job with technical text
    job = create_job(
        source_kind="text",
        source_value=tech_text,
        options={"topic": "Real-Time Streaming Mesh"},
    )
    job_id = job["id"]
    update_job_transcript(job_id, tech_text, ["pasted_text"])

    # 2. Run parallel synthesis (in-process fallback executes deterministically)
    res = synthesize_all_templates_parallel(job_id)
    assert res["saved_count"] == 9
    assert res["blog_count"] == 3
    assert res["carousel_count"] == 6

    # 3. Retrieve all candidate drafts via Gateway API
    api_resp = gateway_client.get(f"/api/jobs/{job_id}/drafts")
    assert api_resp.status_code == 200
    drafts = api_resp.json().get("drafts", [])
    assert len(drafts) == 9

    # 4. Check domain-grounding across all 9 drafts
    banned_placeholders = ["HOW TO MASTER", "Point 01", "Concept 01", "Legacy Stack"]
    
    templates_found = set()
    for d in drafts:
        t_id = d["template_id"]
        fmt = d["format"]
        templates_found.add((fmt, t_id))
        
        preview_html = d["preview_html"]
        assert preview_html, f"Preview HTML empty for {fmt}:{t_id}"
        
        # Ensure no generic placeholders leaked into preview
        for banned in banned_placeholders:
            assert banned not in preview_html, f"Found banned placeholder '{banned}' in {fmt}:{t_id}"

        # Ensure domain entity or metric is grounded in preview HTML
        has_domain_term = (
            "Kafka" in preview_html or
            "PostgreSQL" in preview_html or
            "Streaming" in preview_html or
            "120ms" in preview_html
        )
        assert has_domain_term, f"Draft {fmt}:{t_id} missing domain grounding"

    expected_templates = {
        ("carousel", "bold_editorial"),
        ("carousel", "one_pager"),
        ("carousel", "visual_infographic"),
        ("carousel", "classic"),
        ("carousel", "listicle"),
        ("carousel", "story"),
        ("blog", "classic"),
        ("blog", "how_to"),
        ("blog", "listicle"),
    }
    assert templates_found == expected_templates

    # 5. Verify In-Studio Edit Mode: Edit and save a draft
    bold_draft = get_template_draft(job_id, "carousel", "bold_editorial")
    assert bold_draft is not None
    updated_data = dict(bold_draft["draft_data"])
    updated_data["title"] = "CUSTOM EDITED: Zero-Lock Kafka Streaming Architecture"
    
    save_template_draft(
        job_id=job_id,
        format_type="carousel",
        template_id="bold_editorial",
        draft_data=updated_data,
        preview_html=bold_draft["preview_html"],
    )
    refetched = get_template_draft(job_id, "carousel", "bold_editorial")
    assert refetched["draft_data"]["title"] == "CUSTOM EDITED: Zero-Lock Kafka Streaming Architecture"

    # 6. Verify Template Selection & Finalization
    finalize_resp = gateway_client.post(
        f"/api/jobs/{job_id}/finalize",
        json={"format": "carousel", "template_id": "bold_editorial"},
    )
    assert finalize_resp.status_code == 200
    selected_draft = get_template_draft(job_id, "carousel", "bold_editorial")
    assert selected_draft["is_selected"] is True
