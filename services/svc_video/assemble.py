"""FFmpeg assembly module for video scenes and final concatenation."""

import os
import subprocess
from pathlib import Path
from typing import List
import imageio_ffmpeg


def assemble_scene_clip(frame_png: str, audio_wav: str, output_mp4: str) -> str:
    """Build a scene MP4 with the looped frame and its audio + 0.4s padding."""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

    cmd = [
        ffmpeg_exe,
        "-y",
        "-loop", "1",
        "-r", "25",
        "-i", frame_png,
        "-i", audio_wav,
        "-af", "apad=pad_dur=0.4",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "22",
        "-g", "50",
        "-c:a", "aac",
        "-b:a", "128k",
        "-pix_fmt", "yuv420p",
        "-shortest",
        "-movflags", "+faststart",
        output_mp4,
    ]

    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg scene assembly failed: {res.stderr.decode('utf-8', errors='replace')}")

    return output_mp4


def concatenate_scenes(scene_mp4s: List[str], final_mp4: str) -> str:
    """Concatenate multiple scene MP4 files into a single video.mp4 and clean up scene files."""
    if not scene_mp4s:
        raise ValueError("No scene clips provided for concatenation")

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    target_dir = Path(final_mp4).parent
    concat_list_file = target_dir / "concat_list.txt"

    with open(concat_list_file, "w", encoding="utf-8") as f:
        for clip in scene_mp4s:
            # Escape path for ffmpeg concat demuxer
            safe_path = str(Path(clip).resolve()).replace("\\", "/")
            f.write(f"file '{safe_path}'\n")

    cmd = [
        ffmpeg_exe,
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_list_file.resolve()),
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-r", "25",
        "-g", "50",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        final_mp4,
    ]

    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg concatenation failed: {res.stderr.decode('utf-8', errors='replace')}")

    # Clean up intermediate scene files
    if concat_list_file.exists():
        concat_list_file.unlink()

    for clip in scene_mp4s:
        p = Path(clip)
        if p.exists() and p != Path(final_mp4):
            try:
                p.unlink()
            except OSError:
                pass

    return final_mp4
