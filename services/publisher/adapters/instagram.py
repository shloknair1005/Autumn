"""Instagram Business/Creator platform adapter strategy."""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

from shared import registry
from services.publisher.adapters.base import PlatformAdapter
from services.publisher.media import to_public_url

MAX_INSTAGRAM_CHARS = 2200


@registry.register("platform", "instagram")
class InstagramAdapter(PlatformAdapter):
    """Instagram publishing adapter using Meta Graph API with Cloudinary hosting."""

    def __init__(
        self,
        ig_user_id: Optional[str] = None,
        ig_token: Optional[str] = None,
    ):
        self.ig_user_id = ig_user_id or os.environ.get("META_IG_USER_ID", "").strip()
        self.ig_token = ig_token or os.environ.get("META_IG_TOKEN", "").strip()

    def validate_credentials(self) -> Optional[str]:
        if not self.ig_user_id:
            return "Missing environment variable: META_IG_USER_ID"
        if not self.ig_token:
            return "Missing environment variable: META_IG_TOKEN"
        return None

    def publish(self, text: str, media_paths: Optional[List[str]] = None) -> Dict[str, Any]:
        cred_err = self.validate_credentials()
        if cred_err:
            return {"ok": False, "post_url": None, "error": cred_err}

        valid_media = [p for p in (media_paths or []) if Path(p).exists()]
        if not valid_media:
            return {
                "ok": False,
                "post_url": None,
                "error": "Instagram requires at least one valid image file to publish.",
            }

        clean_text = (text or "").strip()
        if len(clean_text) > MAX_INSTAGRAM_CHARS:
            clean_text = clean_text[: MAX_INSTAGRAM_CHARS - 3] + "..."

        try:
            # 1. Upload local image to public URL via Cloudinary
            public_image_url = to_public_url(valid_media[0])
        except Exception as e:
            return {
                "ok": False,
                "post_url": None,
                "error": f"Failed to generate public URL for Instagram media: {str(e)}",
            }

        try:
            with httpx.Client(timeout=30.0) as client:
                # 2. Create media container
                container_resp = client.post(
                    f"https://graph.facebook.com/v21.0/{self.ig_user_id}/media",
                    data={
                        "image_url": public_image_url,
                        "caption": clean_text,
                        "access_token": self.ig_token,
                    },
                )
                if container_resp.status_code not in [200, 201]:
                    return {
                        "ok": False,
                        "post_url": None,
                        "error": f"Instagram container creation error {container_resp.status_code}: {container_resp.text}",
                    }

                container_id = container_resp.json().get("id")
                if not container_id:
                    return {
                        "ok": False,
                        "post_url": None,
                        "error": f"Instagram container response missing id: {container_resp.text}",
                    }

                # 3. Publish container
                publish_resp = client.post(
                    f"https://graph.facebook.com/v21.0/{self.ig_user_id}/media_publish",
                    data={
                        "creation_id": container_id,
                        "access_token": self.ig_token,
                    },
                )
                if publish_resp.status_code not in [200, 201]:
                    return {
                        "ok": False,
                        "post_url": None,
                        "error": f"Instagram publish error {publish_resp.status_code}: {publish_resp.text}",
                    }

                post_id = publish_resp.json().get("id")

                # 4. Resolve permalink
                permalink_resp = client.get(
                    f"https://graph.facebook.com/v21.0/{post_id}",
                    params={"fields": "permalink", "access_token": self.ig_token},
                )
                post_url = f"https://www.instagram.com/p/{post_id}"
                if permalink_resp.status_code == 200:
                    post_url = permalink_resp.json().get("permalink") or post_url

                return {"ok": True, "post_url": post_url, "error": None}

        except Exception as e:
            return {"ok": False, "post_url": None, "error": f"Network exception: {str(e)}"}
