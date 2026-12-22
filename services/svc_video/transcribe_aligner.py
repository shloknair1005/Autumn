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


def extract_transcript_for_range(
    transcript_segments: List[Dict[str, Any]],
    start_sec: float,
    end_sec: float,
) -> str:
    """Extract spoken transcript words/segments overlapping [start_sec, end_sec]."""
    st = max(0.0, float(start_sec))
    en = max(st, float(end_sec))
    if not transcript_segments or en <= st:
        return ""

    tokens: List[str] = []
    for seg in transcript_segments:
        words = seg.get("words") or []
        if words:
            for w in words:
                ws = float(w.get("start", 0.0))
                we = float(w.get("end", ws))
                if we >= st and ws <= en:
                    wt = str(w.get("word", "")).strip()
                    if wt:
                        tokens.append(wt)
        else:
            ss = float(seg.get("start", 0.0))
            se = float(seg.get("end", ss))
            if se >= st and ss <= en:
                txt = str(seg.get("text", "")).strip()
                if txt:
                    tokens.append(txt)
    return " ".join(tokens).strip()


def infer_archetype_from_text(text: str) -> str:
    """Deterministically infer a suitable diagram archetype from section transcript."""
    low = (text or "").lower()
    if any(k in low for k in ["%", "percent", "metric", "latency", "ms", "faster", "score", "revenue"]):
        return "stats"
    if any(k in low for k in ["vs", "versus", "compare", "before", "after", "better than", "instead of"]):
        return "comparison"
    if any(k in low for k in ["step", "first", "second", "then", "finally", "workflow", "stage"]):
        return "process"
    if any(k in low for k in ["layer", "stack", "architecture", "database", "gateway", "service"]):
        return "layered_architecture"
    if any(k in low for k in ["loop", "cycle", "flywheel", "iterate", "feedback"]):
        return "flywheel_loop"
    return "flowchart"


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


