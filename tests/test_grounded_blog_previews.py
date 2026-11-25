"""Automated tests for rich, code-grounded blog preview mappers."""

import pytest
from services.svc_blog.preview_mapper import map_summary_to_blog_draft


@pytest.fixture
def sample_technical_summary():
    return {
        "thesis": "Transitioning from batch architectures to event-driven real-time pipelines eliminates downstream synchronization lag and scales throughput 10x.",
        "contrarian_hook": {
            "pre_hook": "STOP BUILDING",
            "focus_keyword": "BATCH DATA PIPELINES",
            "accent_hook": "MONOLITHIC",
        },
        "paradigm_shift": {
            "before_title": "PostgreSQL Batch ETL",
            "before_desc": "Nightly batch synchronization with cascading locking and 4-hour latency lag.",
            "after_title": "Kafka Streaming Mesh",
            "after_desc": "Continuous event-driven decoupling with sub-second p99 end-to-end latency.",
        },
        "technical_entities": ["Kafka", "PostgreSQL", "PySpark", "Redis"],
        "granular_milestones": [
            {
                "phase": "01",
                "title": "Schema Contract Audit",
                "desc": "Enforce strict Avro schema registries across producer boundaries.",
                "metric": "0 Breaking Changes",
            },
            {
                "phase": "02",
                "title": "Stream Mesh Ingestion",
                "desc": "Deploy partitioned consumer groups with backpressure monitoring.",
                "metric": "< 120ms Latency",
            },
        ],
        "tradeoffs": {
            "left": "Batch ETL simplicity vs extreme operational latency.",
            "right": "Streaming mesh throughput vs operational cluster complexity.",
            "tension": "Consistency under failure requires deterministic checkpointing.",
            "recommendation": "Decouple stateful sinks to enable replay without side-effects.",
        },
        "code_anchor": {
            "language": "python",
            "filename": "stream_processor.py",
            "snippet": "from kafka import KafkaConsumer\nconsumer = KafkaConsumer('telemetry', bootstrap_servers=['localhost:9092'])",
        },
        "comparison_dimensions": [
            {"dimension": "End-to-End Latency", "legacy": "4-6 Hours", "modern": "< 120ms p99"},
            {"dimension": "Resource Contention", "legacy": "Table-level lock saturation", "modern": "Zero-lock log partitioning"},
            {"dimension": "Failure Blast Radius", "legacy": "Total pipeline halting", "modern": "Isolated DLQ dead-letter routing"},
        ],
        "takeaways": [
            "Contract-First Ingestion: Never ingest unvalidated payloads directly into storage layers.",
            "Log-Structured Decoupling: Use append-only distributed event logs as single sources of truth.",
            "Distributed State Boundaries: Keep stateful transforms isolated behind deterministic checkpoints.",
            "Continuous Telemetry: Alert on consumer lag deltas rather than simple error counts.",
        ],
        "pillars": [
            {"title": "Event Ingress", "description": "High-throughput partitioned intake."},
            {"title": "Stateful Processing", "description": "Deterministic stream windows."},
        ],
        "metrics": ["< 120ms Latency", "10X Throughput", "99.999% SLA"],
        "flow": [
            "1. Avro Contract Ingestion",
            "2. Kafka Partition Routing",
            "3. PySpark Stream Processing",
            "4. Operational Verification",
        ],
    }


def test_classic_blog_has_rich_content_and_code_card(sample_technical_summary):
    res = map_summary_to_blog_draft(sample_technical_summary, template_id="classic", topic="Real-Time Streaming")
    draft = res["draft_data"]
    html_output = res["preview_html"]

    assert res["format"] == "blog"
    assert res["template_id"] == "classic"
    assert len(draft["sections"]) == 4

    # Code snippet present
    sec_code = draft["sections"][1]
    assert "code_snippet" in sec_code
    assert sec_code["code_snippet"]["filename"] == "stream_processor.py"
    assert sec_code["code_snippet"]["language"] == "python"
    assert "KafkaConsumer" in sec_code["code_snippet"]["code"]

    # Comparison table present
    sec_table = draft["sections"][2]
    assert "comparison_table" in sec_table
    assert len(sec_table["comparison_table"]["rows"]) == 3
    assert "End-to-End Latency" in sec_table["comparison_table"]["rows"][0][0]

    # Substantive content
    for sec in draft["sections"]:
        assert len(sec["content"]) > 100

    # HTML verification
    assert "code-card" in html_output
    assert "stream_processor.py" in html_output
    assert "editorial-table" in html_output
    assert "Kafka" in html_output
    assert "PostgreSQL" in html_output

    # No generic placeholders
    assert "Point 01" not in html_output
    assert "Concept 01" not in html_output
    assert "HOW TO MASTER" not in html_output


def test_how_to_blog_has_milestone_steps_and_code(sample_technical_summary):
    res = map_summary_to_blog_draft(sample_technical_summary, template_id="how_to", topic="Real-Time Streaming")
    draft = res["draft_data"]
    html_output = res["preview_html"]

    assert len(draft["sections"]) == 4
    assert "How to Architect" in draft["title"]
    assert "PHASE 01" in draft["sections"][0]["kicker"]
    assert "code_snippet" in draft["sections"][1]
    assert "comparison_table" in draft["sections"][2]
    assert "120ms Latency" in html_output


def test_listicle_blog_has_substantive_lessons_and_table(sample_technical_summary):
    res = map_summary_to_blog_draft(sample_technical_summary, template_id="listicle", topic="Real-Time Streaming")
    draft = res["draft_data"]
    html_output = res["preview_html"]

    assert len(draft["sections"]) == 5
    assert "LESSON 01" in draft["sections"][0]["kicker"]
    assert "code_snippet" in draft["sections"][1]
    assert "comparison_table" in draft["sections"][2]
    assert "Kafka" in html_output
