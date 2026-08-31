"""
import_worker.py — Background worker thread for importing, extracting, and re-syncing subtitles.

Integrates with PySide6 via Qt signals so the UI remains responsive during ffmpeg/alass operations.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Literal

from PySide6.QtCore import QThread, Signal

from core.subtitle_importer import (
    SubtitleImporterError,
    copy_subtitle_as_is,
    extract_embedded_subtitle,
    resync_subtitle,
)


SubtitleSourceMode = Literal["file", "video"]


class ImportSyncWorker(QThread):
    """Background worker that handles subtitle extraction, synchronization, and preparation.

    Signals
    -------
    progress(str)
        Human-readable status text for the UI.
    percent(int)
        Estimated completion percentage or -1 for indeterminate.
    finished_ok(str)
        Emitted on success with the full SRT file content.
    finished_err(str)
        Emitted on failure with an error message.
    """

    progress = Signal(str)
    percent = Signal(int)
    finished_ok = Signal(str)
    finished_err = Signal(str)

    def __init__(
        self,
        target_video_path: str,
        source_mode: SubtitleSourceMode,
        source_path: str,
        auto_sync: bool = True,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.target_video_path = target_video_path
        self.source_mode = source_mode
        self.source_path = source_path
        self.auto_sync = auto_sync

        self._cancel_requested = False
        self._temp_dir: str | None = None

    def request_cancel(self) -> None:
        """Request cooperative cancellation."""
        self._cancel_requested = True

    def run(self) -> None:
        try:
            self._run_pipeline()
        except Exception as exc:  # noqa: BLE001
            try:
                msg = str(exc)
            except Exception:  # noqa: BLE001
                msg = repr(exc)
            self.finished_err.emit(msg)
        finally:
            self._cleanup_temp()

    def _run_pipeline(self) -> None:
        self._temp_dir = tempfile.mkdtemp(prefix="subtle_import_")
        temp_dir_path = Path(self._temp_dir)

        intermediate_srt = temp_dir_path / "intermediate.srt"
        final_srt = temp_dir_path / "final_synced.srt"

        reference_video: str | None = None

        # 1. Acquire source subtitle
        if self.source_mode == "video":
            self.progress.emit("Extracting embedded subtitle track from source video…")
            self.percent.emit(-1)
            extract_embedded_subtitle(self.source_path, intermediate_srt)
            working_sub_path = intermediate_srt
            reference_video = self.source_path
        else:
            working_sub_path = Path(self.source_path)
            reference_video = None

        if self._cancel_requested:
            self.finished_err.emit("Cancelled by user.")
            return

        # 2. Timing re-synchronization
        if self.auto_sync:
            self.progress.emit("Synchronizing subtitle timing with target audio (alass)…")
            self.percent.emit(-1)
            resync_subtitle(
                subtitle_path=working_sub_path,
                target_video_path=self.target_video_path,
                output_srt_path=final_srt,
                reference_video_path=reference_video,
            )
            output_to_read = final_srt
        else:
            self.progress.emit("Preparing subtitle file format…")
            self.percent.emit(-1)
            copy_subtitle_as_is(working_sub_path, final_srt)
            output_to_read = final_srt

        if self._cancel_requested:
            self.finished_err.emit("Cancelled by user.")
            return

        # 3. Read resulting content
        self.progress.emit("Finalizing subtitle content…")
        self.percent.emit(90)

        if not output_to_read.is_file():
            self.finished_err.emit("Failed to produce synchronized subtitle output.")
            return

        try:
            with open(output_to_read, "r", encoding="utf-8") as f:
                content = f.read()
        except UnicodeDecodeError:
            with open(output_to_read, "r", encoding="latin-1", errors="replace") as f:
                content = f.read()

        if not content.strip():
            self.finished_err.emit("The resulting subtitle content is empty.")
            return

        self.percent.emit(100)
        self.progress.emit("Done ✓")
        self.finished_ok.emit(content)

    def _cleanup_temp(self) -> None:
        if self._temp_dir and Path(self._temp_dir).exists():
            shutil.rmtree(self._temp_dir, ignore_errors=True)
            self._temp_dir = None
