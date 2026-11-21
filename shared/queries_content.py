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


def _hydrate_template_row(row: Any) -> Dict[str, Any]:
    """Convert a SQLite templates row into a clean dictionary with parsed JSON configs."""
    t = dict(row)
    t["is_custom"] = bool(t.get("is_custom", 0))
    t["base_template_id"] = t.get("base_template_id") or ""
    t["source_url"] = t.get("source_url") or ""
    for json_field in ("structure_spec", "theme_config"):
        raw = t.get(json_field)
        if isinstance(raw, dict):
            continue
        try:
            t[json_field] = json.loads(raw or "{}") if raw else {}
        except Exception:
            t[json_field] = {}
    return t


def list_templates(format_filter: Optional[str] = None, conn: Optional[sqlite3.Connection] = None) -> List[Dict[str, Any]]:
    """List templates, optionally filtered by format."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        if format_filter:
            cur = conn.execute(
                "SELECT * FROM templates WHERE format = ? ORDER BY is_custom ASC, id ASC;",
                (format_filter,),
            )
        else:
            cur = conn.execute("SELECT * FROM templates ORDER BY is_custom ASC, format ASC, id ASC;")
        return [_hydrate_template_row(r) for r in cur.fetchall()]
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
        return _hydrate_template_row(row) if row else None
    finally:
        if should_close:
            conn.close()


def get_template_by_name(
    format_type: str,
    name: str,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[Dict[str, Any]]:
    """Find a template by case-insensitive name within a format."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute(
            "SELECT * FROM templates WHERE format = ? AND LOWER(name) = LOWER(?);",
            (format_type, name.strip()),
        )
        row = cur.fetchone()
        return _hydrate_template_row(row) if row else None
    finally:
        if should_close:
            conn.close()


