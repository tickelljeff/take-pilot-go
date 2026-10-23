"""Broadcast-style input/playback level meter."""

from __future__ import annotations

import math
import time

from PySide6.QtCore import Qt, QSize, QRectF
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

MIN_DB = -36.0
MAX_DB = 0.0
MAJOR_TICKS_DB = (-36, -30, -24, -18, -12, -6, -3, 0)
PEAK_HOLD_SECONDS = 1.5
PEAK_FALL_DB_PER_SEC = 8.0
LIVE_FALL_DB_PER_SEC = 36.0

BAR_HEIGHT = 30
BAR_CORNER_RADIUS = 5.0
SCALE_HEIGHT = 30
TOP_MARGIN = 14
LEFT_INSET = 22
PEAK_READOUT_WIDTH = 118
READOUT_GAP = 14
WIDGET_HEIGHT = TOP_MARGIN + BAR_HEIGHT + SCALE_HEIGHT + 8


def _minor_ticks_db() -> tuple[float, ...]:
    minors: list[float] = []
    majors = list(MAJOR_TICKS_DB)
    for left, right in zip(majors, majors[1:]):
        value = left + 2.0
        while value < right:
            minors.append(value)
            value += 2.0
    return tuple(minors)


MINOR_TICKS_DB = _minor_ticks_db()


def peak_to_db(peak: float) -> float:
    if peak <= 1e-9:
        return MIN_DB
    return max(MIN_DB, min(MAX_DB, 20.0 * math.log10(peak)))


def db_to_fraction(db: float) -> float:
    return max(0.0, min(1.0, (db - MIN_DB) / (MAX_DB - MIN_DB)))


