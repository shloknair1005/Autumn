"""Text-to-speech audio synthesis using edge-tts (free, no API key)."""

import asyncio
import os
import subprocess
import tempfile
from pathlib import Path
import edge_tts
import imageio_ffmpeg

DEFAULT_VOICE = "en-US-AriaNeural"


async def _synthesize_async(text: str, out_wav_path: str, timeout: float = 30.0) -> None:
    """Run async edge-tts synthesis and convert output to WAV."""
    fd, temp_mp3 = tempfile.mkstemp(suffix=".mp3")
    os.close(fd)

    try:
        communicate = edge_tts.Communicate(text, DEFAULT_VOICE)
        await asyncio.wait_for(communicate.save(temp_mp3), timeout=timeout)

        # Convert mp3 to 16kHz mono WAV using imageio-ffmpeg
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i", temp_mp3,
            "-acodec", "pcm_s16le",
            "-ar", "16000",
            "-ac", "1",
            out_wav_path,
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg audio conversion failed: {res.stderr.decode('utf-8', errors='replace')}")
    except asyncio.TimeoutError:
        raise TimeoutError("edge-tts audio generation timed out after 30 seconds")
    except Exception as e:
        raise RuntimeError(f"TTS synthesis error: {e}")
    finally:
        if os.path.exists(temp_mp3):
            try:
                os.remove(temp_mp3)
            except OSError:
                pass


def speak(text: str, out_wav: str) -> None:
    """Synchronous interface to synthesize speech text into out_wav."""
    text_clean = (text or "").strip()
    if not text_clean:
        raise ValueError("TTS text must not be empty")

    Path(out_wav).parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(_synthesize_async(text_clean, out_wav))
