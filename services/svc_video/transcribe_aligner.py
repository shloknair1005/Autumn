"""Screen recording ingestion, audio extraction, local Whisper transcription,
and fuzzy infographic timestamp alignment.
"""

import json
import logging
import math
import re
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional

import imageio_ffmpeg
try:
    import av
    _orig_av_open = av.open

    def _patched_av_open(*args, **kwargs):
        kwargs.pop("metadata_errors", None)
        return _orig_av_open(*args, **kwargs)

    av.open = _patched_av_open
except Exception:
    pass
from faster_whisper import WhisperModel

from shared.db import connect
from shared.queries_video import save_video_overlays_batch, save_video_recording

logger = logging.getLogger("svc_video.transcribe_aligner")


def get_ffmpeg_exe() -> str:
    """Return absolute path to standalone FFmpeg executable."""
    return imageio_ffmpeg.get_ffmpeg_exe()


def get_video_metadata(video_path: Path) -> Dict[str, Any]:
    """Extract duration, resolution (width, height), and fps using FFmpeg."""
    ffmpeg_bin = get_ffmpeg_exe()
    cmd = [ffmpeg_bin, "-i", str(video_path)]

    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    stderr = proc.stderr or ""

    duration = 0.0
    width = 1920
    height = 1080
    fps = 30.0

    # 1. Parse Duration: 00:01:23.45
    dur_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    if dur_match:
        hours = float(dur_match.group(1))
        minutes = float(dur_match.group(2))
        seconds = float(dur_match.group(3))
        duration = round(hours * 3600 + minutes * 60 + seconds, 2)

    # 2. Parse Video stream resolution and FPS: e.g. 1920x1080, 30 fps
    video_stream_match = re.search(r"Stream #\d+:\d+.*Video:.*,\s*(\d+)x(\d+)(?:\s*\[SAR|\s*,)", stderr)
    if video_stream_match:
        width = int(video_stream_match.group(1))
        height = int(video_stream_match.group(2))

    fps_match = re.search(r"(\d+(?:\.\d+)?)\s*fps", stderr)
    if fps_match:
        fps = round(float(fps_match.group(1)), 2)

    return {
        "duration": duration,
        "width": width,
        "height": height,
        "fps": fps,
    }


def extract_audio_track(video_path: Path, output_audio_path: Optional[Path] = None) -> Path:
    """Extract audio track as 16kHz mono 16-bit PCM WAV for Whisper transcription."""
    if output_audio_path is None:
        output_audio_path = video_path.with_suffix(".wav")

    ffmpeg_bin = get_ffmpeg_exe()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "16000",
        "-ac",
        "1",
        str(output_audio_path),
    ]

    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        logger.warning(f"Audio extraction had non-zero exit code: {res.stderr}")
    return output_audio_path


