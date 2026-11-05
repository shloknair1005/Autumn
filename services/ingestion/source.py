"""Source parsing and transcription helpers for various input formats."""

import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Optional
import imageio_ffmpeg


def clean_subtitle_text(raw_text: str) -> str:
    """Strip SRT/VTT index numbers, timestamp lines, and header cues."""
    lines = raw_text.splitlines()
    cleaned = []
    timestamp_pattern = re.compile(r"\d{1,2}:\d{2}(:\d{2})?([.,]\d{1,3})?\s*-->\s*\d{1,2}:\d{2}(:\d{2})?([.,]\d{1,3})?")

    for line in lines:
        line_str = line.strip()
        if not line_str:
            continue
        if line_str.upper().startswith("WEBVTT"):
            continue
        if line_str.isdigit():
            continue
        if timestamp_pattern.search(line_str):
            continue
        # Remove formatting tags like <v ...> or <i>
        line_clean = re.sub(r"<[^>]+>", "", line_str).strip()
        if line_clean:
            cleaned.append(line_clean)

    return " ".join(cleaned)


def parse_text(text: str) -> str:
    """Directly return trimmed text."""
    return (text or "").strip()


def parse_file(file_path: str) -> str:
    """Parse text from .txt, .srt, or .vtt file."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    content = path.read_text(encoding="utf-8", errors="replace")
    ext = path.suffix.lower()
    if ext in [".srt", ".vtt"]:
        return clean_subtitle_text(content)
    return content.strip()


def extract_audio_wav(media_path: str, output_wav: Optional[str] = None) -> str:
    """Extract a 16kHz mono WAV from an audio or video file using imageio-ffmpeg."""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    if output_wav is None:
        fd, output_wav = tempfile.mkstemp(suffix=".wav")
        os.close(fd)

    cmd = [
        ffmpeg_exe,
        "-y",
        "-i", media_path,
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
        output_wav
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg audio extraction failed: {result.stderr.decode('utf-8', errors='replace')}")

    return output_wav


def parse_media_video(media_path: str) -> str:
    """Transcribe video or audio file to text using faster-whisper."""
    from faster_whisper import WhisperModel

    wav_path = None
    try:
        path = Path(media_path)
        if not path.exists():
            raise FileNotFoundError(f"Media file not found: {media_path}")

        # If already wav, use directly, otherwise extract
        if path.suffix.lower() == ".wav":
            wav_path = str(path)
        else:
            wav_path = extract_audio_wav(str(path))

        model = WhisperModel("base", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(wav_path, beam_size=1)
        transcript = " ".join(seg.text.strip() for seg in segments)
        return transcript.strip()
    finally:
        if wav_path and wav_path != media_path and os.path.exists(wav_path):
            try:
                os.remove(wav_path)
            except OSError:
                pass
