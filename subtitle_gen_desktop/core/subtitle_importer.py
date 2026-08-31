"""
subtitle_importer.py — Extraction, conversion, and timing re-synchronization of subtitle tracks.

Provides functions to:
1. Extract embedded text subtitles from video files via ffmpeg/ffprobe.
2. Synchronize existing subtitle timings against reference/target audio via `alass`.
3. Normalize/copy subtitle files into standard .srt format.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from core.audio_extractor import check_ffmpeg


class SubtitleImporterError(RuntimeError):
    """Base exception for subtitle import and sync errors."""


class NoEmbeddedSubtitleError(SubtitleImporterError):
    """Raised when a video file does not contain any subtitle tracks."""


class ImageBasedSubtitleError(SubtitleImporterError):
    """Raised when an embedded subtitle track is image-based (e.g. PGS/VobSub) and cannot be extracted as text."""


class AlassNotFoundError(SubtitleImporterError):
    """Raised when the 'alass' CLI tool is not found on the system PATH."""


class SubtitleExtractionError(SubtitleImporterError):
    """Raised when ffmpeg fails to extract or convert an embedded subtitle track."""


class SubtitleSyncError(SubtitleImporterError):
    """Raised when alass fails to synchronize subtitle timings."""


# Known image-based subtitle codecs that cannot be converted directly to text without OCR
IMAGE_BASED_CODECS = {
    "hdmv_pgs_subtitle",
    "pgssub",
    "dvd_subtitle",
    "dvdsub",
    "vobsub",
    "dvb_subtitle",
    "dvbsub",
    "xsub",
}


def check_alass() -> str:
    """Return the path to the `alass` or `alass-cli` binary, or raise *AlassNotFoundError*."""
    for candidate in ("alass", "alass-cli"):
        path = shutil.which(candidate)
        if path:
            return path

    raise AlassNotFoundError(
        "The 'alass' subtitle synchronization tool was not found on your system PATH.\n\n"
        "To enable automatic subtitle synchronization:\n"
        "1. Download alass from https://github.com/kaegi/alass/releases\n"
        "2. Add the directory containing the 'alass' executable to your system PATH."
    )


def extract_embedded_subtitle(
    video_path: str | Path,
    output_srt_path: str | Path,
) -> Path:
    """Extract the first text-based embedded subtitle stream from *video_path* into *output_srt_path*.

    Parameters
    ----------
    video_path:
        Source video containing embedded subtitles.
    output_srt_path:
        Destination path for the extracted .srt file.

    Returns
    -------
    Path
        Resolved path to the extracted .srt file.
    """
    video_path = Path(video_path)
    output_srt_path = Path(output_srt_path)

    if not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    check_ffmpeg()
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        raise SubtitleExtractionError(
            "ffprobe was not found on your system PATH.\n"
            "Please ensure ffmpeg and ffprobe are installed and accessible."
        )

    # 1. Probe all subtitle streams
    cmd_probe = [
        ffprobe_bin,
        "-v", "error",
        "-select_streams", "s",
        "-show_entries", "stream=index,codec_name:stream_tags=language",
        "-of", "json",
        str(video_path),
    ]

    try:
        res = subprocess.run(
            cmd_probe,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except subprocess.TimeoutExpired as exc:
        raise SubtitleExtractionError("ffprobe timed out while probing subtitle streams.") from exc

    if res.returncode != 0:
        raise SubtitleExtractionError(f"Failed to inspect subtitle streams:\n{res.stderr.strip()}")

    try:
        data = json.loads(res.stdout or "{}")
        streams = data.get("streams", [])
    except json.JSONDecodeError as exc:
        raise SubtitleExtractionError("Failed to parse ffprobe subtitle metadata.") from exc

    if not streams:
        raise NoEmbeddedSubtitleError(
            f"No embedded subtitle tracks were found in:\n{video_path.name}\n\n"
            "Please choose 'Pick subtitle file directly' to use an external .srt, .ass, or .vtt file."
        )

    # 2. Find first valid text-based subtitle stream
    selected_stream_index: int | None = None
    image_codec_found: str | None = None

    for s in streams:
        codec = s.get("codec_name", "").lower()
        if codec in IMAGE_BASED_CODECS:
            image_codec_found = codec
            continue
        selected_stream_index = s.get("index")
        break

    if selected_stream_index is None:
        raise ImageBasedSubtitleError(
            f"The embedded subtitle track in '{video_path.name}' is image-based ({image_codec_found}).\n\n"
            "Image-based subtitle extraction (OCR) is not supported yet.\n"
            "Please provide a text-based subtitle file (.srt, .ass, .vtt) directly."
        )

    # 3. Extract and convert to standard SRT using ffmpeg
    ffmpeg_bin = check_ffmpeg()
    output_srt_path.parent.mkdir(parents=True, exist_ok=True)

    cmd_extract = [
        ffmpeg_bin,
        "-y",
        "-i", str(video_path),
        "-map", f"0:{selected_stream_index}",
        str(output_srt_path),
    ]

    try:
        extract_proc = subprocess.run(
            cmd_extract,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
    except subprocess.TimeoutExpired as exc:
        raise SubtitleExtractionError("ffmpeg timed out while extracting subtitle stream.") from exc

    if extract_proc.returncode != 0:
        stderr_tail = "\n".join((extract_proc.stderr or "").strip().splitlines()[-4:])
        raise SubtitleExtractionError(
            f"ffmpeg failed to extract subtitle track (code {extract_proc.returncode}):\n{stderr_tail}"
        )

    if not output_srt_path.is_file() or os.path.getsize(output_srt_path) == 0:
        raise SubtitleExtractionError("Extracted subtitle file was empty or could not be generated.")

    return output_srt_path.resolve()


def resync_subtitle(
    subtitle_path: str | Path,
    target_video_path: str | Path,
    output_srt_path: str | Path,
    reference_video_path: str | Path | None = None,
) -> Path:
    """Re-synchronize *subtitle_path* timestamps to match the target or reference video.

    Parameters
    ----------
    subtitle_path:
        The source subtitle file (.srt, .ass, .vtt).
    target_video_path:
        The target video that will play with the synchronized subtitles.
    output_srt_path:
        Destination path for the synchronized .srt file.
    reference_video_path:
        Optional separate video whose audio matches the original timing of *subtitle_path*.
        If omitted or None, *target_video_path* is used as the audio reference.

    Returns
    -------
    Path
        Resolved path to the synchronized .srt file.
    """
    alass_bin = check_alass()
    subtitle_path = Path(subtitle_path)
    target_video_path = Path(target_video_path)
    output_srt_path = Path(output_srt_path)

    if not subtitle_path.is_file():
        raise FileNotFoundError(f"Subtitle file not found: {subtitle_path}")

    # Determine reference video
    sync_ref = target_video_path
    if reference_video_path:
        ref_path = Path(reference_video_path)
        if ref_path.is_file():
            sync_ref = ref_path

    if not sync_ref.is_file():
        raise FileNotFoundError(f"Reference video file not found: {sync_ref}")

    output_srt_path.parent.mkdir(parents=True, exist_ok=True)

    # alass command format: alass <reference-video-or-sub> <target-sub-or-video> <output-sub>
    cmd = [
        alass_bin,
        str(sync_ref),
        str(subtitle_path),
        str(output_srt_path),
    ]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,  # 5 min timeout
        )
    except subprocess.TimeoutExpired as exc:
        raise SubtitleSyncError("Subtitle synchronization with alass timed out.") from exc

    if proc.returncode != 0:
        err_msg = (proc.stderr or proc.stdout or "").strip()
        tail = "\n".join(err_msg.splitlines()[-5:]) if err_msg else "Unknown error."
        raise SubtitleSyncError(f"alass synchronization failed (code {proc.returncode}):\n{tail}")

    if not output_srt_path.is_file() or os.path.getsize(output_srt_path) == 0:
        raise SubtitleSyncError("alass completed but did not produce a valid output file.")

    return output_srt_path.resolve()


def copy_subtitle_as_is(
    subtitle_path: str | Path,
    output_srt_path: str | Path,
) -> Path:
    """Normalize and copy *subtitle_path* to *output_srt_path* without timing adjustments.

    Converts non-SRT formats (.ass, .vtt) to standard .srt via ffmpeg.
    """
    subtitle_path = Path(subtitle_path)
    output_srt_path = Path(output_srt_path)

    if not subtitle_path.is_file():
        raise FileNotFoundError(f"Subtitle file not found: {subtitle_path}")

    output_srt_path.parent.mkdir(parents=True, exist_ok=True)

    # If it is already a .srt file, copy directly
    if subtitle_path.suffix.lower() == ".srt":
        shutil.copy2(subtitle_path, output_srt_path)
        return output_srt_path.resolve()

    # Convert .ass / .vtt to .srt using ffmpeg
    ffmpeg_bin = check_ffmpeg()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i", str(subtitle_path),
        str(output_srt_path),
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    if proc.returncode != 0 or not output_srt_path.is_file():
        # Fallback to plain copy
        shutil.copy2(subtitle_path, output_srt_path)

    return output_srt_path.resolve()
