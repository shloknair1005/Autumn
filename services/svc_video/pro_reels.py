"""Pro Reels visual grammar & audio polish helpers (0 LLM tokens).

Provides:
- Per-job Pro Reels configuration persistence
- 1-2 word centered Pro Pill ASS subtitle generator
- 2-row stacked Opening Hook Banner PNG renderer
- Zero-token FFmpeg Studio Sound audio filter chain
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger("svc_video.pro_reels")

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
RECORDINGS_DIR = ROOT_DIR / "data" / "recordings"
RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_PRO_CONFIG: Dict[str, Any] = {
    "caption_style": "karaoke",
    "accent_color": "#EA4300",
    "hook_enabled": False,
    "hook_top": "The $0 video editor",
    "hook_bottom": "Autumn Studio",
    "hook_duration_sec": 2.5,
    "studio_sound": False,
    "dynamic_split_50_50": False,
    "smart_zoom": False,
}


def normalize_pro_config(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Merge raw dict onto DEFAULT_PRO_CONFIG with safe types."""
    cfg = dict(DEFAULT_PRO_CONFIG)
    if isinstance(raw, dict):
        if raw.get("caption_style") in ("karaoke", "pro_pill"):
            cfg["caption_style"] = raw["caption_style"]
        if isinstance(raw.get("accent_color"), str) and raw["accent_color"].strip().startswith("#"):
            cfg["accent_color"] = raw["accent_color"].strip()
        for bkey in ("hook_enabled", "studio_sound", "dynamic_split_50_50", "smart_zoom"):
            if bkey in raw:
                cfg[bkey] = bool(raw[bkey])
        if "hook_top" in raw and isinstance(raw["hook_top"], str):
            cfg["hook_top"] = raw["hook_top"].strip()
        if "hook_bottom" in raw and isinstance(raw["hook_bottom"], str):
            cfg["hook_bottom"] = raw["hook_bottom"].strip()
        if "hook_duration_sec" in raw:
            try:
                cfg["hook_duration_sec"] = max(0.5, min(8.0, float(raw["hook_duration_sec"])))
            except (TypeError, ValueError):
                pass
    return cfg


def get_job_pro_config(job_id: str) -> Dict[str, Any]:
    """Load persisted Pro Reels config for job_id, or defaults."""
    cfg_file = RECORDINGS_DIR / f"{job_id}_pro_reels.json"
    if cfg_file.exists():
        try:
            data = json.loads(cfg_file.read_text(encoding="utf-8"))
            return normalize_pro_config(data)
        except Exception as exc:
            logger.warning(f"Failed to read Pro Reels config for {job_id}: {exc}")
    return dict(DEFAULT_PRO_CONFIG)


def save_job_pro_config(job_id: str, raw: Dict[str, Any]) -> Dict[str, Any]:
    """Persist Pro Reels config for job_id and return normalized dict."""
    cfg = normalize_pro_config(raw)
    cfg_file = RECORDINGS_DIR / f"{job_id}_pro_reels.json"
    cfg_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg


def hex_to_ass_bgr(hex_color: str, alpha: str = "00") -> str:
    """Convert #RRGGBB hex string to ASS &HAABBGGRR format."""
    cleaned = (hex_color or "#EA4300").strip().lstrip("#")
    if len(cleaned) != 6:
        cleaned = "EA4300"
    r, g, b = cleaned[0:2], cleaned[2:4], cleaned[4:6]
    return f"&H{alpha}{b.upper()}{g.upper()}{r.upper()}"


