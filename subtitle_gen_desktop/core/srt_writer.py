"""
srt_writer.py — Convert subtitle segments into standard SRT format.

Pure-Python, no Qt dependency — reusable in CLI / mobile bridge contexts.
"""

from __future__ import annotations

from typing import Iterable

# Import from sibling module; also usable standalone with duck-typed objects
# that have .index, .start, .end, .text attributes.
from core.transcriber import SubtitleSegment


def _format_timestamp(seconds: float) -> str:
    """Format *seconds* as ``HH:MM:SS,mmm`` (SRT timestamp format)."""
    if seconds < 0:
        seconds = 0.0
    # Round first: rounding only the milliseconds could give an invalid ",1000".
    total_millis = round(seconds * 1000)
    total_secs, millis = divmod(total_millis, 1000)
    hours, rest = divmod(total_secs, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def segments_to_srt(segments: Iterable[SubtitleSegment]) -> str:
    """Convert an iterable of :class:`SubtitleSegment` to an SRT string.

    Parameters
    ----------
    segments:
        An iterable (list or generator) of subtitle segments.

    Returns
    -------
    str
        A complete SRT-formatted string ready to be written to a file.
    """
    blocks: list[str] = []
    for seg in segments:
        block = (
            f"{seg.index}\n"
            f"{_format_timestamp(seg.start)} --> {_format_timestamp(seg.end)}\n"
            f"{seg.text}\n"
        )
        blocks.append(block)
    return "\n".join(blocks)


def write_srt_file(srt_content: str, output_path: str) -> None:
    """Write *srt_content* to *output_path* with UTF-8 encoding."""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(srt_content)
