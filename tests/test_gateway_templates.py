"""Integration tests for Gateway custom template extraction and CRUD endpoints."""

import json
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from services.gateway.main import app as gateway_app
from shared.db import apply_migrations, connect


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM templates WHERE is_custom = 1;")
    conn.commit()
    conn.close()
    yield


@patch("shared.template_extractor.fetch_post_content")
@patch("shared.template_extractor.generate")
def test_gateway_extract_save_update_and_delete_custom_template(mock_generate, mock_fetch):
    sample_html = (
        "<html><head><title>Reference Essay</title>"
        "<style>body{background:#FAF5FF;color:#2E1065;}</style></head>"
        "<body><h1>How Great Teams Write</h1>"
        "<p>Clear narrative writing builds alignment faster than bloated slide decks. "
        "Here is how teams structure memos with crisp context, trade-offs, and next steps.</p>"
        "<h2>Step 1: Frame the Tension</h2><p>Start with the real bottleneck.</p></body></html>"
    )
    mock_fetch.return_value = {
        "url": "https://example.com/great-essay",
        "title": "Reference Essay",
        "readable_text": "Clear narrative writing builds alignment faster than bloated slide decks. Here is how teams structure memos with crisp context, trade-offs, and next steps. Start with the real bottleneck.",
        "headings": [("h1", "How Great Teams Write"), ("h2", "Step 1: Frame the Tension")],
        "colors": ["#FAF5FF", "#2E1065"],
        "computed_theme": {"bg_color": "#FAF5FF", "card_color": "#FFFFFF", "accent_color": "#7C3AED", "text_color": "#2E1065"},
        "raw_html": "<html><body>Reference Essay</body></html>",
    }

    mock_generate.return_value = json.dumps({
        "suggested_name": "Violet Narrative Memo",
        "base_template_id": "classic",
        "body": "Start with organizational tension, use concrete trade-off sections, and conclude cleanly.",
        "structure_spec": {"tone": "Executive narrative", "section_count": 4},
        "theme_config": {
            "bg_color": "#FAF5FF",
            "card_color": "#FFFFFF",
            "accent_color": "#7C3AED",
            "text_color": "#2E1065",
        },
    })

    client = TestClient(gateway_app)

    # 1. Extract preview from URL (step 1 -> review step 2)
    extract_resp = client.post(
        "/api/templates/extract",
        json={"format": "blog", "url": "https://example.com/great-essay"},
    )
    assert extract_resp.status_code == 200
    preview = extract_resp.json()
    assert preview["suggested_name"] == "Violet Narrative Memo"
    assert preview["theme_config"]["accent_color"] == "#7C3AED"

    # 2. Save user-reviewed template
    save_resp = client.post(
        "/api/templates",
        json={
            "format": "blog",
            "name": "Violet Narrative Memo",
            "body": preview["body"],
            "base_template_id": preview["base_template_id"],
            "source_url": preview["source_url"],
            "structure_spec": preview["structure_spec"],
            "theme_config": preview["theme_config"],
        },
    )
    assert save_resp.status_code == 201
    saved = save_resp.json()
    assert saved["is_custom"] is True
    assert saved["id"].startswith("custom_")

    # 3. Duplicate name rejected with 409
    dup_resp = client.post(
        "/api/templates",
        json={"format": "blog", "name": "Violet Narrative Memo", "body": preview["body"]},
    )
    assert dup_resp.status_code == 409

    # 4. List templates includes custom alongside built-in
    list_resp = client.get("/api/templates/blog")
    assert list_resp.status_code == 200
    ids = [t["id"] for t in list_resp.json()["templates"]]
    assert "classic" in ids
    assert saved["id"] in ids

    # 5. Update custom template
    put_resp = client.put(
        f"/api/templates/blog/{saved['id']}",
        json={"name": "Violet Exec Memo"},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["name"] == "Violet Exec Memo"

    # 6. Built-in template protected from edit/delete (403)
    assert client.put("/api/templates/blog/classic", json={"name": "Hacked"}).status_code == 403
    assert client.delete("/api/templates/blog/classic").status_code == 403

    # 7. Delete custom template succeeds
    del_resp = client.delete(f"/api/templates/blog/{saved['id']}")
    assert del_resp.status_code == 200


def test_gateway_extract_rejects_ssrf_and_invalid_format():
    client = TestClient(gateway_app)
    assert client.post("/api/templates/extract", json={"format": "podcast", "raw_text": "hello"}).status_code == 422
    assert client.post("/api/templates/extract", json={"format": "blog", "url": "http://127.0.0.1:8000"}).status_code == 422
    assert client.post("/api/templates/extract", json={"format": "blog"}).status_code == 422
