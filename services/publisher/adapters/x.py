"""X (formerly Twitter) platform adapter strategy."""

import os
from typing import Any, Dict, List, Optional
import httpx

from shared import registry
from services.publisher.adapters.base import PlatformAdapter

MAX_X_CHARS = 280


@registry.register("platform", "x")
class XAdapter(PlatformAdapter):
    """X (Twitter) publishing adapter using Twitter API v2."""

    def __init__(
        self,
        bearer_token: Optional[str] = None,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        access_token: Optional[str] = None,
        access_token_secret: Optional[str] = None,
    ):
        self.bearer_token = bearer_token or os.environ.get("X_BEARER_TOKEN", "")
        self.api_key = api_key or os.environ.get("X_API_KEY", "")
        self.api_secret = api_secret or os.environ.get("X_API_SECRET", "")
        self.access_token = access_token or os.environ.get("X_ACCESS_TOKEN", "")
        self.access_token_secret = access_token_secret or os.environ.get("X_ACCESS_TOKEN_SECRET", "")

    def validate_credentials(self) -> Optional[str]:
        if not self.bearer_token and not (self.api_key and self.access_token):
            return "Missing environment variable: X_BEARER_TOKEN (or X_API_KEY and X_ACCESS_TOKEN)"
        return None

    def publish(self, text: str, media_paths: Optional[List[str]] = None) -> Dict[str, Any]:
        cred_err = self.validate_credentials()
        if cred_err:
            return {"ok": False, "post_url": None, "error": cred_err}

        clean_text = (text or "").strip()
        if len(clean_text) > MAX_X_CHARS:
            clean_text = clean_text[: MAX_X_CHARS - 3] + "..."

        headers = {
            "Content-Type": "application/json",
        }
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"
        else:
            headers["Authorization"] = f"Bearer {self.access_token}"

        payload = {"text": clean_text}

        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    "https://api.x.com/2/tweets",
                    headers=headers,
                    json=payload,
                )
                if resp.status_code in [200, 201]:
                    data = resp.json()
                    tweet_id = data.get("data", {}).get("id") or "status"
                    post_url = f"https://x.com/i/status/{tweet_id}"
                    return {"ok": True, "post_url": post_url, "error": None}
                else:
                    return {
                        "ok": False,
                        "post_url": None,
                        "error": f"X API error {resp.status_code}: {resp.text}",
                    }
        except Exception as e:
            return {"ok": False, "post_url": None, "error": f"Network exception: {str(e)}"}
