"""LinkedIn platform adapter strategy."""

import os
from typing import Any, Dict, List, Optional
import httpx

from shared import registry
from services.publisher.adapters.base import PlatformAdapter

MAX_LINKEDIN_CHARS = 3000


@registry.register("platform", "linkedin")
class LinkedInAdapter(PlatformAdapter):
    """LinkedIn publishing adapter using UGC Posts API."""

    def __init__(
        self,
        access_token: Optional[str] = None,
        author_urn: Optional[str] = None,
    ):
        self.access_token = access_token or os.environ.get("LINKEDIN_ACCESS_TOKEN", "")
        self.author_urn = author_urn or os.environ.get("LINKEDIN_PERSON_URN") or os.environ.get("LINKEDIN_AUTHOR_URN", "")

    def validate_credentials(self) -> Optional[str]:
        if not self.access_token:
            return "Missing environment variable: LINKEDIN_ACCESS_TOKEN"
        return None

    def _resolve_author_urn(self, client: httpx.Client, headers: Dict[str, str]) -> Optional[str]:
        if self.author_urn:
            return self.author_urn
        try:
            # Query userinfo for the user sub
            resp = client.get("https://api.linkedin.com/v2/userinfo", headers=headers)
            if resp.status_code == 200:
                sub = resp.json().get("sub")
                if sub:
                    return f"urn:li:person:{sub}"
            # Fallback to /v2/me
            resp_me = client.get("https://api.linkedin.com/v2/me", headers=headers)
            if resp_me.status_code == 200:
                mid = resp_me.json().get("id")
                if mid:
                    return f"urn:li:person:{mid}"
        except Exception:
            pass
        return None

    def publish(self, text: str, media_paths: Optional[List[str]] = None) -> Dict[str, Any]:
        cred_err = self.validate_credentials()
        if cred_err:
            return {"ok": False, "post_url": None, "error": cred_err}

        clean_text = (text or "").strip()
        if len(clean_text) > MAX_LINKEDIN_CHARS:
            clean_text = clean_text[: MAX_LINKEDIN_CHARS - 3] + "..."

        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0",
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                author_urn = self._resolve_author_urn(client, headers)
                if not author_urn:
                    return {
                        "ok": False,
                        "post_url": None,
                        "error": "LinkedIn authorization error: Unable to resolve author URN. Provide LINKEDIN_PERSON_URN.",
                    }

                payload = {
                    "author": author_urn,
                    "lifecycleState": "PUBLISHED",
                    "specificContent": {
                        "com.linkedin.ugc.ShareContent": {
                            "shareCommentary": {"text": clean_text},
                            "shareMediaCategory": "NONE",
                        }
                    },
                    "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
                }

                resp = client.post(
                    "https://api.linkedin.com/v2/ugcPosts",
                    headers=headers,
                    json=payload,
                )

                if resp.status_code in [200, 201]:
                    data = resp.json()
                    post_urn = data.get("id", "")
                    post_url = f"https://www.linkedin.com/feed/update/{post_urn}/" if post_urn else "https://www.linkedin.com/feed/"
                    return {"ok": True, "post_url": post_url, "error": None}
                else:
                    return {
                        "ok": False,
                        "post_url": None,
                        "error": f"LinkedIn API error {resp.status_code}: {resp.text}",
                    }
        except Exception as e:
            return {"ok": False, "post_url": None, "error": f"Network exception: {str(e)}"}
