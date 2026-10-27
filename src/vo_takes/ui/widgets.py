"""Reusable UI widgets."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QWidget,
)

from vo_takes.session.manager import Take


def format_duration(seconds: float) -> str:
    total = int(round(seconds))
    minutes, secs = divmod(total, 60)
    return f"{minutes}:{secs:02d}"


class LevelMeter(QProgressBar):
    def __init__(self) -> None:
        super().__init__()
        self.setRange(0, 100)
        self.setTextVisible(False)
        self.setFixedHeight(20)

    def set_level(self, peak: float) -> None:
        self.setValue(int(min(100, peak * 100)))


class RecordButton(QPushButton):
    def __init__(self) -> None:
        super().__init__("●  RECORD")
        self.setMinimumHeight(56)
        self.setMinimumWidth(180)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._update_style(False)

    def set_recording(self, recording: bool) -> None:
        self.setText("■  STOP" if recording else "●  RECORD")
        self._update_style(recording)

    def _update_style(self, recording: bool) -> None:
        if recording:
            self.setStyleSheet(
                "QPushButton { background-color: #c0392b; color: white; font-size: 16px; "
                "font-weight: bold; border: 1px solid #922b21; border-radius: 6px; }"
            )
        else:
            self.setStyleSheet(
                "QPushButton { background-color: #2e7d32; color: white; font-size: 16px; "
                "font-weight: bold; border: 1px solid #1b5e20; border-radius: 6px; }"
            )


class TakeRowWidget(QWidget):
    play_requested = Signal(Path)
    stop_requested = Signal(Path)
    delete_requested = Signal(Path)

    def __init__(self, take: Take) -> None:
        super().__init__()
        self.path = take.path

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(6)

        label = QLabel(f"{take.name}   {format_duration(take.duration_seconds)}")
        layout.addWidget(label, stretch=1)

        play_btn = QPushButton("Play")
        play_btn.setToolTip("Play take")
        play_btn.setFixedHeight(28)
        play_btn.setMinimumWidth(48)
        play_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        play_btn.clicked.connect(self._emit_play)
        layout.addWidget(play_btn)

        stop_btn = QPushButton("Stop")
        stop_btn.setToolTip("Stop playback")
        stop_btn.setFixedHeight(28)
        stop_btn.setMinimumWidth(48)
        stop_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        stop_btn.clicked.connect(self._emit_stop)
        layout.addWidget(stop_btn)

        delete_btn = QPushButton("Delete")
        delete_btn.setToolTip("Delete take")
        delete_btn.setFixedHeight(28)
        delete_btn.setMinimumWidth(56)
        delete_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        delete_btn.clicked.connect(self._emit_delete)
        layout.addWidget(delete_btn)

    def _emit_play(self) -> None:
        self.play_requested.emit(self.path)

    def _emit_stop(self) -> None:
        self.stop_requested.emit(self.path)

    def _emit_delete(self) -> None:
        self.delete_requested.emit(self.path)


class TakeListWidget(QListWidget):
    play_requested = Signal(Path)
    stop_requested = Signal(Path)
    delete_requested = Signal(Path)

    def __init__(self) -> None:
        super().__init__()
        self.setAlternatingRowColors(True)

    def set_takes(self, takes: list[Take]) -> None:
        self.clear()
        for take in takes:
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, str(take.path))
            item.setFlags(
                Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsSelectable
                | Qt.ItemFlag.ItemNeverHasChildren
            )
            row = TakeRowWidget(take)
            row.play_requested.connect(self._emit_play_requested)
            row.stop_requested.connect(self._emit_stop_requested)
            row.delete_requested.connect(self._emit_delete_requested)
            self.addItem(item)
            self.setItemWidget(item, row)
            item.setSizeHint(row.sizeHint())

    def _emit_play_requested(self, path: Path) -> None:
        self.play_requested.emit(path)

    def _emit_stop_requested(self, path: Path) -> None:
        self.stop_requested.emit(path)

    def _emit_delete_requested(self, path: Path) -> None:
        self.delete_requested.emit(path)

    def selected_path(self) -> Path | None:
        item = self.currentItem()
        if item is None:
            return None
        value = item.data(Qt.ItemDataRole.UserRole)
        return Path(value) if value else None

    def select_newest(self) -> None:
        if self.count() > 0:
            self.setCurrentRow(0)