def _synthesize_fallback_infographics(
    job_id: str,
    opts: Dict[str, Any],
    source_value: str,
    transcript_segments: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Auto-synthesize 2-4 topic-grounded infographics from job IR, source input, or transcript."""
    from services.svc_images.infographics import render_infographic
    from services.svc_images.standalone_synthesizer import synthesize_diagram_spec

    summary = opts.get("executive_summary") or opts.get("summary") or {}
    candidates: List[tuple[str, str]] = []

    thesis = summary.get("thesis") or opts.get("topic") or ""
    if thesis:
        candidates.append((str(thesis)[:120], "topology"))

    for p in (summary.get("pillars") or [])[:2]:
        label = p.get("title") or p.get("name") or str(p)
        if label:
            candidates.append((str(label)[:120], "architecture_stack"))

    for t in (summary.get("takeaways") or [])[:2]:
        if t and len(candidates) < 3:
            candidates.append((str(t)[:120], "flowchart"))

    if len(candidates) < 2 and transcript_segments:
        # Pick representative spoken segments evenly spaced across the transcript
        step = max(1, len(transcript_segments) // 3)
        archetypes = ["topology", "flowchart", "comparison"]
        for i, seg in enumerate(transcript_segments[::step][:3]):
            txt = (seg.get("text") or "").strip()
            if txt and len(candidates) < 3:
                candidates.append((txt[:120], archetypes[i % len(archetypes)]))

    if len(candidates) < 2 and source_value:
        clean_src = re.sub(r"\s+", " ", source_value).strip()[:120]
        if clean_src:
            candidates.append((clean_src, "topology"))
            if len(candidates) < 2:
                candidates.append((f"{clean_src} Workflow", "flowchart"))

    if not candidates:
        candidates = [
            ("System Overview & Data Flow", "topology"),
            ("Core Execution Pipeline", "flowchart"),
        ]

    synthesized: List[Dict[str, Any]] = []
    for idx, (topic, arch) in enumerate(candidates[:4]):
        try:
            spec = synthesize_diagram_spec(topic=topic, archetype=arch, use_llm=False)
            spec_clean = dict(spec)
            infog_type = spec_clean.pop("infog_type", arch)
            title = spec_clean.pop("title", topic[:70])
            caption = spec_clean.pop("caption", "")
            img_path = render_infographic(
                job_id=job_id,
                index=idx + 1,
                infog_type=infog_type,
                title=title,
                caption=caption,
                **spec_clean,
            )
            synthesized.append({
                "title": title,
                "archetype": infog_type,
                "caption": caption,
                "image_path": str(img_path),
                "spec": spec,
            })
        except Exception as err:
            logger.warning(f"Auto-synthesize fallback diagram {idx} failed: {err}")
            synthesized.append({
                "title": topic[:70],
                "archetype": arch,
                "caption": topic,
            })
    return synthesized


def get_job_infographics(
    job_id: str,
    transcript_segments: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Retrieve available SVG/PNG infographics for a job, or auto-synthesize 2-4 from IR/input/transcript."""
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute("SELECT options, source_value FROM jobs WHERE id = ?;", (job_id,))
        row = cur.fetchone()
        if not row:
            return []

        opts_raw = row["options"] if isinstance(row, dict) else row[0]
        source_val = (row["source_value"] if isinstance(row, dict) else row[1]) or ""
        opts = json.loads(opts_raw) if opts_raw else {}

        # 1. Existing structured infographics or diagrams in job options
        infographics = opts.get("infographics") or opts.get("diagrams") or []
        if isinstance(infographics, dict):
            infographics = [infographics]
        if infographics:
            return infographics

        # 2. Existing rendered infographic PNGs on disk
        root_dir = Path(__file__).resolve().parent.parent.parent
        job_dir = root_dir / "data" / "jobs" / job_id
        if job_dir.exists():
            disk_pngs = sorted(job_dir.glob("infographic_*.png"))
            if disk_pngs:
                return [
                    {
                        "title": f"Infographic Diagram #{i + 1}",
                        "archetype": "topology",
                        "image_path": str(p),
                    }
                    for i, p in enumerate(disk_pngs[:4])
                ]

        # 3. Auto-synthesize 2-4 diagrams from executive summary IR, source input, or transcript
        return _synthesize_fallback_infographics(job_id, opts, source_val, transcript_segments)
    except Exception as err:
        logger.warning(f"Failed to fetch job infographics: {err}")
        return []
    finally:
        conn.close()


def _extract_infographic_keywords(info: Dict[str, Any]) -> List[str]:
    """Extract concept keywords from title, archetype, caption, and nested diagram nodes/stages."""
    stopwords = {
        "a", "an", "the", "and", "or", "in", "on", "at", "to", "for", "of",
        "with", "is", "vs", "system", "architecture", "diagram", "overview",
    }
    parts = [
        str(info.get("title") or info.get("name") or ""),
        str(info.get("archetype") or info.get("type") or ""),
        str(info.get("caption") or ""),
    ]
    spec = info.get("spec") if isinstance(info.get("spec"), dict) else info
    for key in ("nodes", "stages", "steps", "pillars", "items", "chapters", "milestones", "tiers"):
        entries = spec.get(key)
        if isinstance(entries, list):
            for entry in entries:
                if isinstance(entry, dict):
                    parts.append(str(entry.get("title") or entry.get("label") or entry.get("name") or ""))
                    parts.append(str(entry.get("description") or entry.get("subtitle") or ""))
                elif isinstance(entry, str):
                    parts.append(entry)

    words = re.findall(r"\b[A-Za-z0-9_-]{3,}\b", " ".join(parts).lower())
    seen = set()
    keywords = []
    for w in words:
        if w not in stopwords and w not in seen:
            seen.add(w)
            keywords.append(w)
    return keywords


def _resolve_non_overlapping_cues(
    overlay_cues: List[Dict[str, Any]],
    total_duration: float,
    min_gap: float = 0.5,
) -> List[Dict[str, Any]]:
    """Sort cues chronologically and shift/clamp any overlapping intervals."""
    overlay_cues.sort(key=lambda x: x["start_time"])
    prev_end = 0.0
    resolved: List[Dict[str, Any]] = []

    for cue in overlay_cues:
        start_t = max(0.0, float(cue["start_time"]))
        dur = max(1.5, float(cue["duration"]))
        if resolved and start_t < prev_end + min_gap:
            start_t = round(prev_end + min_gap, 2)

        if start_t >= total_duration - 0.8:
            # Clamp inside remaining video window if near end
            start_t = round(max(prev_end + 0.2 if resolved else 0.0, total_duration - min(dur, 2.5)), 2)

        end_t = min(total_duration, start_t + dur)
        final_dur = round(max(0.8, end_t - start_t), 2)
        if final_dur <= 0.8 and start_t >= total_duration:
            continue

        cue["start_time"] = round(start_t, 2)
        cue["duration"] = final_dur
        prev_end = cue["start_time"] + cue["duration"]
        resolved.append(cue)

    return resolved


def align_infographics_to_transcript(
    transcript_segments: List[Dict[str, Any]],
    infographics: List[Dict[str, Any]],
    total_duration: float,
) -> List[Dict[str, Any]]:
    """Concept-score transcript segments against infographic metadata and space cues non-overlapping."""
    overlay_cues: List[Dict[str, Any]] = []
    if not infographics:
        return overlay_cues

    total_duration = max(4.0, float(total_duration or 30.0))
    used_segment_indices = set()
    default_duration = min(6.0, max(2.5, total_duration / max(2, len(infographics) + 1)))

    for idx, info in enumerate(infographics):
        title = info.get("title") or info.get("name") or f"Infographic {idx + 1}"
        archetype = info.get("archetype") or info.get("type") or "flowchart"
        svg_code = info.get("svg") or info.get("code") or ""
        image_path = info.get("image_path") or info.get("file_path") or ""

        keywords = _extract_infographic_keywords(info)

        best_match_seg = None
        best_match_idx = -1
        best_score = 0

        for s_idx, seg in enumerate(transcript_segments):
            if s_idx in used_segment_indices:
                continue
            seg_text = (seg.get("text") or "").lower()
            score = sum(2 if f" {kw} " in f" {seg_text} " else (1 if kw in seg_text else 0) for kw in keywords)
            if score > best_score:
                best_score = score
                best_match_seg = seg
                best_match_idx = s_idx

        if best_match_seg and best_score > 0:
            start_time = max(0.0, float(best_match_seg["start"]))
            end_time = min(total_duration, start_time + max(default_duration, float(best_match_seg["end"]) - start_time + 1.5))
            duration = round(end_time - start_time, 2)
            used_segment_indices.add(best_match_idx)
            voice_cue = (best_match_seg.get("text") or "").strip()
        else:
            slot_duration = total_duration / max(1, len(infographics) + 1)
            start_time = round((idx + 1) * slot_duration - (default_duration / 2.0), 2)
            start_time = max(0.5, min(max(0.5, total_duration - default_duration), start_time))
            duration = min(default_duration, round(total_duration - start_time, 2))
            voice_cue = ""

        overlay_cues.append({
            "infographic_index": idx,
            "title": title,
            "archetype": archetype,
            "svg_code": svg_code,
            "image_path": image_path,
            "start_time": start_time,
            "duration": duration,
            "layout_archetype": "spotlight_pip_left",
            "transition": "fade_in_scale",
            "dim_background": 0.0,
            "blur_background": 0,
            "custom_props": {
                "voice_cue": voice_cue,
                "match_score": best_score,
            },
        })

    return _resolve_non_overlapping_cues(overlay_cues, total_duration=total_duration)


def align_infographics_with_ai(
    transcript_segments: List[Dict[str, Any]],
    infographics: List[Dict[str, Any]],
    total_duration: float,
) -> List[Dict[str, Any]]:
    """Optional single-pass LLM alignment of infographics to transcript timestamps with deterministic fallback."""
    if not infographics or not transcript_segments:
        return align_infographics_to_transcript(transcript_segments, infographics, total_duration)

    try:
        from shared.llm import generate

        seg_lines = [
            f"[{round(float(s.get('start', 0.0)), 1)}s - {round(float(s.get('end', 0.0)), 1)}s] {s.get('text', '').strip()}"
            for s in transcript_segments[:60]
        ]
        info_lines = [
            f"{i}: {inf.get('title') or f'Infographic {i + 1}'} ({inf.get('archetype') or 'topology'})"
            for i, inf in enumerate(infographics)
        ]

        sys_prompt = (
            "You map technical infographics onto spoken video transcript timestamps. "
            "Return ONLY a JSON array of objects: [{\"index\": int, \"start_time\": float, \"duration\": float, \"voice_cue\": str}]. "
            "Keep cues chronological, non-overlapping, and within total video duration."
        )
        user_prompt = (
            f"Total Duration: {total_duration:.1f}s\n\n"
            f"Infographics:\n" + "\n".join(info_lines) + "\n\n"
            f"Transcript:\n" + "\n".join(seg_lines)
        )
        raw = generate(sys_prompt, user_prompt, temperature=0.2, max_tokens=800)
        match = re.search(r"\[.*\]", raw, re.DOTALL)
        if not match:
            return align_infographics_to_transcript(transcript_segments, infographics, total_duration)

        parsed = json.loads(match.group(0))
        if not isinstance(parsed, list) or not parsed:
            return align_infographics_to_transcript(transcript_segments, infographics, total_duration)

        ai_cues: List[Dict[str, Any]] = []
        for item in parsed:
            idx = int(item.get("index", 0))
            if idx < 0 or idx >= len(infographics):
                continue
            info = infographics[idx]
            ai_cues.append({
                "infographic_index": idx,
                "title": info.get("title") or info.get("name") or f"Infographic {idx + 1}",
                "archetype": info.get("archetype") or info.get("type") or "flowchart",
                "svg_code": info.get("svg") or info.get("code") or "",
                "image_path": info.get("image_path") or info.get("file_path") or "",
                "start_time": float(item.get("start_time", 0.0)),
                "duration": float(item.get("duration", 5.0)),
                "layout_archetype": "spotlight_pip_left",
                "transition": "fade_in_scale",
                "dim_background": 0.0,
                "blur_background": 0,
                "custom_props": {"voice_cue": str(item.get("voice_cue") or ""), "match_score": 10},
            })

        if not ai_cues:
            return align_infographics_to_transcript(transcript_segments, infographics, total_duration)
        return _resolve_non_overlapping_cues(ai_cues, total_duration=total_duration)
    except Exception as err:
        logger.warning(f"AI alignment fallback to deterministic aligner: {err}")
        return align_infographics_to_transcript(transcript_segments, infographics, total_duration)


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

    infographics = get_job_infographics(job_id, transcript_segments=transcript)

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

    from services.svc_video.crop_detector import detect_content_crop, save_job_crop
    crop_box = detect_content_crop(
        uploaded_video_path,
        width=meta["width"],
        height=meta["height"],
        duration=meta["duration"] or 10.0,
    )
    save_job_crop(job_id, crop_box)

    from services.svc_video.silence_cleaner import (
        DEFAULT_SILENCE_THRESHOLD_SEC,
        build_cleaned_transcript,
        build_cleanup_plan,
        save_job_cleanup,
    )
    cleanup_config = {
        "enabled": False,
        "silence_threshold_sec": DEFAULT_SILENCE_THRESHOLD_SEC,
        "include_soft": False,
    }
    cleanup_plan = build_cleanup_plan(
        duration_sec=meta["duration"] or 0.0,
        segments=transcript,
        media_path=audio_path,
        silence_threshold_sec=DEFAULT_SILENCE_THRESHOLD_SEC,
        include_soft=False,
    )
    cleaned_transcript = build_cleaned_transcript(
        segments=transcript,
        keep_segments=cleanup_plan["keep_segments"],
        cut_segments=cleanup_plan["cut_segments"],
    )
    save_job_cleanup(job_id, {
        "cleanup_config": cleanup_config,
        "cleanup_plan": cleanup_plan,
        "cleaned_transcript": cleaned_transcript,
    })

    return {
        "recording": recording,
        "transcript": transcript,
        "waveform": waveform,
        "overlays": saved_overlays,
        "crop": crop_box,
        "cleanup_config": cleanup_config,
        "cleanup_plan": cleanup_plan,
    }
