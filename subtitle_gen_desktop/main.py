"""
Subtle — AI Subtitle Generator

Entry point: launches the PySide6 desktop application.
Checks for ffmpeg availability before showing the main window.
"""

from __future__ import annotations

import os
import sys

# Force UTF-8 for all subprocess I/O on Windows — prevents cp1252
# UnicodeDecodeError when faster-whisper / ctranslate2 emit non-ASCII bytes.
os.environ.setdefault("PYTHONUTF8", "1")

# Also reconfigure the *current* process's stdio, since setting
# PYTHONUTF8 via os.environ only affects child processes.
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Suppress the harmless HuggingFace symlinks cache warning on Windows.
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
# Suppress "unauthenticated requests" warning — not needed for public models.
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")

from PySide6.QtWidgets import QApplication, QMessageBox

from core.audio_extractor import FFmpegNotFoundError, check_ffmpeg
from ui.main_window import MainWindow


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("Subtle")
    app.setOrganizationName("Subtle")

    # Pre-flight: ensure ffmpeg is available
    try:
        check_ffmpeg()
    except FFmpegNotFoundError as exc:
        QMessageBox.critical(None, "ffmpeg not found", str(exc))
        sys.exit(1)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
