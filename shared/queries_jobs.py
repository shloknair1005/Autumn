"""Database queries and helpers for jobs and job logs."""

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from shared.db import connect


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_job(
    source_kind: str,
    source_value: str,
    options: Dict[str, Any],
    job_id: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Create a new job row with queued status and pending format statuses."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        jid = job_id or uuid.uuid4().hex
        now = _utc_now_iso()
        format_status = {"blog": "pending", "carousel": "pending", "video": "pending"}

        options_json = json.dumps(options)
        format_status_json = json.dumps(format_status)

        conn.execute(
            """
            INSERT INTO jobs (id, created_at, source_kind, source_value, options, status, format_status, error)
            VALUES (?, ?, ?, ?, ?, 'queued', ?, '');
            """,
            (jid, now, source_kind, source_value, options_json, format_status_json),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()

    return get_job(jid)  # type: ignore


def get_job(job_id: str, conn: Optional[sqlite3.Connection] = None) -> Optional[Dict[str, Any]]:
    """Fetch a job by ID, including its logs."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute("SELECT * FROM jobs WHERE id = ?;", (job_id,))
        row = cur.fetchone()
        if not row:
            return None

        job = dict(row)
        try:
            job["options"] = json.loads(job["options"])
        except Exception:
            pass

        try:
            job["format_status"] = json.loads(job["format_status"])
        except Exception:
            pass

        try:
            job["sources"] = json.loads(job.get("sources", "[]") or "[]")
        except Exception:
            job["sources"] = []

        # Fetch logs
        log_cur = conn.execute(
            "SELECT at, message FROM job_logs WHERE job_id = ? ORDER BY id ASC;",
            (job_id,),
        )
        job["logs"] = [dict(r) for r in log_cur.fetchall()]
        return job
    finally:
        if should_close:
            conn.close()


def list_jobs(conn: Optional[sqlite3.Connection] = None) -> List[Dict[str, Any]]:
    """List all jobs ordered newest first (by created_at descending)."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC;")
        rows = cur.fetchall()
        jobs = []
        for r in rows:
            j = dict(r)
            try:
                j["options"] = json.loads(j["options"])
            except Exception:
                pass
            try:
                j["format_status"] = json.loads(j["format_status"])
            except Exception:
                pass
            try:
                j["sources"] = json.loads(j.get("sources", "[]") or "[]")
            except Exception:
                j["sources"] = []
            jobs.append(j)
        return jobs
    finally:
        if should_close:
            conn.close()


def delete_job(job_id: str, conn: Optional[sqlite3.Connection] = None) -> bool:
    """Delete a job and its logs. Returns True if job was found and deleted."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute("SELECT id FROM jobs WHERE id = ?;", (job_id,))
        if not cur.fetchone():
            return False

        conn.execute("DELETE FROM regeneration_events WHERE job_id = ?;", (job_id,))
        conn.execute("DELETE FROM job_logs WHERE job_id = ?;", (job_id,))
        conn.execute("DELETE FROM jobs WHERE id = ?;", (job_id,))
        conn.commit()
        return True
    finally:
        if should_close:
            conn.close()


def add_log(job_id: str, message: str, conn: Optional[sqlite3.Connection] = None) -> None:
    """Append a log line to job_logs."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        now = _utc_now_iso()
        conn.execute(
            "INSERT INTO job_logs (job_id, at, message) VALUES (?, ?, ?);",
            (job_id, now, message),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()


def update_job_status(
    job_id: str,
    status: str,
    error: str = "",
    conn: Optional[sqlite3.Connection] = None,
) -> None:
    """Update job status and optional error message."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        conn.execute(
            "UPDATE jobs SET status = ?, error = ? WHERE id = ?;",
            (status, error, job_id),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()


def update_job_options(
    job_id: str,
    options: Dict[str, Any],
    conn: Optional[sqlite3.Connection] = None,
) -> None:
    """Update the serialized options JSON on a job row."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        conn.execute(
            "UPDATE jobs SET options = ? WHERE id = ?;",
            (json.dumps(options or {}), job_id),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()


def update_job_transcript(
    job_id: str,
    transcript: str,
    sources: Optional[List[str]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> None:
    """Store the extracted transcript and source URLs on the job row."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        sources_json = json.dumps(sources or [])
        conn.execute(
            "UPDATE jobs SET transcript = ?, sources = ? WHERE id = ?;",
            (transcript, sources_json, job_id),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()


def update_format_status(
    job_id: str,
    format_key: str,
    status: str,
    conn: Optional[sqlite3.Connection] = None,
) -> None:
    """Update status of a specific format inside format_status JSON."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute("SELECT format_status FROM jobs WHERE id = ?;", (job_id,))
        row = cur.fetchone()
        if not row:
            return
        try:
            fmt_status = json.loads(row["format_status"])
        except Exception:
            fmt_status = {}

        fmt_status[format_key] = status
        conn.execute(
            "UPDATE jobs SET format_status = ? WHERE id = ?;",
            (json.dumps(fmt_status), job_id),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()


def create_regeneration_event(
    job_id: str,
    formats: List[str],
    feedback: str = "",
    reflection_notes: Optional[Dict[str, str]] = None,
    event_id: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Record a selective content refinement / reflection run for a job."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    eid = event_id or f"regen_{uuid.uuid4().hex[:12]}"
    now = _utc_now_iso()
    formats_json = json.dumps(formats)
    notes_json = json.dumps(reflection_notes or {})

    try:
        conn.execute(
            """
            INSERT INTO regeneration_events (id, job_id, formats, feedback, reflection_notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (eid, job_id, formats_json, feedback or "", notes_json, now),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()

    return {
        "id": eid,
        "job_id": job_id,
        "formats": formats,
        "feedback": feedback or "",
        "reflection_notes": reflection_notes or {},
        "created_at": now,
    }


def update_regeneration_event_notes(
    event_id: str,
    reflection_notes: Dict[str, str],
    conn: Optional[sqlite3.Connection] = None,
) -> None:
    """Update reflection summary notes for a regeneration event."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        conn.execute(
            "UPDATE regeneration_events SET reflection_notes = ? WHERE id = ?;",
            (json.dumps(reflection_notes or {}), event_id),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()


def list_regeneration_events(
    job_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    """List all regeneration events for a job, newest first."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute(
            "SELECT * FROM regeneration_events WHERE job_id = ? ORDER BY created_at DESC;",
            (job_id,),
        )
        events = []
        for r in cur.fetchall():
            ev = dict(r)
            try:
                ev["formats"] = json.loads(ev.get("formats", "[]"))
            except Exception:
                ev["formats"] = []
            try:
                ev["reflection_notes"] = json.loads(ev.get("reflection_notes", "{}"))
            except Exception:
                ev["reflection_notes"] = {}
            events.append(ev)
        return events
    finally:
        if should_close:
            conn.close()
