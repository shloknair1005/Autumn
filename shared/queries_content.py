"""Database queries for content items and preset templates."""

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from shared.db import connect


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_content(
    job_id: str,
    format_type: str,
    template: str,
    title: str,
    files: List[str],
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Create a new content item record."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    cid = uuid.uuid4().hex
    now = _utc_now_iso()
    files_json = json.dumps(files)

    try:
        conn.execute(
            """
            INSERT INTO content_items (id, job_id, format, template, title, files, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (cid, job_id, format_type, template, title, files_json, now),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()

    return {
        "id": cid,
        "job_id": job_id,
        "format": format_type,
        "template": template,
        "title": title,
        "files": files,
        "created_at": now,
    }


def list_content(job_id: str, conn: Optional[sqlite3.Connection] = None) -> List[Dict[str, Any]]:
    """List all content items for a job."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute(
            "SELECT * FROM content_items WHERE job_id = ? ORDER BY created_at ASC;",
            (job_id,),
        )
        items = []
        for row in cur.fetchall():
            item = dict(row)
            try:
                item["files"] = json.loads(item.get("files", "[]"))
            except Exception:
                item["files"] = []
            items.append(item)
        return items
    finally:
        if should_close:
            conn.close()


def list_all_content(conn: Optional[sqlite3.Connection] = None) -> List[Dict[str, Any]]:
    """List all content items across all jobs, newest first."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute("SELECT * FROM content_items ORDER BY created_at DESC;")
        items = []
        for row in cur.fetchall():
            item = dict(row)
            try:
                item["files"] = json.loads(item.get("files", "[]"))
            except Exception:
                item["files"] = []
            items.append(item)
        return items
    finally:
        if should_close:
            conn.close()


def get_content(content_id: str, conn: Optional[sqlite3.Connection] = None) -> Optional[Dict[str, Any]]:
    """Get a content item by ID."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute("SELECT * FROM content_items WHERE id = ?;", (content_id,))
        row = cur.fetchone()
        if not row:
            return None
        item = dict(row)
        try:
            item["files"] = json.loads(item.get("files", "[]"))
        except Exception:
            item["files"] = []
        return item
    finally:
        if should_close:
            conn.close()


def append_content_files(
    content_id: str,
    new_files: List[str],
    conn: Optional[sqlite3.Connection] = None,
) -> List[str]:
    """Append new file paths to an existing content item."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute("SELECT files FROM content_items WHERE id = ?;", (content_id,))
        row = cur.fetchone()
        if not row:
            return new_files

        try:
            current_files = json.loads(row["files"])
        except Exception:
            current_files = []

        # Avoid duplicates while preserving order
        for f in new_files:
            if f not in current_files:
                current_files.append(f)

        conn.execute(
            "UPDATE content_items SET files = ? WHERE id = ?;",
            (json.dumps(current_files), content_id),
        )
        conn.commit()
        return current_files
    finally:
        if should_close:
            conn.close()


def list_templates(format_filter: Optional[str] = None, conn: Optional[sqlite3.Connection] = None) -> List[Dict[str, Any]]:
    """List templates, optionally filtered by format."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        if format_filter:
            cur = conn.execute("SELECT * FROM templates WHERE format = ? ORDER BY id ASC;", (format_filter,))
        else:
            cur = conn.execute("SELECT * FROM templates ORDER BY id ASC;")
        return [dict(r) for r in cur.fetchall()]
    finally:
        if should_close:
            conn.close()


def get_template(
    template_id: str,
    format_type: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[Dict[str, Any]]:
    """Get a template by ID, optionally matching format."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        if format_type:
            cur = conn.execute(
                "SELECT * FROM templates WHERE id = ? AND format = ?;",
                (template_id, format_type),
            )
        else:
            cur = conn.execute("SELECT * FROM templates WHERE id = ?;", (template_id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        if should_close:
            conn.close()


def update_content_title(
    job_id: str,
    format_type: str,
    title: str,
    conn: Optional[sqlite3.Connection] = None,
) -> bool:
    """Update title of an existing content item."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute(
            "UPDATE content_items SET title = ? WHERE job_id = ? AND format = ?;",
            (title, job_id, format_type),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        if should_close:
            conn.close()