def _format_ass_time(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = min(99, int(round((seconds - int(seconds)) * 100)))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def generate_pro_pill_ass_subtitles(
    transcript: List[Dict[str, Any]],
    output_path: Path,
    aspect_ratio: str = "9:16",
    accent_color: str = "#EA4300",
) -> Optional[Path]:
    """Generate 1-2 word micro-phrase replacement ASS subtitles with solid accent pill."""
    if not transcript:
        return None

    is_vertical = aspect_ratio == "9:16"
    res_x = 1080 if is_vertical else 1920
    res_y = 1920 if is_vertical else 1080
    font_size = 56 if is_vertical else 44
    pill_bgr = hex_to_ass_bgr(accent_color, alpha="00")

    # Alignment=5 = dead-center vertically & horizontally (straddles 50/50 split seam)
    # BorderStyle=3 = opaque box around text
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {res_x}
PlayResY: {res_y}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ProPill,Segoe UI,{font_size},&H00FFFFFF,&H00FFFFFF,{pill_bgr},{pill_bgr},-1,0,0,0,100,100,0,0,3,16,0,5,40,40,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: List[str] = []

    flat_words: List[Dict[str, Any]] = []
    for seg in transcript:
        words = seg.get("words") or []
        if words:
            for w in words:
                wt = str(w.get("word", "")).strip()
                if wt:
                    flat_words.append({
                        "word": wt,
                        "start": float(w.get("start", 0.0)),
                        "end": float(w.get("end", 0.0)),
                    })
        else:
            tokens = [t for t in str(seg.get("text", "")).strip().split() if t]
            if tokens:
                st = float(seg.get("start", 0.0))
                en = max(st + 0.3, float(seg.get("end", st + 1.0)))
                step = (en - st) / len(tokens)
                for idx, tok in enumerate(tokens):
                    flat_words.append({
                        "word": tok,
                        "start": st + idx * step,
                        "end": st + (idx + 1) * step,
                    })

    if not flat_words:
        return None

    i = 0
    while i < len(flat_words):
        w1 = flat_words[i]
        phrase = w1["word"]
        st = w1["start"]
        en = max(st + 0.12, w1["end"])

        if i + 1 < len(flat_words):
            w2 = flat_words[i + 1]
            combined = f"{phrase} {w2['word']}"
            if len(combined) <= 14 and (w2["start"] - w1["end"]) < 0.35:
                phrase = combined
                en = max(st + 0.15, w2["end"])
                i += 2
            else:
                i += 1
        else:
            i += 1

        events.append(f"Dialogue: 0,{_format_ass_time(st)},{_format_ass_time(en)},ProPill,,0,0,0,,{phrase}")

    if not events:
        return None

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return output_path


def _load_bold_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _hex_to_rgb(hex_color: str, fallback: Tuple[int, int, int] = (234, 67, 0)) -> Tuple[int, int, int]:
    cleaned = (hex_color or "").strip().lstrip("#")
    if len(cleaned) != 6:
        return fallback
    try:
        return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError:
        return fallback


def render_hook_banner_png(
    hook_top: str,
    hook_bottom: str,
    output_path: Path,
    canvas_w: int = 1080,
    canvas_h: int = 1920,
    accent_color: str = "#EA4300",
) -> Path:
    """Render a centered 2-row stacked Opening Hook Banner on a transparent RGBA canvas."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    top_text = (hook_top or "").strip()
    bot_text = (hook_bottom or "").strip()
    if not top_text and not bot_text:
        img.save(output_path, "PNG")
        return output_path

    is_vertical = canvas_h > canvas_w
    font_size = 52 if is_vertical else 44
    font = _load_bold_font(font_size)
    pad_x = 34 if is_vertical else 28
    pad_y = 18 if is_vertical else 14
    radius = 16
    row_gap = 12
    accent_rgb = _hex_to_rgb(accent_color)

    rows: List[Tuple[str, Tuple[int, int, int, int], Tuple[int, int, int, int]]] = []
    if top_text:
        rows.append((top_text, (255, 255, 255, 255), (15, 23, 42, 255)))
    if bot_text:
        rows.append((bot_text, (*accent_rgb, 255), (255, 255, 255, 255)))

    measured: List[Tuple[str, int, int, Tuple[int, int, int, int], Tuple[int, int, int, int]]] = []
    total_h = 0
    for idx, (text, bg, fg) in enumerate(rows):
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = max(40, bbox[2] - bbox[0])
        th = max(24, bbox[3] - bbox[1])
        bw = min(canvas_w - 80, tw + pad_x * 2)
        bh = th + pad_y * 2
        measured.append((text, bw, bh, bg, fg))
        total_h += bh + (row_gap if idx > 0 else 0)

    center_y = int(canvas_h * (0.47 if is_vertical else 0.24))
    y_cursor = center_y - total_h // 2

    for text, bw, bh, bg, fg in measured:
        x0 = (canvas_w - bw) // 2
        y0 = y_cursor
        draw.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=radius, fill=bg)
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        tx = x0 + (bw - tw) // 2 - bbox[0]
        ty = y0 + (bh - th) // 2 - bbox[1]
        draw.text((tx, ty), text, font=font, fill=fg)
        y_cursor += bh + row_gap

    img.save(output_path, "PNG")
    return output_path


def build_studio_sound_filter() -> str:
    """Return zero-token FFmpeg audio polish filter chain for voice clarity."""
    return "highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=10:release=120,loudnorm=I=-14:TP=-1.5:LRA=11"