def create_custom_template(
    format_type: str,
    name: str,
    body: str,
    base_template_id: str = "",
    source_url: str = "",
    structure_spec: Optional[Dict[str, Any]] = None,
    theme_config: Optional[Dict[str, Any]] = None,
    template_id: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Create and persist a custom template extracted from a post or user blueprint."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    tid = template_id or f"custom_{uuid.uuid4().hex[:8]}"
    now = _utc_now_iso()
    spec_json = json.dumps(structure_spec or {})
    theme_json = json.dumps(theme_config or {})

    try:
        conn.execute(
            """
            INSERT INTO templates (
                id, format, name, body, is_custom, base_template_id, source_url, structure_spec, theme_config, created_at
            ) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?);
            """,
            (
                tid,
                format_type,
                name.strip(),
                body.strip(),
                base_template_id.strip(),
                source_url.strip(),
                spec_json,
                theme_json,
                now,
            ),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()

    return get_template(tid, format_type=format_type)  # type: ignore


def update_custom_template(
    format_type: str,
    template_id: str,
    updates: Dict[str, Any],
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[Dict[str, Any]]:
    """Update a custom template's name, body, base_template_id, structure_spec, or theme_config."""
    existing = get_template(template_id, format_type=format_type, conn=conn)
    if not existing or not existing.get("is_custom"):
        return None

    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    name = (updates.get("name") if updates.get("name") is not None else existing["name"]).strip()
    body = (updates.get("body") if updates.get("body") is not None else existing["body"]).strip()
    base_id = (
        updates.get("base_template_id")
        if updates.get("base_template_id") is not None
        else existing.get("base_template_id", "")
    ).strip()
    spec = updates.get("structure_spec") if updates.get("structure_spec") is not None else existing.get("structure_spec", {})
    theme = updates.get("theme_config") if updates.get("theme_config") is not None else existing.get("theme_config", {})

    try:
        conn.execute(
            """
            UPDATE templates
            SET name = ?, body = ?, base_template_id = ?, structure_spec = ?, theme_config = ?
            WHERE id = ? AND format = ? AND is_custom = 1;
            """,
            (name, body, base_id, json.dumps(spec), json.dumps(theme), template_id, format_type),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()

    return get_template(template_id, format_type=format_type)


def delete_custom_template(
    format_type: str,
    template_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> bool:
    """Delete a custom template. Built-in templates (is_custom = 0) cannot be deleted."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute(
            "DELETE FROM templates WHERE id = ? AND format = ? AND is_custom = 1;",
            (template_id, format_type),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        if should_close:
            conn.close()


def resolve_strategy_key(registered_keys: List[str], template_row: Dict[str, Any], default_key: str) -> str:
    """Resolve the registered Python strategy key for either a built-in or custom template."""
    tid = str(template_row.get("id") or "").strip()
    if tid in registered_keys:
        return tid
    base_id = str(template_row.get("base_template_id") or "").strip()
    if base_id in registered_keys:
        return base_id
    return default_key


def format_effective_template_body(template_row: Dict[str, Any]) -> str:
    """Combine template body with extracted structural rules for custom templates."""
    body = str(template_row.get("body") or "").strip()
    spec = template_row.get("structure_spec")
    if not isinstance(spec, dict) or not spec:
        return body

    rules = []
    if spec.get("tone"):
        rules.append(f"Tone & Voice: {spec['tone']}")
    if spec.get("hook_style"):
        rules.append(f"Opening Hook Style: {spec['hook_style']}")
    if spec.get("section_count"):
        rules.append(f"Target Section/Slide Count: ~{spec['section_count']}")
    if spec.get("cta_style"):
        rules.append(f"Closing CTA Style: {spec['cta_style']}")
    if spec.get("uses_code") is False:
        rules.append("Code Snippets: Only include code if essential; keep non-code narrative natural.")
    if spec.get("uses_tables") is True:
        rules.append("Comparison Table: Include a clear comparison table matching the reference style.")
    if not rules:
        return body

    return f"{body}\n\nEXTRACTED TEMPLATE BLUEPRINT CONSTRAINTS:\n" + "\n".join(f"- {r}" for r in rules)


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


def save_template_draft(
    job_id: str,
    format_type: str,
    template_id: str,
    draft_data: Dict[str, Any],
    preview_html: str = "",
    is_selected: bool = False,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Insert or replace a pre-computed candidate template draft."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    did = uuid.uuid4().hex
    now = _utc_now_iso()
    data_json = json.dumps(draft_data)
    sel_int = 1 if is_selected else 0

    try:
        conn.execute(
            """
            INSERT INTO template_drafts (id, job_id, format, template_id, draft_data, preview_html, is_selected, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id, format, template_id) DO UPDATE SET
                draft_data = excluded.draft_data,
                preview_html = excluded.preview_html,
                is_selected = excluded.is_selected,
                created_at = excluded.created_at;
            """,
            (did, job_id, format_type, template_id, data_json, preview_html, sel_int, now),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()

    return {
        "id": did,
        "job_id": job_id,
        "format": format_type,
        "template_id": template_id,
        "draft_data": draft_data,
        "preview_html": preview_html,
        "is_selected": is_selected,
        "created_at": now,
    }


def list_template_drafts(
    job_id: str,
    format_type: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    """List all candidate drafts for a job, optionally filtered by format."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        if format_type:
            cur = conn.execute(
                "SELECT * FROM template_drafts WHERE job_id = ? AND format = ? ORDER BY created_at ASC;",
                (job_id, format_type),
            )
        else:
            cur = conn.execute(
                "SELECT * FROM template_drafts WHERE job_id = ? ORDER BY format ASC, created_at ASC;",
                (job_id,),
            )
        drafts = []
        for row in cur.fetchall():
            draft_data = {}
            if row["draft_data"]:
                try:
                    draft_data = json.loads(row["draft_data"])
                except Exception:
                    pass
            drafts.append(
                {
                    "id": row["id"],
                    "job_id": row["job_id"],
                    "format": row["format"],
                    "template_id": row["template_id"],
                    "draft_data": draft_data,
                    "preview_html": row["preview_html"],
                    "is_selected": bool(row["is_selected"]),
                    "created_at": row["created_at"],
                }
            )
        return drafts
    finally:
        if should_close:
            conn.close()


def get_template_draft(
    job_id: str,
    format_type: str,
    template_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch a single template draft by job, format, and template_id."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute(
            "SELECT * FROM template_drafts WHERE job_id = ? AND format = ? AND template_id = ?;",
            (job_id, format_type, template_id),
        )
        row = cur.fetchone()
        if not row:
            return None
        draft_data = {}
        if row["draft_data"]:
            try:
                draft_data = json.loads(row["draft_data"])
            except Exception:
                pass
        return {
            "id": row["id"],
            "job_id": row["job_id"],
            "format": row["format"],
            "template_id": row["template_id"],
            "draft_data": draft_data,
            "preview_html": row["preview_html"],
            "is_selected": bool(row["is_selected"]),
            "created_at": row["created_at"],
        }
    finally:
        if should_close:
            conn.close()


def select_template_draft(
    job_id: str,
    format_type: str,
    template_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> bool:
    """Mark one template draft as selected for a job and format, deselecting all others in that format."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        conn.execute(
            "UPDATE template_drafts SET is_selected = 0 WHERE job_id = ? AND format = ?;",
            (job_id, format_type),
        )
        cur = conn.execute(
            "UPDATE template_drafts SET is_selected = 1 WHERE job_id = ? AND format = ? AND template_id = ?;",
            (job_id, format_type, template_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        if should_close:
            conn.close()
