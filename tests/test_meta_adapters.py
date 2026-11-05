"""Tests for Meta platform adapters (Facebook Pages & Instagram) and Cloudinary media upload."""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from shared import registry
import services.publisher.main  # Ensures all adapters are imported and registered
from services.publisher.adapters.facebook import FacebookAdapter, MAX_FACEBOOK_CHARS
from services.publisher.adapters.instagram import InstagramAdapter, MAX_INSTAGRAM_CHARS
from services.publisher.media import to_public_url


def test_registry_contains_all_five_platforms():
    platforms = registry.list("platform")
    assert "mastodon" in platforms
    assert "x" in platforms
    assert "linkedin" in platforms
    assert "facebook" in platforms
    assert "instagram" in platforms
    assert len(platforms) >= 5


def test_facebook_adapter_credentials_validation():
    fb = FacebookAdapter(page_id="", page_token="")
    err = fb.validate_credentials()
    assert "Missing environment variable: META_PAGE_ID" in err

    fb2 = FacebookAdapter(page_id="12345", page_token="")
    err2 = fb2.validate_credentials()
    assert "Missing environment variable: META_PAGE_TOKEN" in err2


def test_facebook_feed_post_text_only():
    fb = FacebookAdapter(page_id="page_123", page_token="token_abc")
    with patch("httpx.Client.post") as mock_post:
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"id": "page_123_post_456"},
        )
        res = fb.publish("Hello from Autumn Facebook post!")
        assert res["ok"] is True
        assert res["post_url"] == "https://www.facebook.com/page_123_post_456"
        assert "v21.0/page_123/feed" in mock_post.call_args[0][0]


def test_facebook_photo_post(tmp_path):
    fb = FacebookAdapter(page_id="page_123", page_token="token_abc")
    dummy_img = tmp_path / "slide.png"
    dummy_img.write_bytes(b"dummy image bytes")

    with patch("httpx.Client.post") as mock_post:
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"id": "photo_789", "post_id": "page_123_photo_789"},
        )
        res = fb.publish("Photo caption", media_paths=[str(dummy_img)])
        assert res["ok"] is True
        assert res["post_url"] == "https://www.facebook.com/page_123_photo_789"
        assert "v21.0/page_123/photos" in mock_post.call_args[0][0]


def test_facebook_truncation_limit():
    fb = FacebookAdapter(page_id="page_123", page_token="token_abc")
    long_text = "F" * 6000
    with patch("httpx.Client.post") as mock_post:
        mock_post.return_value = MagicMock(status_code=200, json=lambda: {"id": "123"})
        fb.publish(long_text)
        sent_msg = mock_post.call_args[1]["json"]["message"]
        assert len(sent_msg) <= MAX_FACEBOOK_CHARS
        assert sent_msg.endswith("...")


def test_cloudinary_missing_credentials_raises_value_error(tmp_path):
    dummy_file = tmp_path / "img.png"
    dummy_file.write_bytes(b"img")
    with patch.dict(os.environ, {"CLOUDINARY_CLOUD_NAME": "", "CLOUDINARY_UPLOAD_PRESET": ""}):
        with pytest.raises(ValueError) as exc_info:
            to_public_url(str(dummy_file))
        assert "Missing environment variable: CLOUDINARY_CLOUD_NAME" in str(exc_info.value)


@patch("services.publisher.adapters.instagram.to_public_url")
def test_instagram_publish_sequence(mock_to_public, tmp_path):
    mock_to_public.return_value = "https://res.cloudinary.com/demo/image/upload/sample.jpg"
    ig = InstagramAdapter(ig_user_id="ig_12345", ig_token="ig_token_abc")

    dummy_img = tmp_path / "slide1.png"
    dummy_img.write_bytes(b"png data")

    # Sequence of mock responses: 1) create container, 2) publish container, 3) get permalink
    container_resp = MagicMock(status_code=200, json=lambda: {"id": "container_999"})
    publish_resp = MagicMock(status_code=200, json=lambda: {"id": "ig_post_888"})
    permalink_resp = MagicMock(status_code=200, json=lambda: {"permalink": "https://www.instagram.com/p/ig_post_888/"})

    def mock_post_route(url, **kwargs):
        if "/media_publish" in url:
            return publish_resp
        return container_resp

    with patch("httpx.Client.post", side_effect=mock_post_route), \
         patch("httpx.Client.get", return_value=permalink_resp):
        res = ig.publish("Autumn Instagram Post", media_paths=[str(dummy_img)])
        assert res["ok"] is True
        assert res["post_url"] == "https://www.instagram.com/p/ig_post_888/"


def test_instagram_truncation_limit(tmp_path):
    ig = InstagramAdapter(ig_user_id="ig_123", ig_token="ig_tok")
    dummy_img = tmp_path / "slide.png"
    dummy_img.write_bytes(b"bytes")

    long_caption = "I" * 2500
    with patch("services.publisher.adapters.instagram.to_public_url", return_value="https://cdn.example.com/img.jpg"), \
         patch("httpx.Client.post") as mock_post, \
         patch("httpx.Client.get") as mock_get:
        mock_post.return_value = MagicMock(status_code=200, json=lambda: {"id": "111"})
        mock_get.return_value = MagicMock(status_code=200, json=lambda: {"permalink": "https://instagram.com/p/111"})

        ig.publish(long_caption, media_paths=[str(dummy_img)])
        # Check container payload caption
        container_call = mock_post.call_args_list[0]
        sent_caption = container_call[1]["data"]["caption"]
        assert len(sent_caption) <= MAX_INSTAGRAM_CHARS
        assert sent_caption.endswith("...")
