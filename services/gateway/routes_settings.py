"""Gateway settings routes for brand block and template defaults."""

from typing import Any, Dict
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from shared.db import connect

router = APIRouter(prefix="/api/settings", tags=["settings"])

DEFAULT_SETTINGS: Dict[str, str] = {
    "brand_name": "",
    "brand_handle": "",
    "brand_hashtags": "",
    "default_template_blog": "classic",
    "default_template_carousel": "classic",
    "default_template_video": "explainer",
    "default_image_method": "code_rendered",
}

ALLOWED_KEYS = set(DEFAULT_SETTINGS.keys())


def get_all_settings() -> Dict[str, str]:
    """Retrieve all settings merged with default fallback values."""
    settings = dict(DEFAULT_SETTINGS)
    with connect() as conn:
        rows = conn.execute("SELECT key, value FROM settings;").fetchall()
        for r in rows:
            if r["key"] in ALLOWED_KEYS:
                settings[r["key"]] = r["value"]
    return settings


@router.get("")
def read_settings() -> Dict[str, str]:
    """Return the seven settings with stored or default values."""
    return get_all_settings()


@router.put("")
def update_settings(payload: Dict[str, Any]) -> Dict[str, str]:
    """Update settings. Validates against allowlist; empty string deletes the stored row."""
    # Validate keys
    for k in payload.keys():
        if k not in ALLOWED_KEYS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unknown settings key '{k}'. Allowed keys: {sorted(list(ALLOWED_KEYS))}",
            )

    with connect() as conn:
        for k, v in payload.items():
            val_str = str(v).strip() if v is not None else ""
            if not val_str:
                conn.execute("DELETE FROM settings WHERE key = ?;", (k,))
            else:
                conn.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?);",
                    (k, val_str),
                )
        conn.commit()

    return get_all_settings()
