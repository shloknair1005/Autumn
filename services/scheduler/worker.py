"""Scheduler background worker: processes due posts, dispatches to publisher, manages retries."""

import asyncio
from datetime import datetime, timedelta, timezone
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

from shared.config import PORTS
from shared.queries_content import get_content
from shared.queries_schedule import due_posts, mark_post

logger = logging.getLogger("scheduler.worker")


def extract_post_payload(content_item: Dict[str, Any], platform: str) -> tuple[str, List[str]]:
    """Extract post text and media paths based on content type and platform."""
    title = content_item.get("title", "Post")
    format_type = content_item.get("format", "")
    files = content_item.get("files", [])
    if isinstance(files, str):
        try:
            files = json.loads(files)
        except Exception:
            files = []

    body_preview = ""
    media_paths: List[str] = []

    if format_type == "blog" and files:
        md_path = Path(files[0])
        if md_path.exists():
            try:
                content = md_path.read_text(encoding="utf-8")
                # Remove title line if present
                lines = [l for l in content.splitlines() if not l.startswith("#")]
                body_preview = "\n".join(lines).strip()[:1000]
            except Exception:
                pass
    elif format_type == "carousel" and files:
        # Check for carousel.json or slide images
        for f in files:
            p = Path(f)
            if p.suffix.lower() == ".png" and platform == "mastodon":
                media_paths.append(str(p))
            elif p.name == "carousel.json" and p.exists():
                try:
                    deck = json.loads(p.read_text(encoding="utf-8"))
                    slide_titles = [s.get("title", "") for s in deck.get("slides", []) if s.get("title")]
                    body_preview = " | ".join(slide_titles)
                except Exception:
                    pass
    elif format_type == "video" and files:
        body_preview = "Watch our latest video breakdown."

    text = f"{title}\n\n{body_preview}".strip() if body_preview else title
    # X and LinkedIn are text-only in this phase
    if platform in ["x", "linkedin"]:
        media_paths = []

    return text, media_paths


def process_due_posts(now_iso: Optional[str] = None) -> int:
    """Process all pending posts that are due. Returns count of processed posts."""
    if not now_iso:
        now_iso = datetime.now(timezone.utc).isoformat()

    due = due_posts(now_iso)
    publisher_url = f"http://127.0.0.1:{PORTS['publisher']}/publish"
    processed_count = 0

    for post in due:
        processed_count += 1
        post_id = post["id"]
        platform = post["platform"]
        content_id = post["content_id"]
        attempts = post.get("attempts", 0)

        content_item = get_content(content_id)
        if not content_item:
            mark_post(
                post_id=post_id,
                status="failed",
                attempts=attempts + 1,
                next_try_at=post["next_try_at"],
                post_url="",
                error=f"Content item '{content_id}' not found.",
            )
            continue

        text, media_paths = extract_post_payload(content_item, platform)

        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    publisher_url,
                    json={
                        "platform": platform,
                        "text": text,
                        "media_paths": media_paths,
                    },
                )
                if resp.status_code in [200, 201]:
                    data = resp.json()
                    if data.get("ok"):
                        mark_post(
                            post_id=post_id,
                            status="posted",
                            attempts=attempts + 1,
                            next_try_at=post["next_try_at"],
                            post_url=data.get("post_url", ""),
                            error="",
                        )
                        continue
                    else:
                        error_msg = data.get("error") or "Unknown publisher error"
                elif resp.status_code in [400, 422]:
                    error_msg = resp.json().get("detail") or resp.text
                else:
                    error_msg = f"Publisher HTTP {resp.status_code}: {resp.text}"

        except Exception as e:
            error_msg = f"Failed to contact publisher: {str(e)}"

        # Handle failure / retry logic
        new_attempts = attempts + 1
        if new_attempts >= 3:
            mark_post(
                post_id=post_id,
                status="failed",
                attempts=new_attempts,
                next_try_at=post["next_try_at"],
                post_url="",
                error=error_msg,
            )
        else:
            next_retry = (datetime.now(timezone.utc) + timedelta(seconds=60)).isoformat()
            mark_post(
                post_id=post_id,
                status="pending",
                attempts=new_attempts,
                next_try_at=next_retry,
                post_url="",
                error=error_msg,
            )

    return processed_count


async def run_worker_loop(interval_seconds: int = 30):
    """Background polling loop."""
    logger.info("Scheduler worker loop started.")
    while True:
        try:
            process_due_posts()
        except Exception as e:
            logger.error(f"Error in scheduler worker: {e}", exc_info=True)
        await asyncio.sleep(interval_seconds)
