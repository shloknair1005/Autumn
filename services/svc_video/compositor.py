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
    if placement == "spotlight_pip_left":
        card_w = canvas_w
        card_h = canvas_h
    elif placement in ("fullscreen_focus", "fullscreen"):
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
    if placement == "spotlight_pip_left":
        card_bg = (15, 23, 42, 255)        # Full opaque slate backdrop for spotlight mode
        card_border = (30, 41, 59, 255)
        draw.rectangle([0, 0, card_w - 1, card_h - 1], fill=card_bg, outline=card_border, width=2)
    else:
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
    if placement == "spotlight_pip_left":
        return 0, 0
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


def _merge_spotlight_windows(
    overlays: List[Dict[str, Any]],
    gap_threshold: float = 0.7,
) -> List[Tuple[float, float]]:
    """Merge consecutive spotlight_pip_left cues separated by < gap_threshold seconds."""
    windows: List[Tuple[float, float]] = []
    for cue in overlays:
        placement = cue.get("layout_archetype") or cue.get("placement") or "dock_bottom"
        if placement != "spotlight_pip_left":
            continue
        start_t = float(cue.get("start_time", 0.0))
        dur = float(cue.get("duration", 5.0))
        end_t = start_t + dur
        if windows and (start_t - windows[-1][1]) < gap_threshold:
            prev_s, prev_e = windows[-1]
            windows[-1] = (prev_s, max(prev_e, end_t))
        else:
            windows.append((start_t, end_t))
    return windows


