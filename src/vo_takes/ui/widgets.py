"""Reusable UI widgets."""

from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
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
MARK_BUTTON_BASE = (
    "QPushButton { background-color: #3a3a3a; color: #d0d0d0; font-weight: bold; "
    "border: 1px solid #555; border-radius: 4px; }"
)
MARK_APPROVE_STYLE = (
    MARK_BUTTON_BASE
    + "QPushButton:checked { background-color: #2e7d32; color: white; "
    "border: 1px solid #1b5e20; }"
)
MARK_REJECT_STYLE = (
    MARK_BUTTON_BASE
    + "QPushButton:checked { background-color: #c0392b; color: white; "
    "border: 1px solid #922b21; }"
)


def format_duration(seconds: float) -> str:
    total = int(round(seconds))
    minutes, secs = divmod(total, 60)
    return f"{minutes}:{secs:02d}"


def take_display_name(filename: str) -> str:
    if filename.lower().endswith(".wav"):
        return filename[:-4]
    return filename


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


class _MarkButton(QPushButton):
    def __init__(self, symbol: str, *, style: str) -> None:
        super().__init__(symbol)
        self.setCheckable(True)
        self.setFixedSize(28, 28)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setStyleSheet(style)


class TakeRowWidget(QWidget):
    play_requested = Signal(Path)
    stop_requested = Signal(Path)
    delete_requested = Signal(Path)
    rename_requested = Signal(Path, str)
    mark_changed = Signal(Path)

    def __init__(self, take: Take) -> None:
        super().__init__()
        self.path = take.path
        self._playing = False
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.set_selected(False, alternate=False)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(6)

        self.name_edit = QLineEdit(take_display_name(take.name))
        self.name_edit.setToolTip("Rename take")
        self.name_edit.editingFinished.connect(self._commit_rename)
        layout.addWidget(self.name_edit, stretch=1)

        duration_label = QLabel(format_duration(take.duration_seconds))
        duration_label.setMinimumWidth(44)
        layout.addWidget(duration_label)

        self.play_stop_btn = QPushButton("Play")
        self.play_stop_btn.setToolTip("Play take")
        self.play_stop_btn.setFixedHeight(28)
        self.play_stop_btn.setMinimumWidth(48)
        self.play_stop_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.play_stop_btn.clicked.connect(self._on_play_stop_clicked)
        layout.addWidget(self.play_stop_btn)

        self.approve_btn = _MarkButton("✓", style=MARK_APPROVE_STYLE)
        self.approve_btn.setToolTip("Mark take to keep")
        self.approve_btn.clicked.connect(self._on_approve_clicked)
        layout.addWidget(self.approve_btn)

        self.reject_btn = _MarkButton("✗", style=MARK_REJECT_STYLE)
        self.reject_btn.setToolTip("Mark take to reject")
        self.reject_btn.clicked.connect(self._on_reject_clicked)
        layout.addWidget(self.reject_btn)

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

    def update_path(self, path: Path, name: str) -> None:
        self.path = path
        self.name_edit.blockSignals(True)
        self.name_edit.setText(take_display_name(name))
        self.name_edit.blockSignals(False)

    def _commit_rename(self) -> None:
        new_name = self.name_edit.text().strip()
        if not new_name:
            self.name_edit.setText(take_display_name(self.path.name))
            return
        if new_name == take_display_name(self.path.name):
            return
        self.rename_requested.emit(self.path, new_name)

    def revert_name(self, filename: str) -> None:
        self.name_edit.blockSignals(True)
        self.name_edit.setText(take_display_name(filename))
        self.name_edit.blockSignals(False)

    def _on_approve_clicked(self) -> None:
        if self.approve_btn.isChecked():
            self.reject_btn.setChecked(False)
        self.mark_changed.emit(self.path)

    def _on_reject_clicked(self) -> None:
        if self.reject_btn.isChecked():
            self.approve_btn.setChecked(False)
        self.mark_changed.emit(self.path)

    def mark_state(self) -> str:
        if self.approve_btn.isChecked():
            return "approve"
        if self.reject_btn.isChecked():
            return "reject"
        return "none"

    def set_mark(self, state: str) -> None:
        self.approve_btn.setChecked(state == "approve")
        self.reject_btn.setChecked(state == "reject")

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
    rename_requested = Signal(Path, str)
    marks_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setAlternatingRowColors(False)
        self._marks: dict[str, str] = {}
        self.currentRowChanged.connect(self._update_row_selection_styles)

    def _capture_marks(self) -> None:
        for row in range(self.count()):
            item = self.item(row)
            if item is None:
                continue
            widget = self.itemWidget(item)
            if isinstance(widget, TakeRowWidget):
                self._marks[str(widget.path)] = widget.mark_state()

    def set_takes(self, takes: list[Take]) -> None:
        self._capture_marks()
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
            row.set_mark(self._marks.get(str(take.path), "none"))
            row.play_requested.connect(self._emit_play_requested)
            row.stop_requested.connect(self._emit_stop_requested)
            row.delete_requested.connect(self._emit_delete_requested)
            row.rename_requested.connect(self._emit_rename_requested)
            row.mark_changed.connect(self._on_mark_changed)
            self.addItem(item)
            self.setItemWidget(item, row)
            item.setSizeHint(row.sizeHint())
        self._update_row_selection_styles()
        self.marks_changed.emit()

    def rejected_paths(self) -> list[Path]:
        paths: list[Path] = []
        for row in range(self.count()):
            item = self.item(row)
            if item is None:
                continue
            widget = self.itemWidget(item)
            if isinstance(widget, TakeRowWidget) and widget.mark_state() == "reject":
                paths.append(widget.path)
        return paths

    def _on_mark_changed(self, path: Path) -> None:
        for row in range(self.count()):
            item = self.item(row)
            if item is None:
                continue
            widget = self.itemWidget(item)
            if isinstance(widget, TakeRowWidget) and widget.path == path:
                self._marks[str(path)] = widget.mark_state()
                self.marks_changed.emit()
                return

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

    def update_take_path(self, old_path: Path, new_path: Path, new_name: str) -> None:
        old_key = str(old_path)
        new_key = str(new_path)
        if old_key in self._marks:
            self._marks[new_key] = self._marks.pop(old_key)

        for row in range(self.count()):
            item = self.item(row)
            if item is None:
                continue
            if item.data(Qt.ItemDataRole.UserRole) != str(old_path):
                continue
            item.setData(Qt.ItemDataRole.UserRole, str(new_path))
            widget = self.itemWidget(item)
            if isinstance(widget, TakeRowWidget):
                widget.update_path(new_path, new_name)
            return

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

    def _emit_rename_requested(self, path: Path, new_name: str) -> None:
        self.rename_requested.emit(path, new_name)

    def selected_path(self) -> Path | None:
        item = self.currentItem()
        if item is None:
            return None
        value = item.data(Qt.ItemDataRole.UserRole)
        return Path(value) if value else None

    def select_newest(self) -> None:
        if self.count() > 0:
            self.setCurrentRow(0)
