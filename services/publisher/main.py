"""Publisher service entrypoint and routes."""

from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from shared import registry
# Import adapters so they register with the shared registry
import services.publisher.adapters.mastodon  # noqa: F401
import services.publisher.adapters.x  # noqa: F401
import services.publisher.adapters.linkedin  # noqa: F401
import services.publisher.adapters.facebook  # noqa: F401
import services.publisher.adapters.instagram  # noqa: F401

app = FastAPI(title="publisher")


class PublishRequest(BaseModel):
    platform: str
    text: str
    media_paths: Optional[List[str]] = Field(default_factory=list)


@app.get("/health")
def health():
    return {"service": "publisher", "ok": True}


@app.post("/publish")
def publish(req: PublishRequest):
    platform_key = req.platform.lower().strip()
    available_platforms = registry.list("platform")

    if platform_key not in available_platforms:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown platform '{req.platform}'. Available platforms: {available_platforms}",
        )

    adapter = registry.create("platform", platform_key)

    # Check credentials
    if hasattr(adapter, "validate_credentials"):
        cred_err = adapter.validate_credentials()
        if cred_err:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=cred_err,
            )

    result = adapter.publish(text=req.text, media_paths=req.media_paths)
    if not result.get("ok"):
        err = result.get("error", "Publish failed")
        if "missing environment variable" in err.lower():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err)

    return result
