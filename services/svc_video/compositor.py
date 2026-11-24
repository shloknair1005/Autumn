"""Deterministic FFmpeg video compositor for faceless screen recordings with
timed infographic overlays, alpha transitions, and dual-format export (16:9 & 9:16).
Zero LLM tokens during video compilation.
"""

import json
import logging
import math
import os
import struct
import subprocess
import wave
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


def generate_sfx_pop_wav(output_path: Path) -> Path:
    """Generate subtle high-frequency to low-frequency pop sound effect using pure Python."""
    if output_path.exists() and output_path.stat().st_size > 1000:
        return output_path

    sample_rate = 44100
    duration_s = 0.14
    num_samples = int(sample_rate * duration_s)

    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)

        frames = bytearray()
        for i in range(num_samples):
            t = i / sample_rate
            # Pitch drop 580Hz -> 200Hz
            freq = 580.0 - (380.0 * (t / duration_s))
            if t < 0.012:
                envelope = t / 0.012
            else:
                envelope = math.exp(-22.0 * (t - 0.012))

            sample_val = int(32767.0 * 0.45 * envelope * math.sin(2.0 * math.pi * freq * t))
            sample_val = max(-32768, min(32767, sample_val))
            frames.extend(struct.pack("<h", sample_val))

        wf.writeframes(frames)
    return output_path


