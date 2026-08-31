"""
main_window.py — PySide6 main window for the Subtitle Generator.

Clean, modern desktop UI with file picker, task/model selectors,
progress bar, and save-as dialog.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QSize, QEvent
from PySide6.QtGui import QFont, QIcon, QColor, QPalette, QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.worker_thread import TranscriptionWorker


# ---------------------------------------------------------------------------
# Style constants
# ---------------------------------------------------------------------------

_STYLESHEET = """
QMainWindow {
    background-color: #1e1e2e;
}

QLabel {
    color: #cdd6f4;
    font-size: 13px;
}

QLabel#title_label {
    font-size: 22px;
    font-weight: 700;
    color: #cba6f7;
    padding: 8px 0;
}

QLabel#subtitle_label {
    font-size: 13px;
    color: #a6adc8;
    padding-bottom: 12px;
}

QLabel#status_label {
    font-size: 14px;
    font-weight: 500;
    color: #a6e3a1;
    padding: 4px 0;
    min-height: 24px;
}

QLineEdit {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 13px;
    selection-background-color: #585b70;
}

QLineEdit:focus {
    border-color: #cba6f7;
}

QComboBox {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 13px;
    min-width: 140px;
}

QComboBox:focus {
    border-color: #cba6f7;
}

QComboBox::drop-down {
    border: none;
    padding-right: 8px;
}

QComboBox QAbstractItemView {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    selection-background-color: #585b70;
    selection-color: #cdd6f4;
    outline: none;
}

QGroupBox {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 10px;
    margin-top: 14px;
    padding: 18px 14px 14px 14px;
    font-size: 13px;
    font-weight: 600;
    color: #a6adc8;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 6px;
    color: #bac2de;
}

QPushButton {
    border-radius: 8px;
    padding: 10px 20px;
    font-size: 14px;
    font-weight: 600;
}

QPushButton#browse_btn {
    background-color: #45475a;
    color: #cdd6f4;
    border: 1px solid #585b70;
    min-width: 80px;
}

QPushButton#browse_btn:hover {
    background-color: #585b70;
}

QPushButton#generate_btn {
    background-color: #cba6f7;
    color: #1e1e2e;
    border: none;
    min-width: 160px;
    padding: 12px 28px;
    font-size: 15px;
}

QPushButton#generate_btn:hover {
    background-color: #b4befe;
}

QPushButton#generate_btn:disabled {
    background-color: #45475a;
    color: #6c7086;
}

QPushButton#cancel_btn {
    background-color: #f38ba8;
    color: #1e1e2e;
    border: none;
    min-width: 100px;
}

QPushButton#cancel_btn:hover {
    background-color: #eba0ac;
}

QProgressBar {
    background-color: #313244;
    border: 1px solid #45475a;
    border-radius: 6px;
    text-align: center;
    color: #cdd6f4;
    font-size: 12px;
    min-height: 22px;
}

