"""AI-generated slide imagery using Pollinations.ai with fallback to code rendering."""

import logging
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List
import httpx
from PIL import Image

from shared.config import DATA_DIR
from services.svc_images.render import get_brand_settings, render_deck_code, render_slide_image

logger = logging.getLogger("svc_images.ai")


def download_pollinations_image(prompt: str, output_path: Path, timeout: float = 30.0) -> bool:
    """Download an AI image from Pollinations.ai (free, no API key)."""
    encoded_prompt = urllib.parse.quote(prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1080&height=1350&nologo=true"

    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get(url)
            if resp.status_code == 200 and len(resp.content) > 1000:
                with open(output_path, "wb") as f:
                    f.write(resp.content)
                # Verify it is a valid image
                with Image.open(str(output_path)) as img:
                    img.verify()
                return True
    except Exception as e:
        logger.warning(f"Pollinations AI image generation failed: {e}")

    return False


def render_deck_ai(job_id: str, deck_data: Dict[str, Any], template: str = "classic") -> List[str]:
    """Generate slide images via Pollinations AI, falling back to Pillow rendering per slide if failed."""
    slides = deck_data.get("slides", [])
    brand = get_brand_settings()
    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    png_paths: List[str] = []

    for idx, slide in enumerate(slides, start=1):
        filename = f"slide_{idx:02d}.png"
        out_file = job_dir / filename

        prompt = f"Minimal modern clean graphic slide about {slide.get('title', '')}, professional branding, vertical 4:5 format"
        success = download_pollinations_image(prompt, out_file, timeout=30.0)

        if not success:
            logger.warning(f"Falling back to code-rendered graphic for slide {idx}")
            render_slide_image(
                slide=slide,
                slide_index=idx,
                total_slides=len(slides),
                template=template,
                brand=brand,
                output_path=out_file,
            )

        png_paths.append(str(out_file.resolve()))

    return png_paths
