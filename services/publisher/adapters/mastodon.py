"""Mastodon platform adapter strategy."""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

from shared import registry
from services.publisher.adapters.base import PlatformAdapter

MAX_MASTODON_CHARS = 500


@registry.register("platform", "mastodon")
class MastodonAdapter(PlatformAdapter):
    """Mastodon publishing adapter using REST API v1/v2."""

    def __init__(self, base_url: Optional[str] = None, access_token: Optional[str] = None):
        self.base_url = (base_url or os.environ.get("MASTODON_BASE_URL", "")).rstrip("/")
        self.access_token = access_token or os.environ.get("MASTODON_ACCESS_TOKEN", "")

    def validate_credentials(self) -> Optional[str]:
        if not self.base_url:
            return "Missing environment variable: MASTODON_BASE_URL"
        if not self.access_token:
            return "Missing environment variable: MASTODON_ACCESS_TOKEN"
        return None

    def publish(self, text: str, media_paths: Optional[List[str]] = None) -> Dict[str, Any]:
        cred_err = self.validate_credentials()
        if cred_err:
            return {"ok": False, "post_url": None, "error": cred_err}

        # Truncate text if exceeding limit
        clean_text = (text or "").strip()
        if len(clean_text) > MAX_MASTODON_CHARS:
            clean_text = clean_text[: MAX_MASTODON_CHARS - 3] + "..."

        headers = {
            "Authorization": f"Bearer {self.access_token}",
        }

        media_ids: List[str] = []
        try:
            with httpx.Client(timeout=30.0) as client:
                # 1. Upload media if present (up to 4 items)
                if media_paths:
                    for m_path in media_paths[:4]:
                        p = Path(m_path)
                        if not p.exists():
                            continue
                        with open(p, "rb") as f:
                            files = {"file": (p.name, f)}
                            upload_resp = client.post(
                                f"{self.base_url}/api/v2/media",
                                headers=headers,
                                files=files,
                            )
                            if upload_resp.status_code in [200, 202]:
                                m_id = upload_resp.json().get("id")
                                if m_id:
                                    media_ids.append(m_id)

                # 2. Post status
                payload: Dict[str, Any] = {"status": clean_text}
                if media_ids:
                    payload["media_ids"] = media_ids

                resp = client.post(
                    f"{self.base_url}/api/v1/statuses",
                    headers=headers,
                    json=payload,
                )

                if resp.status_code in [200, 201]:
                    data = resp.json()
                    post_url = data.get("url") or data.get("uri")
                    return {"ok": True, "post_url": post_url, "error": None}
                else:
                    return {
                        "ok": False,
                        "post_url": None,
                        "error": f"Mastodon API error {resp.status_code}: {resp.text}",
                    }
        except Exception as e:
            return {"ok": False, "post_url": None, "error": f"Network exception: {str(e)}"}