QProgressBar::chunk {
    background-color: #cba6f7;
    border-radius: 5px;
}
"""


class MainWindow(QMainWindow):
    """Application main window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Subtle — AI Subtitle Generator")
        self.setMinimumSize(QSize(600, 480))
        self.resize(660, 520)

        self._worker: TranscriptionWorker | None = None

        self._build_ui()
        self.setStyleSheet(_STYLESHEET)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(6)

        # — Title
        title = QLabel("Subtle")
        title.setObjectName("title_label")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(title)

        subtitle = QLabel("Convert video & audio into subtitles — fully offline")
        subtitle.setObjectName("subtitle_label")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(subtitle)

        # — File input group
        file_group = QGroupBox("Source File")
        file_lay = QHBoxLayout(file_group)
        file_lay.setContentsMargins(10, 10, 10, 10)

        self._file_edit = QLineEdit()
        self._file_edit.setPlaceholderText("Select a video file…")
        self._file_edit.setReadOnly(True)
        file_lay.addWidget(self._file_edit, stretch=1)

        browse_btn = QPushButton("Browse")
        browse_btn.setObjectName("browse_btn")
        browse_btn.clicked.connect(self._on_browse)
        file_lay.addWidget(browse_btn)

        root.addWidget(file_group)

        # — Options group
        opts_group = QGroupBox("Options")
        opts_lay = QHBoxLayout(opts_group)
        opts_lay.setContentsMargins(10, 10, 10, 10)
        opts_lay.setSpacing(18)

        # Task selector
        task_col = QVBoxLayout()
        task_col.setSpacing(4)
        task_col.addWidget(QLabel("Task"))
        self._task_combo = QComboBox()
        self._task_combo.addItem("Transcribe (original language)", "transcribe")
        self._task_combo.addItem("Translate to English", "translate")
        task_col.addWidget(self._task_combo)
        opts_lay.addLayout(task_col, stretch=1)

        # Language selector
        lang_col = QVBoxLayout()
        lang_col.setSpacing(4)
        lang_col.addWidget(QLabel("Language"))
        self._lang_combo = QComboBox()
        self._lang_combo.addItem("Auto-detect", None)
        for code, name in [
            ("en", "English"),
            ("hi", "Hindi"),
            ("es", "Spanish"),
            ("fr", "French"),
            ("de", "German"),
            ("ja", "Japanese"),
            ("ko", "Korean"),
            ("zh", "Chinese"),
            ("pt", "Portuguese"),
            ("ru", "Russian"),
            ("ar", "Arabic"),
            ("it", "Italian"),
        ]:
            self._lang_combo.addItem(f"{name} ({code})", code)
        lang_col.addWidget(self._lang_combo)
        opts_lay.addLayout(lang_col, stretch=1)

        # Model selector
        model_col = QVBoxLayout()
        model_col.setSpacing(4)
        model_col.addWidget(QLabel("Model size"))
        self._model_combo = QComboBox()
        for name, tip in [
            ("tiny",     "~39 MB  — fastest, least accurate"),
            ("base",     "~74 MB  — good balance"),
            ("small",    "~244 MB — higher accuracy"),
            ("medium",   "~769 MB — great accuracy"),
            ("large-v3", "~1.5 GB — best accuracy, slowest"),
        ]:
            self._model_combo.addItem(f"{name}  ({tip})", name)
        self._model_combo.setCurrentIndex(1)  # default: base
        model_col.addWidget(self._model_combo)
        opts_lay.addLayout(model_col, stretch=1)

        root.addWidget(opts_group)

        # — Progress section
        progress_group = QGroupBox("Progress")
        progress_lay = QVBoxLayout(progress_group)
        progress_lay.setContentsMargins(10, 10, 10, 10)
        progress_lay.setSpacing(8)

        self._status_label = QLabel("Ready")
        self._status_label.setObjectName("status_label")
        progress_lay.addWidget(self._status_label)

        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        progress_lay.addWidget(self._progress_bar)

        root.addWidget(progress_group)

        # — Action buttons
        root.addSpacing(8)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_row.addStretch()

        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.setObjectName("cancel_btn")
        self._cancel_btn.setVisible(False)
        self._cancel_btn.clicked.connect(self._on_cancel)
        btn_row.addWidget(self._cancel_btn)

        self._generate_btn = QPushButton("Generate Subtitles")
        self._generate_btn.setObjectName("generate_btn")
        self._generate_btn.clicked.connect(self._on_generate)
        btn_row.addWidget(self._generate_btn)

        btn_row.addStretch()
        root.addLayout(btn_row)

        root.addStretch()

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Video File",
            "",
            "Video Files (*.mp4 *.mkv *.mov *.avi *.webm);;All Files (*)",
        )
        if path:
            self._file_edit.setText(path)

    def _on_generate(self) -> None:
        video_path = self._file_edit.text().strip()
        if not video_path:
            QMessageBox.warning(self, "No file selected", "Please select a video file first.")
            return
        if not Path(video_path).is_file():
            QMessageBox.warning(self, "File not found", f"Cannot find:\n{video_path}")
            return

        task: str = self._task_combo.currentData()
        model_size: str = self._model_combo.currentData()
        language: str | None = self._lang_combo.currentData()

        # Disable controls
        self._generate_btn.setEnabled(False)
        self._cancel_btn.setVisible(True)
        self._progress_bar.setValue(0)
        self._status_label.setText("Starting…")

        # Launch worker
        self._worker = TranscriptionWorker(
            video_path=video_path,
            model_size=model_size,  # type: ignore[arg-type]
            task=task,  # type: ignore[arg-type]
            language=language,
            parent=self,
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.percent.connect(self._on_percent)
        self._worker.finished_ok.connect(self._on_success)
        self._worker.finished_err.connect(self._on_error)
        self._worker.start()

    def _on_cancel(self) -> None:
        if self._worker and self._worker.isRunning():
            self._status_label.setText("Cancelling…")
            self._worker.request_cancel()

    def _on_progress(self, message: str) -> None:
        self._status_label.setText(message)

    def _on_percent(self, value: int) -> None:
        if value < 0:
            # Indeterminate
            self._progress_bar.setRange(0, 0)
        else:
            self._progress_bar.setRange(0, 100)
            self._progress_bar.setValue(value)

    def _on_success(self, srt_content: str) -> None:
        self._reset_controls()

        # Derive default filename from input
        input_path = Path(self._file_edit.text().strip())
        default_name = input_path.with_suffix(".srt").name
        default_dir = str(input_path.parent / default_name)

        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Subtitle File",
            default_dir,
            "SubRip Subtitle (*.srt);;All Files (*)",
        )
        if save_path:
            try:
                with open(save_path, "w", encoding="utf-8") as f:
                    f.write(srt_content)
                QMessageBox.information(
                    self,
                    "Subtitles saved",
                    f"Subtitles saved to:\n{save_path}",
                )
            except OSError as exc:
                QMessageBox.critical(
                    self,
                    "Save failed",
                    f"Could not write file:\n{exc}",
                )
        else:
            QMessageBox.information(
                self,
                "Not saved",
                "Subtitles were generated but not saved.\n"
                "You can re-run the generation if needed.",
            )

    def _on_error(self, message: str) -> None:
        self._reset_controls()
        QMessageBox.critical(self, "Error", message)
        self._status_label.setText("Failed — see error dialog")

    def _reset_controls(self) -> None:
        self._generate_btn.setEnabled(True)
        self._cancel_btn.setVisible(False)
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._worker = None

    # ------------------------------------------------------------------
    # Window close — gracefully shut down any running worker thread
    # ------------------------------------------------------------------

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.request_cancel()
            self._worker.wait(5000)  # wait up to 5 seconds for thread to stop
            if self._worker.isRunning():
                self._worker.terminate()  # force-kill as last resort
                self._worker.wait(1000)
        event.accept()
