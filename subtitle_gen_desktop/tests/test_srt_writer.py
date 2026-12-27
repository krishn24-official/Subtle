import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.srt_writer import _format_timestamp, segments_to_srt
from core.transcriber import SubtitleSegment


@pytest.mark.parametrize("seconds, expected", [
    (0, "00:00:00,000"),
    (-1, "00:00:00,000"),
    (3661.25, "01:01:01,250"),
    (1.9996, "00:00:02,000"),
    (59.9999, "00:01:00,000"),
    (3599.9996, "01:00:00,000"),
])
def test_timestamps_are_valid_srt(seconds, expected):
    assert _format_timestamp(seconds) == expected


def test_segments_become_srt_blocks():
    segments = [SubtitleSegment(1, 0.0, 1.5, "Hello"), SubtitleSegment(2, 2.0, 3.0, "नमस्ते")]
    assert segments_to_srt(segments) == (
        "1\n00:00:00,000 --> 00:00:01,500\nHello\n"
        "\n"
        "2\n00:00:02,000 --> 00:00:03,000\nनमस्ते\n"
    )
