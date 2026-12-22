"""Verification suite for Zero-Truncation One-Pager Carousel Rendering (Phases 99-100)."""

from __future__ import annotations

from services.svc_carousel.html_generator import (
    _render_one_pager_anti_pattern_playbook,
    _render_one_pager_decision_matrix,
    _render_one_pager_dual,
    _render_one_pager_stack_architecture,
    _render_one_pager_system_topology,
)


def _assert_no_truncation(html: str, expected_phrases: list[str]) -> None:
    assert "truncate" not in html, "Found 'truncate' class in One-Pager HTML"
    assert "line-clamp-" not in html, "Found 'line-clamp-' class in One-Pager HTML"
    for phrase in expected_phrases:
        assert phrase in html, f"Expected full phrase missing: {phrase}"


def test_system_topology_no_truncation():
    slide = {
        "title": "Why Row-Based Data Fails at Analytical Scale",
        "subtitle": "Apache Parquet decouples schema from storage, enabling O(1) metadata access and massive compression for modern data lakes.",
        "scale_kpis": [{"badge": "EFFICIENCY", "metric": "30-50%", "label": "Compression Ratio"}],
        "topology_steps": [
            {
                "tier": "INGEST LAYER",
                "name": "Columnar Writer",
                "proto": "Binary",
                "desc": "Serializes data column-by-column into compact row groups for vectorized analytical scans.",
            }
        ],
        "bottlenecks_and_fixes": [
            {
                "bottleneck": "Row-Wide Write Overhead",
                "fix": "Columnar segmentation isolates changes to specific attributes without rewriting entire records.",
            }
        ],
        "footer_takeaway": "Parquet is not just a file format; it is a system-level optimization for analytical workloads.",
    }
    html = _render_one_pager_system_topology(slide, "AUTUMN • STRATEGY", "AUTUMN ARCHITECTURE SERIES", {})
    _assert_no_truncation(
        html,
        [
            "vectorized analytical scans.",
            "without rewriting entire records.",
            "system-level optimization for analytical workloads.",
        ],
    )


def test_comparison_no_truncation():
    slide = {
        "title": "Row vs Columnar Storage",
        "subtitle": "Choosing the right physical layout prevents full-table scans on analytical dashboards.",
        "left_paradigm": {"name": "Row Store", "nodes": ["Point Lookups"]},
        "right_paradigm": {"name": "Columnar Store", "nodes": ["Analytical Aggregations"]},
        "breakdown_cards": [
            {
                "kicker": "SCAN COST",
                "title": "Projection Pushdown",
                "desc": "Reads only the requested columns instead of deserializing every unused attribute.",
            }
        ],
        "footer_takeaway": "Match storage layout to query access patterns.",
    }
    html = _render_one_pager_dual(slide, "AUTUMN", "AUTUMN SERIES", {})
    _assert_no_truncation(
        html,
        ["Analytical Aggregations", "every unused attribute.", "Match storage layout to query access patterns."],
    )


def test_stack_architecture_no_truncation():
    slide = {
        "title": "4-Tier Platform Stack",
        "subtitle": "Decoupled layers keep ingestion resilient under traffic spikes.",
        "tiers": [
            {
                "name": "Compute Tier",
                "role": "Stateless query workers",
                "proto": "gRPC",
                "components": ["QueryPlanner", "VectorEngine"],
            }
        ],
        "side_summary": {"heading": "KEY RULES", "bullets": ["Zero shared mutable state between stateless workers and object storage."]},
        "footer_takeaway": "Decoupling compute from storage enables independent scaling.",
    }
    html = _render_one_pager_stack_architecture(slide, "AUTUMN", "AUTUMN SERIES", {})
    _assert_no_truncation(html, ["stateless workers and object storage.", "independent scaling."])


def test_decision_matrix_no_truncation():
    slide = {
        "title": "Engine Selection Matrix",
        "subtitle": "Evaluate latency SLAs and concurrency before picking an execution engine.",
        "quadrant": {"items": [{"name": "Interactive BI", "desc": "Sub-second dashboards"}]},
        "comparison_table": [{"criterion": "Concurrency", "option_a": "High parallel readers", "option_b": "Single-writer batch"}],
        "rule_box": {"title": "RULE", "rule": "Use columnar engines whenever queries aggregate across millions of rows."},
        "footer_takeaway": "Benchmark with realistic concurrency before committing.",
    }
    html = _render_one_pager_decision_matrix(slide, "AUTUMN", "AUTUMN SERIES", {})
    _assert_no_truncation(html, ["across millions of rows.", "Benchmark with realistic concurrency"])


def test_anti_pattern_playbook_no_truncation():
    slide = {
        "title": "Production Reliability Playbook",
        "subtitle": "Guardrails that prevent cascading failures in distributed pipelines.",
        "anti_patterns": [{"title": "Unbounded Retries", "danger": "Amplifies downstream overload during partial brownouts."}],
        "best_practices": [{"title": "Jittered Backoff", "solution": "Spread retry storms evenly across recovery windows."}],
        "footer_takeaway": "Treat every network call as potentially slow or unreachable.",
    }
    html = _render_one_pager_anti_pattern_playbook(slide, "AUTUMN", "AUTUMN SERIES", {})
    _assert_no_truncation(html, ["during partial brownouts.", "across recovery windows."])
