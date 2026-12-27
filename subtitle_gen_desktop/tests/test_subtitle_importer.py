"""ffmpeg, ffprobe and alass are faked, so none of them need to be installed."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import subtitle_importer as importer


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "movie.mkv"
    path.write_bytes(b"video")
    return path


@pytest.fixture
def tools(monkeypatch):
    """Fakes the command-line tools. Returns the list of commands that were run."""
    commands = []
    monkeypatch.setattr(importer.shutil, "which", lambda name: name)

    def setup(streams=(), code=0):
        def run(cmd, **kwargs):
            commands.append(cmd)
            if cmd[0] == "ffprobe":
                return subprocess.CompletedProcess(cmd, 0, json.dumps({"streams": list(streams)}), "")
            if code == 0:
                Path(cmd[-1]).write_text("1\n00:00:01,000 --> 00:00:02,000\nHi\n", encoding="utf-8")
            return subprocess.CompletedProcess(cmd, code, "", "it broke")
        monkeypatch.setattr(importer.subprocess, "run", run)
        return commands
    return setup


def test_picks_the_first_text_track(tools, video, tmp_path):
    commands = tools([{"index": 2, "codec_name": "hdmv_pgs_subtitle"}, {"index": 3, "codec_name": "subrip"}])
    out = importer.extract_embedded_subtitle(video, tmp_path / "out.srt")
    assert "Hi" in out.read_text(encoding="utf-8")
    assert "0:3" in commands[-1]


def test_explains_missing_and_image_only_tracks(tools, video, tmp_path):
    tools([])
    with pytest.raises(importer.NoEmbeddedSubtitleError):
        importer.extract_embedded_subtitle(video, tmp_path / "out.srt")
    tools([{"index": 2, "codec_name": "dvd_subtitle"}])
    with pytest.raises(importer.ImageBasedSubtitleError):
        importer.extract_embedded_subtitle(video, tmp_path / "out.srt")


def test_sync_failure_is_reported(tools, video, tmp_path):
    subtitle = tmp_path / "in.srt"
    subtitle.write_text("x", encoding="utf-8")
    tools(code=1)
    with pytest.raises(importer.SubtitleSyncError, match="it broke"):
        importer.resync_subtitle(subtitle, video, tmp_path / "out.srt")
