"""End-to-end tests for Gateway UI content editing static assets and API integration."""

from fastapi.testclient import TestClient
from services.gateway.main import app as gateway_app


def test_gateway_serves_updated_index_html_with_modal():
    client = TestClient(gateway_app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "rerender-confirm-modal" in resp.text
    assert "Re-render Slide Images?" in resp.text


def test_gateway_serves_updated_app_js_with_editor():
    client = TestClient(gateway_app)
    resp = client.get("/app.js")
    assert resp.status_code == 200
    assert "setupIframeEditable" in resp.text
    assert "btn-edit-carousel" in resp.text
    assert "btn-edit-blog" in resp.text
    assert "checkIframeOverflow" in resp.text


def test_gateway_serves_updated_app_css_with_editor_styles():
    client = TestClient(gateway_app)
    resp = client.get("/app.css")
    assert resp.status_code == 200
    assert ".edit-content-btn" in resp.text
    assert ".editor-toolbar" in resp.text
    assert ".editor-status-badge.overflowing" in resp.text
