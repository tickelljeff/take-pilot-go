"""QApplication bootstrap."""

from __future__ import annotations

import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from vo_takes.config import Settings
from vo_takes.core.constants import APP_NAME
from vo_takes.ui.app_icon import apply_app_icon
from vo_takes.ui.main_window import MainWindow
from vo_takes.ui.splash import SPLASH_DURATION_MS, finish_startup_splash, show_startup_splash
from vo_takes.ui.theme import apply_dark_theme


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    apply_app_icon(app)

    settings = Settings.load()
    splash = show_startup_splash(app) if settings.show_logo_on_startup else None

    apply_dark_theme(app)

    main_window: MainWindow | None = None

    def open_main_window() -> None:
        nonlocal main_window
        main_window = MainWindow(settings)
        main_window.show()
        main_window.raise_()
        main_window.activateWindow()

    if splash is not None:
        def reveal_main_window() -> None:
            if main_window is None:
                open_main_window()
            finish_startup_splash(splash, main_window)

        QTimer.singleShot(SPLASH_DURATION_MS, reveal_main_window)
    else:
        open_main_window()

    return app.exec()
