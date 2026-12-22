"""Database queries for faceless screen recordings and timed infographic overlay cues."""

import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from shared.db import connect


def save_video_recording(
    job_id: str,
    filename: str,
    video_path: str,
    audio_path: str = "",
    duration: float = 0.0,
    width: int = 1920,
    height: int = 1080,
    fps: float = 30.0,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Store or update uploaded screen recording metadata."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    rec_id = uuid.uuid4().hex
    now = datetime.now(timezone.utc).isoformat()

    try:
        cur = conn.cursor()
        # Delete prior recording for this job to enforce single base recording
        cur.execute("DELETE FROM video_recordings WHERE job_id = ?;", (job_id,))
        cur.execute(
            """
            INSERT INTO video_recordings (id, job_id, filename, video_path, audio_path, duration, width, height, fps, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (rec_id, job_id, filename, video_path, audio_path, duration, width, height, fps, now),
        )
        conn.commit()
        return {
            "id": rec_id,
            "job_id": job_id,
            "filename": filename,
            "video_path": video_path,
            "audio_path": audio_path,
            "duration": duration,
            "width": width,
            "height": height,
            "fps": fps,
            "created_at": now,
        }
    finally:
        if should_close:
            conn.close()


def get_video_recording(job_id: str, conn: Optional[sqlite3.Connection] = None) -> Optional[Dict[str, Any]]:
    """Retrieve recording metadata for a job."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM video_recordings WHERE job_id = ? ORDER BY created_at DESC LIMIT 1;", (job_id,))
        row = cur.fetchone()
        if not row:
            return None
        return dict(row)
    finally:
        if should_close:
            conn.close()


def save_video_overlays_batch(
    job_id: str,
    recording_id: str,
    overlays: List[Dict[str, Any]],
    replace_all: bool = True,
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    """Insert or replace a list of timed infographic overlay cues."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    now = datetime.now(timezone.utc).isoformat()
    saved: List[Dict[str, Any]] = []

    try:
        cur = conn.cursor()
        if replace_all:
            cur.execute("DELETE FROM video_overlays WHERE job_id = ?;", (job_id,))

        for item in overlays:
            ov_id = item.get("id") or uuid.uuid4().hex
            info_id = str(item.get("infographic_id") or item.get("archetype") or "general_diagram")
            info_path = str(item.get("infographic_path") or item.get("image_path") or item.get("svg_code") or "")
            start_t = float(item.get("start_time", 0.0))
            dur = float(item.get("duration", 5.0))
            placement = str(item.get("placement") or item.get("layout_archetype") or "spotlight_pip_left")
            scale = float(item.get("scale", 1.0))
            transition = str(item.get("transition") or "fade")
            custom_label = str(item.get("custom_label") or item.get("title") or "")

            cur.execute(
                """
                INSERT INTO video_overlays (id, job_id, recording_id, infographic_id, infographic_path, start_time, duration, placement, scale, transition, custom_label, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (ov_id, job_id, recording_id, info_id, info_path, start_t, dur, placement, scale, transition, custom_label, now),
            )
            saved.append({
                "id": ov_id,
                "job_id": job_id,
                "recording_id": recording_id,
                "infographic_id": info_id,
                "infographic_path": info_path,
                "start_time": start_t,
                "duration": dur,
                "placement": placement,
                "layout_archetype": placement,
                "scale": scale,
                "transition": transition,
                "custom_label": custom_label,
                "title": custom_label,
                "created_at": now,
            })
        conn.commit()
        return saved
    finally:
        if should_close:
            conn.close()


def list_video_overlays(job_id: str, conn: Optional[sqlite3.Connection] = None) -> List[Dict[str, Any]]:
    """List all overlay cue points for a job, ordered by start_time."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM video_overlays WHERE job_id = ? ORDER BY start_time ASC;", (job_id,))
        rows = [dict(row) for row in cur.fetchall()]
        for r in rows:
            r["title"] = r.get("custom_label") or r.get("infographic_id")
            r["layout_archetype"] = r.get("placement") or "fullscreen_focus"
        return rows
    finally:
        if should_close:
            conn.close()


def delete_video_overlay(overlay_id: str, conn: Optional[sqlite3.Connection] = None) -> bool:
    """Delete a single overlay cue by ID."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM video_overlays WHERE id = ?;", (overlay_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        if should_close:
            conn.close()
