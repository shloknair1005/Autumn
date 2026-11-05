"""Media upload helper for public URL generation (Cloudinary unsigned upload)."""

import os
from pathlib import Path
from typing import Optional
import httpx


def to_public_url(path: str) -> str:
    """Upload a local image file to Cloudinary unsigned preset and return its public HTTPS URL."""
    cloud_name = os.environ.get("CLOUDINARY_CLOUD_NAME", "").strip()
    preset = os.environ.get("CLOUDINARY_UPLOAD_PRESET", "").strip()

    if not cloud_name or not preset:
        raise ValueError(
            "Missing environment variable: CLOUDINARY_CLOUD_NAME or CLOUDINARY_UPLOAD_PRESET. "
            "Cloudinary credentials required to host public images for Instagram."
        )

    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Media file not found: {path}")

    url = f"https://api.cloudinary.com/v1_1/{cloud_name}/image/upload"

    with open(file_path, "rb") as f:
        files = {"file": (file_path.name, f)}
        data = {"upload_preset": preset}

        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, data=data, files=files)
            if resp.status_code != 200:
                raise RuntimeError(
                    f"Cloudinary upload failed with status {resp.status_code}: {resp.text}"
                )
            result = resp.json()
            secure_url = result.get("secure_url") or result.get("url")
            if not secure_url:
                raise RuntimeError(f"Cloudinary response missing URL: {result}")
            return secure_url
