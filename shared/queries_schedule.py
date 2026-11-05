"""Database queries for scheduled_posts table."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

from shared.db import connect


def create_posts(content_id: str, platforms: List[str], scheduled_at: str) -> List[Dict[str, Any]]:
    """Create a scheduled_post row for each platform."""
    now_utc = datetime.now(timezone.utc).isoformat()
    created = []

    with connect() as conn:
        for platform in platforms:
            post_id = uuid.uuid4().hex
            conn.execute(
                """
                INSERT INTO scheduled_posts (
                    id, content_id, platform, scheduled_at, status, attempts, next_try_at, post_url, error, created_at
                ) VALUES (?, ?, ?, ?, 'pending', 0, ?, '', '', ?)
                """,
                (post_id, content_id, platform, scheduled_at, scheduled_at, now_utc),
            )
            created.append({
                "id": post_id,
                "content_id": content_id,
                "platform": platform,
                "scheduled_at": scheduled_at,
                "status": "pending",
                "attempts": 0,
                "next_try_at": scheduled_at,
                "post_url": "",
                "error": "",
                "created_at": now_utc,
            })
        conn.commit()

    return created


def list_posts() -> List[Dict[str, Any]]:
    """List all scheduled posts, newest first."""
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, content_id, platform, scheduled_at, status, attempts, next_try_at, post_url, error, created_at
            FROM scheduled_posts
            ORDER BY created_at DESC, scheduled_at DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def get_post(post_id: str) -> Optional[Dict[str, Any]]:
    """Fetch a scheduled post by ID."""
    with connect() as conn:
        row = conn.execute(
            """
            SELECT id, content_id, platform, scheduled_at, status, attempts, next_try_at, post_url, error, created_at
            FROM scheduled_posts
            WHERE id = ?
            """,
            (post_id,),
        ).fetchone()
        return dict(row) if row else None


def due_posts(now_iso: str) -> List[Dict[str, Any]]:
    """Fetch all pending posts due on or before now_iso."""
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, content_id, platform, scheduled_at, status, attempts, next_try_at, post_url, error, created_at
            FROM scheduled_posts
            WHERE status = 'pending' AND next_try_at <= ?
            ORDER BY next_try_at ASC
            """,
            (now_iso,),
        ).fetchall()
        return [dict(r) for r in rows]


def mark_post(
    post_id: str,
    status: str,
    attempts: int,
    next_try_at: str,
    post_url: str = "",
    error: str = "",
) -> None:
    """Update post status, attempt count, retry timestamp, URL and error message."""
    with connect() as conn:
        conn.execute(
            """
            UPDATE scheduled_posts
            SET status = ?, attempts = ?, next_try_at = ?, post_url = ?, error = ?
            WHERE id = ?
            """,
            (status, attempts, next_try_at, post_url, error, post_id),
        )
        conn.commit()
