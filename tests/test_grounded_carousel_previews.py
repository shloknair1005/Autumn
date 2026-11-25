import pytest
from services.svc_carousel.preview_mapper import (
    map_summary_to_bold_editorial,
    map_summary_to_one_pager,
    map_summary_to_visual_infographic,
    map_summary_to_standard_carousel,
    map_summary_to_carousel_draft,
)


@pytest.fixture
def sample_technical_summary():
    return {
        "thesis": "Migrating from synchronous PostgreSQL batch queries to an asynchronous Kafka event mesh eliminated data lag.",
        "contrarian_hook": {
            "pre": "STOP BUILDING",
            "accent": "MONOLITHIC",
            "topic": "BATCH DATA PIPELINES",
        },
        "paradigm_shift": {
            "before_title": "PostgreSQL Batch ETL",
            "before_desc": "Multi-hour batch lag and table lock contention.",
            "after_title": "Kafka Streaming Mesh",
            "after_desc": "Sub-second event propagation with RocksDB state stores.",
        },
        "technical_entities": ["Apache Kafka", "PySpark", "PostgreSQL", "RocksDB", "Protobuf", "gRPC"],
        "takeaways": [
            "Decouple stream ingestion from downstream transformation sinks.",
            "Enforce strict Protobuf schema contracts to prevent silent breakages.",
            "Utilize RocksDB checkpointing for zero-data-loss failover.",
            "Monitor consumer lag and partition skew over raw CPU usage.",
        ],
        "pillars": [
            {"title": "Kafka Ingress Buffer", "description": "High-throughput durable commit log isolating transient producer spikes."},
            {"title": "PySpark Streaming Core", "description": "Stateless micro-batch transformation with idempotent write semantics."},
            {"title": "RocksDB State Layer", "description": "Local embedded key-value store enabling low-latency window aggregations."},
        ],
        "granular_milestones": [
            {"phase": "01", "title": "Schema Contract Audit", "desc": "Define strict Protobuf schemas across all producer services.", "metric": "0 Breaking Changes"},
            {"phase": "02", "title": "Kafka Cluster Provisioning", "desc": "Configure 3-broker replication with rack-aware partition assignment.", "metric": "99.999% Uptime"},
            {"phase": "03", "title": "PySpark Engine Tuning", "desc": "Tune trigger intervals and checkpoint directories on NVMe storage.", "metric": "< 120ms P99 Latency"},
            {"phase": "04", "title": "Cutover & Telemetry", "desc": "Route production traffic and monitor consumer group offset lag.", "metric": "250k req/s"},
        ],
        "tradeoffs": {
            "dimension": "Latency vs Operational Overhead",
            "left": "Batch Processing: Simple operations, high multi-hour latency.",
            "right": "Stream Processing: Sub-second SLA, complex state management.",
            "recommendation": "Adopt structured streaming with automated checkpoint recovery.",
        },
        "code_anchor": {
            "language": "python",
            "filename": "kafka_stream_consumer.py",
            "code": "df = spark.readStream.format('kafka').option('kafka.bootstrap.servers', 'broker:9092').load()",
        },
        "comparison_dimensions": [
            {"criterion": "End-to-End Latency", "legacy": "45 Minutes", "target": "< 120ms (P99)"},
            {"criterion": "State Management", "legacy": "Shared Database", "target": "Local RocksDB Checkpoint"},
            {"criterion": "Throughput Capacity", "legacy": "10k records/sec", "target": "250k records/sec"},
            {"criterion": "Schema Governance", "legacy": "Ad-hoc JSON", "target": "Strict Protobuf Contracts"},
        ],
        "metrics": ["< 120ms Latency", "250k req/s", "99.999% Uptime"],
        "flow": [
            "1. Schema Contract Audit",
            "2. Kafka Cluster Ingress",
            "3. PySpark Stream Processing",
            "4. Operational Verification",
        ],
    }


def test_bold_editorial_has_no_generic_placeholders(sample_technical_summary):
    deck = map_summary_to_bold_editorial(sample_technical_summary, topic="Real-Time Streaming")
    slides = deck["slides"]
    
    # Slide 1: Hook
    assert slides[0]["headline_pre"] == "STOP BUILDING"
    assert slides[0]["headline_accent"] == "MONOLITHIC"
    assert "BATCH DATA PIPELINES" in slides[0]["boxed_keyword"]

    # Slide 2: Milestones
    assert slides[1]["milestones"][0]["title"] == "Schema Contract Audit"
    assert "0 Breaking Changes" in slides[1]["milestones"][0]["desc"] or "0 Breaking Changes" in str(slides[1]["milestones"][0])

    # Ensure no generic "HOW TO MASTER"
    deck_str = str(deck)
    assert "HOW TO MASTER" not in deck_str
    assert "Concept 01" not in deck_str


def test_one_pager_has_no_generic_placeholders(sample_technical_summary):
    deck = map_summary_to_one_pager(sample_technical_summary, topic="Real-Time Streaming")
    master_slide = deck["slides"][0]

    assert master_slide["left_paradigm"]["title"] == "PostgreSQL Batch ETL"
    assert master_slide["right_paradigm"]["title"] == "Kafka Streaming Mesh"
    assert "Concept 01" not in str(deck)
    assert "Legacy Stack" not in str(deck)


def test_visual_infographic_has_domain_metrics(sample_technical_summary):
    deck = map_summary_to_visual_infographic(sample_technical_summary, topic="Real-Time Streaming")
    assert "< 120ms Latency" in str(deck)
    assert "Kafka Ingress Buffer" in str(deck) or "Apache Kafka" in str(deck)


def test_standard_carousel_templates_grounded(sample_technical_summary):
    for t_id in ["classic", "listicle", "story"]:
        draft = map_summary_to_carousel_draft(sample_technical_summary, template_id=t_id, topic="Real-Time Streaming")
        assert draft["preview_html"]
        assert "Point 01" not in str(draft["draft_data"])
        assert "Point 02" not in str(draft["draft_data"])
        assert "Kafka" in draft["preview_html"] or "PostgreSQL" in draft["preview_html"]