def extract_waveform_peaks(audio_path: Path, num_peaks: int = 150) -> List[float]:
    """Extract normalized audio amplitude peaks (0.0 to 1.0) from WAV for frontend visualization."""
    if not audio_path.exists() or audio_path.stat().st_size < 44:
        return [0.0] * num_peaks

    try:
        with wave.open(str(audio_path), "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            n_frames = wf.getnframes()
            if n_frames == 0:
                return [0.0] * num_peaks

            chunk_size = max(1, n_frames // num_peaks)
            peaks: List[float] = []
            fmt = "<h" if sampwidth == 2 else "<b"

            for _ in range(num_peaks):
                frames = wf.readframes(chunk_size)
                if not frames:
                    peaks.append(0.0)
                    continue

                count = len(frames) // (sampwidth * n_channels)
                if count == 0:
                    peaks.append(0.0)
                    continue

                max_val = 0
                step = max(1, count // 20)
                for i in range(0, count, step):
                    offset = i * sampwidth * n_channels
                    if offset + sampwidth <= len(frames):
                        val = abs(struct.unpack_from(fmt, frames, offset)[0])
                        if val > max_val:
                            max_val = val

                norm = min(1.0, max_val / (32768.0 if sampwidth == 2 else 128.0))
                peaks.append(round(norm, 3))

            return peaks
    except Exception as exc:
        logger.warning(f"Failed to extract audio peaks from {audio_path}: {exc}")
        return [0.0] * num_peaks


def get_job_transcript_and_waveform(job_id: str) -> Dict[str, Any]:
    """Retrieve saved Whisper transcript segments and audio waveform peaks for a job."""
    root_dir = Path(__file__).resolve().parent.parent.parent
    recordings_dir = root_dir / "data" / "recordings"

    transcript: List[Dict[str, Any]] = []
    waveform: List[float] = []

    t_file = recordings_dir / f"{job_id}_transcript.json"
    if t_file.exists():
        try:
            transcript = json.loads(t_file.read_text(encoding="utf-8"))
        except Exception:
            pass

    w_file = recordings_dir / f"{job_id}_waveform.json"
    if w_file.exists():
        try:
            waveform = json.loads(w_file.read_text(encoding="utf-8"))
        except Exception:
            pass

    return {
        "transcript": transcript,
        "waveform": waveform,
    }


def transcribe_with_timestamps(audio_path: Path, model_size: str = "base") -> List[Dict[str, Any]]:
    """Transcribe audio track using local faster-whisper with word-level timestamps.
    Zero external API calls, zero LLM tokens.
    """
    if not audio_path.exists() or audio_path.stat().st_size == 0:
        logger.warning(f"Audio file {audio_path} does not exist or is empty.")
        return []

    try:
        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        segments, info = model.transcribe(str(audio_path), word_timestamps=True)

        results = []
        for seg in segments:
            words = []
            if seg.words:
                for w in seg.words:
                    words.append({
                        "word": str(w.word),
                        "start": float(round(float(w.start), 2)),
                        "end": float(round(float(w.end), 2)),
                        "probability": float(round(float(w.probability), 2)),
                    })
            results.append({
                "start": float(round(float(seg.start), 2)),
                "end": float(round(float(seg.end), 2)),
                "text": str(seg.text).strip(),
                "words": words,
            })
        return results
    except Exception as e:
        logger.error(f"Whisper transcription error: {e}", exc_info=True)
        return []


def get_job_infographics(job_id: str) -> List[Dict[str, Any]]:
    """Retrieve available SVG/PNG infographics and diagram assets for a job."""
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute("SELECT options FROM jobs WHERE id = ?;", (job_id,))
        row = cur.fetchone()
        if not row:
            return []

        opts_raw = row["options"] if isinstance(row, dict) else row[0]
        opts = json.loads(opts_raw) if opts_raw else {}

        # Look in options.infographics or options.diagrams
        infographics = opts.get("infographics") or opts.get("diagrams") or []
        if isinstance(infographics, dict):
            infographics = [infographics]
        return infographics
    except Exception as err:
        logger.warning(f"Failed to fetch job infographics: {err}")
        return []
    finally:
        conn.close()


def align_infographics_to_transcript(
    transcript_segments: List[Dict[str, Any]],
    infographics: List[Dict[str, Any]],
    total_duration: float,
) -> List[Dict[str, Any]]:
    """Fuzzy match keywords in transcript segments to infographic titles/archetypes.
    Fallback: Spreads infographic overlays evenly across total video duration.
    """
    overlay_cues: List[Dict[str, Any]] = []
    if not infographics:
        return overlay_cues

    used_segment_indices = set()
    default_duration = 6.0

    # Stopwords to filter out during matching
    stopwords = {"a", "an", "the", "and", "or", "in", "on", "at", "to", "for", "of", "with", "is", "vs", "system", "architecture"}

    for idx, info in enumerate(infographics):
        title = info.get("title") or info.get("name") or f"Infographic {idx + 1}"
        archetype = info.get("archetype") or info.get("type") or "flowchart"
        svg_code = info.get("svg") or info.get("code") or ""
        image_path = info.get("image_path") or info.get("file_path") or ""

        # Extract search keywords from title & archetype
        words = re.findall(r"\b[A-Za-z0-9_-]{3,}\b", f"{title} {archetype}".lower())
        keywords = [w for w in words if w not in stopwords]

        best_match_seg = None
        best_match_idx = -1
        best_score = 0

        for s_idx, seg in enumerate(transcript_segments):
            if s_idx in used_segment_indices:
                continue
            seg_text = seg.get("text", "").lower()
            score = sum(1 for kw in keywords if kw in seg_text)
            if score > best_score:
                best_score = score
                best_match_seg = seg
                best_match_idx = s_idx

        if best_match_seg and best_score > 0:
            start_time = max(0.0, best_match_seg["start"])
            end_time = min(total_duration, start_time + max(default_duration, best_match_seg["end"] - best_match_seg["start"] + 1.5))
            duration = round(end_time - start_time, 2)
            used_segment_indices.add(best_match_idx)
        else:
            # Fallback: Evenly space through video duration
            slot_duration = total_duration / max(1, len(infographics) + 1)
            start_time = round((idx + 1) * slot_duration - (default_duration / 2.0), 2)
            start_time = max(1.0, min(total_duration - default_duration, start_time))
            duration = min(default_duration, round(total_duration - start_time, 2))

        overlay_cues.append({
            "infographic_index": idx,
            "title": title,
            "archetype": archetype,
            "svg_code": svg_code,
            "image_path": image_path,
            "start_time": start_time,
            "duration": duration,
            "layout_archetype": "fullscreen_focus" if idx == 0 else "dock_bottom",
            "transition": "fade_in_scale",
            "dim_background": 0.6 if idx == 0 else 0.0,
            "blur_background": 10 if idx == 0 else 0,
            "custom_props": {"voice_cue": best_match_seg.get("text") if best_match_seg else ""},
        })

    # Sort overlay cues chronologically by start_time
    overlay_cues.sort(key=lambda x: x["start_time"])
    return overlay_cues


def process_screen_recording_ingestion(
    job_id: str,
    uploaded_video_path: Path,
    original_filename: str,
) -> Dict[str, Any]:
    """Ingest screen recording, extract audio, run Whisper, align infographics,
    and persist recording & overlays to SQLite database.
    """
    meta = get_video_metadata(uploaded_video_path)
    audio_path = extract_audio_track(uploaded_video_path)

    recording = save_video_recording(
        job_id=job_id,
        filename=original_filename,
        video_path=str(uploaded_video_path),
        audio_path=str(audio_path),
        duration=meta["duration"],
        width=meta["width"],
        height=meta["height"],
        fps=meta["fps"],
    )

    transcript = transcribe_with_timestamps(audio_path)
    waveform = extract_waveform_peaks(audio_path, num_peaks=150)

    # Persist transcript and waveform files
    recordings_dir = uploaded_video_path.parent
    try:
        (recordings_dir / f"{job_id}_transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        (recordings_dir / f"{job_id}_waveform.json").write_text(json.dumps(waveform), encoding="utf-8")
    except Exception as err:
        logger.warning(f"Could not write transcript/waveform cache: {err}")

    infographics = get_job_infographics(job_id)

    overlay_cues = align_infographics_to_transcript(
        transcript_segments=transcript,
        infographics=infographics,
        total_duration=meta["duration"] or 30.0,
    )

    saved_overlays = save_video_overlays_batch(
        job_id=job_id,
        recording_id=recording["id"],
        overlays=overlay_cues,
        replace_all=True,
    )

    return {
        "recording": recording,
        "transcript": transcript,
        "waveform": waveform,
        "overlays": saved_overlays,
    }
