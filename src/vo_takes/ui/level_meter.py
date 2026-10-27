"""Broadcast-style input/playback level meter."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

from PySide6.QtCore import Qt, QSize, QRectF
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

MIN_DB = -36.0
MAX_DB = 0.0
MAJOR_TICKS_DB = (-36, -30, -24, -18, -12, -6, -3, 0)
PEAK_HOLD_SECONDS = 1.5
PEAK_FALL_DB_PER_SEC = 8.0
LIVE_FALL_DB_PER_SEC = 36.0

BAR_HEIGHT_STEREO = 15
STEREO_ROW_GAP = 3
BAR_STACK_HEIGHT = BAR_HEIGHT_STEREO * 2 + STEREO_ROW_GAP
BAR_HEIGHT_MONO = BAR_STACK_HEIGHT
BAR_CORNER_RADIUS = 5.0
BAR_CORNER_RADIUS_STEREO = 4.0
SCALE_HEIGHT = 30
SCALE_GAP = 5
PEAK_HEADROOM = 10
PEAK_LABEL_PAD = 4
BAR_TOP = 14 + PEAK_HEADROOM
LEFT_INSET = 22
PEAK_READOUT_WIDTH = 118
READOUT_GAP = 14
WIDGET_HEIGHT = BAR_TOP + BAR_HEIGHT_MONO + SCALE_GAP + SCALE_HEIGHT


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


@dataclass
class _ChannelState:
    live_db: float = MIN_DB
    peak_hold_db: float = MIN_DB
    peak_hold_until: float = 0.0
    last_tick: float = 0.0

    def reset(self) -> None:
        self.live_db = MIN_DB
        self.peak_hold_db = MIN_DB
        self.peak_hold_until = 0.0
        self.last_tick = 0.0

    def update(self, peak: float) -> None:
        now = time.monotonic()
        dt = 0.033 if self.last_tick <= 0.0 else max(0.001, min(0.1, now - self.last_tick))
        self.last_tick = now

        target_db = peak_to_db(peak)
        if target_db >= self.live_db:
            self.live_db = target_db
        else:
            self.live_db = max(target_db, self.live_db - LIVE_FALL_DB_PER_SEC * dt)

        if self.live_db > self.peak_hold_db:
            self.peak_hold_db = self.live_db
            self.peak_hold_until = now + PEAK_HOLD_SECONDS
        elif now >= self.peak_hold_until:
            self.peak_hold_db = max(
                self.live_db,
                self.peak_hold_db - PEAK_FALL_DB_PER_SEC * dt,
            )


class LevelMeter(QWidget):
    """Log-scaled meter with gradient bar, scale, and peak hold."""

    def __init__(self) -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(420)
        self.setFixedHeight(WIDGET_HEIGHT)
        self._channels = 1
        self._states = [_ChannelState(), _ChannelState()]

    def minimumSizeHint(self) -> QSize:
        return QSize(420, WIDGET_HEIGHT)

    def set_channel_count(self, channels: int) -> None:
        channels = 2 if channels >= 2 else 1
        if channels == self._channels:
            return
        self._channels = channels
        self.reset_level()
        self.update()

    def set_peaks(self, peaks: list[float]) -> None:
        if self._channels == 1:
            peak = peaks[0] if peaks else 0.0
            self._states[0].update(peak)
        else:
            left = peaks[0] if len(peaks) > 0 else 0.0
            right = peaks[1] if len(peaks) > 1 else 0.0
            self._states[0].update(left)
            self._states[1].update(right)
        self.update()

    def set_level(self, peak: float) -> None:
        self.set_peaks([peak])

    def reset_level(self) -> None:
        for state in self._states:
            state.reset()
        self.update()

    def _meter_width(self) -> float:
        return max(
            40.0,
            float(self.width() - LEFT_INSET - PEAK_READOUT_WIDTH - READOUT_GAP),
        )

    def _bar_rect(self, top: float, height: float) -> QRectF:
        return QRectF(float(LEFT_INSET), top, self._meter_width(), height)

    def _paint_bar(
        self,
        painter: QPainter,
        bar_rect: QRectF,
        state: _ChannelState,
        *,
        corner_radius: float,
    ) -> None:
        gradient = QLinearGradient(bar_rect.left(), 0.0, bar_rect.right(), 0.0)
        gradient.setColorAt(db_to_fraction(MIN_DB), QColor("#2ecc71"))
        gradient.setColorAt(db_to_fraction(-8.0), QColor("#2ecc71"))
        gradient.setColorAt(db_to_fraction(-4.0), QColor("#f1c40f"))
        gradient.setColorAt(db_to_fraction(MAX_DB), QColor("#e74c3c"))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(bar_rect, corner_radius, corner_radius)

        live_fraction = db_to_fraction(state.live_db)
        if live_fraction < 1.0:
            overlay_left = bar_rect.left() + bar_rect.width() * live_fraction
            overlay = QRectF(
                overlay_left,
                bar_rect.top(),
                bar_rect.right() - overlay_left,
                bar_rect.height(),
            )
            painter.fillRect(overlay, QColor(24, 24, 24, 215))

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#8a8a8a"), 1.5))
        painter.drawRoundedRect(bar_rect, corner_radius, corner_radius)

        peak_fraction = db_to_fraction(state.peak_hold_db)
        if peak_fraction > 0.0 and state.peak_hold_db > MIN_DB + 0.05:
            peak_x = bar_rect.left() + bar_rect.width() * peak_fraction
            painter.setPen(QPen(QColor("#ffffff"), 2.0))
            painter.drawLine(
                int(peak_x),
                int(bar_rect.top() + 2),
                int(peak_x),
                int(bar_rect.bottom() - 2),
            )

    def _paint_scale(self, painter: QPainter, bar_rect: QRectF) -> None:
        scale_top = bar_rect.bottom() + SCALE_GAP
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

    def _peak_title_baseline(self, painter: QPainter, title_font: QFont) -> int:
        painter.setFont(title_font)
        return PEAK_LABEL_PAD + painter.fontMetrics().ascent()

    def _paint_peak_title(self, painter: QPainter) -> None:
        readout_x = int(self.width() - PEAK_READOUT_WIDTH)
        title_font = QFont(self.font())
        title_font.setPointSize(max(8, title_font.pointSize() - 1))
        painter.setFont(title_font)
        painter.setPen(QColor("#bdbdbd"))
        painter.drawText(
            readout_x,
            self._peak_title_baseline(painter, title_font),
            "Peak",
        )

    def _paint_peak_readout(
        self,
        painter: QPainter,
        bar_rect: QRectF,
        state: _ChannelState,
        title: str,
    ) -> None:
        readout_x = int(self.width() - PEAK_READOUT_WIDTH)
        title_font = QFont(self.font())
        title_font.setPointSize(max(8, title_font.pointSize() - 1))
        value_font = QFont(self.font())
        value_font.setPointSize(max(10, value_font.pointSize() + 1))
        value_font.setBold(True)

        painter.setFont(value_font)
        value_metrics = painter.fontMetrics()
        if state.peak_hold_db <= MIN_DB + 0.05:
            value_text = "--- dB"
        else:
            value_text = f"{state.peak_hold_db:.1f} dB"

        if title:
            painter.setFont(title_font)
            painter.setPen(QColor("#bdbdbd"))
            painter.drawText(readout_x, self._peak_title_baseline(painter, title_font), title)
            painter.setFont(value_font)

        value_baseline = int(bar_rect.center().y() + value_metrics.ascent() / 2)

        painter.setPen(QColor("#ffffff"))
        painter.drawText(readout_x, value_baseline, value_text)

    def _paint_channel_label(
        self,
        painter: QPainter,
        bar_rect: QRectF,
        label: str,
    ) -> None:
        font = QFont(self.font())
        font.setBold(True)
        font.setPointSize(max(9, font.pointSize()))
        painter.setFont(font)
        painter.setPen(QColor("#cccccc"))
        metrics = painter.fontMetrics()
        x = int((LEFT_INSET - metrics.horizontalAdvance(label)) / 2)
        y = int(bar_rect.center().y() + metrics.ascent() / 2 - 1)
        painter.drawText(x, y, label)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if self._channels == 1:
            bar_rect = self._bar_rect(float(BAR_TOP), float(BAR_HEIGHT_MONO))
            self._paint_bar(
                painter,
                bar_rect,
                self._states[0],
                corner_radius=BAR_CORNER_RADIUS,
            )
            self._paint_scale(painter, bar_rect)
            self._paint_peak_readout(painter, bar_rect, self._states[0], "Peak")
        else:
            self._paint_peak_title(painter)
            top = float(BAR_TOP)
            left_rect = self._bar_rect(top, float(BAR_HEIGHT_STEREO))
            self._paint_channel_label(painter, left_rect, "L")
            self._paint_bar(
                painter,
                left_rect,
                self._states[0],
                corner_radius=BAR_CORNER_RADIUS_STEREO,
            )
            self._paint_peak_readout(painter, left_rect, self._states[0], "")

            top += BAR_HEIGHT_STEREO + STEREO_ROW_GAP
            right_rect = self._bar_rect(top, float(BAR_HEIGHT_STEREO))
            self._paint_channel_label(painter, right_rect, "R")
            self._paint_bar(
                painter,
                right_rect,
                self._states[1],
                corner_radius=BAR_CORNER_RADIUS_STEREO,
            )
            self._paint_peak_readout(painter, right_rect, self._states[1], "")
            self._paint_scale(painter, right_rect)

        painter.end()
