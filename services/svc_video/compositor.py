"""Deterministic FFmpeg video compositor for faceless screen recordings with
timed infographic overlays, alpha transitions, and dual-format export (16:9 & 9:16).
Zero LLM tokens during video compilation.
"""

import json
import logging
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

from services.svc_images.infographics import get_font
from shared.queries_video import get_video_recording, list_video_overlays

logger = logging.getLogger("svc_video.compositor")

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
OUTPUT_DIR = ROOT_DIR / "data" / "rendered_videos"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

TEMP_DIR = ROOT_DIR / "data" / "temp_overlays"
TEMP_DIR.mkdir(parents=True, exist_ok=True)


def get_ffmpeg_exe() -> str:
    """Return path to imageio-ffmpeg standalone binary."""
    return imageio_ffmpeg.get_ffmpeg_exe()


def _resolve_existing_infographic_file(cue: Dict[str, Any]) -> Optional[Path]:
    """Check if the cue or its parent job has an existing infographic PNG image."""
    for key in ("image_path", "infographic_path"):
        raw_path = cue.get(key)
        if raw_path:
            p = Path(raw_path)
            if not p.is_absolute():
                p = ROOT_DIR / p
            if p.exists() and p.is_file():
                return p

    job_id = cue.get("job_id")
    if job_id:
        job_dir = ROOT_DIR / "data" / "jobs" / job_id
        if job_dir.exists():
            idx = cue.get("infographic_index", 0) + 1
            candidate = job_dir / f"infographic_{idx:02d}.png"
            if candidate.exists():
                return candidate
            any_infogs = sorted(job_dir.glob("infographic_*.png"))
            if any_infogs:
                return any_infogs[0]
            any_slides = sorted(job_dir.glob("carousel_linkedin/slide_*.png"))
            if any_slides:
                return any_slides[0]

    return None


