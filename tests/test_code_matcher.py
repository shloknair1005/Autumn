"""Unit tests for semantic AST-to-section code matcher."""

from services.svc_blog.code_matcher import (
    score_code_block_relevance,
    match_code_blocks_to_sections,
    _tokenize,
)


def test_tokenize():
    tokens = _tokenize("PipelineWorker and async_fetch_api_data")
    assert "pipeline" in tokens
    assert "worker" in tokens
    assert "fetch" in tokens
    assert "api" in tokens
    assert "data" in tokens
    assert "and" not in tokens  # Stopword


def test_score_code_block_relevance_matching():
    block = {
        "name": "PipelineWorker",
        "relative_path": "services/pipeline/worker.py",
        "docstring": "Asynchronous job dispatcher and worker pool manager.",
        "code": "def process_task(): pass\n" * 15,
        "line_count": 25,
    }

    # Highly relevant section
    high_score = score_code_block_relevance(
        block,
        heading="2. Implementing the Async Pipeline Worker Pool",
        topic="Event-Driven Microservices",
        body="This worker listens to the message queue and dispatches jobs.",
    )

    # Completely unrelated section
    low_score = score_code_block_relevance(
        block,
        heading="4. Long-Term Business Strategy and Executive Value",
        topic="Event-Driven Microservices",
        body="Measuring cost of ownership and cloud expenditure over 3 years.",
    )

    assert high_score > 30.0
    assert high_score > low_score


def test_match_code_blocks_to_sections():
    blocks = [
        {
            "name": "IngestionGateway",
            "language": "python",
            "relative_path": "src/gateway.py",
            "line_start": 12,
            "line_end": 35,
            "docstring": "Validates incoming HTTP requests.",
            "code": "class IngestionGateway:\n    def validate(self): pass",
            "line_count": 24,
        },
        {
            "name": "StateStoreManager",
            "language": "python",
            "relative_path": "src/state/manager.py",
            "line_start": 40,
            "line_end": 75,
            "docstring": "Decoupled state persistence layer.",
            "code": "class StateStoreManager:\n    def commit(self): pass",
            "line_count": 36,
        },
    ]

    sections = [
        {
            "heading": "1. Building the Ingestion Gateway Layer",
            "content": "Handles fast request validation.",
        },
        {
            "heading": "2. Decoupled State Storage Architecture",
            "content": "Persisting state transitions safely.",
        },
    ]

    matched = match_code_blocks_to_sections(
        sections=sections,
        indexed_blocks=blocks,
        repo_url="https://github.com/my-org/core-platform",
        branch="main",
        topic="Microservices",
    )

    assert len(matched) == 2

    # Section 1 matched IngestionGateway
    sec1_cs = matched[0]["code_snippet"]
    assert sec1_cs["is_synthetic"] is False
    assert sec1_cs["symbol_name"] == "IngestionGateway"
    assert sec1_cs["filename"] == "src/gateway.py"
    assert sec1_cs["line_start"] == 12
    assert "https://github.com/my-org/core-platform/blob/main/src/gateway.py#L12-L35" == sec1_cs["github_url"]

    # Section 2 matched StateStoreManager
    sec2_cs = matched[1]["code_snippet"]
    assert sec2_cs["is_synthetic"] is False
    assert sec2_cs["symbol_name"] == "StateStoreManager"
    assert sec2_cs["filename"] == "src/state/manager.py"
    assert "https://github.com/my-org/core-platform/blob/main/src/state/manager.py#L40-L75" == sec2_cs["github_url"]


def test_match_code_blocks_fallback_to_synthetic():
    sections = [
        {
            "heading": "1. Overview",
            "content": "Introductory remarks.",
            "code_snippet": {
                "language": "python",
                "filename": "mock.py",
                "code": "# synthetic",
            },
        }
    ]

    # No blocks provided
    matched = match_code_blocks_to_sections(
        sections=sections,
        indexed_blocks=[],
        repo_url="https://github.com/empty/repo",
    )

    # Should retain existing snippet as synthetic
    assert matched[0]["code_snippet"]["code"] == "# synthetic"
    assert "github_url" not in matched[0]["code_snippet"]
