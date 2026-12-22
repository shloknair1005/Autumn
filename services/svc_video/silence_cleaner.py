"""Zero-token local silence & filler-word detector, transcript cleaner, and timeline remapper."""

from __future__ import annotations

import copy
import json
import logging
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

import imageio_ffmpeg

logger = logging.getLogger("svc_video.silence_cleaner")

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
RECORDINGS_DIR = ROOT_DIR / "data" / "recordings"
RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)

STRICT_FILLERS = {"um", "uh", "erm", "hmm", "ah"}
SOFT_FILLERS_SINGLE = {"like", "basically", "actually"}
SOFT_FILLERS_BIGRAMS = {("you", "know")}
DEFAULT_SILENCE_THRESHOLD_SEC = 0.7
MIN_SEGMENT_GAP_SEC = 0.12

_SILENCE_START_RE = re.compile(r"silence_start:\s*([0-9]+(?:\.[0-9]+)?)")
_SILENCE_END_RE = re.compile(r"silence_end:\s*([0-9]+(?:\.[0-9]+)?)")


def _normalize_token(raw: str) -> str:
    return re.sub(r"^[^\w]+|[^\w]+$", "", (raw or "").strip().lower())


def _flatten_words(segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    words: List[Dict[str, Any]] = []
    for seg in segments or []:
        seg_words = seg.get("words") or []
        if seg_words:
            for w in seg_words:
                ws = float(w.get("start", 0.0))
                we = float(w.get("end", ws))
                if we >= ws:
                    words.append({
                        "word": str(w.get("word", "")),
                        "start": ws,
                        "end": we,
                        "probability": float(w.get("probability", 1.0)),
                    })
        else:
            ss = float(seg.get("start", 0.0))
            se = float(seg.get("end", ss))
            if se > ss and (seg.get("text") or "").strip():
                words.append({
                    "word": str(seg.get("text", "")),
                    "start": ss,
                    "end": se,
                    "probability": 1.0,
                })
    words.sort(key=lambda item: (item["start"], item["end"]))
    return words


def detect_silences_ffmpeg(
    media_path: Path,
    threshold_sec: float = DEFAULT_SILENCE_THRESHOLD_SEC,
    noise_db: str = "-35dB",
) -> List[Dict[str, Any]]:
    """Run FFmpeg silencedetect on audio/video and return silence intervals."""
    if not media_path or not Path(media_path).exists():
        return []

    ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-i", str(media_path),
        "-af", f"silencedetect=noise={noise_db}:d={max(0.1, float(threshold_sec))}",
        "-f", "null",
        "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        stderr = proc.stderr or ""
    except Exception as exc:
        logger.warning(f"FFmpeg silencedetect failed on {media_path}: {exc}")
        return []

    silences: List[Dict[str, Any]] = []
    current_start: Optional[float] = None
    for line in stderr.splitlines():
        m_start = _SILENCE_START_RE.search(line)
        if m_start:
            current_start = float(m_start.group(1))
            continue
        m_end = _SILENCE_END_RE.search(line)
        if m_end and current_start is not None:
            end_val = float(m_end.group(1))
            if end_val > current_start:
                silences.append({
                    "start": round(current_start, 3),
                    "end": round(end_val, 3),
                    "reason": "silence",
                })
            current_start = None
    return silences


def detect_silences_from_transcript(
    segments: List[Dict[str, Any]],
    duration_sec: float,
    threshold_sec: float = DEFAULT_SILENCE_THRESHOLD_SEC,
) -> List[Dict[str, Any]]:
    """Detect silence gaps >= threshold_sec from Whisper word/segment timestamps."""
    dur = max(0.0, float(duration_sec or 0.0))
    thresh = max(0.1, float(threshold_sec))
    words = _flatten_words(segments)
    if not words:
        return []

    silences: List[Dict[str, Any]] = []
    if words[0]["start"] >= thresh:
        silences.append({"start": 0.0, "end": round(words[0]["start"], 3), "reason": "silence"})

    prev_end = words[0]["end"]
    for w in words[1:]:
        gap = w["start"] - prev_end
        if gap >= thresh:
            silences.append({"start": round(prev_end, 3), "end": round(w["start"], 3), "reason": "silence"})
        prev_end = max(prev_end, w["end"])

    if dur > 0.0 and (dur - prev_end) >= thresh:
        silences.append({"start": round(prev_end, 3), "end": round(dur, 3), "reason": "silence"})

    return silences


def detect_filler_words(
    segments: List[Dict[str, Any]],
    include_soft: bool = False,
) -> List[Dict[str, Any]]:
    """Detect strict hesitation fillers (and optional soft fillers) from word timestamps."""
    words = _flatten_words(segments)
    if not words:
        return []

    cuts: List[Dict[str, Any]] = []
    i = 0
    while i < len(words):
        tok = _normalize_token(words[i]["word"])
        if include_soft and i + 1 < len(words):
            next_tok = _normalize_token(words[i + 1]["word"])
            if (tok, next_tok) in SOFT_FILLERS_BIGRAMS:
                cuts.append({
                    "start": round(words[i]["start"], 3),
                    "end": round(words[i + 1]["end"], 3),
                    "word": f"{tok} {next_tok}",
                    "reason": "filler",
                })
                i += 2
                continue

        is_strict = tok in STRICT_FILLERS
        is_soft = include_soft and (tok in SOFT_FILLERS_SINGLE)
        if is_strict or is_soft:
            cuts.append({
                "start": round(words[i]["start"], 3),
                "end": round(words[i]["end"], 3),
                "word": tok,
                "reason": "filler",
            })
        i += 1
    return cuts


def build_cleanup_plan(
    duration_sec: float,
    segments: List[Dict[str, Any]],
    media_path: Optional[Path] = None,
    silence_threshold_sec: float = DEFAULT_SILENCE_THRESHOLD_SEC,
    include_soft: bool = False,
    pad_sec: float = 0.06,
) -> Dict[str, Any]:
    """Build non-destructive cut_segments, keep_segments, and time_saved_sec."""
    dur = max(0.0, float(duration_sec or 0.0))
    if dur <= 0.0:
        words = _flatten_words(segments)
        dur = max((w["end"] for w in words), default=0.0)

    raw_cuts: List[Dict[str, Any]] = []
    for s in detect_silences_from_transcript(segments, dur, threshold_sec=silence_threshold_sec):
        st = max(0.0, s["start"] + pad_sec)
        en = min(dur, s["end"] - pad_sec)
        if en - st >= 0.15:
            raw_cuts.append({"start": st, "end": en, "reason": "silence"})

    if media_path is not None and Path(media_path).exists():
        for s in detect_silences_ffmpeg(Path(media_path), threshold_sec=silence_threshold_sec):
            st = max(0.0, s["start"] + pad_sec)
            en = min(dur, s["end"] - pad_sec)
            if en - st >= 0.15:
                raw_cuts.append({"start": st, "end": en, "reason": "silence"})

    for f in detect_filler_words(segments, include_soft=include_soft):
        st = max(0.0, f["start"])
        en = min(dur, f["end"])
        if en > st:
            raw_cuts.append({"start": st, "end": en, "reason": "filler", "word": f.get("word", "")})

    raw_cuts.sort(key=lambda item: (item["start"], item["end"]))

    merged_cuts: List[Dict[str, Any]] = []
    for item in raw_cuts:
        if not merged_cuts:
            merged_cuts.append(dict(item))
            continue
        prev = merged_cuts[-1]
        if item["start"] - prev["end"] < MIN_SEGMENT_GAP_SEC:
            prev["end"] = max(prev["end"], item["end"])
            if prev.get("reason") != item.get("reason"):
                prev["reason"] = "silence+filler"
        else:
            merged_cuts.append(dict(item))

    keep_segments: List[Dict[str, float]] = []
    cursor = 0.0
    for cut in merged_cuts:
        if cut["start"] - cursor >= 0.08:
            keep_segments.append({"start": round(cursor, 3), "end": round(cut["start"], 3)})
        cursor = max(cursor, cut["end"])
    if dur - cursor >= 0.08:
        keep_segments.append({"start": round(cursor, 3), "end": round(dur, 3)})

    if not keep_segments and dur > 0.0:
        keep_segments = [{"start": 0.0, "end": round(dur, 3)}]
        merged_cuts = []

    cut_segments = [
        {
            "start": round(c["start"], 3),
            "end": round(c["end"], 3),
            "reason": c.get("reason", "silence"),
            **({"word": c["word"]} if c.get("word") else {}),
        }
        for c in merged_cuts
    ]

    cleaned_duration = round(sum(seg["end"] - seg["start"] for seg in keep_segments), 3)
    original_duration = round(dur, 3)
    time_saved = round(max(0.0, original_duration - cleaned_duration), 3)

    return {
        "original_duration_sec": original_duration,
        "cleaned_duration_sec": cleaned_duration,
        "time_saved_sec": time_saved,
        "cut_count": len(cut_segments),
        "cut_segments": cut_segments,
        "keep_segments": keep_segments,
    }


def remap_timestamp(t: float, keep_segments: List[Dict[str, Any]]) -> float:
    """Map an original timeline timestamp t onto the compacted timeline."""
    if not keep_segments:
        return max(0.0, round(float(t), 3))

    val = float(t)
    elapsed = 0.0
    for seg in keep_segments:
        s = float(seg["start"])
        e = float(seg["end"])
        if val <= s:
            return round(elapsed, 3)
        if val <= e:
            return round(elapsed + (val - s), 3)
        elapsed += max(0.0, e - s)
    return round(elapsed, 3)


def build_cleaned_transcript(
    segments: List[Dict[str, Any]],
    keep_segments: List[Dict[str, Any]],
    cut_segments: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Strip cut filler words and remap surviving word & segment timestamps."""
    def _is_cut(start: float, end: float) -> bool:
        mid = (start + end) / 2.0
        return any(float(c["start"]) <= mid <= float(c["end"]) for c in (cut_segments or []))

    cleaned_segments: List[Dict[str, Any]] = []
    full_texts: List[str] = []

    for seg in segments or []:
        seg_words = seg.get("words") or []
        if seg_words:
            kept_words: List[Dict[str, Any]] = []
            for w in seg_words:
                ws = float(w.get("start", 0.0))
                we = float(w.get("end", ws))
                if _is_cut(ws, we):
                    continue
                kept_words.append({
                    **w,
                    "start": remap_timestamp(ws, keep_segments),
                    "end": remap_timestamp(we, keep_segments),
                })
            if not kept_words:
                continue
            seg_text = " ".join(str(w.get("word", "")).strip() for w in kept_words if str(w.get("word", "")).strip())
            cleaned_segments.append({
                "start": kept_words[0]["start"],
                "end": kept_words[-1]["end"],
                "text": seg_text,
                "words": kept_words,
            })
            if seg_text:
                full_texts.append(seg_text)
        else:
            ss = float(seg.get("start", 0.0))
            se = float(seg.get("end", ss))
            if _is_cut(ss, se):
                continue
            seg_text = (seg.get("text") or "").strip()
            if not seg_text:
                continue
            cleaned_segments.append({
                "start": remap_timestamp(ss, keep_segments),
                "end": remap_timestamp(se, keep_segments),
                "text": seg_text,
                "words": [],
            })
            full_texts.append(seg_text)

    return {
        "text": " ".join(full_texts).strip(),
        "segments": cleaned_segments,
    }


def remap_overlay_cues(
    overlays: List[Dict[str, Any]],
    keep_segments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Remap infographic overlay cues onto the compacted timeline."""
    remapped: List[Dict[str, Any]] = []
    for ov in overlays or []:
        item = copy.deepcopy(ov)
        if "start_time" in item:
            orig_start = float(item.get("start_time", 0.0))
            orig_dur = float(item.get("duration", 5.0))
            new_start = remap_timestamp(orig_start, keep_segments)
            new_end = remap_timestamp(orig_start + orig_dur, keep_segments)
            new_dur = round(max(0.5, new_end - new_start), 3)
            item["start_time"] = new_start
            item["duration"] = new_dur
        if "start_sec" in item or "end_sec" in item:
            orig_start = float(item.get("start_sec", 0.0))
            orig_end = float(item.get("end_sec", orig_start + 5.0))
            new_start = remap_timestamp(orig_start, keep_segments)
            new_end = remap_timestamp(orig_end, keep_segments)
            if new_end - new_start < 0.5:
                new_end = round(new_start + 0.5, 3)
            item["start_sec"] = new_start
            item["end_sec"] = new_end
        remapped.append(item)
    return remapped


def save_job_cleanup(job_id: str, payload: Dict[str, Any]) -> None:
    """Persist non-destructive cleanup config, plan, and cleaned transcript for a job."""
    out_file = RECORDINGS_DIR / f"{job_id}_cleanup.json"
    out_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def get_job_cleanup(job_id: str) -> Dict[str, Any]:
    """Load saved cleanup config/plan for a job, or return sensible defaults."""
    in_file = RECORDINGS_DIR / f"{job_id}_cleanup.json"
    if in_file.exists():
        try:
            data = json.loads(in_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception as exc:
            logger.warning(f"Failed to read cleanup metadata for {job_id}: {exc}")
    return {
        "cleanup_config": {
            "enabled": False,
            "silence_threshold_sec": DEFAULT_SILENCE_THRESHOLD_SEC,
            "include_soft": False,
        },
        "cleanup_plan": {
            "original_duration_sec": 0.0,
            "cleaned_duration_sec": 0.0,
            "time_saved_sec": 0.0,
            "cut_count": 0,
            "cut_segments": [],
            "keep_segments": [],
        },
        "cleaned_transcript": {"text": "", "segments": []},
    }
