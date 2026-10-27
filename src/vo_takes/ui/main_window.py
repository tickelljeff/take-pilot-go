"""Main application window."""

from __future__ import annotations

import subprocess
from enum import Enum, auto
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QEvent, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QFileDialog,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from vo_takes.audio.devices import resolve_device_index, resolve_output_device_index
from vo_takes.core.constants import APP_NAME
from vo_takes.audio.levels import LevelMonitor
from vo_takes.audio.player import Player
from vo_takes.audio.recorder import Recorder
from vo_takes.config import Settings, normalize_channels
from vo_takes.session.info import reset_session_identity
from vo_takes.session.layout import parse_session_dir
from vo_takes.session.manager import SessionManager, Take
from vo_takes.ui.app_icon import app_icon
from vo_takes.ui.settings_dialog import SettingsDialog
from vo_takes.ui.widgets import LevelMeter, RecordButton, TakeListWidget, format_duration


class AppState(Enum):
    MONITORING = auto()
    RECORDING = auto()
    PLAYING = auto()


class MainWindow(QWidget):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.state = AppState.MONITORING

        self.recorder = Recorder()
        self.player = Player()
        self.level_monitor = LevelMonitor()
        self.session = SessionManager(self.settings)

        self._elapsed = QElapsedTimer()
        self._takes_by_path: dict[str, Take] = {}
        self._playing_path: Path | None = None

        self.setWindowTitle(APP_NAME)
        icon = app_icon()
        if not icon.isNull():
            self.setWindowIcon(icon)
        self.setMinimumSize(720, 420)
        self._build_ui()
        self._wire_signals()
        self._wire_shortcuts()
        QApplication.instance().installEventFilter(self)
        self._refresh_take_list()
        self._update_session_label()
        self._start_monitoring()

        self._meter_timer = QTimer(self)
        self._meter_timer.setInterval(33)
        self._meter_timer.timeout.connect(self._update_meter)
        self._meter_timer.start()

        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self._update_timer_label)

        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._persist_settings)

    def show_maximized(self) -> None:
        self.showMaximized()
        self.raise_()
        self.activateWindow()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        header = QHBoxLayout()
        self.level_meter = LevelMeter()
        self.level_meter.set_channel_count(normalize_channels(self.settings.recording_channels))
        header.addWidget(self.level_meter, stretch=1)

        button_column = QVBoxLayout()
        button_column.setSpacing(6)
        self.delete_selected_button = QPushButton("Delete Selected")
        self.delete_selected_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.delete_selected_button.clicked.connect(self._delete_selected_takes)
        self.delete_selected_button.setFixedSize(170, 30)
        self.settings_button = QPushButton("Settings")
        self.open_save_folder_button = QPushButton("Open Root Folder")
        self.load_previous_takes_button = QPushButton("Load Previous Session")
        for button in (
            self.settings_button,
            self.open_save_folder_button,
            self.load_previous_takes_button,
        ):
            button.setFixedSize(170, 30)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button_column.addWidget(self.settings_button)
        button_column.addWidget(self.open_save_folder_button)
        button_column.addWidget(self.load_previous_takes_button)
        header.addLayout(button_column)
        layout.addLayout(header)

        center = QVBoxLayout()
        center.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.record_button = RecordButton()
        center.addWidget(self.record_button, alignment=Qt.AlignmentFlag.AlignCenter)
        self.timer_label = QLabel("00:00")
        self.timer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.timer_label.setStyleSheet("font-size: 24px; color: #f0f0f0;")
        center.addWidget(self.timer_label)
        layout.addLayout(center)

        self.session_label = QLabel()
        self.session_label.setObjectName("sessionLabel")
        self.session_label.setWordWrap(True)
        layout.addWidget(self.session_label)

        delete_selected_row = QHBoxLayout()
        delete_selected_row.addStretch()
        delete_selected_row.addWidget(self.delete_selected_button)
        layout.addLayout(delete_selected_row)

        self.take_list = TakeListWidget()
        self.take_list.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        layout.addWidget(self.take_list, stretch=1)

        hint = QLabel(
            "Space: record/stop  •  Enter: play/stop  •  Delete: remove  •  Esc: stop playback"
        )
        hint.setObjectName("hintLabel")
        layout.addWidget(hint)

    def _wire_signals(self) -> None:
        self.settings_button.clicked.connect(self._open_settings)
        self.open_save_folder_button.clicked.connect(self._open_save_folder)
        self.load_previous_takes_button.clicked.connect(self._load_previous_takes)
        self.record_button.clicked.connect(self._toggle_recording)
        self.take_list.itemDoubleClicked.connect(lambda _item: self._play_selected())
        self.take_list.play_requested.connect(self._play_take_path)
        self.take_list.stop_requested.connect(self._stop_take_path)
        self.take_list.delete_requested.connect(self._delete_take_path)
        self.take_list.rename_requested.connect(self._rename_take_path)
        self.take_list.marks_changed.connect(self._update_delete_selected_button)
        self.player.started.connect(self._on_playback_started)
        self.player.finished.connect(self._on_playback_finished)
        self.player.error.connect(self._show_error)

    def _wire_shortcuts(self) -> None:
        space = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        space.setContext(Qt.ShortcutContext.WindowShortcut)
        space.activated.connect(self._toggle_recording)

    def eventFilter(self, obj, event) -> bool:
        if event.type() != QEvent.Type.KeyPress:
            return False

        if QApplication.activeModalWidget() is not None:
            return False

        if not isinstance(obj, QWidget) or not self.isVisible():
            return False

        if obj is not self and not self.isAncestorOf(obj):
            return False

        if self._text_input_has_focus():
            return False

        if event.modifiers() != Qt.KeyboardModifier.NoModifier:
            return False

        key = event.key()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            return self._handle_enter_key()
        if key == Qt.Key.Key_Delete:
            return self._handle_delete_key()
        if key == Qt.Key.Key_Escape:
            return self._handle_escape_key()

        return False

    def _text_input_has_focus(self) -> bool:
        focus = QApplication.focusWidget()
        if focus is None:
            return False
        if isinstance(focus, (QLineEdit, QPlainTextEdit, QSpinBox)):
            return True
        return isinstance(focus, QComboBox) and focus.isEditable()

    def _handle_enter_key(self) -> bool:
        if self.state == AppState.RECORDING:
            return True
        path = self.take_list.selected_path()
        if path is None:
            return True
        if self._playing_path == path and self.player.is_playing:
            self.player.stop()
        else:
            self._play_take_path(path)
        return True

    def _handle_delete_key(self) -> bool:
        if self.state == AppState.RECORDING:
            return True
        path = self.take_list.selected_path()
        if path is None:
            return True
        self._delete_take_path(path)
        return True

    def _handle_escape_key(self) -> bool:
        if self.state == AppState.RECORDING:
            return False
        if self.player.is_playing:
            self.player.stop()
        return True

    def _recording_device_index(self) -> int:
        return resolve_device_index(self.settings.device_index)

    def _playback_device_index(self) -> int | None:
        return resolve_output_device_index(
            self.settings.playback_device_index,
            recording_device_index=self._recording_device_index(),
        )

    def _reset_meter(self) -> None:
        self.level_meter.reset_level()

    def _open_save_folder_on_exit_if_needed(self) -> None:
        if not self.settings.open_save_folder_on_exit:
            return
        self._open_client_folder()

    def _open_save_folder(self) -> None:
        folder = self.session.output_root
        folder.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.Popen(["xdg-open", str(folder)])
        except OSError as exc:
            self._show_error(f"Could not open recordings root folder: {exc}")

    def _open_client_folder(self) -> None:
        folder = self.session.client_path
        folder.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.Popen(["xdg-open", str(folder)])
        except OSError as exc:
            self._show_error(f"Could not open current client folder: {exc}")

    def _load_previous_takes(self) -> None:
        if self.state == AppState.RECORDING:
            self._show_error("Stop recording before loading takes.")
            return
        if self.state == AppState.PLAYING:
            self._show_error("Stop playback before loading takes.")
            return

        start_dir = str(self.session.output_root)
        if self.session.session_path.is_dir():
            start_dir = str(self.session.session_path)

        folder = QFileDialog.getExistingDirectory(
            self,
            "Load Previous Session",
            start_dir,
        )
        if not folder:
            return

        try:
            self.session.load_session(Path(folder))
        except ValueError as exc:
            self._show_error(str(exc))
            return
        except Exception as exc:
            self._show_error(f"Could not load takes: {exc}")
            return

        self._refresh_take_list()
        self._update_session_label()

    def _update_session_label(self) -> None:
        info = self.session.session_info
        self.session_label.setText(
            f"Client: {info.client}\n"
            f"Project: {info.project}\n"
            f"Session: {info.session_date}\n"
            f"Next file: {self.session.next_save_path().name}"
        )

    def _open_settings(self) -> None:
        if self.state == AppState.RECORDING:
            self._show_error("Stop recording before opening settings.")
            return

        dialog = SettingsDialog(self.settings, self)
        if dialog.exec() != SettingsDialog.DialogCode.Accepted:
            return

        self.settings = dialog.result_settings()
        self._apply_settings()

    def _persist_settings(self) -> None:
        self.session.settings = self.settings
        self.settings.last_session_dir = str(self.session.session_path)
        self.settings.save()

    def _apply_settings(self) -> None:
        if self.state == AppState.PLAYING:
            self.player.stop()

        self._stop_monitoring()

        new_output_root = Path(self.settings.output_root).expanduser()
        output_root_changed = str(new_output_root) != str(self.session.recordings_root)

        parsed = parse_session_dir(self.session.session_path, self.session.recordings_root)
        identity_changed = False
        if parsed is not None:
            identity_changed = (
                parsed.client != self.settings.client_name
                or parsed.project != self.settings.project_name
            )
        else:
            identity_changed = (
                self.settings.client_name != self.session.session_info.client
                or self.settings.project_name != self.session.session_info.project
            )

        if output_root_changed or identity_changed:
            reset_session_identity(self.settings)

        if not self.settings.remember_last_project:
            self.settings.last_session_dir = None

        self.session = SessionManager(self.settings)
        self._persist_settings()

        self.level_meter.set_channel_count(normalize_channels(self.settings.recording_channels))
        self._refresh_take_list()
        self._update_session_label()
        self._start_monitoring()

    def _start_monitoring(self) -> None:
        try:
            self.level_monitor.start(
                self._recording_device_index(),
                self.settings.sample_rate,
                channels=self.settings.recording_channels,
                gain_db=self.settings.input_gain_db,
            )
            self.state = AppState.MONITORING
            self.record_button.setEnabled(True)
        except Exception as exc:
            self.record_button.setEnabled(False)
            self._show_error(str(exc))

    def _stop_monitoring(self) -> None:
        self.level_monitor.stop()

    def _toggle_recording(self) -> None:
        if self.state == AppState.PLAYING:
            return
        if self.state == AppState.RECORDING:
            self._stop_recording()
        else:
            self._start_recording()

    def _start_recording(self) -> None:
        self._stop_monitoring()
        try:
            self.recorder.start(
                self._recording_device_index(),
                self.settings.sample_rate,
                channels=self.settings.recording_channels,
                gain_db=self.settings.input_gain_db,
            )
        except Exception as exc:
            self._show_error(f"Could not start recording: {exc}")
            self._start_monitoring()
            return

        self.state = AppState.RECORDING
        self.record_button.set_recording(True)
        self.settings_button.setEnabled(False)
        self._elapsed.start()
        self._timer.start()
        self._update_timer_label()

    def _stop_recording(self) -> None:
        if not self.recorder.is_recording:
            return

        self._timer.stop()
        try:
            audio = self.recorder.stop()
        except Exception as exc:
            self._show_error(f"Could not stop recording: {exc}")
            self.state = AppState.MONITORING
            self.record_button.set_recording(False)
            self.settings_button.setEnabled(True)
            self._start_monitoring()
            return

        self.state = AppState.MONITORING
        self.record_button.set_recording(False)
        self.settings_button.setEnabled(True)
        self._start_monitoring()

        if audio.size == 0:
            self._show_error("Recording was empty and was not saved.")
            return

        save_path = self.session.next_save_path()
        overwrite = False
        if save_path.exists():
            if self.settings.confirm_before_overwrite:
                answer = QMessageBox.question(
                    self,
                    "Overwrite file",
                    f"{save_path.name} already exists. Overwrite it?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
            overwrite = True

        try:
            take = self.session.save_take(
                audio,
                sample_rate=self.settings.sample_rate,
                bit_depth=self.settings.bit_depth,
                overwrite=overwrite,
            )
        except Exception as exc:
            self._show_error(f"Could not save take: {exc}")
            return

        self._update_session_label()
        self._refresh_take_list(select_path=take.path)

    def _refresh_take_list(self, select_path: Path | None = None) -> None:
        takes = self.session.list_takes()
        self._takes_by_path = {str(take.path): take for take in takes}
        self.take_list.set_takes(takes)
        if self._playing_path is not None and self.player.is_playing:
            self.take_list.set_playing_path(self._playing_path)

        if select_path is not None:
            for row in range(self.take_list.count()):
                item = self.take_list.item(row)
                if item and item.data(Qt.ItemDataRole.UserRole) == str(select_path):
                    self.take_list.setCurrentRow(row)
                    return
        elif takes:
            self.take_list.select_newest()
        self._update_delete_selected_button()

    def _update_delete_selected_button(self) -> None:
        count = len(self.take_list.rejected_paths())
        self.delete_selected_button.setEnabled(count > 0)
        if count == 1:
            self.delete_selected_button.setText("Delete Selected (1 take)")
        elif count > 1:
            self.delete_selected_button.setText(f"Delete Selected ({count} takes)")
        else:
            self.delete_selected_button.setText("Delete Selected")

    def _delete_selected_takes(self) -> None:
        if self.state == AppState.RECORDING:
            return

        paths = self.take_list.rejected_paths()
        if not paths:
            return

        count = len(paths)
        take_word = "Take" if count == 1 else "Takes"
        answer = QMessageBox.question(
            self,
            "Delete takes",
            f"Delete {count} Selected {take_word}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        playing_path = self._playing_path
        if playing_path is not None and playing_path in paths and self.player.is_playing:
            self.player.stop()

        errors: list[str] = []
        for path in paths:
            take = self._takes_by_path.get(str(path))
            if take is None:
                continue
            try:
                self.session.delete_take(take)
            except Exception as exc:
                errors.append(f"{take.name}: {exc}")

        if playing_path in paths:
            self._playing_path = None
            self.take_list.set_playing_path(None)

        if errors:
            self._show_error("Could not delete some takes:\n" + "\n".join(errors))

        self._update_session_label()
        self._refresh_take_list()

    def _play_selected(self) -> None:
        path = self.take_list.selected_path()
        if path is not None:
            self._play_take_path(path)

    def _play_take_path(self, path: Path) -> None:
        if self.state == AppState.RECORDING:
            return
        if not path.exists():
            self._show_error("Take file no longer exists.")
            self._refresh_take_list()
            return

        if self._playing_path == path and self.player.is_playing:
            self.player.stop()
            return

        self._playing_path = path
        self.take_list.set_playing_path(path)
        self._reset_meter()
        self._stop_monitoring()
        self.state = AppState.PLAYING
        self.record_button.setEnabled(False)
        self.settings_button.setEnabled(False)
        try:
            self.player.play_async(path, device_index=self._playback_device_index())
        except Exception as exc:
            self._playing_path = None
            self.take_list.set_playing_path(None)
            self.state = AppState.MONITORING
            self.record_button.setEnabled(True)
            self.settings_button.setEnabled(True)
            self._start_monitoring()
            self._show_error(f"Could not start playback: {exc}")

    def _stop_take_path(self, path: Path) -> None:
        if not self.player.is_playing:
            return
        if self._playing_path != path:
            return
        self.player.stop()

    def _delete_take_path(self, path: Path) -> None:
        if self.state == AppState.RECORDING:
            return
        take = self._takes_by_path.get(str(path))
        if take is None:
            return

        answer = QMessageBox.question(
            self,
            "Delete take",
            f"Delete {take.name}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        if self.player.is_playing and self._playing_path == path:
            self.player.stop()

        try:
            self.session.delete_take(take)
        except Exception as exc:
            self._show_error(f"Could not delete take: {exc}")
            return

        if self._playing_path == path:
            self._playing_path = None
            self.take_list.set_playing_path(None)

        self._update_session_label()
        self._refresh_take_list()

    def _rename_take_path(self, path: Path, new_name: str) -> None:
        if self.state == AppState.RECORDING:
            return
        take = self._takes_by_path.get(str(path))
        if take is None:
            return

        try:
            renamed = self.session.rename_take(take, new_name)
        except FileExistsError as exc:
            self._show_error(str(exc))
            self.take_list.update_take_path(path, path, take.name)
            return
        except Exception as exc:
            self._show_error(f"Could not rename take: {exc}")
            self.take_list.update_take_path(path, path, take.name)
            return

        self._takes_by_path.pop(str(path), None)
        self._takes_by_path[str(renamed.path)] = renamed

        if self._playing_path == path:
            self._playing_path = renamed.path
            self.take_list.set_playing_path(renamed.path)

        self.take_list.update_take_path(path, renamed.path, renamed.name)
        self._update_session_label()

    def _on_playback_started(self) -> None:
        self.level_meter.reset_level()
        self.state = AppState.PLAYING
        self.record_button.setEnabled(False)
        self.settings_button.setEnabled(False)
        if self._playing_path is not None:
            self.take_list.set_playing_path(self._playing_path)

    def _on_playback_finished(self) -> None:
        self._playing_path = None
        self.take_list.set_playing_path(None)
        self.state = AppState.MONITORING
        self.record_button.setEnabled(True)
        self.settings_button.setEnabled(True)
        self._start_monitoring()

    def _update_meter(self) -> None:
        channels = normalize_channels(self.settings.recording_channels)
        if self.state == AppState.PLAYING and self.player.is_playing:
            peaks = self.player.read_peaks(channels)
        elif self.state == AppState.MONITORING and self.level_monitor.is_active:
            peaks = self.level_monitor.read_peaks(channels)
        elif self.state == AppState.RECORDING and self.recorder.is_recording:
            peaks = self.recorder.read_peaks(channels)
        else:
            peaks = [0.0] * channels
        self.level_meter.set_peaks(peaks)

    def _update_timer_label(self) -> None:
        if self.state == AppState.RECORDING and self._elapsed.isValid():
            elapsed_ms = self._elapsed.elapsed()
            seconds = elapsed_ms // 1000
            self.timer_label.setText(format_duration(seconds))
            if (
                self.settings.max_recording_seconds > 0
                and seconds >= self.settings.max_recording_seconds
            ):
                self._stop_recording()
        else:
            self.timer_label.setText("00:00")

    def _show_error(self, message: str) -> None:
        QMessageBox.critical(self, APP_NAME, message)

    def closeEvent(self, event) -> None:
        QApplication.instance().removeEventFilter(self)
        if self.recorder.is_recording:
            try:
                self.recorder.stop()
            except RuntimeError:
                pass
        if self.player.is_playing:
            self.player.stop()
        self._stop_monitoring()
        self._persist_settings()
        self._open_save_folder_on_exit_if_needed()
        super().closeEvent(event)
