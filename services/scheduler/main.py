"""Scheduler microservice: queue management, post scheduling, and background worker lifecycle."""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from shared.queries_content import get_content
from shared.queries_schedule import create_posts, list_posts
from services.scheduler.worker import run_worker_loop

SUPPORTED_PLATFORMS = {"mastodon", "x", "linkedin", "facebook", "instagram"}


class ScheduleRequest(BaseModel):
    content_id: str
    platforms: List[str] = Field(..., min_length=1)
    scheduled_at: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start background worker task
    task = asyncio.create_task(run_worker_loop(30))
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="scheduler", lifespan=lifespan)


@app.get("/health")
def health():
    return {"service": "scheduler", "ok": True}


@app.post("/posts", status_code=status.HTTP_201_CREATED)
def schedule_posts(req: ScheduleRequest):
    # 1. Validate content_id exists
    content = get_content(req.content_id)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content item '{req.content_id}' not found.",
        )

    # 2. Validate platforms
    platforms_clean = [p.lower().strip() for p in req.platforms]
    for p in platforms_clean:
        if p not in SUPPORTED_PLATFORMS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unsupported platform '{p}'. Supported: {sorted(list(SUPPORTED_PLATFORMS))}",
            )

    # 3. Parse scheduled_at
    try:
        dt = datetime.fromisoformat(req.scheduled_at)
        # If naive, assume local time and convert to UTC
        if dt.tzinfo is None:
            # Assume local system timezone
            dt = dt.astimezone()
        utc_dt = dt.astimezone(timezone.utc)
        utc_iso = utc_dt.isoformat()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid ISO datetime string for scheduled_at: {e}",
        )

    now_utc = datetime.now(timezone.utc)
    if utc_dt < now_utc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot schedule in the past.",
        )

    # Create scheduled rows
    created = create_posts(
        content_id=req.content_id,
        platforms=platforms_clean,
        scheduled_at=utc_iso,
    )
    return {"ids": [item["id"] for item in created]}


@app.get("/posts")
def get_posts():
    return {"posts": list_posts()}
