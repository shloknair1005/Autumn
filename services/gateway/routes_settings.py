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
    "kb_backend": "local",
    "kb_local_path": "",
    "kb_github_token": "",
    "kb_github_repo": "",
    "kb_github_branch": "main",
    "kb_github_folder": "AutumnKB",
    "kb_sharepoint_tenant_id": "",
    "kb_sharepoint_client_id": "",
    "kb_sharepoint_client_secret": "",
    "kb_sharepoint_site_url": "",
    "kb_sharepoint_folder": "AutumnKB",
}

ALLOWED_KEYS = set(DEFAULT_SETTINGS.keys())
SECRET_KEYS = {"kb_github_token", "kb_sharepoint_client_secret"}


def _mask_secret(val: str) -> str:
    if not val:
        return ""
    if len(val) <= 4:
        return "****"
    return "***" + val[-4:]


def get_raw_settings() -> Dict[str, str]:
    """Retrieve unmasked settings for internal backend services."""
    settings = dict(DEFAULT_SETTINGS)
    with connect() as conn:
        rows = conn.execute("SELECT key, value FROM settings;").fetchall()
        for r in rows:
            if r["key"] in ALLOWED_KEYS:
                settings[r["key"]] = r["value"]
    return settings


def get_all_settings() -> Dict[str, str]:
    """Retrieve all settings merged with defaults, with secrets masked."""
    settings = get_raw_settings()
    for sk in SECRET_KEYS:
        if settings.get(sk):
            settings[sk] = _mask_secret(settings[sk])
    return settings


@router.get("")
def read_settings() -> Dict[str, str]:
    """Return all settings with stored or default values (secrets masked)."""
    return get_all_settings()


@router.put("")
def update_settings(payload: Dict[str, Any]) -> Dict[str, str]:
    """Update settings. Validates against allowlist; preserves secrets if masked placeholder sent."""
    for k in payload.keys():
        if k not in ALLOWED_KEYS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unknown settings key '{k}'. Allowed keys: {sorted(list(ALLOWED_KEYS))}",
            )

    with connect() as conn:
        for k, v in payload.items():
            val_str = str(v).strip() if v is not None else ""
            if k in SECRET_KEYS and (val_str.startswith("***") or val_str == "****"):
                continue
            if not val_str:
                conn.execute("DELETE FROM settings WHERE key = ?;", (k,))
            else:
                conn.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?);",
                    (k, val_str),
                )
        conn.commit()

    return get_all_settings()
