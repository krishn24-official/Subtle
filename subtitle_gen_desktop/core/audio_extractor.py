"""
audio_extractor.py — Extract audio from video files using ffmpeg subprocess.

Converts a video file to 16 kHz mono WAV suitable for Whisper ingestion.
Designed to be reusable outside the Qt GUI (e.g., in a CLI or mobile bridge).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


class FFmpegNotFoundError(RuntimeError):
    """Raised when ffmpeg is not found on the system PATH."""


class AudioExtractionError(RuntimeError):
    """Raised when ffmpeg exits with a non-zero code or produces no output."""


def check_ffmpeg() -> str:
    """Return the absolute path to ffmpeg, or raise *FFmpegNotFoundError*."""
    path = shutil.which("ffmpeg")
    if path is None:
        raise FFmpegNotFoundError(
            "ffmpeg was not found on your system PATH.\n\n"
            "Install it from https://ffmpeg.org/download.html and make sure "
            "the 'ffmpeg' binary is accessible from the command line."
        )
    return path


def get_duration_seconds(video_path: str | Path) -> float:
    """Probe the total duration in seconds using ffprobe (if available)."""
    ffprobe = shutil.which("ffprobe")
    if ffprobe is None:
        return 0.0  # non-critical — progress just won't show a total

    try:
        result = subprocess.run(
            [
                ffprobe,
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        return float(result.stdout.strip())
    except (ValueError, subprocess.TimeoutExpired):
        return 0.0


def extract_audio(
    video_path: str | Path,
    output_wav_path: str | Path,
    *,
    sample_rate: int = 16_000,
) -> Path:
    """Extract audio from *video_path* into a 16 kHz mono WAV at *output_wav_path*.

    Parameters
    ----------
    video_path:
        Path to the source video file (.mp4, .mkv, .mov, etc.).
    output_wav_path:
        Destination path for the extracted WAV file.
    sample_rate:
        Target sample rate (default 16 000 Hz, required by Whisper).

    Returns
    -------
    Path
        The *output_wav_path* as a resolved Path object.

    Raises
    ------
    FFmpegNotFoundError
        If ffmpeg cannot be found.
    AudioExtractionError
        If ffmpeg fails or produces an empty file.
    FileNotFoundError
        If *video_path* does not exist.
    """
    video_path = Path(video_path)
    output_wav_path = Path(output_wav_path)

    if not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    ffmpeg_bin = check_ffmpeg()

    cmd = [
        ffmpeg_bin,
        "-y",                        # overwrite without asking
        "-i", str(video_path),
        "-vn",                        # discard video stream
        "-acodec", "pcm_s16le",       # 16-bit PCM
        "-ar", str(sample_rate),      # 16 kHz
        "-ac", "1",                   # mono
        str(output_wav_path),
    ]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,  # 10 min ceiling for extraction
        )
    except subprocess.TimeoutExpired as exc:
        raise AudioExtractionError(
            "ffmpeg timed out while extracting audio.  "
            "The video file may be corrupt or extremely large."
        ) from exc

    if proc.returncode != 0:
        stderr_tail = (proc.stderr or "").strip().splitlines()
        detail = "\n".join(stderr_tail[-5:]) if stderr_tail else "(no details)"
        raise AudioExtractionError(
            f"ffmpeg exited with code {proc.returncode}:\n{detail}"
        )

    if not output_wav_path.is_file() or os.path.getsize(output_wav_path) == 0:
        raise AudioExtractionError(
            "ffmpeg produced no audio output — the file may lack an audio track."
        )

    return output_wav_path.resolve()
