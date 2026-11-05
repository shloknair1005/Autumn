"""Tests for settings routes, allowlist validation, and brand defaults."""

import pytest
from fastapi.testclient import TestClient

from shared.db import apply_migrations, connect
from services.gateway.main import app as gateway_app


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    with connect() as conn:
        conn.execute("DELETE FROM settings;")
        conn.commit()
    yield


def test_settings_defaults():
    client = TestClient(gateway_app)
    resp = client.get("/api/settings")
    assert resp.status_code == 200
    data = resp.json()

    assert data["brand_name"] == ""
    assert data["brand_handle"] == ""
    assert data["brand_hashtags"] == ""
    assert data["default_template_blog"] == "classic"
    assert data["default_template_carousel"] == "classic"
    assert data["default_template_video"] == "explainer"
    assert data["default_image_method"] == "code_rendered"
    assert len(data) == 7


def test_save_and_reload_settings():
    client = TestClient(gateway_app)
    payload = {
        "brand_name": "Autumn Content Repurposer",
        "brand_handle": "@autumn_hq",
        "brand_hashtags": "#AI #Content",
        "default_template_blog": "how_to",
        "default_template_carousel": "story",
        "default_template_video": "tips",
        "default_image_method": "ai",
    }
    resp = client.put("/api/settings", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["brand_handle"] == "@autumn_hq"
    assert data["default_template_blog"] == "how_to"
    assert data["default_image_method"] == "ai"

    # Reload with GET
    resp_get = client.get("/api/settings")
    assert resp_get.status_code == 200
    data_get = resp_get.json()
    assert data_get["brand_handle"] == "@autumn_hq"
    assert data_get["brand_name"] == "Autumn Content Repurposer"


def test_clear_field_restores_default_and_deletes_row():
    client = TestClient(gateway_app)

    # First save a brand handle
    client.put("/api/settings", json={"brand_handle": "@temporary"})

    with connect() as conn:
        count = conn.execute("SELECT count(*) as cnt FROM settings WHERE key = 'brand_handle';").fetchone()["cnt"]
        assert count == 1

    # Now set back to empty string
    resp_clear = client.put("/api/settings", json={"brand_handle": ""})
    assert resp_clear.status_code == 200
    assert resp_clear.json()["brand_handle"] == ""

    # Verify deleted from DB
    with connect() as conn:
        count_after = conn.execute("SELECT count(*) as cnt FROM settings WHERE key = 'brand_handle';").fetchone()["cnt"]
        assert count_after == 0


def test_unknown_key_returns_422_and_changes_nothing():
    client = TestClient(gateway_app)
    resp = client.put("/api/settings", json={"non_existent_key": "some_value"})
    assert resp.status_code == 422
    assert "Unknown settings key" in resp.json()["detail"]

    # Ensure no rows were added to settings
    with connect() as conn:
        rows = conn.execute("SELECT * FROM settings;").fetchall()
        assert len(rows) == 0
