"""Local 0-cost AI-generated content detection for proof-of-work evidence (text, docs, and video)."""

import logging
import math
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

import imageio_ffmpeg
import numpy as np

logger = logging.getLogger("ingestion.ai_detector")

AI_TEXT_CLICHES = [
    "delve into",
    "in today's fast-paced",
    "ever-evolving landscape",
    "testament to",
    "tapestry of",
    "game-changer",
    "game changer",
    "unlock the power",
    "it's worth noting",
    "it is worth noting",
    "in conclusion,",
    "seamless integration",
    "pave the way",
    "revolutionize the way",
    "at the forefront of",
    "harness the power",
    "paradigm shift",
    "holistic approach",
    "foster innovation",
    "meticulously crafted",
]

AI_TRANSITION_STARTERS = (
    "furthermore,",
    "moreover,",
    "additionally,",
    "consequently,",
    "in conclusion,",
    "in summary,",
    "ultimately,",
)

AI_VIDEO_METADATA_TAGS = [
    "sora",
    "runway",
    "gen-2",
    "gen-3",
    "veo",
    "kling",
    "heygen",
    "synthesia",
    "pika",
    "luma",
    "c2pa",
    "made with ai",
    "ai generated",
    "ai-generated",
    "midjourney",
    "hailuo",
    "wan2",
]


def detect_ai_text(text: str) -> Dict[str, Any]:
    """Score text/transcript using stylometric burstiness, transition repetition, and LLM clichés."""
    clean = (text or "").strip()
    if len(clean) < 30:
        return {"score": 0.0, "reasons": [], "is_flagged": False}

    lower = clean.lower()
    reasons: List[str] = []
    score = 0.0

    # 1. LLM cliché phrase matches
    cliche_hits = [phrase for phrase in AI_TEXT_CLICHES if phrase in lower]
    if cliche_hits:
        cliche_score = min(0.65, 0.22 * len(cliche_hits))
        score += cliche_score
        reasons.append(f"LLM cliché phrases detected ({', '.join(cliche_hits[:3])})")

    # 2. Repetitive formal transition starters
    sentences = [s.strip() for s in re.split(r"[.!?]+", clean) if len(s.strip().split()) >= 3]
    if sentences:
        starter_hits = sum(
            1 for s in sentences if any(s.lower().startswith(st) for st in AI_TRANSITION_STARTERS)
        )
        if starter_hits >= 2:
            score += min(0.30, 0.12 * starter_hits)
            reasons.append(f"Repetitive AI transition starters ({starter_hits} sentences)")

    # 3. Low sentence-length burstiness (only meaningful on multi-sentence prose >= 6 sentences)
    if len(sentences) >= 6:
        lengths = [len(s.split()) for s in sentences]
        mean_len = sum(lengths) / len(lengths)
        if mean_len > 6.0:
            variance = sum((l - mean_len) ** 2 for l in lengths) / len(lengths)
            cv = math.sqrt(variance) / mean_len
            if cv < 0.22:
                score += 0.25
                reasons.append(f"Unusually uniform sentence cadence (CV={cv:.2f})")

    final_score = round(min(1.0, score), 2)
    return {
        "score": final_score,
        "reasons": reasons,
        "is_flagged": final_score >= 0.50,
    }


