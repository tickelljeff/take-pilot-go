"""Application icon helpers."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QIcon

_THEME_ICON_NAMES = (
    "audio-input-microphone",
    "microphone-sensitivity-high",
    "input-microphone",
    "microphone",
)

_BUNDLED_ICON = Path(__file__).resolve().parent.parent / "assets" / "quicktakes-go.svg"


def bundled_icon_path() -> Path:
    return _BUNDLED_ICON


def app_icon() -> QIcon:
    for name in _THEME_ICON_NAMES:
        themed = QIcon.fromTheme(name)
        if not themed.isNull():
            return themed

    if _BUNDLED_ICON.exists():
        icon = QIcon(str(_BUNDLED_ICON))
        if not icon.isNull():
            return icon

    return QIcon()


def apply_app_icon(app) -> QIcon:
    icon = app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)
    if hasattr(app, "setDesktopFileName"):
        app.setDesktopFileName("quicktakes-go")
    return icon
