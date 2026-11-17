"""Database queries for user-defined configuration presets."""

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from shared.db import connect


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    """Convert config_presets SQLite Row to python dict with JSON deserialization."""
    d = dict(row)
    # Deserialize JSON fields
    for json_field in ("formats", "templates", "target_channels"):
        val = d.get(json_field)
        if isinstance(val, str):
            try:
                d[json_field] = json.loads(val)
            except Exception:
                d[json_field] = [] if json_field != "templates" else {}
        elif val is None:
            d[json_field] = [] if json_field != "templates" else {}

    d["is_default"] = bool(d.get("is_default", 0))
    d["include_infographics"] = bool(d.get("include_infographics", 1))
    d["infographic_count"] = d.get("infographic_count") or "auto"
    return d


def create_preset(
    name: str,
    description: str = "",
    is_default: bool = False,
    formats: Optional[List[str]] = None,
    templates: Optional[Dict[str, str]] = None,
    target_channels: Optional[List[str]] = None,
    image_method: str = "code_rendered",
    include_infographics: bool = True,
    brand_name: str = "",
    brand_handle: str = "",
    brand_hashtags: str = "",
    infographic_count: str = "auto",
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Create a new configuration preset."""
    preset_id = f"preset_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc).isoformat()

    formats_json = json.dumps(formats or ["blog", "carousel", "video"])
    templates_json = json.dumps(templates or {"blog": "how_to", "carousel": "classic", "video": "explainer"})
    channels_json = json.dumps(target_channels or ["instagram", "linkedin"])
    is_def_val = 1 if is_default else 0
    inc_info_val = 1 if include_infographics else 0

    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        if is_default:
            conn.execute("UPDATE config_presets SET is_default = 0;")

        conn.execute(
            """
            INSERT INTO config_presets (
                id, name, description, is_default, formats, templates,
                target_channels, image_method, include_infographics,
                brand_name, brand_handle, brand_hashtags, infographic_count, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                preset_id,
                name.strip(),
                description.strip(),
                is_def_val,
                formats_json,
                templates_json,
                channels_json,
                image_method,
                inc_info_val,
                brand_name.strip(),
                brand_handle.strip(),
                brand_hashtags.strip(),
                infographic_count.strip() or "auto",
                now,
                now,
            ),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()

    preset = get_preset(preset_id)
    if not preset:
        raise RuntimeError("Failed to retrieve newly created preset")
    return preset


def get_preset(preset_id: str, conn: Optional[sqlite3.Connection] = None) -> Optional[Dict[str, Any]]:
    """Retrieve a configuration preset by ID."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute("SELECT * FROM config_presets WHERE id = ?;", (preset_id,))
        row = cur.fetchone()
        return _row_to_dict(row) if row else None
    finally:
        if should_close:
            conn.close()


def get_preset_by_name(name: str, conn: Optional[sqlite3.Connection] = None) -> Optional[Dict[str, Any]]:
    """Retrieve a configuration preset by name (case-insensitive)."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute("SELECT * FROM config_presets WHERE LOWER(name) = LOWER(?);", (name.strip(),))
        row = cur.fetchone()
        return _row_to_dict(row) if row else None
    finally:
        if should_close:
            conn.close()


def list_presets(conn: Optional[sqlite3.Connection] = None) -> List[Dict[str, Any]]:
    """List all presets, sorted with the default first, then alphabetically by name."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute("SELECT * FROM config_presets ORDER BY is_default DESC, name ASC;")
        rows = cur.fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        if should_close:
            conn.close()


def update_preset(
    preset_id: str,
    updates: Dict[str, Any],
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[Dict[str, Any]]:
    """Update fields on an existing preset."""
    existing = get_preset(preset_id, conn=conn)
    if not existing:
        return None

    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    now = datetime.now(timezone.utc).isoformat()
    fields: List[str] = ["updated_at = ?"]
    params: List[Any] = [now]

    if "name" in updates and updates["name"]:
        fields.append("name = ?")
        params.append(str(updates["name"]).strip())

    if "description" in updates:
        fields.append("description = ?")
        params.append(str(updates["description"]).strip())

    if "is_default" in updates:
        is_def = bool(updates["is_default"])
        if is_def:
            conn.execute("UPDATE config_presets SET is_default = 0;")
        fields.append("is_default = ?")
        params.append(1 if is_def else 0)

    if "formats" in updates:
        fields.append("formats = ?")
        params.append(json.dumps(updates["formats"]))

    if "templates" in updates:
        fields.append("templates = ?")
        params.append(json.dumps(updates["templates"]))

    if "target_channels" in updates:
        fields.append("target_channels = ?")
        params.append(json.dumps(updates["target_channels"]))

    if "image_method" in updates:
        fields.append("image_method = ?")
        params.append(str(updates["image_method"]))

    if "include_infographics" in updates:
        fields.append("include_infographics = ?")
        params.append(1 if updates["include_infographics"] else 0)

    if "infographic_count" in updates and updates["infographic_count"]:
        fields.append("infographic_count = ?")
        params.append(str(updates["infographic_count"]).strip())

    for brand_key in ("brand_name", "brand_handle", "brand_hashtags"):
        if brand_key in updates:
            fields.append(f"{brand_key} = ?")
            params.append(str(updates[brand_key]).strip())

    params.append(preset_id)
    query = f"UPDATE config_presets SET {', '.join(fields)} WHERE id = ?;"

    try:
        conn.execute(query, tuple(params))
        conn.commit()
    finally:
        if should_close:
            conn.close()

    return get_preset(preset_id)


def delete_preset(preset_id: str, conn: Optional[sqlite3.Connection] = None) -> bool:
    """Delete a configuration preset."""
    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    try:
        cur = conn.execute("DELETE FROM config_presets WHERE id = ?;", (preset_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        if should_close:
            conn.close()


def set_default_preset(preset_id: str, conn: Optional[sqlite3.Connection] = None) -> Optional[Dict[str, Any]]:
    """Set a specific preset as default and unset all others."""
    existing = get_preset(preset_id, conn=conn)
    if not existing:
        return None

    should_close = False
    if conn is None:
        conn = connect()
        should_close = True

    now = datetime.now(timezone.utc).isoformat()
    try:
        conn.execute("UPDATE config_presets SET is_default = 0;")
        conn.execute(
            "UPDATE config_presets SET is_default = 1, updated_at = ? WHERE id = ?;",
            (now, preset_id),
        )
        conn.commit()
    finally:
        if should_close:
            conn.close()

    return get_preset(preset_id)