def format_ass_time(seconds: float) -> str:
    """Format seconds into ASS timestamp H:MM:SS.cs"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def generate_kinetic_ass_subtitles(
    transcript: List[Dict[str, Any]],
    output_path: Path,
    aspect_ratio: str = "16:9",
) -> Optional[Path]:
    """Generate styled ASS subtitle file with karaoke active-word highlights."""
    if not transcript:
        return None

    is_vertical = aspect_ratio == "9:16"
    res_x = 1080 if is_vertical else 1920
    res_y = 1920 if is_vertical else 1080
    font_size = 46 if is_vertical else 34
    margin_v = 360 if is_vertical else 70  # Keep above IG/TikTok bottom controls

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {res_x}
PlayResY: {res_y}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: KineticSub,Segoe UI,{font_size},&H00FFFFFF,&H00F8BD38,&H000F172A,&H80000000,-1,0,0,0,100,100,0,0,1,3.2,1,2,30,30,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: List[str] = []

    for seg in transcript:
        words = seg.get("words") or []
        if not words:
            text = seg.get("text", "").strip()
            if text:
                st = format_ass_time(seg.get("start", 0.0))
                et = format_ass_time(seg.get("end", 0.0))
                events.append(f"Dialogue: 0,{st},{et},KineticSub,,0,0,0,,{text}")
            continue

        chunk_size = 4 if is_vertical else 5
        for i in range(0, len(words), chunk_size):
            chunk = words[i:i + chunk_size]
            chunk_start = chunk[0].get("start", 0.0)
            chunk_end = chunk[-1].get("end", chunk_start + 1.0)

            for w_idx, active_word in enumerate(chunk):
                w_start = format_ass_time(active_word.get("start", chunk_start))
                w_end = format_ass_time(active_word.get("end", chunk_end))

                # Assemble line with active word highlighted in Electric Sky Blue (&H00F8BD38&)
                parts = []
                for o_idx, other_word in enumerate(chunk):
                    w_text = other_word.get("word", "").strip()
                    if o_idx == w_idx:
                        parts.append(f"{{\\c&H00F8BD38&\\b1}}{w_text}{{\\c&H00FFFFFF&\\b0}}")
                    else:
                        parts.append(w_text)
                line_text = " ".join(parts)
                events.append(f"Dialogue: 0,{w_start},{w_end},KineticSub,,0,0,0,,{line_text}")

    if not events:
        return None

    full_ass = header + "\n".join(events) + "\n"
    output_path.write_text(full_ass, encoding="utf-8")
    return output_path


def build_filtergraph_and_command(
    recording: Dict[str, Any],
    overlays: List[Dict[str, Any]],
    overlay_meta: List[Tuple[Path, int, int]],
    output_video_path: Path,
    aspect_ratio: str = "16:9",
    burn_subtitles: bool = True,
    enable_sfx: bool = True,
    transcript: Optional[List[Dict[str, Any]]] = None,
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

    # Optional SFX input
    sfx_inp_idx: Optional[int] = None
    has_audio = bool(recording.get("audio_path")) or True
    if enable_sfx and overlays:
        sfx_path = generate_sfx_pop_wav(TEMP_DIR / "cue_pop.wav")
        cmd.extend(["-i", str(sfx_path)])
        sfx_inp_idx = len(overlay_meta) + 1

    filter_chains = []

    if aspect_ratio == "9:16":
        canvas_w, canvas_h = 1080, 1920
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

    # Burn kinetic ASS subtitles if enabled and transcript present
    if burn_subtitles and transcript:
        job_id = overlays[0].get("job_id") if overlays else "clip"
        ass_path = TEMP_DIR / f"{job_id}_subs_{aspect_ratio.replace(':', 'x')}.ass"
        generated_ass = generate_kinetic_ass_subtitles(transcript, ass_path, aspect_ratio=aspect_ratio)
        if generated_ass and generated_ass.exists():
            safe_ass = str(generated_ass.resolve()).replace("\\", "/").replace(":", "\\:")
            next_base_label = "base_sub"
            filter_chains.append(f"[{base_label}]subtitles='{safe_ass}'[{next_base_label}]")
            base_label = next_base_label

    # Mix audio SFX at cue start times if enabled
    audio_map = "0:a?"
    if sfx_inp_idx is not None and overlays:
        try:
            if len(overlays) == 1:
                delay_ms = max(10, int(float(overlays[0].get("start_time", 0.0)) * 1000))
                filter_chains.append(f"[{sfx_inp_idx}:a]adelay={delay_ms}|{delay_ms}[sfx_d0]")
                filter_chains.append(f"[0:a][sfx_d0]amix=inputs=2:duration=first:dropout_transition=0[aout]")
            else:
                filter_chains.append(f"[{sfx_inp_idx}:a]asplit={len(overlays)}" + "".join(f"[sfx_sp{i}]" for i in range(len(overlays))))
                for i, cue in enumerate(overlays):
                    delay_ms = max(10, int(float(cue.get("start_time", 0.0)) * 1000))
                    filter_chains.append(f"[sfx_sp{i}]adelay={delay_ms}|{delay_ms}[sfx_d{i}]")
                d_inps = "".join(f"[sfx_d{i}]" for i in range(len(overlays)))
                filter_chains.append(f"[0:a]{d_inps}amix=inputs={len(overlays) + 1}:duration=first:dropout_transition=0[aout]")
            audio_map = "[aout]"
        except Exception as e:
            logger.warning(f"Failed to assemble SFX audio mix: {e}")
            audio_map = "0:a?"

    full_filter = ";".join(filter_chains)

    cmd.extend([
        "-filter_complex", full_filter,
        "-map", f"[{base_label}]",
        "-map", audio_map,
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


def composite_video_with_overlays(
    job_id: str,
    aspect_ratio: str = "16:9",
    burn_subtitles: bool = True,
    enable_sfx: bool = True,
) -> Path:
    """Read recording & overlays for job, render infographic PNGs,
    execute FFmpeg composite filtergraph, and save final MP4.
    """
    recording = get_video_recording(job_id)
    if not recording or not recording.get("video_path"):
        raise ValueError(f"No screen recording found for job {job_id}")

    overlays = list_video_overlays(job_id)

    # Load transcript if available for kinetic subtitles
    transcript = None
    transcript_file = ROOT_DIR / "data" / "recordings" / f"{job_id}_transcript.json"
    if transcript_file.exists():
        try:
            transcript = json.loads(transcript_file.read_text(encoding="utf-8"))
        except Exception:
            pass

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
        burn_subtitles=burn_subtitles,
        enable_sfx=enable_sfx,
        transcript=transcript,
    )

    logger.info(f"Running FFmpeg video composite for job {job_id} ({aspect_ratio})...")
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    if res.returncode != 0:
        logger.error(f"FFmpeg composite failed: {res.stderr}")
        raise RuntimeError(f"FFmpeg execution failed: {res.stderr[-500:]}")

    logger.info(f"Successfully composited video: {output_path}")
    return output_path