def build_filtergraph_and_command(
    recording: Dict[str, Any],
    overlays: List[Dict[str, Any]],
    overlay_meta: List[Tuple[Path, int, int]],
    output_video_path: Path,
    aspect_ratio: str = "16:9",
    burn_subtitles: bool = True,
    enable_sfx: bool = True,
    transcript: Optional[List[Dict[str, Any]]] = None,
    crop: Optional[Dict[str, Any]] = None,
    pro_config: Optional[Dict[str, Any]] = None,
    hook_banner_path: Optional[Path] = None,
) -> List[str]:
    """Build FFmpeg execution command and filtergraph."""
    from services.svc_video.pro_reels import (
        build_studio_sound_filter,
        generate_pro_pill_ass_subtitles,
        normalize_pro_config,
    )

    pro_cfg = normalize_pro_config(pro_config)
    ffmpeg_bin = get_ffmpeg_exe()
    input_video = Path(recording["video_path"])
    if not input_video.is_absolute():
        input_video = ROOT_DIR / input_video

    cmd = [ffmpeg_bin, "-y", "-i", str(input_video)]

    # Add each overlay PNG as a looped input
    for png_path, _, _ in overlay_meta:
        cmd.extend(["-loop", "1", "-i", str(png_path)])

    hook_inp_idx: Optional[int] = None
    if hook_banner_path is not None and Path(hook_banner_path).exists():
        cmd.extend(["-loop", "1", "-i", str(hook_banner_path)])
        hook_inp_idx = len(overlay_meta) + 1

    # Optional SFX input
    sfx_inp_idx: Optional[int] = None
    if enable_sfx and overlays:
        sfx_path = generate_sfx_pop_wav(TEMP_DIR / "cue_pop.wav")
        cmd.extend(["-i", str(sfx_path)])
        sfx_inp_idx = len(overlay_meta) + 1 + (1 if hook_inp_idx is not None else 0)

    filter_chains = []

    src_stream = "0:v"
    if crop and crop.get("is_cropped"):
        cx = max(0, int(crop.get("x", 0)))
        cy = max(0, int(crop.get("y", 0)))
        cw = max(2, int(crop.get("width", 0)) - (int(crop.get("width", 0)) % 2))
        ch = max(2, int(crop.get("height", 0)) - (int(crop.get("height", 0)) % 2))
        filter_chains.append(f"[0:v]crop={cw}:{ch}:{cx}:{cy}[src_cropped]")
        src_stream = "src_cropped"

    if pro_cfg.get("smart_zoom"):
        z_expr = "1+0.10*sin(min(PI,t/4))"
        if aspect_ratio == "9:16":
            filter_chains.append(
                f"[{src_stream}]scale=w='trunc(1080*({z_expr})/2)*2':h=-2:eval=frame,"
                f"crop=1080:'min(ih,1920)':(iw-1080)/2:'max(0,(ih-1920)/2)'[src_zoomed]"
            )
        else:
            filter_chains.append(
                f"[{src_stream}]scale=w='trunc(1920*({z_expr})/2)*2':h=-2:eval=frame,"
                f"crop=1920:'min(ih,1080)':(iw-1920)/2:'max(0,(ih-1080)/2)'[src_zoomed]"
            )
        src_stream = "src_zoomed"

    is_dynamic_split = bool(pro_cfg.get("dynamic_split_50_50")) and aspect_ratio == "9:16"
    spotlight_windows = _merge_spotlight_windows(overlays, gap_threshold=0.7)

    if aspect_ratio == "9:16":
        canvas_w, canvas_h = 1080, 1920
        if is_dynamic_split:
            # Full-screen edge-to-edge screen recording by default; top/bottom 50/50 split when infographics are active
            if spotlight_windows:
                filter_chains.append(f"[{src_stream}]split=2[src_full][src_top_raw]")
                filter_chains.append(
                    "[src_full]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[base0]"
                )
                filter_chains.append(
                    "[src_top_raw]scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960[split_top]"
                )
                enable_terms = [f"between(t,{ws},{we})" for ws, we in spotlight_windows]
                split_enable = "+".join(enable_terms)
                filter_chains.append("color=c=#0F172A:s=1080x960[split_bot_bg]")
                filter_chains.append(
                    f"[base0][split_top]overlay=0:0:enable='{split_enable}'[split_step1]"
                )
                filter_chains.append(
                    f"[split_step1][split_bot_bg]overlay=0:960:enable='{split_enable}'[base_split]"
                )
                base_label = "base_split"
            else:
                filter_chains.append(
                    f"[{src_stream}]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[base0]"
                )
                base_label = "base0"
        else:
            filter_chains.append(
                f"[{src_stream}]split=2[main][bg];"
                "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5,eq=brightness=-0.18[bgblur];"
                "[main]scale=1080:-2[fg];"
                "[bgblur][fg]overlay=(W-w)/2:(H-h)/2[base0]"
            )
            base_label = "base0"
    else:
        canvas_w, canvas_h = 1920, 1080
        filter_chains.append(f"[{src_stream}]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(1920-iw)/2:(1080-ih)/2[base0]")
        base_label = "base0"

    if spotlight_windows and not is_dynamic_split:
        filter_chains.append(f"[{base_label}]split=2[bg_base][pip_src]")
        base_label = "bg_base"

    # Sequentially composite each timed overlay
    for idx, (cue, (_, card_w, card_h)) in enumerate(zip(overlays, overlay_meta)):
        inp_idx = idx + 1
        start_t = float(cue.get("start_time", 0.0))
        dur = float(cue.get("duration", 5.0))
        end_t = start_t + dur
        placement = cue.get("layout_archetype") or cue.get("placement") or "dock_bottom"

        if is_dynamic_split:
            x = max(0, (1080 - card_w) // 2)
            y = 960 + max(0, (960 - card_h) // 2)
        else:
            x, y = compute_overlay_coordinates(placement, canvas_w, canvas_h, card_w, card_h)

        fade_in_d = 0.25 if is_dynamic_split else (0.35 if placement == "spotlight_pip_left" else 0.4)
        fade_out_d = 0.25 if is_dynamic_split else (0.35 if placement == "spotlight_pip_left" else 0.4)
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

    # Overlay animated bottom-left video PiP over spotlight infographics (classic mode)
    if spotlight_windows and not is_dynamic_split:
        trans_d = 0.35
        pip_w = int(canvas_w * 0.25) - (int(canvas_w * 0.25) % 2)
        pip_h = int(canvas_h * 0.25) - (int(canvas_h * 0.25) % 2)
        margin_x = int(canvas_w * 0.03)
        margin_y = 430 if aspect_ratio == "9:16" else int(canvas_h * 0.04)
        pip_x = margin_x
        pip_y = max(0, canvas_h - pip_h - margin_y)

        p_terms = []
        enable_terms = []
        for ws, we in spotlight_windows:
            p_terms.append(f"min(min(1\\,max(0\\,(t-{ws})/{trans_d}))\\,min(1\\,max(0\\,({we}-t)/{trans_d})))")
            enable_terms.append(f"between(t,{ws},{we})")
        p_expr = "+".join(p_terms)
        enable_expr = "+".join(enable_terms)

        w_expr = f"trunc(({canvas_w}-({canvas_w}-{pip_w})*({p_expr}))/2)*2"
        h_expr = f"trunc(({canvas_h}-({canvas_h}-{pip_h})*({p_expr}))/2)*2"
        x_expr = f"{pip_x}*({p_expr})"
        y_expr = f"{pip_y}*({p_expr})"

        filter_chains.append(
            f"[pip_src]scale=w='{w_expr}':h='{h_expr}':eval=frame,"
            f"drawbox=x=0:y=0:w=iw:h=ih:color=0x38BDF8@0.9:t=4[pip_framed]"
        )
        filter_chains.append(
            f"[{base_label}][pip_framed]overlay=x='{x_expr}':y='{y_expr}':enable='{enable_expr}'[base_pip]"
        )
        base_label = "base_pip"

    # Opening Hook Banner overlay
    if hook_inp_idx is not None:
        hook_dur = float(pro_cfg.get("hook_duration_sec") or 2.5)
        hook_fade_st = max(0.2, hook_dur - 0.25)
        filter_chains.append(
            f"[{hook_inp_idx}:v]format=rgba,fade=t=out:st={hook_fade_st}:d=0.25:alpha=1[hook_fade]"
        )
        filter_chains.append(
            f"[{base_label}][hook_fade]overlay=0:0:enable='between(t,0,{hook_dur})'[base_hook]"
        )
        base_label = "base_hook"

    # Burn kinetic ASS subtitles if enabled and transcript present
    if burn_subtitles and transcript:
        job_id = overlays[0].get("job_id") if overlays else "clip"
        ass_path = TEMP_DIR / f"{job_id}_subs_{aspect_ratio.replace(':', 'x')}.ass"
        if pro_cfg.get("caption_style") == "pro_pill":
            generated_ass = generate_pro_pill_ass_subtitles(
                transcript,
                ass_path,
                aspect_ratio=aspect_ratio,
                accent_color=pro_cfg.get("accent_color", "#EA4300"),
            )
        else:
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

    if pro_cfg.get("studio_sound"):
        studio_chain = build_studio_sound_filter()
        if audio_map == "[aout]":
            filter_chains.append(f"[aout]{studio_chain}[aout_studio]")
        else:
            filter_chains.append(f"[0:a]{studio_chain}[aout_studio]")
        audio_map = "[aout_studio]"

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


def splice_keep_segments_ffmpeg(
    input_path: Path,
    output_path: Path,
    keep_segments: List[Dict[str, Any]],
    crossfade_sec: float = 0.04,
) -> Path:
    """Splice keep_segments from input_path into output_path with ~40ms audio crossfades."""
    if not keep_segments:
        raise ValueError("keep_segments cannot be empty")

    ffmpeg_bin = get_ffmpeg_exe()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.unlink(missing_ok=True)

    if len(keep_segments) == 1:
        seg = keep_segments[0]
        cmd = [
            ffmpeg_bin,
            "-y",
            "-ss", str(float(seg["start"])),
            "-to", str(float(seg["end"])),
            "-i", str(input_path),
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            str(output_path),
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg single-segment trim failed: {res.stderr[-400:]}")
        return output_path

    min_seg_dur = min(max(0.05, float(s["end"]) - float(s["start"])) for s in keep_segments)
    cf = round(min(float(crossfade_sec), min_seg_dur * 0.4), 4)
    cf = max(0.01, cf)

    filter_parts: List[str] = []
    v_labels: List[str] = []
    for idx, seg in enumerate(keep_segments):
        st = float(seg["start"])
        en = float(seg["end"])
        filter_parts.append(f"[0:v]trim=start={st}:end={en},setpts=PTS-STARTPTS[v{idx}]")
        filter_parts.append(f"[0:a]atrim=start={st}:end={en},asetpts=PTS-STARTPTS[a{idx}]")
        v_labels.append(f"[v{idx}]")

    n = len(keep_segments)
    filter_parts.append(f"{''.join(v_labels)}concat=n={n}:v=1:a=0[vout]")

    prev_a = "[a0]"
    for idx in range(1, n):
        out_a = "[aout]" if idx == n - 1 else f"[amix{idx}]"
        filter_parts.append(f"{prev_a}[a{idx}]acrossfade=d={cf}:c1=tri:c2=tri{out_a}")
        prev_a = out_a

    cmd = [
        ffmpeg_bin,
        "-y",
        "-i", str(input_path),
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        str(output_path),
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg crossfade splice failed: {res.stderr[-500:]}")
    return output_path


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

    from services.svc_video.silence_cleaner import (
        build_cleaned_transcript,
        get_job_cleanup,
        remap_overlay_cues,
    )
    cleanup_data = get_job_cleanup(job_id)
    cleanup_cfg = cleanup_data.get("cleanup_config") or {}
    cleanup_plan = cleanup_data.get("cleanup_plan") or {}
    keep_segments = cleanup_plan.get("keep_segments") or []
    cut_segments = cleanup_plan.get("cut_segments") or []

    temp_cleaned_path: Optional[Path] = None
    effective_recording = dict(recording)
    if cleanup_cfg.get("enabled") and keep_segments and cut_segments:
        orig_vid = Path(recording["video_path"])
        if not orig_vid.is_absolute():
            orig_vid = ROOT_DIR / orig_vid
        if orig_vid.exists():
            temp_cleaned_path = TEMP_DIR / f"{job_id}_cleaned.mp4"
            splice_keep_segments_ffmpeg(orig_vid, temp_cleaned_path, keep_segments, crossfade_sec=0.04)
            effective_recording["video_path"] = str(temp_cleaned_path)
            if cleanup_plan.get("cleaned_duration_sec"):
                effective_recording["duration"] = cleanup_plan["cleaned_duration_sec"]
            overlays = remap_overlay_cues(overlays, keep_segments)
            cleaned_segs = (cleanup_data.get("cleaned_transcript") or {}).get("segments")
            if cleaned_segs is not None:
                transcript = cleaned_segs
            elif transcript:
                transcript = build_cleaned_transcript(transcript, keep_segments, cut_segments)["segments"]

    safe_ratio = "16x9" if aspect_ratio == "16:9" else "9x16"
    output_filename = f"autumn_{job_id[:8]}_{safe_ratio}.mp4"
    output_path = OUTPUT_DIR / output_filename
    output_path.unlink(missing_ok=True)

    canvas_w = 1080 if aspect_ratio == "9:16" else 1920
    canvas_h = 1920 if aspect_ratio == "9:16" else 1080

    from services.svc_video.pro_reels import get_job_pro_config, render_hook_banner_png
    pro_config = get_job_pro_config(job_id)
    is_dynamic_split = bool(pro_config.get("dynamic_split_50_50")) and aspect_ratio == "9:16"
    card_canvas_h = 960 if is_dynamic_split else canvas_h

    hook_banner_path: Optional[Path] = None
    if pro_config.get("hook_enabled") and (pro_config.get("hook_top") or pro_config.get("hook_bottom")):
        hook_banner_path = render_hook_banner_png(
            hook_top=pro_config.get("hook_top", ""),
            hook_bottom=pro_config.get("hook_bottom", ""),
            output_path=TEMP_DIR / f"{job_id}_hook.png",
            canvas_w=canvas_w,
            canvas_h=canvas_h,
            accent_color=pro_config.get("accent_color", "#EA4300"),
        )

    # 1. Render overlay transparent PNGs
    overlay_meta: List[Tuple[Path, int, int]] = []
    for idx, cue in enumerate(overlays):
        png_path = TEMP_DIR / f"{job_id}_ov_{idx}.png"
        meta = render_overlay_graphic_image(cue, png_path, canvas_w, card_canvas_h)
        overlay_meta.append(meta)

    # 2. Build FFmpeg command and execute
    from services.svc_video.crop_detector import get_job_crop
    crop_box = get_job_crop(
        job_id,
        default_w=int(effective_recording.get("width") or 1920),
        default_h=int(effective_recording.get("height") or 1080),
    )

    try:
        cmd = build_filtergraph_and_command(
            recording=effective_recording,
            overlays=overlays,
            overlay_meta=overlay_meta,
            output_video_path=output_path,
            aspect_ratio=aspect_ratio,
            burn_subtitles=burn_subtitles,
            enable_sfx=enable_sfx,
            transcript=transcript,
            crop=crop_box,
            pro_config=pro_config,
            hook_banner_path=hook_banner_path,
        )

        logger.info(f"Running FFmpeg video composite for job {job_id} ({aspect_ratio})...")
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        if res.returncode != 0:
            logger.error(f"FFmpeg composite failed: {res.stderr}")
            raise RuntimeError(f"FFmpeg execution failed: {res.stderr[-500:]}")

        logger.info(f"Successfully composited video: {output_path}")
        return output_path
    finally:
        if temp_cleaned_path is not None:
            temp_cleaned_path.unlink(missing_ok=True)
