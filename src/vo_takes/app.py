"""QApplication bootstrap."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from vo_takes.config import Settings
from vo_takes.ui.main_window import MainWindow
from vo_takes.ui.theme import apply_dark_theme


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("VO Quick Takes")
    apply_dark_theme(app)

    settings = Settings.load()
    window = MainWindow(settings)
    window.show()

    return app.exec()
