"""Reusable UI widgets."""

from __future__ import annotations

import math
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

ROW_BG = "#252525"
ROW_ALT_BG = "#2a2a2a"
ROW_SELECTED_BG = "#333c66"


def format_duration(seconds: float) -> str:
    total = int(round(seconds))
    minutes, secs = divmod(total, 60)
    return f"{minutes}:{secs:02d}"


class LevelMeter(QProgressBar):
    """Log-scaled meter with sensitive response for quiet inputs."""

    MIN_DB = -42.0

    def __init__(self) -> None:
        super().__init__()
        self.setRange(0, 100)
        self.setTextVisible(False)
        self.setFixedHeight(24)
        self._display = 0.0

    def _peak_to_percent(self, peak: float) -> float:
        db = 20.0 * math.log10(max(peak, 1e-9))
        ratio = (db - self.MIN_DB) / -self.MIN_DB
        return max(0.0, min(100.0, ratio * 100.0))

    def set_level(self, peak: float) -> None:
        target = self._peak_to_percent(peak)
        if target >= self._display:
            self._display = target
        else:
            self._display = max(target, self._display * 0.78)
        self.setValue(int(self._display))

    def reset_level(self) -> None:
        self._display = 0.0
        self.setValue(0)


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
        self._playing = False
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.set_selected(False, alternate=False)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(6)

        label = QLabel(f"{take.name}   {format_duration(take.duration_seconds)}")
        layout.addWidget(label, stretch=1)

        self.play_stop_btn = QPushButton("Play")
        self.play_stop_btn.setToolTip("Play take")
        self.play_stop_btn.setFixedHeight(28)
        self.play_stop_btn.setMinimumWidth(48)
        self.play_stop_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.play_stop_btn.clicked.connect(self._on_play_stop_clicked)
        layout.addWidget(self.play_stop_btn)

        delete_btn = QPushButton("Delete")
        delete_btn.setToolTip("Delete take")
        delete_btn.setFixedHeight(28)
        delete_btn.setMinimumWidth(56)
        delete_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        delete_btn.clicked.connect(self._emit_delete)
        layout.addWidget(delete_btn)

    def set_playing(self, playing: bool) -> None:
        self._playing = playing
        self.play_stop_btn.setText("Stop" if playing else "Play")
        self.play_stop_btn.setToolTip("Stop playback" if playing else "Play take")

    def _on_play_stop_clicked(self) -> None:
        if self._playing:
            self.stop_requested.emit(self.path)
        else:
            self.play_requested.emit(self.path)

    def _emit_delete(self) -> None:
        self.delete_requested.emit(self.path)

    def set_selected(self, selected: bool, *, alternate: bool) -> None:
        if selected:
            background = ROW_SELECTED_BG
        else:
            background = ROW_ALT_BG if alternate else ROW_BG
        self.setStyleSheet(f"TakeRowWidget {{ background-color: {background}; border: none; }}")


class TakeListWidget(QListWidget):
    play_requested = Signal(Path)
    stop_requested = Signal(Path)
    delete_requested = Signal(Path)

    def __init__(self) -> None:
        super().__init__()
        self.setAlternatingRowColors(False)
        self.currentRowChanged.connect(self._update_row_selection_styles)

    def set_takes(self, takes: list[Take]) -> None:
        self.clear()
        for index, take in enumerate(takes):
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, str(take.path))
            item.setFlags(
                Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsSelectable
                | Qt.ItemFlag.ItemNeverHasChildren
            )
            row = TakeRowWidget(take)
            row.set_selected(False, alternate=index % 2 == 1)
            row.play_requested.connect(self._emit_play_requested)
            row.stop_requested.connect(self._emit_stop_requested)
            row.delete_requested.connect(self._emit_delete_requested)
            self.addItem(item)
            self.setItemWidget(item, row)
            item.setSizeHint(row.sizeHint())
        self._update_row_selection_styles()

    def set_playing_path(self, path: Path | None) -> None:
        playing = str(path) if path is not None else None
        for row in range(self.count()):
            item = self.item(row)
            if item is None:
                continue
            widget = self.itemWidget(item)
            if not isinstance(widget, TakeRowWidget):
                continue
            widget.set_playing(str(widget.path) == playing)

    def _update_row_selection_styles(self, _current_row: int = -1) -> None:
        selected_row = self.currentRow()
        for row in range(self.count()):
            item = self.item(row)
            if item is None:
                continue
            widget = self.itemWidget(item)
            if isinstance(widget, TakeRowWidget):
                widget.set_selected(row == selected_row, alternate=row % 2 == 1)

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
