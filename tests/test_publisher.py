"""Unit and API tests for publisher service and Mastodon adapter."""

import os
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from shared import registry
from services.publisher.main import app as publisher_app
from services.publisher.adapters.base import PlatformAdapter
from services.publisher.adapters.mastodon import MastodonAdapter


@pytest.fixture(autouse=True)
def clean_env():
    old_base = os.environ.get("MASTODON_BASE_URL")
    old_token = os.environ.get("MASTODON_ACCESS_TOKEN")
    yield
    if old_base is not None:
        os.environ["MASTODON_BASE_URL"] = old_base
    else:
        os.environ.pop("MASTODON_BASE_URL", None)

    if old_token is not None:
        os.environ["MASTODON_ACCESS_TOKEN"] = old_token
    else:
        os.environ.pop("MASTODON_ACCESS_TOKEN", None)


def test_missing_credentials_returns_400():
    os.environ.pop("MASTODON_BASE_URL", None)
    os.environ.pop("MASTODON_ACCESS_TOKEN", None)

    client = TestClient(publisher_app)
    resp = client.post("/publish", json={"platform": "mastodon", "text": "Hello"})
    assert resp.status_code == 400
    assert "Missing environment variable" in resp.json()["detail"]


def test_unknown_platform_returns_404():
    client = TestClient(publisher_app)
    resp = client.post("/publish", json={"platform": "unsupported_network", "text": "Hello"})
    assert resp.status_code == 404
    assert "Unknown platform" in resp.json()["detail"]


def test_mastodon_caption_truncation():
    adapter = MastodonAdapter(base_url="https://mastodon.social", access_token="mock_token")
    long_text = "A" * 600

    def mock_post(url, **kwargs):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"url": "https://mastodon.social/@user/123"}
        # verify status length
        sent_status = kwargs["json"]["status"]
        assert len(sent_status) <= 500
        assert sent_status.endswith("...")
        return mock_resp

    with patch("httpx.Client.post", side_effect=mock_post):
        res = adapter.publish(text=long_text)
        assert res["ok"] is True
        assert res["post_url"] == "https://mastodon.social/@user/123"


def test_publish_api_success_with_mock():
    import httpx
    os.environ["MASTODON_BASE_URL"] = "https://mastodon.example"
    os.environ["MASTODON_ACCESS_TOKEN"] = "valid_token"

    orig_post = httpx.Client.post

    def mock_post(self, url, **kwargs):
        if not str(url).startswith("http"):
            return orig_post(self, url, **kwargs)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"url": "https://mastodon.example/@autumn/999"}
        return mock_resp

    client = TestClient(publisher_app)
    with patch.object(httpx.Client, "post", mock_post):
        resp = client.post("/publish", json={"platform": "mastodon", "text": "Autumn proof post"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["ok"] is True
        assert data["post_url"] == "https://mastodon.example/@autumn/999"


def test_plug_and_play_new_platform_registration():
    @registry.register("platform", "bluesky_mock")
    class BlueskyAdapter(PlatformAdapter):
        def publish(self, text, media_paths=None):
            return {"ok": True, "post_url": "https://bsky.app/post/1", "error": None}

    assert "bluesky_mock" in registry.list("platform")
    client = TestClient(publisher_app)
    resp = client.post("/publish", json={"platform": "bluesky_mock", "text": "Hello Bluesky"})
    assert resp.status_code == 200
    assert resp.json()["post_url"] == "https://bsky.app/post/1"