def render_overlay_graphic_image(
    cue: Dict[str, Any],
    output_path: Path,
    canvas_w: int,
    canvas_h: int,
) -> Tuple[Path, int, int]:
    """Render high-resolution transparent PNG card with architecture diagram elements."""
    placement = cue.get("layout_archetype") or cue.get("placement") or "dock_bottom"

    # Sizing based on layout placement
    if placement in ("fullscreen_focus", "fullscreen"):
        card_w = min(1360, int(canvas_w * 0.80))
        card_h = min(720, int(canvas_h * 0.74))
    elif placement in ("dock_bottom", "dock_top"):
        card_w = min(1440, int(canvas_w * 0.88))
        card_h = min(360, int(canvas_h * 0.33))
    else:  # Corner PiP
        card_w = min(680, int(canvas_w * 0.44))
        card_h = min(380, int(canvas_h * 0.38))

    # Ensure even dimensions for FFmpeg
    card_w = card_w - (card_w % 2)
    card_h = card_h - (card_h % 2)

    img = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 1. Outer Card Background: Dark slate with electric sky blue border
    card_bg = (15, 23, 42, 245)        # Slate-900 (96% opacity)
    card_border = (56, 189, 248, 255)  # Electric Sky Blue
    draw.rounded_rectangle([2, 2, card_w - 3, card_h - 3], radius=18, fill=card_bg, outline=card_border, width=3)

    # Check for pre-existing graphic asset
    existing_img_file = _resolve_existing_infographic_file(cue)
    if existing_img_file:
        try:
            with Image.open(str(existing_img_file)) as source_asset:
                source_asset = source_asset.convert("RGBA")
                max_content_w = card_w - 48
                max_content_h = card_h - 70

                aspect = source_asset.width / source_asset.height
                if max_content_w / max_content_h > aspect:
                    target_h = max_content_h
                    target_w = int(target_h * aspect)
                else:
                    target_w = max_content_w
                    target_h = int(target_w / aspect)

                resized_asset = source_asset.resize((target_w, target_h), Image.Resampling.LANCZOS)
                paste_x = (card_w - target_w) // 2
                paste_y = 50 + (max_content_h - target_h) // 2
                img.paste(resized_asset, (paste_x, paste_y), resized_asset)

                # Header badge
                font_badge = get_font(size=14, bold=True)
                draw.rounded_rectangle([24, 14, 230, 40], radius=6, fill=(2, 132, 199, 220), outline=(56, 189, 248, 255), width=1)
                draw.text((34, 18), "AUTUMN INFOGRAPHIC", fill=(255, 255, 255, 255), font=font_badge)

                title = cue.get("title") or cue.get("custom_label") or "System Architecture"
                font_title = get_font(size=18, bold=True)
                draw.text((246, 17), title[:55], fill=(248, 250, 252, 255), font=font_title)

                img.save(str(output_path), format="PNG")
                return output_path, card_w, card_h
        except Exception as e:
            logger.warning(f"Could not composite existing infographic file {existing_img_file}: {e}")

    # Fallback to rich code-rendered architectural card
    font_badge = get_font(size=13, bold=True)
    font_title = get_font(size=22 if card_h <= 360 else 26, bold=True)
    font_node_tag = get_font(size=12, mono=True)
    font_node_title = get_font(size=16 if card_h <= 360 else 18, bold=True)
    font_metric = get_font(size=12, mono=True)

    # 2. Header
    header_y = 18
    badge_label = f"INFOGRAPHIC: {(cue.get('archetype') or 'TOPOLOGY').upper()}"
    draw.rounded_rectangle([24, header_y, 240, header_y + 26], radius=6, fill=(2, 132, 199, 220), outline=(56, 189, 248, 255), width=1)
    draw.text((34, header_y + 4), badge_label, fill=(255, 255, 255, 255), font=font_badge)

    draw.text((card_w - 170, header_y + 4), "CODE-RENDERED", fill=(148, 163, 184, 255), font=font_badge)

    # Title
    title = cue.get("title") or cue.get("custom_label") or "System Architecture"
    draw.text((24, header_y + 36), title[:65], fill=(248, 250, 252, 255), font=font_title)

    # 3. Architectural Diagram Nodes
    diagram_top = header_y + 76
    diagram_height = card_h - diagram_top - 44
    node_w = max(130, int((card_w - 160) / 3))
    node_h = max(70, min(110, diagram_height - 10))
    node_y = diagram_top + (diagram_height - node_h) // 2

    nodes = [
        ("INGESTION", "API Gateway", "99.99% Uptime", (2, 132, 199, 255)),
        ("PROCESSING", "Worker Pool", "Auto-Scaled 12x", (16, 185, 129, 255)),
        ("PERSISTENCE", "State Store", "< 2ms Latency", (168, 85, 247, 255)),
    ]

    for i, (tag, name, subtext, color) in enumerate(nodes):
        node_x = 24 + i * (node_w + 48)
        draw.rounded_rectangle(
            [node_x, node_y, node_x + node_w, node_y + node_h],
            radius=12,
            fill=(30, 41, 59, 255),
            outline=color,
            width=2,
        )
        draw.text((node_x + 16, node_y + 12), tag, fill=color, font=font_node_tag)
        draw.text((node_x + 16, node_y + 34), name, fill=(248, 250, 252, 255), font=font_node_title)
        draw.text((node_x + 16, node_y + 60), subtext, fill=(148, 163, 184, 255), font=font_metric)

        # Vector arrow connector (geometry line + solid arrow head)
        if i < len(nodes) - 1:
            arrow_start_x = node_x + node_w + 6
            arrow_end_x = arrow_start_x + 36
            arrow_mid_y = node_y + (node_h // 2)

            draw.line([(arrow_start_x, arrow_mid_y), (arrow_end_x, arrow_mid_y)], fill=(56, 189, 248, 255), width=3)
            draw.polygon([
                (arrow_end_x, arrow_mid_y),
                (arrow_end_x - 8, arrow_mid_y - 6),
                (arrow_end_x - 8, arrow_mid_y + 6),
            ], fill=(56, 189, 248, 255))

    # 4. Metrics Footer
    footer_y = card_h - 30
    draw.text((24, footer_y), "Autumn Pipeline Metrics: 140k msg/s | P99 < 12ms | Zero LLM Tokens", fill=(100, 116, 139, 255), font=font_metric)

    img.save(str(output_path), format="PNG")
    return output_path, card_w, card_h


def compute_overlay_coordinates(
    placement: str,
    canvas_w: int,
    canvas_h: int,
    card_w: int,
    card_h: int,
) -> Tuple[int, int]:
    """Compute X, Y offset coordinates for overlay on canvas."""
    if placement in ("fullscreen_focus", "fullscreen"):
        x = (canvas_w - card_w) // 2
        y = (canvas_h - card_h) // 2
    elif placement == "dock_bottom":
        x = (canvas_w - card_w) // 2
        y = canvas_h - card_h - int(canvas_h * 0.05)
    elif placement == "dock_top":
        x = (canvas_w - card_w) // 2
        y = int(canvas_h * 0.05)
    elif placement in ("pip_bottom_right", "pip"):
        x = canvas_w - card_w - int(canvas_w * 0.04)
        y = canvas_h - card_h - int(canvas_h * 0.06)
    elif placement == "pip_top_right":
        x = canvas_w - card_w - int(canvas_w * 0.04)
        y = int(canvas_h * 0.06)
    else:
        x = (canvas_w - card_w) // 2
        y = canvas_h - card_h - int(canvas_h * 0.05)

    return max(0, x), max(0, y)


def build_filtergraph_and_command(
    recording: Dict[str, Any],
    overlays: List[Dict[str, Any]],
    overlay_meta: List[Tuple[Path, int, int]],
    output_video_path: Path,
    aspect_ratio: str = "16:9",
) -> List[str]:
    """Build FFmpeg execution command and filtergraph."""
    ffmpeg_bin = get_ffmpeg_exe()
    input_video = Path(recording["video_path"])
    if not input_video.is_absolute():
        input_video = ROOT_DIR / input_video

    cmd = [ffmpeg_bin, "-y", "-i", str(input_video)]

    # Add each overlay PNG as a looped input
    for png_path, _, _ in overlay_meta:
        cmd.extend(["-loop", "1", "-i", str(png_path)])

    filter_chains = []

    if aspect_ratio == "9:16":
        canvas_w, canvas_h = 1080, 1920
        # 1. Blurred background canvas + centered foreground recording
        filter_chains.append(
            "[0:v]split=2[main][bg];"
            "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5,eq=brightness=-0.18[bgblur];"
            "[main]scale=1080:-2[fg];"
            "[bgblur][fg]overlay=(W-w)/2:(H-h)/2[base0]"
        )
        base_label = "base0"
    else:
        canvas_w, canvas_h = 1920, 1080
        filter_chains.append("[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(1920-iw)/2:(1080-ih)/2[base0]")
        base_label = "base0"

    # Sequentially composite each timed overlay
    for idx, (cue, (_, card_w, card_h)) in enumerate(zip(overlays, overlay_meta)):
        inp_idx = idx + 1
        start_t = float(cue.get("start_time", 0.0))
        dur = float(cue.get("duration", 5.0))
        end_t = start_t + dur
        placement = cue.get("layout_archetype") or cue.get("placement") or "dock_bottom"

        x, y = compute_overlay_coordinates(placement, canvas_w, canvas_h, card_w, card_h)

        fade_in_d = 0.4
        fade_out_d = 0.4
        fade_out_st = max(start_t, end_t - fade_out_d)

        # Alpha fade in and fade out on the looped overlay input
        fade_label = f"ov_fade{idx}"
        filter_chains.append(
            f"[{inp_idx}:v]format=rgba,fade=t=in:st={start_t}:d={fade_in_d}:alpha=1,"
            f"fade=t=out:st={fade_out_st}:d={fade_out_d}:alpha=1[{fade_label}]"
        )

        next_base_label = f"base{idx + 1}"
        filter_chains.append(
            f"[{base_label}][{fade_label}]overlay={x}:{y}:enable='between(t,{start_t},{end_t})'[{next_base_label}]"
        )
        base_label = next_base_label

    full_filter = ";".join(filter_chains)

    cmd.extend([
        "-filter_complex", full_filter,
        "-map", f"[{base_label}]",
        "-map", "0:a?",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        str(output_video_path),
    ])

    return cmd


def composite_video_with_overlays(job_id: str, aspect_ratio: str = "16:9") -> Path:
    """Read recording & overlays for job, render infographic PNGs,
    execute FFmpeg composite filtergraph, and save final MP4.
    """
    recording = get_video_recording(job_id)
    if not recording or not recording.get("video_path"):
        raise ValueError(f"No screen recording found for job {job_id}")

    overlays = list_video_overlays(job_id)

    safe_ratio = "16x9" if aspect_ratio == "16:9" else "9x16"
    output_filename = f"autumn_{job_id[:8]}_{safe_ratio}.mp4"
    output_path = OUTPUT_DIR / output_filename
    output_path.unlink(missing_ok=True)

    canvas_w = 1080 if aspect_ratio == "9:16" else 1920
    canvas_h = 1920 if aspect_ratio == "9:16" else 1080

    # 1. Render overlay transparent PNGs
    overlay_meta: List[Tuple[Path, int, int]] = []
    for idx, cue in enumerate(overlays):
        png_path = TEMP_DIR / f"{job_id}_ov_{idx}.png"
        meta = render_overlay_graphic_image(cue, png_path, canvas_w, canvas_h)
        overlay_meta.append(meta)

    # 2. Build FFmpeg command and execute
    cmd = build_filtergraph_and_command(
        recording=recording,
        overlays=overlays,
        overlay_meta=overlay_meta,
        output_video_path=output_path,
        aspect_ratio=aspect_ratio,
    )

    logger.info(f"Running FFmpeg video composite for job {job_id} ({aspect_ratio})...")
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    if res.returncode != 0:
        logger.error(f"FFmpeg composite failed: {res.stderr}")
        raise RuntimeError(f"FFmpeg execution failed: {res.stderr[-500:]}")

    logger.info(f"Successfully composited video: {output_path}")
    return output_path