class LevelMeter(QWidget):
    """Log-scaled meter with gradient bar, scale, and peak hold."""

    def __init__(self) -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(420)
        self.setFixedHeight(WIDGET_HEIGHT)

        self._live_db = MIN_DB
        self._peak_hold_db = MIN_DB
        self._peak_hold_until = 0.0
        self._last_tick = 0.0

    def minimumSizeHint(self) -> QSize:
        return QSize(420, WIDGET_HEIGHT)

    def set_level(self, peak: float) -> None:
        now = time.monotonic()
        dt = 0.033 if self._last_tick <= 0.0 else max(0.001, min(0.1, now - self._last_tick))
        self._last_tick = now

        target_db = peak_to_db(peak)

        if target_db >= self._live_db:
            self._live_db = target_db
        else:
            self._live_db = max(target_db, self._live_db - LIVE_FALL_DB_PER_SEC * dt)

        if self._live_db > self._peak_hold_db:
            self._peak_hold_db = self._live_db
            self._peak_hold_until = now + PEAK_HOLD_SECONDS
        elif now >= self._peak_hold_until:
            self._peak_hold_db = max(
                self._live_db,
                self._peak_hold_db - PEAK_FALL_DB_PER_SEC * dt,
            )

        self.update()

    def reset_level(self) -> None:
        self._live_db = MIN_DB
        self._peak_hold_db = MIN_DB
        self._peak_hold_until = 0.0
        self._last_tick = 0.0
        self.update()

    def _bar_rect(self) -> QRectF:
        width = float(self.width() - LEFT_INSET - PEAK_READOUT_WIDTH - READOUT_GAP)
        return QRectF(
            float(LEFT_INSET),
            float(TOP_MARGIN),
            max(40.0, width),
            float(BAR_HEIGHT),
        )

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        bar_rect = self._bar_rect()

        gradient = QLinearGradient(bar_rect.left(), 0.0, bar_rect.right(), 0.0)
        gradient.setColorAt(db_to_fraction(MIN_DB), QColor("#2ecc71"))
        gradient.setColorAt(db_to_fraction(-8.0), QColor("#2ecc71"))
        gradient.setColorAt(db_to_fraction(-4.0), QColor("#f1c40f"))
        gradient.setColorAt(db_to_fraction(MAX_DB), QColor("#e74c3c"))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(bar_rect, BAR_CORNER_RADIUS, BAR_CORNER_RADIUS)

        live_fraction = db_to_fraction(self._live_db)
        if live_fraction < 1.0:
            overlay_left = bar_rect.left() + bar_rect.width() * live_fraction
            overlay = QRectF(overlay_left, bar_rect.top(), bar_rect.right() - overlay_left, bar_rect.height())
            painter.fillRect(overlay, QColor(24, 24, 24, 215))

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#8a8a8a"), 1.5))
        painter.drawRoundedRect(bar_rect, BAR_CORNER_RADIUS, BAR_CORNER_RADIUS)

        peak_fraction = db_to_fraction(self._peak_hold_db)
        if peak_fraction > 0.0 and self._peak_hold_db > MIN_DB + 0.05:
            peak_x = bar_rect.left() + bar_rect.width() * peak_fraction
            painter.setPen(QPen(QColor("#ffffff"), 2.0))
            painter.drawLine(int(peak_x), int(bar_rect.top() + 2), int(peak_x), int(bar_rect.bottom() - 2))

        scale_top = bar_rect.bottom() + 5.0
        major_tick_bottom = scale_top + 13.0
        minor_tick_bottom = scale_top + 10.0
        label_baseline = scale_top + SCALE_HEIGHT - 4.0

        label_font = QFont(self.font())
        label_font.setPointSize(max(8, label_font.pointSize() - 1))
        painter.setFont(label_font)

        painter.setPen(QPen(QColor("#aaaaaa"), 1.0))
        for db in MINOR_TICKS_DB:
            x = bar_rect.left() + bar_rect.width() * db_to_fraction(db)
            painter.drawLine(int(x), int(scale_top + 5), int(x), int(minor_tick_bottom))

        painter.setPen(QPen(QColor("#dddddd"), 1.0))
        for db in MAJOR_TICKS_DB:
            x = bar_rect.left() + bar_rect.width() * db_to_fraction(db)
            painter.drawLine(int(x), int(scale_top), int(x), int(major_tick_bottom))

        painter.setPen(QColor("#ffffff"))
        metrics = painter.fontMetrics()
        for index, db in enumerate(MAJOR_TICKS_DB):
            x = bar_rect.left() + bar_rect.width() * db_to_fraction(db)
            label = f"{int(db)}" if db != 0 else "0"
            text_width = metrics.horizontalAdvance(label)
            if index == 0:
                text_x = int(bar_rect.left())
            elif index == len(MAJOR_TICKS_DB) - 1:
                text_x = int(x - text_width)
            else:
                text_x = int(x - text_width / 2)
            painter.drawText(text_x, int(label_baseline), label)

        db_label = "dB"
        db_x = bar_rect.left() + bar_rect.width() + 4
        painter.drawText(int(db_x), int(label_baseline), db_label)

        readout_x = int(self.width() - PEAK_READOUT_WIDTH)
        title_font = QFont(self.font())
        title_font.setPointSize(max(8, title_font.pointSize() - 1))
        value_font = QFont(self.font())
        value_font.setPointSize(max(10, value_font.pointSize() + 1))
        value_font.setBold(True)

        painter.setFont(title_font)
        title_metrics = painter.fontMetrics()
        title_baseline = title_metrics.ascent() + 2
        painter.setPen(QColor("#bdbdbd"))
        painter.drawText(readout_x, title_baseline, "Peak")

        painter.setFont(value_font)
        value_metrics = painter.fontMetrics()
        painter.setPen(QColor("#ffffff"))
        if self._peak_hold_db <= MIN_DB + 0.05:
            value_text = "--- dB"
        else:
            value_text = f"{self._peak_hold_db:.1f} dB"
        value_baseline = int(bar_rect.center().y() + value_metrics.ascent() / 2)
        painter.drawText(readout_x, value_baseline, value_text)

        painter.end()
