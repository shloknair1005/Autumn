"""Deterministic 0-token computer-vision detector for static OS taskbars, docks,
menu bars, and desktop icon margins in screen recordings.
"""

import io
import json
import logging
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

import imageio_ffmpeg
import numpy as np
from PIL import Image

logger = logging.getLogger("svc_video.crop_detector")

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
RECORDINGS_DIR = ROOT_DIR / "data" / "recordings"
RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)


def _even(val: int) -> int:
    return max(0, int(val) - (int(val) % 2))


def full_frame_crop(width: int, height: int, confidence: float = 0.0) -> Dict[str, Any]:
    w = max(2, _even(width or 1920))
    h = max(2, _even(height or 1080))
    return {
        "x": 0,
        "y": 0,
        "width": w,
        "height": h,
        "frame_width": w,
        "frame_height": h,
        "is_cropped": False,
        "confidence": round(float(confidence), 2),
        "detected_regions": [],
    }


def _sample_video_frames(video_path: Path, duration: float, num_samples: int = 6) -> List[np.ndarray]:
    """Sample evenly spaced RGB frames from video_path using FFmpeg pipe."""
    ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
    dur = max(1.0, float(duration or 6.0))
    timestamps = [round(dur * (i + 1) / (num_samples + 1), 2) for i in range(num_samples)]

    frames: List[np.ndarray] = []
    for ts in timestamps:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-ss", str(ts),
            "-i", str(video_path),
            "-frames:v", "1",
            "-f", "image2pipe",
            "-vcodec", "png",
            "pipe:1",
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if res.returncode == 0 and res.stdout:
            try:
                img = Image.open(io.BytesIO(res.stdout)).convert("RGB")
                frames.append(np.asarray(img, dtype=np.float32))
            except Exception as err:
                logger.debug(f"Frame decode failed at {ts}s: {err}")
    return frames


def detect_content_crop(
    video_path: Path,
    width: int = 1920,
    height: int = 1080,
    duration: float = 10.0,
) -> Dict[str, Any]:
    """Detect static outer chrome/taskbars/icon strips and return an even-aligned crop box.
    Falls back safely to full frame if no clear boundary is detected.
    """
    if not video_path.exists():
        return full_frame_crop(width, height)

    frames = _sample_video_frames(video_path, duration=duration, num_samples=6)
    if len(frames) < 2:
        return full_frame_crop(width, height)

    stack = np.stack(frames, axis=0)  # (N, H, W, 3)
    _, h, w, _ = stack.shape
    if h < 120 or w < 160:
        return full_frame_crop(w, h)

    mean_frame = np.mean(stack, axis=0)  # (H, W, 3)
    temporal_std = np.std(stack, axis=0).mean(axis=2)  # (H, W)

    # Row/col edge gradients across full width/height
    row_grad = np.abs(np.diff(mean_frame, axis=0)).mean(axis=(1, 2))  # (H - 1,)
    col_grad = np.abs(np.diff(mean_frame, axis=1)).mean(axis=(0, 2))  # (W - 1,)
    row_var = temporal_std.mean(axis=1)
    col_var = temporal_std.mean(axis=0)

    center_var = float(np.mean(temporal_std[int(h * 0.25):int(h * 0.75), int(w * 0.25):int(w * 0.75)]))
    row_base_grad = float(np.median(row_grad[int(h * 0.2):int(h * 0.8)]))
    col_base_grad = float(np.median(col_grad[int(w * 0.2):int(w * 0.8)]))

    top_y = 0
    bottom_y = h
    left_x = 0
    right_x = w
    detected_regions: List[str] = []
    confidences: List[float] = []

    def _is_static_strip(strip_var: float) -> bool:
        return strip_var <= max(4.0, center_var * 0.45)

    # 1. Bottom OS Taskbar / Dock (bottom 4% - 20%)
    b_start, b_end = int(h * 0.80), h - 10
    if b_end > b_start:
        cand_idx = b_start + int(np.argmax(row_grad[b_start:b_end]))
        peak = float(row_grad[cand_idx])
        strip_var = float(np.mean(row_var[cand_idx + 2:])) if cand_idx + 2 < h else 0.0
        if peak >= 14.0 and peak >= max(14.0, row_base_grad * 2.5) and _is_static_strip(strip_var):
            bottom_y = cand_idx
            detected_regions.append("bottom_taskbar")
            confidences.append(min(0.98, 0.75 + (peak / 100.0)))

    # 2. Top Menu / Browser Tab Bar (top 4% - 16%)
    t_start, t_end = 10, int(h * 0.16)
    if t_end > t_start:
        cand_idx = t_start + int(np.argmax(row_grad[t_start:t_end]))
        peak = float(row_grad[cand_idx])
        strip_var = float(np.mean(row_var[:max(1, cand_idx - 1)]))
        if peak >= 14.0 and peak >= max(14.0, row_base_grad * 2.5) and _is_static_strip(strip_var):
            top_y = cand_idx + 1
            detected_regions.append("top_bar")
            confidences.append(min(0.96, 0.72 + (peak / 100.0)))

    # 3. Left Dock / Desktop Icons Strip (left 4% - 16%)
    l_start, l_end = 10, int(w * 0.16)
    if l_end > l_start:
        cand_idx = l_start + int(np.argmax(col_grad[l_start:l_end]))
        peak = float(col_grad[cand_idx])
        strip_var = float(np.mean(col_var[:max(1, cand_idx - 1)]))
        if peak >= 14.0 and peak >= max(14.0, col_base_grad * 2.5) and _is_static_strip(strip_var):
            left_x = cand_idx + 1
            detected_regions.append("left_icons")
            confidences.append(min(0.95, 0.72 + (peak / 100.0)))

    # 4. Right Dock / Margin (right 4% - 16%)
    r_start, r_end = int(w * 0.84), w - 10
    if r_end > r_start:
        cand_idx = r_start + int(np.argmax(col_grad[r_start:r_end]))
        peak = float(col_grad[cand_idx])
        strip_var = float(np.mean(col_var[cand_idx + 2:])) if cand_idx + 2 < w else 0.0
        if peak >= 14.0 and peak >= max(14.0, col_base_grad * 2.5) and _is_static_strip(strip_var):
            right_x = cand_idx
            detected_regions.append("right_margin")
            confidences.append(min(0.95, 0.72 + (peak / 100.0)))

    if not detected_regions:
        return full_frame_crop(w, h)

    x = _even(left_x)
    y = _even(top_y)
    crop_w = _even(right_x - x)
    crop_h = _even(bottom_y - y)

    # Safety guard: never crop more than 35% of total area
    if crop_w < int(w * 0.65) or crop_h < int(h * 0.65):
        return full_frame_crop(w, h)

    is_cropped = not (x == 0 and y == 0 and crop_w >= _even(w) and crop_h >= _even(h))
    if not is_cropped:
        return full_frame_crop(w, h)

    avg_conf = sum(confidences) / len(confidences)
    return {
        "x": x,
        "y": y,
        "width": crop_w,
        "height": crop_h,
        "frame_width": _even(w),
        "frame_height": _even(h),
        "is_cropped": True,
        "confidence": round(avg_conf, 2),
        "detected_regions": detected_regions,
    }