def detect_ai_video(video_path: Optional[Path]) -> Dict[str, Any]:
    """Inspect video container metadata/C2PA tags and sampled-frame shimmer consistency."""
    if not video_path or not video_path.exists():
        return {"score": 0.0, "confirmed_ai_metadata": False, "reasons": [], "is_flagged": False}

    reasons: List[str] = []
    confirmed_meta = False

    # 1. Scan raw header/tail bytes for C2PA / AI encoder tags
    try:
        size = video_path.stat().st_size
        with open(video_path, "rb") as f:
            head = f.read(min(size, 65536))
            tail = b""
            if size > 65536:
                f.seek(max(0, size - 65536))
                tail = f.read(65536)
        raw_blob = (head + b" " + tail).decode("latin-1", errors="ignore").lower()
        for tag in AI_VIDEO_METADATA_TAGS:
            if tag in raw_blob:
                confirmed_meta = True
                reasons.append(f"Confirmed AI generator metadata/tag detected: '{tag}'")
                break
    except Exception as err:
        logger.debug(f"Raw video metadata scan skipped: {err}")

    # 2. FFmpeg metadata inspection
    if not confirmed_meta:
        try:
            ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
            proc = subprocess.run(
                [ffmpeg_bin, "-i", str(video_path)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            meta_blob = (proc.stderr or "").lower()
            for tag in AI_VIDEO_METADATA_TAGS:
                if tag in meta_blob:
                    confirmed_meta = True
                    reasons.append(f"Confirmed AI encoder metadata detected: '{tag}'")
                    break
        except Exception as err:
            logger.debug(f"FFmpeg metadata scan skipped: {err}")

    if confirmed_meta:
        return {
            "score": 1.0,
            "confirmed_ai_metadata": True,
            "reasons": reasons,
            "is_flagged": True,
        }

    # 3. Visual shimmer heuristic across flat regions on real playable videos
    score = 0.0
    try:
        from services.svc_video.crop_detector import _sample_video_frames
        frames = _sample_video_frames(video_path, duration=6.0, num_samples=4)
        if len(frames) >= 2:
            stack = np.stack(frames, axis=0)
            mean_frame = np.mean(stack, axis=0)
            temporal_std = np.std(stack, axis=0).mean(axis=2)
            dx = np.abs(np.diff(mean_frame, axis=1, prepend=mean_frame[:, :1, :])).mean(axis=2)
            flat_mask = dx < 4.0
            if np.any(flat_mask):
                flat_shimmer = float(np.mean(temporal_std[flat_mask]))
                if flat_shimmer > 9.5:
                    score = 0.58
                    reasons.append(f"High temporal shimmer across flat regions ({flat_shimmer:.1f})")
    except Exception as err:
        logger.debug(f"Visual shimmer check skipped: {err}")

    return {
        "score": round(score, 2),
        "confirmed_ai_metadata": False,
        "reasons": reasons,
        "is_flagged": score >= 0.50,
    }


def evaluate_proof_of_work_authenticity(
    text: str = "",
    doc_path: Optional[Path] = None,
    video_path: Optional[Path] = None,
    human_attested: bool = False,
) -> Dict[str, Any]:
    """Evaluate both text/document and video proof-of-work for AI generation."""
    resolved_text = (text or "").strip()
    if not resolved_text and doc_path and doc_path.exists():
        try:
            from services.ingestion.parsers import parse_file
            resolved_text = parse_file(str(doc_path))
        except Exception:
            try:
                resolved_text = doc_path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                resolved_text = ""

    text_res = detect_ai_text(resolved_text)
    video_res = detect_ai_video(video_path)

    overall_score = round(max(text_res["score"], video_res["score"]), 2)
    confirmed_meta = bool(video_res["confirmed_ai_metadata"])
    reasons = list(dict.fromkeys(video_res["reasons"] + text_res["reasons"]))

    flagged = confirmed_meta or overall_score >= 0.50
    allow_override = (not confirmed_meta) and (0.50 <= overall_score < 0.80)

    if flagged:
        if human_attested and allow_override:
            is_blocked = False
            flagged_ai_generated = True
            status = "ai_flagged_override"
        else:
            is_blocked = True
            flagged_ai_generated = True
            status = "blocked"
    else:
        is_blocked = False
        flagged_ai_generated = False
        status = "verified_human"

    return {
        "is_blocked": is_blocked,
        "flagged_ai_generated": flagged_ai_generated,
        "status": status,
        "allow_override": allow_override,
        "human_attested": bool(human_attested and allow_override),
        "overall_score": overall_score,
        "confirmed_ai_metadata": confirmed_meta,
        "reasons": reasons,
        "text_result": text_res,
        "video_result": video_res,
    }
