"""Tests for post scheduling, multi-platform dispatch, worker retries, and platform adapters."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from shared.db import apply_migrations, connect
from shared.queries_content import create_content
from shared.queries_jobs import create_job
from shared.queries_schedule import (
    create_posts,
    due_posts,
    get_post,
    list_posts,
    mark_post,
)
from services.scheduler.main import app as scheduler_app
from services.scheduler.worker import process_due_posts
from services.publisher.adapters.mastodon import MastodonAdapter, MAX_MASTODON_CHARS
from services.publisher.adapters.x import XAdapter, MAX_X_CHARS
from services.publisher.adapters.linkedin import LinkedInAdapter, MAX_LINKEDIN_CHARS


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM scheduled_posts;")
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.commit()
    conn.close()
    yield


def test_platform_adapters_truncation_limits():
    # 1. Mastodon truncation
    mastodon = MastodonAdapter(base_url="https://mastodon.social", access_token="token")
    long_mastodon_text = "M" * 600
    with patch("httpx.Client.post") as mock_post:
        mock_post.return_value = MagicMock(status_code=200, json=lambda: {"url": "https://mastodon.social/@test/1"})
        res = mastodon.publish(long_mastodon_text)
        assert res["ok"] is True
        sent_body = mock_post.call_args[1]["json"]["status"]
        assert len(sent_body) <= MAX_MASTODON_CHARS
        assert sent_body.endswith("...")

    # 2. X truncation
    x_adapter = XAdapter(bearer_token="dummy_token")
    long_x_text = "X" * 350
    with patch("httpx.Client.post") as mock_post:
        mock_post.return_value = MagicMock(status_code=201, json=lambda: {"data": {"id": "12345"}})
        res = x_adapter.publish(long_x_text)
        assert res["ok"] is True
        sent_text = mock_post.call_args[1]["json"]["text"]
        assert len(sent_text) <= MAX_X_CHARS
        assert sent_text.endswith("...")

    # 3. LinkedIn truncation
    linkedin_adapter = LinkedInAdapter(access_token="dummy_token", author_urn="urn:li:person:123")
    long_li_text = "L" * 3500
    with patch("httpx.Client.post") as mock_post:
        mock_post.return_value = MagicMock(status_code=201, json=lambda: {"id": "urn:li:share:98765"})
        res = linkedin_adapter.publish(long_li_text)
        assert res["ok"] is True
        sent_commentary = mock_post.call_args[1]["json"]["specificContent"]["com.linkedin.ugc.ShareContent"]["shareCommentary"]["text"]
        assert len(sent_commentary) <= MAX_LINKEDIN_CHARS
        assert sent_commentary.endswith("...")


def test_schedule_validation_errors():
    client = TestClient(scheduler_app)

    # 1. Unknown content_id -> 404
    future_time = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
    resp = client.post(
        "/posts",
        json={"content_id": "non-existent-content", "platforms": ["mastodon"], "scheduled_at": future_time},
    )
    assert resp.status_code == 404

    # Create dummy content
    job = create_job("text", "Content for scheduling", {})
    content = create_content(job["id"], "blog", "classic", "Schedule Blog Title", [])

    # 2. Past time -> 422
    past_time = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    resp_past = client.post(
        "/posts",
        json={"content_id": content["id"], "platforms": ["mastodon"], "scheduled_at": past_time},
    )
    assert resp_past.status_code == 422
    assert "Cannot schedule in the past" in resp_past.json()["detail"]

    # 3. Unsupported platform -> 422
    resp_bad_plat = client.post(
        "/posts",
        json={"content_id": content["id"], "platforms": ["myspace"], "scheduled_at": future_time},
    )
    assert resp_bad_plat.status_code == 422
    assert "Unsupported platform" in resp_bad_plat.json()["detail"]


def test_schedule_multiple_platforms_creates_independent_rows():
    job = create_job("text", "Multi-platform schedule test", {})
    content = create_content(job["id"], "blog", "classic", "Multi Platform Post", [])

    client = TestClient(scheduler_app)
    future_time = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()

    resp = client.post(
        "/posts",
        json={
            "content_id": content["id"],
            "platforms": ["mastodon", "x", "linkedin"],
            "scheduled_at": future_time,
        },
    )
    assert resp.status_code == 201
    ids = resp.json()["ids"]
    assert len(ids) == 3

    all_posts = list_posts()
    assert len(all_posts) == 3
    platforms = {p["platform"] for p in all_posts}
    assert platforms == {"mastodon", "x", "linkedin"}
    for p in all_posts:
        assert p["status"] == "pending"
        assert p["attempts"] == 0


def test_worker_due_selection_and_successful_dispatch():
    job = create_job("text", "Dispatch test", {})
    content = create_content(job["id"], "blog", "classic", "Due Blog", [])

    now = datetime.now(timezone.utc)
    past_due_time = (now - timedelta(seconds=30)).isoformat()
    future_time = (now + timedelta(hours=1)).isoformat()

    # Create one due post and one future post
    due_post = create_posts(content["id"], ["mastodon"], past_due_time)[0]
    future_post = create_posts(content["id"], ["x"], future_time)[0]

    with patch("httpx.Client.post") as mock_publish:
        mock_publish.return_value = MagicMock(
            status_code=200,
            json=lambda: {"ok": True, "post_url": "https://mastodon.social/@test/123", "error": None},
        )
        processed = process_due_posts(now.isoformat())
        assert processed == 1

    # Check due post status is updated to 'posted'
    updated_due = get_post(due_post["id"])
    assert updated_due["status"] == "posted"
    assert updated_due["attempts"] == 1
    assert updated_due["post_url"] == "https://mastodon.social/@test/123"

    # Check future post remains pending
    updated_future = get_post(future_post["id"])
    assert updated_future["status"] == "pending"
    assert updated_future["attempts"] == 0


def test_worker_retry_and_three_attempt_failure():
    job = create_job("text", "Retry test", {})
    content = create_content(job["id"], "blog", "classic", "Retry Post", [])

    now = datetime.now(timezone.utc)
    due_time = (now - timedelta(seconds=10)).isoformat()

    post = create_posts(content["id"], ["x"], due_time)[0]

    with patch("httpx.Client.post") as mock_publish:
        mock_publish.return_value = MagicMock(
            status_code=400,
            headers={"content-type": "application/json"},
            json=lambda: {"detail": "Missing environment variable: X_BEARER_TOKEN"},
            text="Missing environment variable: X_BEARER_TOKEN",
        )

        # Attempt 1: fails, status remains pending, attempts=1
        process_due_posts(now.isoformat())
        p1 = get_post(post["id"])
        assert p1["status"] == "pending"
        assert p1["attempts"] == 1
        assert "Missing environment variable" in p1["error"]

        # Simulate 60s later: Attempt 2
        future_mock_now = (now + timedelta(seconds=70)).isoformat()
        process_due_posts(future_mock_now)
        p2 = get_post(post["id"])
        assert p2["status"] == "pending"
        assert p2["attempts"] == 2

        # Simulate another 60s later: Attempt 3 -> Marks failed
        third_mock_now = (now + timedelta(seconds=140)).isoformat()
        process_due_posts(third_mock_now)
        p3 = get_post(post["id"])
        assert p3["status"] == "failed"
        assert p3["attempts"] == 3
        assert "Missing environment variable" in p3["error"]


def test_worker_survives_single_raising_row():
    job = create_job("text", "Crash test", {})
    content = create_content(job["id"], "blog", "classic", "Crash Post", [])

    now = datetime.now(timezone.utc)
    due_time = (now - timedelta(seconds=5)).isoformat()

    post1 = create_posts(content["id"], ["mastodon"], due_time)[0]
    post2 = create_posts(content["id"], ["x"], due_time)[0]

    call_count = 0

    def mock_publish_func(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise ConnectionResetError("Simulated sudden network drop")
        return MagicMock(
            status_code=200,
            json=lambda: {"ok": True, "post_url": "https://x.com/i/status/999", "error": None},
        )

    with patch("httpx.Client.post", side_effect=mock_publish_func):
        processed = process_due_posts(now.isoformat())
        assert processed == 2

    # Post 1 recorded failure and retry
    p1 = get_post(post1["id"])
    assert p1["status"] == "pending"
    assert p1["attempts"] == 1
    assert "Simulated sudden network drop" in p1["error"]

    # Post 2 successfully processed despite post 1 exception
    p2 = get_post(post2["id"])
    assert p2["status"] == "posted"
    assert p2["post_url"] == "https://x.com/i/status/999"
