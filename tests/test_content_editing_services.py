"""Tests for blog and carousel content mutation, rollback, and AI auto-trim endpoints."""

import json
from pathlib import Path
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from shared.config import DATA_DIR
from shared.db import apply_migrations, connect
from shared.queries_content import create_content
from shared.queries_jobs import create_job
from services.svc_blog.main import app as blog_app
from services.svc_carousel.main import app as carousel_app


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.commit()
    conn.close()
    yield


def test_blog_update_content_and_revert(tmp_path):
    job = create_job("blog", "topic", "Architecture")
    job_id = job["id"]
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # Setup initial blog files
    md_file = job_dir / "blog.md"
    html_file = job_dir / "blog.html"
    md_file.write_text("# Initial Title\n\nInitial content paragraph.", encoding="utf-8")
    html_file.write_text("<html><h1>Initial Title</h1><p>Initial content paragraph.</p></html>", encoding="utf-8")

    create_content(job_id=job_id, format_type="blog", template="classic", title="Initial Title", files=[str(md_file)])

    client = TestClient(blog_app)

    # 1. Update content
    update_payload = {
        "title": "Edited Architectural Masterpiece",
        "subtitle": "A refined subtitle for the modern era",
        "tldr": "An updated TLDR explaining the core breakthroughs.",
        "sections": [
            {
                "kicker": "PHASE 01 // FOUNDATION",
                "heading": "Refined Foundation Strategy",
                "content": "Updated deep-dive content with new analysis.",
                "list_items": ["Point A", "Point B"],
            }
        ],
    }

    resp = client.patch(f"/blog/content/{job_id}", json=update_payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "updated"
    assert data["title"] == "Edited Architectural Masterpiece"
    assert data["has_backup"] is True

    # Verify backup exists
    assert (job_dir / "blog.orig.md").exists()
    assert (job_dir / "blog.orig.html").exists()

    # Verify new content written
    new_md = md_file.read_text(encoding="utf-8")
    assert "Edited Architectural Masterpiece" in new_md
    assert "Refined Foundation Strategy" in new_md
    new_html = html_file.read_text(encoding="utf-8")
    assert "Edited Architectural Masterpiece" in new_html

    # 2. Revert content
    rev_resp = client.post(f"/blog/content/{job_id}/revert")
    assert rev_resp.status_code == 200
    rev_data = rev_resp.json()
    assert rev_data["status"] == "reverted"
    assert rev_data["has_backup"] is False

    # Verify original content restored
    restored_md = md_file.read_text(encoding="utf-8")
    assert "Initial Title" in restored_md
    assert not (job_dir / "blog.orig.md").exists()

    # 3. Second revert should return 404 because backup is cleared
    rev2 = client.post(f"/blog/content/{job_id}/revert")
    assert rev2.status_code == 404


@patch("services.svc_blog.pipeline.generate")
def test_blog_trim_ai(mock_generate):
    mock_generate.return_value = "Concise architectural system with zero overhead."
    client = TestClient(blog_app)
    resp = client.post(
        "/blog/trim-ai",
        json={"text": "This is a very long rambling sentence that definitely needs to be condensed significantly.", "target_reduction_pct": 25},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["trimmed_text"] == "Concise architectural system with zero overhead."
    assert data["original_length"] > data["trimmed_length"]
    assert data["reduction_pct"] > 0


def test_carousel_update_and_revert(tmp_path):
    job = create_job("carousel", "topic", "Systems")
    job_id = job["id"]
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # Setup initial carousel files
    root_json = job_dir / "carousel.json"
    root_html = job_dir / "carousel.html"
    initial_deck = {
        "title": "Initial Deck Title",
        "slides": [
            {"n": 1, "archetype": "hook_circuit", "kicker": "HOOK", "headline": "Initial Headline", "bullets": []},
            {"n": 2, "archetype": "content_card", "kicker": "STEP 1", "headline": "Initial Step", "bullets": ["Bullet 1"]},
        ],
    }
    with open(root_json, "w", encoding="utf-8") as f:
        json.dump(initial_deck, f)
    root_html.write_text("<html>Initial Carousel</html>", encoding="utf-8")

    # Channel subfolder
    ig_dir = job_dir / "carousel_instagram"
    ig_dir.mkdir(parents=True, exist_ok=True)
    with open(ig_dir / "carousel.json", "w", encoding="utf-8") as f:
        json.dump(initial_deck, f)
    (ig_dir / "carousel.html").write_text("<html>Initial IG Carousel</html>", encoding="utf-8")

    create_content(job_id=job_id, format_type="carousel", template="classic", title="Initial Deck Title", files=[str(root_json)])

    client = TestClient(carousel_app)

    # 1. Update single channel (Instagram)
    updated_deck = {
        "title": "Refined Social Deck",
        "slides": [
            {"n": 1, "archetype": "hook_circuit", "kicker": "NEW HOOK", "headline": "Refined Hook Headline", "bullets": []},
            {"n": 2, "archetype": "content_card", "kicker": "STEP 1", "headline": "Tuned Content", "bullets": ["Short point"]},
        ],
    }
    update_resp = client.patch(
        f"/carousel/content/{job_id}",
        json={"channel": "instagram", "sync_all": False, "deck": updated_deck},
    )
    assert update_resp.status_code == 200
    u_data = update_resp.json()
    assert u_data["status"] == "updated"
    assert u_data["has_backup"] is True

    # Verify backup exists
    assert (job_dir / "carousel.orig.json").exists()

    # Verify updated content
    with open(ig_dir / "carousel.json", "r", encoding="utf-8") as f:
        saved_deck = json.load(f)
    assert saved_deck["title"] == "Refined Social Deck"
    assert "Refined Hook Headline" in (ig_dir / "carousel.html").read_text(encoding="utf-8")

    # 2. Revert content
    rev_resp = client.post(f"/carousel/content/{job_id}/revert")
    assert rev_resp.status_code == 200
    assert not (job_dir / "carousel.orig.json").exists()

    # Verify original restored
    with open(root_json, "r", encoding="utf-8") as f:
        restored = json.load(f)
    assert restored["title"] == "Initial Deck Title"


def test_carousel_update_sync_all_channels(tmp_path):
    job = create_job("carousel", "topic", "Multi-Channel")
    job_id = job["id"]
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # Setup two channels
    for ch in ("instagram", "linkedin"):
        ch_dir = job_dir / f"carousel_{ch}"
        ch_dir.mkdir(parents=True, exist_ok=True)
        deck = {"title": "Base Title", "slides": [{"n": 1, "headline": "Base"}]}
        with open(ch_dir / "carousel.json", "w", encoding="utf-8") as f:
            json.dump(deck, f)
        (ch_dir / "carousel.html").write_text("Base", encoding="utf-8")

    with open(job_dir / "carousel.json", "w", encoding="utf-8") as f:
        json.dump({"title": "Base Title", "slides": [{"n": 1, "headline": "Base"}]}, f)

    create_content(job_id=job_id, format_type="carousel", template="classic", title="Base Title", files=[])

    client = TestClient(carousel_app)
    new_deck = {"title": "Synchronized Title", "slides": [{"n": 1, "headline": "Sync Hook", "bullets": []}]}
    resp = client.patch(
        f"/carousel/content/{job_id}",
        json={"sync_all": True, "deck": new_deck},
    )
    assert resp.status_code == 200

    # Both channels must have the updated title
    for ch in ("instagram", "linkedin"):
        with open(job_dir / f"carousel_{ch}" / "carousel.json", "r", encoding="utf-8") as f:
            ch_data = json.load(f)
        assert ch_data["title"] == "Synchronized Title"
        assert "Sync Hook" in (job_dir / f"carousel_{ch}" / "carousel.html").read_text(encoding="utf-8")


def test_blog_update_preserves_content_when_fields_empty(tmp_path):
    """Ensure partial edits or empty content fields merge with original draft without data loss."""
    job = create_job("blog", "topic", "Security")
    job_id = job["id"]
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    initial_md = """# Original High Security Architecture

*A guide to enterprise safety*

**10 min read** • *By Architect | Modern Data 101*

> [!NOTE]
> **Executive Architectural Summary:** Core architectural breakthrough summary.

## [STEP 01 // WATERMARK] Watermarking Techniques

This is deep technical content that must never be erased accidentally.

> [!TIP]
> **Key Architectural Highlights:**
> - Crucial bullet 1
> - Crucial bullet 2
"""
    (job_dir / "blog.md").write_text(initial_md, encoding="utf-8")
    (job_dir / "blog.html").write_text("<h1>Original</h1><p>This is deep technical content that must never be erased accidentally.</p>", encoding="utf-8")
    create_content(job_id=job_id, format_type="blog", template="classic", title="Original High Security Architecture", files=[])

    client = TestClient(blog_app)

    # User only changed heading, content is empty string in payload
    partial_payload = {
        "title": "Renamed High Security Architecture",
        "sections": [
            {
                "heading": "Step 1: Renamed Watermarking",
                "content": "",  # Empty string simulate extraction failure or partial edit
            }
        ],
    }

    resp = client.patch(f"/blog/content/{job_id}", json=partial_payload)
    assert resp.status_code == 200

    updated_md = (job_dir / "blog.md").read_text(encoding="utf-8")
    # Verify heading was updated
    assert "Step 1: Renamed Watermarking" in updated_md
    # Verify deep technical content was preserved from base draft, NOT erased!
    assert "This is deep technical content that must never be erased accidentally." in updated_md
    # Verify takeaways were preserved
    assert "Crucial bullet 1" in updated_md

    updated_html = (job_dir / "blog.html").read_text(encoding="utf-8")
    assert "This is deep technical content that must never be erased accidentally." in updated_html


def test_carousel_update_with_edited_html_persists_exact_html_without_overwriting(tmp_path):
    job = create_job("carousel", "topic", "Exact HTML Persistence")
    job_id = job["id"]
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    root_json = job_dir / "carousel.json"
    root_html = job_dir / "carousel.html"
    initial_deck = {
        "title": "Initial Deck",
        "slides": [{"n": 1, "title": "Old Hook", "bullets": ["Old point"]}],
    }
    with open(root_json, "w", encoding="utf-8") as f:
        json.dump(initial_deck, f)
    root_html.write_text("<html><body><h2>Old Hook</h2><p>Old point</p></body></html>", encoding="utf-8")

    ig_dir = job_dir / "carousel_instagram"
    ig_dir.mkdir(parents=True, exist_ok=True)
    with open(ig_dir / "carousel.json", "w", encoding="utf-8") as f:
        json.dump(initial_deck, f)
    (ig_dir / "carousel.html").write_text("<html><body><h2>Old Hook</h2><p>Old point</p></body></html>", encoding="utf-8")

    create_content(job_id=job_id, format_type="carousel", template="classic", title="Initial Deck", files=[])

    client = TestClient(carousel_app)

    # User edited HTML in the iframe without re-rendering images
    edited_html = "<!DOCTYPE html><html><body><h2>My Custom Edited Slide Headline</h2><p>My Custom Edited Line of Text</p></body></html>"
    payload = {
        "channel": "instagram",
        "sync_all": False,
        "html": edited_html,
        "deck": {
            "title": "My Custom Edited Title",
            "slides": [{"n": 1, "headline": "My Custom Edited Slide Headline", "bullets": ["My Custom Edited Line of Text"]}]
        }
    }

    resp = client.patch(f"/carousel/content/{job_id}", json=payload)
    assert resp.status_code == 200

    # Verify that the channel carousel.html contains the exact edited content
    ig_html_content = (ig_dir / "carousel.html").read_text(encoding="utf-8")
    assert "My Custom Edited Slide Headline" in ig_html_content
    assert "My Custom Edited Line of Text" in ig_html_content

    # Verify root carousel.html also contains the exact edited content
    root_html_content = root_html.read_text(encoding="utf-8")
    assert "My Custom Edited Slide Headline" in root_html_content
    assert "My Custom Edited Line of Text" in root_html_content

    # Verify json is also updated
    with open(ig_dir / "carousel.json", "r", encoding="utf-8") as f:
        saved_json = json.load(f)
    assert saved_json["title"] == "My Custom Edited Title"
    assert saved_json["slides"][0]["headline"] == "My Custom Edited Slide Headline"


