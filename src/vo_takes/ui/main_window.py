"""Main application window."""

from __future__ import annotations

import subprocess
from enum import Enum, auto
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vo_takes.audio.devices import resolve_device_index, resolve_output_device_index
from vo_takes.core.constants import APP_NAME
from vo_takes.audio.levels import LevelMonitor
from vo_takes.audio.player import Player
from vo_takes.audio.recorder import Recorder
from vo_takes.config import Settings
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

        self.setWindowTitle(APP_NAME)
        icon = app_icon()
        if not icon.isNull():
            self.setWindowIcon(icon)
        self.setMinimumSize(520, 420)
        self._build_ui()
        self._wire_signals()
        self._wire_shortcuts()
        self._refresh_take_list()
        self._update_session_label()
        self._start_monitoring()
        self._open_save_folder_if_needed()

        self._meter_timer = QTimer(self)
        self._meter_timer.setInterval(33)
        self._meter_timer.timeout.connect(self._update_meter)
        self._meter_timer.start()

        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self._update_timer_label)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        header = QHBoxLayout()
        header.addWidget(QLabel("Level:"))
        self.level_meter = LevelMeter()
        header.addWidget(self.level_meter, stretch=1)
        self.settings_button = QPushButton("Settings")
        self.settings_button.setFixedWidth(90)
        header.addWidget(self.settings_button)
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

        self.take_list = TakeListWidget()
        layout.addWidget(self.take_list, stretch=1)

        hint = QLabel(
            "Space: record/stop  •  Enter: play  •  Delete: remove  •  Esc: stop playback"
        )
        hint.setObjectName("hintLabel")
        layout.addWidget(hint)

    def _wire_signals(self) -> None:
        self.settings_button.clicked.connect(self._open_settings)
        self.record_button.clicked.connect(self._toggle_recording)
        self.take_list.itemDoubleClicked.connect(lambda _item: self._play_selected())
        self.take_list.play_requested.connect(self._play_take_path)
        self.take_list.stop_requested.connect(self._stop_take_path)
        self.take_list.delete_requested.connect(self._delete_take_path)
        self.player.started.connect(self._on_playback_started)
        self.player.finished.connect(self._on_playback_finished)
        self.player.error.connect(self._show_error)

    def _wire_shortcuts(self) -> None:
        context = Qt.ShortcutContext.WindowShortcut

        space = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        space.setContext(context)
        space.activated.connect(self._toggle_recording)

        enter = QShortcut(QKeySequence(Qt.Key.Key_Return), self)
        enter.setContext(context)
        enter.activated.connect(self._play_selected)

        delete = QShortcut(QKeySequence(Qt.Key.Key_Delete), self)
        delete.setContext(context)
        delete.activated.connect(self._delete_selected)

        esc = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        esc.setContext(context)
        esc.activated.connect(self._stop_playback)

    def _delete_selected(self) -> None:
        path = self.take_list.selected_path()
        if path is not None:
            self._delete_take_path(path)

    def _stop_playback(self) -> None:
        if self.player.is_playing:
            self.player.stop()

    def _recording_device_index(self) -> int:
        return resolve_device_index(self.settings.device_index)

    def _playback_device_index(self) -> int | None:
        return resolve_output_device_index(
            self.settings.playback_device_index,
            recording_device_index=self._recording_device_index(),
        )

    def _open_save_folder_if_needed(self) -> None:
        if not self.settings.open_save_folder_on_launch:
            return
        folder = self.session.session_path
        if not folder.exists():
            return
        try:
            subprocess.Popen(["xdg-open", str(folder)])
        except OSError:
            pass

    def _update_session_label(self) -> None:
        self.session_label.setText(
            f"Save folder: {self.session.output_root}\n"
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
        self.settings.save()
        self._apply_settings()

    def _apply_settings(self) -> None:
        if self.state == AppState.PLAYING:
            self.player.stop()

        self._stop_monitoring()

        new_output_root = Path(self.settings.output_root).expanduser()
        output_root_changed = str(new_output_root) != str(self.session.output_root)

        if output_root_changed:
            self.settings.last_session_dir = None

        if not self.settings.remember_last_project:
            self.settings.last_session_dir = None
            self.session.reset_session()
        else:
            self.session = SessionManager(self.settings)

        if output_root_changed:
            self.settings.save()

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

        if select_path is not None:
            for row in range(self.take_list.count()):
                item = self.take_list.item(row)
                if item and item.data(Qt.ItemDataRole.UserRole) == str(select_path):
                    self.take_list.setCurrentRow(row)
                    return
        elif takes:
            self.take_list.select_newest()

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

        if self.player.is_playing:
            self.player.stop()

        self._stop_monitoring()
        self.state = AppState.PLAYING
        self.record_button.setEnabled(False)
        self.settings_button.setEnabled(False)
        try:
            self.player.play_async(path, device_index=self._playback_device_index())
        except Exception as exc:
            self.state = AppState.MONITORING
            self.record_button.setEnabled(True)
            self.settings_button.setEnabled(True)
            self._start_monitoring()
            self._show_error(f"Could not start playback: {exc}")

    def _stop_take_path(self, path: Path) -> None:
        if not self.player.is_playing:
            return
        self.player.stop()

    def _delete_take_path(self, path: Path) -> None:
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

        if self.player.is_playing and self.take_list.selected_path() == path:
            self.player.stop()

        try:
            self.session.delete_take(take)
        except Exception as exc:
            self._show_error(f"Could not delete take: {exc}")
            return

        self._update_session_label()
        self._refresh_take_list()

    def _on_playback_started(self) -> None:
        self.state = AppState.PLAYING
        self.record_button.setEnabled(False)
        self.settings_button.setEnabled(False)

    def _on_playback_finished(self) -> None:
        self.state = AppState.MONITORING
        self.record_button.setEnabled(True)
        self.settings_button.setEnabled(True)
        self._start_monitoring()

    def _update_meter(self) -> None:
        if self.state == AppState.MONITORING and self.level_monitor.is_active:
            self.level_meter.set_level(self.level_monitor.read_peak())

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
        if self.recorder.is_recording:
            try:
                self.recorder.stop()
            except RuntimeError:
                pass
        if self.player.is_playing:
            self.player.stop()
        self._stop_monitoring()
        self.settings.last_session_dir = str(self.session.session_path)
        self.settings.save()
        super().closeEvent(event)
