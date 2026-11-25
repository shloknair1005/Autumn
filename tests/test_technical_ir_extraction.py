import pytest
from services.ingestion.summarizer import _heuristic_summary, generate_executive_summary


def test_heuristic_summary_generates_all_technical_ir_fields():
    raw_text = """
    We migrated our core transactional architecture from a legacy PostgreSQL monolith to an Apache Kafka and PySpark streaming pipeline.
    The primary motivation was reducing end-to-end data processing latency from 45 minutes to sub-second (under 120ms).
    However, streaming state management in RocksDB introduces higher memory footprint and operational complexity.
    Our team established strict schema contracts with Protobuf to avoid upstream breaking changes.
    Key benchmarks showed 10x throughput scaling, handling up to 250k req/s at 99.99% uptime.
    """
    summary = _heuristic_summary(raw_text, topic="Streaming Migration")

    assert isinstance(summary, dict)
    assert "thesis" in summary and len(summary["thesis"]) > 10
    assert "takeaways" in summary and len(summary["takeaways"]) >= 1
    assert "pillars" in summary and len(summary["pillars"]) >= 2
    assert "metrics" in summary and len(summary["metrics"]) >= 1
    assert "flow" in summary and len(summary["flow"]) >= 3

    # New deep technical IR fields
    assert "contrarian_hook" in summary
    hook = summary["contrarian_hook"]
    assert isinstance(hook, dict) and "pre" in hook and "accent" in hook and "topic" in hook

    assert "paradigm_shift" in summary
    ps = summary["paradigm_shift"]
    assert isinstance(ps, dict) and "before_title" in ps and "after_title" in ps

    assert "technical_entities" in summary
    assert isinstance(summary["technical_entities"], list)
    assert len(summary["technical_entities"]) > 0

    assert "granular_milestones" in summary
    assert isinstance(summary["granular_milestones"], list)
    assert len(summary["granular_milestones"]) >= 3
    assert "phase" in summary["granular_milestones"][0]
    assert "title" in summary["granular_milestones"][0]

    assert "tradeoffs" in summary
    assert isinstance(summary["tradeoffs"], dict)
    assert "dimension" in summary["tradeoffs"]

    assert "code_anchor" in summary
    assert isinstance(summary["code_anchor"], dict)
    assert "language" in summary["code_anchor"]
    assert "code" in summary["code_anchor"]

    assert "comparison_dimensions" in summary
    assert isinstance(summary["comparison_dimensions"], list)
    assert len(summary["comparison_dimensions"]) >= 2


def test_generate_executive_summary_empty_fallback():
    summary = generate_executive_summary("", topic="Distributed Systems")
    assert isinstance(summary, dict)
    assert "thesis" in summary
    assert "paradigm_shift" in summary
    assert "technical_entities" in summary
