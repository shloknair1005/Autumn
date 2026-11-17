"""Looping MP4 video reel exporter with native browser DOM animation for One-Pager and carousel slides."""

import asyncio
import base64
import json
import logging
import os
import socket
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Optional

import imageio_ffmpeg
import websockets

from shared.config import DATA_DIR
from services.svc_carousel.html_generator import generate_single_slide_html, get_channel_specs
from services.svc_images.render import find_headless_browser, render_slide_image

logger = logging.getLogger("svc_carousel.export_video")


def _find_free_port() -> int:
    """Find an available TCP port for Chrome CDP."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def _capture_dom_animated_frames(
    html_content: str,
    output_dir: Path,
    browser_exe: str,
    fps: int = 30,
    cycle_duration: float = 1.0,
) -> int:
    """Capture a seamless cycle of animation frames directly from Chrome's DOM rendering engine."""
    port = _find_free_port()
    output_dir.mkdir(parents=True, exist_ok=True)

    temp_html = output_dir / f"_temp_render_{os.getpid()}_{int(time.time())}.html"
    temp_html.write_text(html_content, encoding="utf-8")
    abs_url = f"file:///{str(temp_html.resolve()).replace('\\', '/')}"

    proc = subprocess.Popen([
        browser_exe,
        "--headless=new",
        f"--remote-debugging-port={port}",
        "--no-sandbox",
        "--disable-gpu",
        "--hide-scrollbars",
        "--window-size=1080,1350",
        "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    num_frames = max(int(fps * cycle_duration), 15)
    captured = 0

    try:
        # Wait up to 3 seconds for Chrome to bind CDP port
        ws_url: Optional[str] = None
        for _ in range(30):
            await asyncio.sleep(0.1)
            try:
                import urllib.request
                req = urllib.request.Request(f"http://127.0.0.1:{port}/json")
                with urllib.request.urlopen(req, timeout=0.5) as r:
                    targets = json.loads(r.read())
                    page_t = next((t for t in targets if t.get("type") == "page"), None)
                    if page_t and "webSocketDebuggerUrl" in page_t:
                        ws_url = page_t["webSocketDebuggerUrl"]
                        break
            except Exception:
                pass

        if not ws_url:
            raise RuntimeError(f"Could not connect to Chrome CDP on port {port}")

        async with websockets.connect(ws_url, max_size=35_000_000) as ws:
            async def call(method: str, params: Optional[Dict[str, Any]] = None, cid: int = 1) -> Dict[str, Any]:
                msg: Dict[str, Any] = {"id": cid, "method": method}
                if params:
                    msg["params"] = params
                await ws.send(json.dumps(msg))
                while True:
                    raw = await ws.recv()
                    res = json.loads(raw)
                    if res.get("id") == cid:
                        return res

            await call("Page.enable", cid=1)
            await call("Page.navigate", {"url": abs_url}, cid=2)
            # Allow Tailwind CDN, layout, and web fonts to complete layout
            await asyncio.sleep(0.8)

            for i in range(num_frames):
                dash_offset = -(i * (20.0 / num_frames))
                pulse_phase = (i / num_frames) * 2.0 * 3.14159
                pulse_scale = 0.95 + 0.25 * (0.5 + 0.5 * (1.0 if i == 0 else (0.5 + 0.5 * (i % 2))))

                js = f"""
                document.querySelectorAll('.motion-flow-path').forEach(el => {{
                    el.style.strokeDashoffset = '{dash_offset}px';
                }});
                document.querySelectorAll('.motion-pulse-dot').forEach(el => {{
                    el.style.transform = 'scale({pulse_scale})';
                }});
                """
                await call("Runtime.evaluate", {"expression": js}, cid=10 + i)
                res = await call("Page.captureScreenshot", {"format": "png"}, cid=100 + i)
                data = base64.b64decode(res["result"]["data"])
                (output_dir / f"f_{i:03d}.png").write_bytes(data)
                captured += 1

    finally:
        try:
            proc.terminate()
            proc.wait(timeout=2.0)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        if temp_html.exists():
            try:
                temp_html.unlink()
            except OSError:
                pass

    return captured


def export_one_pager_video_loop(
    job_id: str,
    channel: str = "instagram",
    duration: float = 6.0,
    fps: int = 30,
) -> Dict[str, Any]:
    """Compile a 1080x1350 6-second seamless H.264 MP4 video loop from One-Pager slide.

    Targeted for Instagram Reels, X video feed, and LinkedIn video posts.
    """
    job_dir = DATA_DIR / "jobs" / job_id
    if not job_dir.exists():
        raise ValueError(f"Job directory not found for job_id '{job_id}'")

    ch = (channel or "instagram").lower()
    ch_dir = job_dir / f"carousel_{ch}"
    target_dir = ch_dir if ch_dir.exists() else job_dir

    # Look for slide 1 PNG and carousel.json
    slide_png = target_dir / "slide_01.png"
    if not slide_png.exists() and (job_dir / "slide_01.png").exists():
        slide_png = job_dir / "slide_01.png"

    json_file = target_dir / "carousel.json"
    if not json_file.exists() and (job_dir / "carousel.json").exists():
        json_file = job_dir / "carousel.json"

    deck: Dict[str, Any] = {}
    if json_file.exists():
        with open(json_file, "r", encoding="utf-8") as f:
            deck = json.load(f)

    slides = deck.get("slides") or []
    slide = slides[0] if slides else {}
    template = deck.get("template", "one_pager")
    brand = deck.get("brand") or {
        "name": "AUTUMN",
        "handle": "@AutumnRepurpose",
        "category": "AUTUMN \u2022 STRATEGY",
        "series": "Autumn Architecture Series",
    }

    if not slide_png.exists() and slide:
        slide_png = render_slide_image(
            slide=slide,
            slide_index=1,
            total_slides=max(len(slides), 1),
            template=template,
            brand=brand,
            output_path=target_dir / "slide_01.png",
            channel=ch,
        )

    out_mp4 = target_dir / "one_pager_loop.mp4"
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    browser_exe = find_headless_browser()

    animated = False
    temp_frames_dir = target_dir / f"_cdp_frames_{job_id[:8]}"

    if browser_exe and slide:
        try:
            html_content = generate_single_slide_html(
                slide=slide,
                slide_index=1,
                total_slides=max(len(slides), 1),
                channel=ch,
                brand=brand,
            )
            # Run async frame capture in event loop
            captured_count = asyncio.run(
                _capture_dom_animated_frames(
                    html_content=html_content,
                    output_dir=temp_frames_dir,
                    browser_exe=browser_exe,
                    fps=fps,
                    cycle_duration=1.0,
                )
            )

            if captured_count >= 15:
                # Compile seamless looping MP4 using FFmpeg
                cmd = [
                    ffmpeg_exe,
                    "-y",
                    "-loop", "1",
                    "-framerate", str(captured_count),
                    "-i", str((temp_frames_dir / "f_%03d.png").resolve()),
                    "-t", str(duration),
                    "-r", str(fps),
                    "-vf", "scale=1080:1350,format=yuv420p",
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "18",
                    "-movflags", "+faststart",
                    str(out_mp4.resolve()),
                ]
                res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                if res.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 1000:
                    animated = True
                    logger.info(f"Generated native DOM animated MP4 reel: {out_mp4} ({out_mp4.stat().st_size} bytes)")
        except Exception as e:
            logger.warning(f"Native DOM animated frame capture failed, falling back to static loop: {e}")
        finally:
            # Clean up frame images
            for p in temp_frames_dir.glob("f_*.png"):
                try:
                    p.unlink()
                except OSError:
                    pass
            try:
                temp_frames_dir.rmdir()
            except OSError:
                pass

    # Fallback to direct image loop if animated render was not possible
    if not animated:
        if not slide_png.exists():
            raise ValueError(f"No slide images or carousel slides found for job '{job_id}'")

        cmd = [
            ffmpeg_exe,
            "-y",
            "-loop", "1",
            "-i", str(slide_png.resolve()),
            "-t", str(duration),
            "-r", str(fps),
            "-vf", "scale=1080:1350,format=yuv420p",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "18",
            "-movflags", "+faststart",
            str(out_mp4.resolve()),
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if res.returncode != 0:
            err_msg = res.stderr.decode("utf-8", errors="replace")
            raise RuntimeError(f"FFmpeg loop video generation failed: {err_msg}")

    return {
        "status": "success",
        "job_id": job_id,
        "channel": ch,
        "video_path": str(out_mp4.resolve()),
        "duration": duration,
        "fps": fps,
        "resolution": "1080x1350",
        "animated": animated,
        "size_bytes": out_mp4.stat().st_size if out_mp4.exists() else 0,
    }
