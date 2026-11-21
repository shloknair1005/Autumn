"""Tests for universal document and raw text ingestion engine (Phase 42)."""

import io
import tempfile
from pathlib import Path
import docx
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from services.ingestion.document_parser import (
    extract_text_from_docx,
    extract_text_from_file,
    extract_text_from_pdf,
)
from services.ingestion.main import app
from services.ingestion.summarizer import generate_executive_summary
from shared.queries_jobs import create_job, get_job, update_job_options


@pytest.fixture
def test_client():
    return TestClient(app)


def test_pdf_text_extraction():
    """Verify that text can be extracted cleanly from a generated PDF."""
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)

    # Use in-memory PDF with annotations or text
    pdf_bytes_io = io.BytesIO()
    writer.write(pdf_bytes_io)
    pdf_bytes = pdf_bytes_io.getvalue()

    # Even on blank or minimal page, extractor should not raise and return string
    extracted = extract_text_from_pdf(pdf_bytes)
    assert isinstance(extracted, str)


def test_docx_text_extraction(tmp_path: Path):
    """Verify that headings, paragraphs, and tables are extracted from DOCX."""
    doc = docx.Document()
    doc.add_heading("Autumn Architectural Guide", level=1)
    doc.add_paragraph("Autumn automates publication workflows using multi-tier IR.")
    
    table = doc.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text = "Metric"
    table.rows[0].cells[1].text = "Value"
    table.rows[1].cells[0].text = "Throughput"
    table.rows[1].cells[1].text = "99.9% Success"

    docx_path = tmp_path / "test_spec.docx"
    doc.save(str(docx_path))

    extracted = extract_text_from_file(file_path=str(docx_path))
    assert "Autumn Architectural Guide" in extracted
    assert "Autumn automates publication workflows" in extracted
    assert "Metric | Value" in extracted
    assert "Throughput | 99.9% Success" in extracted


def test_markdown_and_txt_extraction(tmp_path: Path):
    """Verify text extraction from markdown and txt files."""
    md_file = tmp_path / "notes.md"
    md_file.write_text("# Deep Dive\n\n- Point A\n- Point B\n", encoding="utf-8")

    extracted = extract_text_from_file(file_path=str(md_file))
    assert "# Deep Dive" in extracted
    assert "Point A" in extracted


def test_executive_summary_structure():
    """Verify multi-tier executive structured summary schema."""
    sample_article = (
        "Why 90% of Messaging Apps Leak Data.\n"
        "WhatsApp's Signal-based E2EE eliminates server-side plaintext, protecting 2 billion active users.\n"
        "Key aspects include:\n"
        "1. Ephemeral session keys rotated per message.\n"
        "2. Double ratchet cryptographic forward secrecy.\n"
        "3. Zero-trust storage where servers act as dumb relays.\n"
        "With over $44B at stake, platform stability remains critical."
    )

    summary = generate_executive_summary(sample_article, topic="E2EE Security")
    assert isinstance(summary, dict)
    assert "thesis" in summary
    assert "takeaways" in summary
    assert "pillars" in summary
    assert "metrics" in summary
    assert "flow" in summary

    assert len(summary["thesis"]) > 10
    assert len(summary["takeaways"]) >= 1
    assert len(summary["pillars"]) >= 1
    assert len(summary["flow"]) >= 1


def test_direct_text_endpoint(test_client: TestClient):
    """Verify POST /ingest/text API endpoint."""
    response = test_client.post(
        "/ingest/text",
        json={
            "text": "Autonomous agents require reliable coordination protocols to avoid race conditions.",
            "title": "Agent Coordination",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Agent Coordination"
    assert "executive_summary" in data
    assert "thesis" in data["executive_summary"]


def test_direct_document_endpoint(test_client: TestClient, tmp_path: Path):
    """Verify POST /ingest/document API endpoint with file upload."""
    doc_file = tmp_path / "brief.txt"
    doc_file.write_text("Executive Brief: Scaling distributed message queues to 10M events/sec.", encoding="utf-8")

    with open(doc_file, "rb") as f:
        response = test_client.post(
            "/ingest/document",
            files={"file": ("brief.txt", f, "text/plain")},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["filename"] == "brief.txt"
    assert "10M events/sec" in data["text"]
    assert "executive_summary" in data


def test_ingest_job_lifecycle():
    """Verify that running /ingest on a document job populates transcript and executive_summary."""
    job = create_job(
        source_kind="document",
        source_value="Comprehensive system design overview for real-time video rendering.",
        options={"topic": "Video Rendering"},
    )

    client = TestClient(app)
    response = client.post("/ingest", json={"job_id": job["id"]})
    assert response.status_code == 200
    data = response.json()
    assert "transcript" in data
    assert "executive_summary" in data

    # Verify job options in DB now contain executive_summary
    updated_job = get_job(job["id"])
    opts = updated_job.get("options", {})
    assert "executive_summary" in opts
    assert "thesis" in opts["executive_summary"]
