"""
worker_thread.py — QThread subclass that runs the full transcription pipeline.

Pipeline: extract audio → load model → transcribe → collect SRT segments.
Emits Qt signals for progress updates so the GUI stays responsive.
"""

from __future__ import annotations

import tempfile
import shutil
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from core.audio_extractor import (
    AudioExtractionError,
    FFmpegNotFoundError,
    extract_audio,
    get_duration_seconds,
)
from core.transcriber import (
    ModelSize,
    SubtitleSegment,
    Task,
    load_model,
    transcribe_audio,
)
from core.srt_writer import segments_to_srt


class TranscriptionWorker(QThread):
    """Background worker that drives the full subtitle-generation pipeline.

    Signals
    -------
    progress(str)
        Human-readable status message for the UI.
    percent(int)
        Estimated completion percentage (0–100), or -1 for indeterminate.
    finished_ok(str)
        Emitted on success with the full SRT content string.
    finished_err(str)
        Emitted on failure with a user-friendly error message.
    """

    progress = Signal(str)
    percent = Signal(int)
    finished_ok = Signal(str)
    finished_err = Signal(str)

    def __init__(
        self,
        video_path: str,
        model_size: ModelSize,
        task: Task,
        language: str | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.video_path = video_path
        self.model_size = model_size
        self.task = task
        self.language = language

        self._cancel_requested = False
        self._temp_dir: str | None = None

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def request_cancel(self) -> None:
        """Request a cooperative cancellation (checked between segments)."""
        self._cancel_requested = True

    # ------------------------------------------------------------------
    # Thread body
    # ------------------------------------------------------------------

    def run(self) -> None:  # noqa: C901 (complexity is acceptable for a pipeline)
        try:
            self._run_pipeline()
        except Exception as exc:  # noqa: BLE001
            # Guard against non-UTF-8 bytes in exception text (Windows cp1252)
            try:
                msg = str(exc)
            except Exception:  # noqa: BLE001
                msg = repr(exc)
            self.finished_err.emit(msg)
        finally:
            self._cleanup_temp()

    def _run_pipeline(self) -> None:
        # 1. Create a temp directory for intermediate files
        self._temp_dir = tempfile.mkdtemp(prefix="subtitle_gen_")
        wav_path = str(Path(self._temp_dir) / "audio.wav")

        # 2. Probe duration (best-effort)
        self.progress.emit("Probing video duration…")
        self.percent.emit(-1)
        total_duration = get_duration_seconds(self.video_path)

        # 3. Extract audio
        self.progress.emit("Extracting audio from video…")
        self.percent.emit(-1)
        try:
            extract_audio(self.video_path, wav_path)
        except (FFmpegNotFoundError, AudioExtractionError, FileNotFoundError) as exc:
            self.finished_err.emit(str(exc))
            return

        if self._cancel_requested:
            self.finished_err.emit("Cancelled by user.")
            return

        # 4. Load whisper model
        self.progress.emit(f"Loading '{self.model_size}' model (first run downloads it)…")
        self.percent.emit(-1)
        try:
            model = load_model(self.model_size)
        except Exception as exc:  # noqa: BLE001
            self.finished_err.emit(
                f"Failed to load model '{self.model_size}':\n{exc}\n\n"
                "If this is an out-of-memory error, try a smaller model size."
            )
            return

        if self._cancel_requested:
            self.finished_err.emit("Cancelled by user.")
            return

        # 5. Transcribe — stream segments
        self.progress.emit("Transcribing… 00:00")
        self.percent.emit(0)

        segments: list[SubtitleSegment] = []
        try:
            for seg in transcribe_audio(model, wav_path, task=self.task, language=self.language):
                if self._cancel_requested:
                    self.finished_err.emit("Cancelled by user.")
                    return

                segments.append(seg)

                # Build a friendly progress message
                mins, secs = divmod(int(seg.end), 60)
                hrs, mins = divmod(mins, 60)
                current_ts = f"{hrs:02d}:{mins:02d}:{secs:02d}"

                if total_duration > 0:
                    pct = min(int((seg.end / total_duration) * 100), 99)
                    total_mins, total_secs = divmod(int(total_duration), 60)
                    total_hrs, total_mins = divmod(total_mins, 60)
                    total_ts = f"{total_hrs:02d}:{total_mins:02d}:{total_secs:02d}"
                    self.progress.emit(f"Transcribing… {current_ts} / {total_ts}")
                    self.percent.emit(pct)
                else:
                    self.progress.emit(f"Transcribing… {current_ts}")
                    self.percent.emit(-1)

        except Exception as exc:  # noqa: BLE001
            self.finished_err.emit(f"Transcription failed:\n{exc}")
            return

        if not segments:
            self.finished_err.emit(
                "No speech was detected in the audio.\n\n"
                "The file may be silent, corrupt, or in an unsupported format."
            )
            return

        # 6. Generate SRT string
        self.progress.emit("Generating subtitle file…")
        self.percent.emit(99)
        srt_content = segments_to_srt(segments)

        self.percent.emit(100)
        self.progress.emit("Done ✓")
        self.finished_ok.emit(srt_content)

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def _cleanup_temp(self) -> None:
        """Remove the temp directory and all its contents."""
        if self._temp_dir and Path(self._temp_dir).exists():
            shutil.rmtree(self._temp_dir, ignore_errors=True)
            self._temp_dir = None
