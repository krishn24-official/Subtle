"""
main_window.py — PySide6 main window for Subtle.

Provides two workflow modes:
1. Generate with AI (faster-whisper transcription/translation).
2. Import & Sync Subtitles (extract embedded subs or re-sync existing subs with alass).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont, QIcon, QColor, QPalette, QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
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
    QRadioButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.worker_thread import TranscriptionWorker
from core.import_worker import ImportSyncWorker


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
    padding: 6px 0 2px 0;
}

QLabel#subtitle_label {
    font-size: 13px;
    color: #a6adc8;
    padding-bottom: 8px;
}

QLabel#status_label {
    font-size: 14px;
    font-weight: 500;
    color: #a6e3a1;
    padding: 4px 0;
    min-height: 24px;
}

QLabel#hint_label {
    font-size: 12px;
    color: #9399b2;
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
    margin-top: 12px;
    padding: 16px 14px 14px 14px;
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

QRadioButton {
    color: #cdd6f4;
    font-size: 13px;
    spacing: 8px;
}

QRadioButton::indicator {
    width: 16px;
    height: 16px;
    border-radius: 8px;
    border: 2px solid #585b70;
    background-color: #313244;
}

QRadioButton::indicator:checked {
    border: 2px solid #cba6f7;
    background-color: #cba6f7;
}

QCheckBox {
    color: #cdd6f4;
    font-size: 13px;
    spacing: 8px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 2px solid #585b70;
    background-color: #313244;
}

QCheckBox::indicator:checked {
    border: 2px solid #cba6f7;
    background-color: #cba6f7;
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

QPushButton#mode_btn_active {
    background-color: #cba6f7;
    color: #1e1e2e;
    border: none;
    border-radius: 6px;
    padding: 8px 18px;
    font-size: 13px;
    font-weight: 700;
}

QPushButton#mode_btn_inactive {
    background-color: #313244;
    color: #a6adc8;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 8px 18px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton#mode_btn_inactive:hover {
    background-color: #45475a;
    color: #cdd6f4;
}

QPushButton#action_btn {
    background-color: #cba6f7;
    color: #1e1e2e;
    border: none;
    min-width: 180px;
    padding: 12px 28px;
    font-size: 15px;
}

QPushButton#action_btn:hover {
    background-color: #b4befe;
}

QPushButton#action_btn:disabled {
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
        self.setWindowTitle("Subtle — AI Subtitle Studio")
        self.setMinimumSize(QSize(660, 560))
        self.resize(700, 600)

        self._worker: TranscriptionWorker | ImportSyncWorker | None = None
        self._current_mode_index: int = 0  # 0: AI Generation, 1: Import & Sync

        self._build_ui()
        self.setStyleSheet(_STYLESHEET)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(28, 16, 28, 20)
        root.setSpacing(6)

        # — Title Header
        title = QLabel("Subtle")
        title.setObjectName("title_label")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(title)

        subtitle = QLabel("Generate, extract, and synchronize subtitles — 100% offline")
        subtitle.setObjectName("subtitle_label")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(subtitle)

        # — Mode Selector Navigation
        mode_container = QHBoxLayout()
        mode_container.setSpacing(10)
        mode_container.addStretch()

        self._mode_ai_btn = QPushButton("✨ Generate with AI")
        self._mode_ai_btn.setObjectName("mode_btn_active")
        self._mode_ai_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mode_ai_btn.clicked.connect(lambda: self._set_mode(0))
        mode_container.addWidget(self._mode_ai_btn)

        self._mode_import_btn = QPushButton("🔄 Import & Sync Subtitles")
        self._mode_import_btn.setObjectName("mode_btn_inactive")
        self._mode_import_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mode_import_btn.clicked.connect(lambda: self._set_mode(1))
        mode_container.addWidget(self._mode_import_btn)

        mode_container.addStretch()
        root.addLayout(mode_container)

        # — Stacked Widget for Mode Views
        self._stacked_views = QStackedWidget()

        # View 1: AI Generation
        ai_view = self._build_ai_view()
        self._stacked_views.addWidget(ai_view)

        # View 2: Import & Sync
        import_view = self._build_import_view()
        self._stacked_views.addWidget(import_view)

        root.addWidget(self._stacked_views)

        # — Common Progress Section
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

        # — Common Action Buttons
        root.addSpacing(6)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_row.addStretch()

        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.setObjectName("cancel_btn")
        self._cancel_btn.setVisible(False)
        self._cancel_btn.clicked.connect(self._on_cancel)
        btn_row.addWidget(self._cancel_btn)

        self._action_btn = QPushButton("Generate Subtitles")
        self._action_btn.setObjectName("action_btn")
        self._action_btn.clicked.connect(self._on_action_clicked)
        btn_row.addWidget(self._action_btn)

        btn_row.addStretch()
        root.addLayout(btn_row)

        root.addStretch()

    def _build_ai_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # File input group
        file_group = QGroupBox("Source Video")
        file_lay = QHBoxLayout(file_group)
        file_lay.setContentsMargins(10, 10, 10, 10)

        self._ai_file_edit = QLineEdit()
        self._ai_file_edit.setPlaceholderText("Select a video file to transcribe…")
        self._ai_file_edit.setReadOnly(True)
        file_lay.addWidget(self._ai_file_edit, stretch=1)

        browse_btn = QPushButton("Browse")
        browse_btn.setObjectName("browse_btn")
        browse_btn.clicked.connect(self._on_ai_browse)
        file_lay.addWidget(browse_btn)

        layout.addWidget(file_group)

        # Options group
        opts_group = QGroupBox("AI Transcription Options")
        opts_lay = QHBoxLayout(opts_group)
        opts_lay.setContentsMargins(10, 10, 10, 10)
        opts_lay.setSpacing(14)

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
            ("ja", "Japanese"),
            ("hi", "Hindi"),
            ("es", "Spanish"),
            ("fr", "French"),
            ("de", "German"),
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
            ("tiny",     "~39 MB  — fastest"),
            ("base",     "~74 MB  — recommended default"),
            ("small",    "~244 MB — higher accuracy"),
            ("medium",   "~769 MB — great accuracy"),
            ("large-v3", "~1.5 GB — best accuracy"),
        ]:
            self._model_combo.addItem(f"{name}  ({tip})", name)
        self._model_combo.setCurrentIndex(1)  # default: base
        model_col.addWidget(self._model_combo)
        opts_lay.addLayout(model_col, stretch=1)

        layout.addWidget(opts_group)
        return widget

    def _build_import_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # 1. Target Video
        target_group = QGroupBox("Target Video (Needs Subtitles)")
        target_lay = QHBoxLayout(target_group)
        target_lay.setContentsMargins(10, 10, 10, 10)

        self._target_video_edit = QLineEdit()
        self._target_video_edit.setPlaceholderText("Select the video that needs subtitles (e.g. 1080p release)…")
        self._target_video_edit.setReadOnly(True)
        target_lay.addWidget(self._target_video_edit, stretch=1)

        target_browse_btn = QPushButton("Browse")
        target_browse_btn.setObjectName("browse_btn")
        target_browse_btn.clicked.connect(self._on_target_browse)
        target_lay.addWidget(target_browse_btn)

        layout.addWidget(target_group)

        # 2. Subtitle Source
        source_group = QGroupBox("Subtitle Source")
        source_lay = QVBoxLayout(source_group)
        source_lay.setContentsMargins(10, 10, 10, 10)
        source_lay.setSpacing(8)

        # Toggle radio buttons
        radio_row = QHBoxLayout()
        radio_row.setSpacing(20)

        self._radio_sub_file = QRadioButton("Pick subtitle file directly (.srt, .ass, .vtt)")
        self._radio_sub_file.setChecked(True)
        self._radio_sub_file.toggled.connect(self._on_source_radio_changed)
        radio_row.addWidget(self._radio_sub_file)

        self._radio_sub_video = QRadioButton("Extract from another video (embedded track)")
        self._radio_sub_video.toggled.connect(self._on_source_radio_changed)
        radio_row.addWidget(self._radio_sub_video)

        radio_row.addStretch()
        source_lay.addLayout(radio_row)

        # File picker row
        picker_row = QHBoxLayout()
        self._source_file_edit = QLineEdit()
        self._source_file_edit.setPlaceholderText("Select subtitle file (.srt, .ass, .vtt)…")
        self._source_file_edit.setReadOnly(True)
        picker_row.addWidget(self._source_file_edit, stretch=1)

        self._source_browse_btn = QPushButton("Browse")
        self._source_browse_btn.setObjectName("browse_btn")
        self._source_browse_btn.clicked.connect(self._on_source_browse)
        picker_row.addWidget(self._source_browse_btn)

        source_lay.addLayout(picker_row)

        # Auto-sync checkbox
        self._sync_checkbox = QCheckBox("Auto-sync timing to target video audio using alass")
        self._sync_checkbox.setChecked(True)
        source_lay.addWidget(self._sync_checkbox)

        hint = QLabel("💡 Aligns dialogue timing accurately even across different video cuts or framerate variations.")
        hint.setObjectName("hint_label")
        source_lay.addWidget(hint)

        layout.addWidget(source_group)
        return widget

    # ------------------------------------------------------------------
    # Mode Switching
    # ------------------------------------------------------------------

    def _set_mode(self, mode_index: int) -> None:
        if self._worker and self._worker.isRunning():
            QMessageBox.warning(self, "Task in Progress", "Please cancel or wait for the current process to complete.")
            return

        self._current_mode_index = mode_index
        self._stacked_views.setCurrentIndex(mode_index)

        if mode_index == 0:
            self._mode_ai_btn.setObjectName("mode_btn_active")
            self._mode_import_btn.setObjectName("mode_btn_inactive")
            self._action_btn.setText("Generate Subtitles")
        else:
            self._mode_ai_btn.setObjectName("mode_btn_inactive")
            self._mode_import_btn.setObjectName("mode_btn_active")
            self._action_btn.setText("Import & Sync Subtitles")

        # Re-apply styles to update button states
        self.setStyleSheet(_STYLESHEET)
        self._status_label.setText("Ready")

    # ------------------------------------------------------------------
    # Browse Slots
    # ------------------------------------------------------------------

    def _on_ai_browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Video File",
            "",
            "Video Files (*.mp4 *.mkv *.mov *.avi *.webm *.flv *.ts);;All Files (*)",
        )
        if path:
            self._ai_file_edit.setText(path)

    def _on_target_browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Target Video File",
            "",
            "Video Files (*.mp4 *.mkv *.mov *.avi *.webm *.flv *.ts);;All Files (*)",
        )
        if path:
            self._target_video_edit.setText(path)

    def _on_source_radio_changed(self) -> None:
        self._source_file_edit.clear()
        if self._radio_sub_file.isChecked():
            self._source_file_edit.setPlaceholderText("Select subtitle file (.srt, .ass, .vtt)…")
        else:
            self._source_file_edit.setPlaceholderText("Select source video containing embedded subtitles…")

    def _on_source_browse(self) -> None:
        if self._radio_sub_file.isChecked():
            path, _ = QFileDialog.getOpenFileName(
                self,
                "Select Subtitle File",
                "",
                "Subtitle Files (*.srt *.ass *.vtt *.sub);;All Files (*)",
            )
        else:
            path, _ = QFileDialog.getOpenFileName(
                self,
                "Select Source Video With Subtitles",
                "",
                "Video Files (*.mp4 *.mkv *.mov *.avi *.webm);;All Files (*)",
            )
        if path:
            self._source_file_edit.setText(path)

    # ------------------------------------------------------------------
    # Execution Dispatch
    # ------------------------------------------------------------------

    def _on_action_clicked(self) -> None:
        if self._current_mode_index == 0:
            self._start_ai_generation()
        else:
            self._start_import_sync()

    def _start_ai_generation(self) -> None:
        video_path = self._ai_file_edit.text().strip()
        if not video_path:
            QMessageBox.warning(self, "No file selected", "Please select a video file first.")
            return
        if not Path(video_path).is_file():
            QMessageBox.warning(self, "File not found", f"Cannot find:\n{video_path}")
            return

        task: str = self._task_combo.currentData()
        model_size: str = self._model_combo.currentData()
        language: str | None = self._lang_combo.currentData()

        self._set_running_state(True)
        self._status_label.setText("Starting AI transcription…")

        self._worker = TranscriptionWorker(
            video_path=video_path,
            model_size=model_size,  # type: ignore[arg-type]
            task=task,  # type: ignore[arg-type]
            language=language,
            parent=self,
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.percent.connect(self._on_percent)
        self._worker.finished_ok.connect(lambda srt: self._on_success(srt, video_path))
        self._worker.finished_err.connect(self._on_error)
        self._worker.start()

    def _start_import_sync(self) -> None:
        target_video = self._target_video_edit.text().strip()
        if not target_video:
            QMessageBox.warning(self, "No target video selected", "Please select the target video file first.")
            return
        if not Path(target_video).is_file():
            QMessageBox.warning(self, "File not found", f"Cannot find target video:\n{target_video}")
            return

        source_path = self._source_file_edit.text().strip()
        if not source_path:
            label = "subtitle file" if self._radio_sub_file.isChecked() else "source video"
            QMessageBox.warning(self, "No source selected", f"Please select the {label}.")
            return
        if not Path(source_path).is_file():
            QMessageBox.warning(self, "File not found", f"Cannot find source:\n{source_path}")
            return

        source_mode = "file" if self._radio_sub_file.isChecked() else "video"
        auto_sync = self._sync_checkbox.isChecked()

        self._set_running_state(True)
        self._status_label.setText("Starting import and synchronization…")

        self._worker = ImportSyncWorker(
            target_video_path=target_video,
            source_mode=source_mode,  # type: ignore[arg-type]
            source_path=source_path,
            auto_sync=auto_sync,
            parent=self,
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.percent.connect(self._on_percent)
        self._worker.finished_ok.connect(lambda srt: self._on_success(srt, target_video))
        self._worker.finished_err.connect(self._on_error)
        self._worker.start()

    # ------------------------------------------------------------------
    # Progress & Feedback Slots
    # ------------------------------------------------------------------

    def _set_running_state(self, running: bool) -> None:
        self._action_btn.setEnabled(not running)
        self._mode_ai_btn.setEnabled(not running)
        self._mode_import_btn.setEnabled(not running)
        self._cancel_btn.setVisible(running)
        self._progress_bar.setValue(0)

    def _on_cancel(self) -> None:
        if self._worker and self._worker.isRunning():
            self._status_label.setText("Cancelling…")
            self._worker.request_cancel()

    def _on_progress(self, message: str) -> None:
        self._status_label.setText(message)

    def _on_percent(self, value: int) -> None:
        if value < 0:
            self._progress_bar.setRange(0, 0)  # indeterminate
        else:
            self._progress_bar.setRange(0, 100)
            self._progress_bar.setValue(value)

    def _on_success(self, srt_content: str, default_ref_path: str) -> None:
        self._reset_controls()

        input_path = Path(default_ref_path)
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
                    "Subtitles Saved",
                    f"Subtitles successfully saved to:\n{save_path}",
                )
            except OSError as exc:
                QMessageBox.critical(
                    self,
                    "Save Failed",
                    f"Could not write file:\n{exc}",
                )
        else:
            QMessageBox.information(
                self,
                "Not Saved",
                "Subtitles were prepared but not saved.",
            )

    def _on_error(self, message: str) -> None:
        self._reset_controls()
        QMessageBox.critical(self, "Error", message)
        self._status_label.setText("Failed — see error dialog")

    def _reset_controls(self) -> None:
        self._set_running_state(False)
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._worker = None

    # ------------------------------------------------------------------
    # Window close — gracefully shut down running worker
    # ------------------------------------------------------------------

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.request_cancel()
            self._worker.wait(5000)
            if self._worker.isRunning():
                self._worker.terminate()
                self._worker.wait(1000)
        event.accept()