def normalize_crop_box(crop: Dict[str, Any], frame_w: int, frame_h: int) -> Dict[str, Any]:
    """Clamp and even-align a user or auto-detected crop box within frame_w x frame_h."""
    fw = max(2, _even(frame_w or crop.get("frame_width") or 1920))
    fh = max(2, _even(frame_h or crop.get("frame_height") or 1080))
    x = max(0, min(fw - 64, _even(int(crop.get("x", 0)))))
    y = max(0, min(fh - 64, _even(int(crop.get("y", 0)))))
    cw = max(64, min(fw - x, _even(int(crop.get("width", fw - x)))))
    ch = max(64, min(fh - y, _even(int(crop.get("height", fh - y)))))
    is_cropped = not (x == 0 and y == 0 and cw >= fw and ch >= fh)
    return {
        "x": x,
        "y": y,
        "width": cw,
        "height": ch,
        "frame_width": fw,
        "frame_height": fh,
        "is_cropped": is_cropped,
        "confidence": round(float(crop.get("confidence", 1.0 if is_cropped else 0.0)), 2),
        "detected_regions": list(crop.get("detected_regions") or []),
    }


def save_job_crop(job_id: str, crop: Dict[str, Any]) -> Dict[str, Any]:
    """Persist crop metadata JSON for job_id in data/recordings/{job_id}_crop.json."""
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    path = RECORDINGS_DIR / f"{job_id}_crop.json"
    path.write_text(json.dumps(crop, indent=2), encoding="utf-8")
    return crop


def get_job_crop(job_id: str, default_w: int = 1920, default_h: int = 1080) -> Dict[str, Any]:
    """Load persisted crop metadata for job_id or return full-frame default."""
    path = RECORDINGS_DIR / f"{job_id}_crop.json"
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return normalize_crop_box(data, default_w, default_h)
        except Exception as err:
            logger.warning(f"Failed to load crop metadata for {job_id}: {err}")
    return full_frame_crop(default_w, default_h)
