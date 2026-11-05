"""Tests for ingestion service, text/file/topic parsing, and orchestrator integration."""

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from shared.db import apply_migrations, connect
from shared.queries_jobs import create_job, get_job
from services.ingestion.main import app as ingestion_app
from services.ingestion.source import clean_subtitle_text, parse_file, parse_text
from services.gateway.main import app as gateway_app
from services.orchestrator.graph import run_job


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.commit()
    conn.close()
    yield


def test_clean_subtitle_text():
    srt_content = """1
00:00:01,000 --> 00:00:04,000
Welcome to Autumn.

2
00:00:04,500 --> 00:00:08,000
This is a modern <i>content repurposing</i> engine.
"""
    cleaned = clean_subtitle_text(srt_content)
    assert cleaned == "Welcome to Autumn. This is a modern content repurposing engine."


def test_parse_file_srt():
    with tempfile.NamedTemporaryFile("w", suffix=".srt", delete=False, encoding="utf-8") as f:
        f.write("1\n00:00:00,000 --> 00:00:02,000\nHello world!\n")
        tmp_name = f.name

    try:
        parsed = parse_file(tmp_name)
        assert parsed == "Hello world!"
    finally:
        Path(tmp_name).unlink(missing_ok=True)


def test_ingestion_api_text_job():
    job = create_job(source_kind="text", source_value="Pasted blog draft text.", options={})
    client = TestClient(ingestion_app)

    resp = client.post("/ingest", json={"job_id": job["id"]})
    assert resp.status_code == 200
    data = resp.json()
    assert data["transcript"] == "Pasted blog draft text."

    updated = get_job(job["id"])
    assert updated["transcript"] == "Pasted blog draft text."


@patch("services.ingestion.search.DDGS")
def test_ingestion_api_topic_job(mock_ddgs_cls):
    mock_instance = MagicMock()
    mock_instance.__enter__.return_value = mock_instance
    mock_instance.text.return_value = [
        {"title": "Agentic AI 2026", "body": "Overview of autonomous agent workflows.", "href": "https://example.com/1"},
        {"title": "LangGraph in Production", "body": "How to orchestrate stateful LLM apps.", "href": "https://example.com/2"},
        {"title": "Microservices with Python", "body": "Designing clean event-driven services.", "href": "https://example.com/3"},
    ]
    mock_ddgs_cls.return_value = mock_instance

    job = create_job(source_kind="topic", source_value="AI workflows", options={})
    client = TestClient(ingestion_app)

    resp = client.post("/ingest", json={"job_id": job["id"]})
    assert resp.status_code == 200
    data = resp.json()
    assert "Agentic AI 2026" in data["transcript"]
    assert len(data["sources"]) == 3
    assert "https://example.com/1" in data["sources"]

    updated = get_job(job["id"])
    assert updated["transcript"] != ""
    assert len(updated["sources"]) == 3


def test_gateway_empty_topic_validation():
    client = TestClient(gateway_app)
    resp = client.post("/api/jobs", json={"source_kind": "topic", "source_value": "   "})
    assert resp.status_code == 422


def test_orchestrator_missing_ingestion_service_fails_gracefully():
    # If ingestion service is unreachable (e.g., port closed / bad url)
    job = create_job(source_kind="text", source_value="Orchestrator test", options={})
    
    with patch("services.orchestrator.graph.PORTS", {"ingestion": 59999}):
        result = run_job(job["id"])
        assert result.get("status") == "error"

    updated = get_job(job["id"])
    assert updated["status"] == "error"
    assert "ingestion service" in updated["error"].lower()
    log_messages = [l["message"].lower() for l in updated["logs"]]
    assert any("ingestion" in m for m in log_messages)
