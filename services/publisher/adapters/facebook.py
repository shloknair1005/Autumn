"""Facebook Pages platform adapter strategy."""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

from shared import registry
from services.publisher.adapters.base import PlatformAdapter

MAX_FACEBOOK_CHARS = 5000


@registry.register("platform", "facebook")
class FacebookAdapter(PlatformAdapter):
    """Facebook Page publishing adapter using Meta Graph API."""

    def __init__(
        self,
        page_id: Optional[str] = None,
        page_token: Optional[str] = None,
    ):
        self.page_id = page_id or os.environ.get("META_PAGE_ID", "").strip()
        self.page_token = page_token or os.environ.get("META_PAGE_TOKEN", "").strip()

    def validate_credentials(self) -> Optional[str]:
        if not self.page_id:
            return "Missing environment variable: META_PAGE_ID"
        if not self.page_token:
            return "Missing environment variable: META_PAGE_TOKEN"
        return None

    def publish(self, text: str, media_paths: Optional[List[str]] = None) -> Dict[str, Any]:
        cred_err = self.validate_credentials()
        if cred_err:
            return {"ok": False, "post_url": None, "error": cred_err}

        clean_text = (text or "").strip()
        if len(clean_text) > MAX_FACEBOOK_CHARS:
            clean_text = clean_text[: MAX_FACEBOOK_CHARS - 3] + "..."

        try:
            with httpx.Client(timeout=30.0) as client:
                # If image exists, post to /{page_id}/photos
                valid_media = [p for p in (media_paths or []) if Path(p).exists()]
                if valid_media:
                    photo_path = Path(valid_media[0])
                    with open(photo_path, "rb") as f:
                        files = {"source": (photo_path.name, f)}
                        data = {
                            "caption": clean_text,
                            "access_token": self.page_token,
                        }
                        resp = client.post(
                            f"https://graph.facebook.com/v21.0/{self.page_id}/photos",
                            data=data,
                            files=files,
                        )
                else:
                    # Post to /{page_id}/feed
                    payload = {
                        "message": clean_text,
                        "access_token": self.page_token,
                    }
                    resp = client.post(
                        f"https://graph.facebook.com/v21.0/{self.page_id}/feed",
                        json=payload,
                    )

                if resp.status_code in [200, 201]:
                    data = resp.json()
                    post_id = data.get("post_id") or data.get("id")
                    post_url = f"https://www.facebook.com/{post_id}" if post_id else "https://www.facebook.com"
                    return {"ok": True, "post_url": post_url, "error": None}
                else:
                    return {
                        "ok": False,
                        "post_url": None,
                        "error": f"Facebook API error {resp.status_code}: {resp.text}",
                    }
        except Exception as e:
            return {"ok": False, "post_url": None, "error": f"Network exception: {str(e)}"}
