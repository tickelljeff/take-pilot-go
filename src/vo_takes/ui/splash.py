"""Startup splash screen."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QPixmap
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QVBoxLayout, QWidget

STARTUP_LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "startup-logo.jpg"
SPLASH_DURATION_MS = 5000
SPLASH_MAX_SIZE = 720


class StartupSplash(QDialog):
    """Frameless splash dialog that is not affected by the app-wide dark theme."""

    def __init__(self, pixmap: QPixmap) -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.SplashScreen
            | Qt.WindowType.NoDropShadowWindowHint,
        )
        self.setModal(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setStyleSheet("QDialog { background-color: #000000; border: none; }")

        label = QLabel()
        label.setPixmap(pixmap)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("background-color: #000000; border: none;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(label)

        self.setFixedSize(pixmap.size())
        self._center_on_screen()

    def _center_on_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        self.move(
            available.x() + (available.width() - self.width()) // 2,
            available.y() + (available.height() - self.height()) // 2,
        )


def _load_logo_pixmap() -> QPixmap | None:
    if not STARTUP_LOGO_PATH.exists():
        return None

    pixmap = QPixmap(str(STARTUP_LOGO_PATH))
    if pixmap.isNull():
        return None

    if pixmap.width() > SPLASH_MAX_SIZE or pixmap.height() > SPLASH_MAX_SIZE:
        pixmap = pixmap.scaled(
            SPLASH_MAX_SIZE,
            SPLASH_MAX_SIZE,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    return pixmap


def show_startup_splash(app: QApplication) -> StartupSplash | None:
    pixmap = _load_logo_pixmap()
    if pixmap is None:
        return None

    splash = StartupSplash(pixmap)
    splash.show()
    splash.raise_()
    splash.activateWindow()
    app.processEvents()
    return splash


def finish_startup_splash(splash: StartupSplash, main_window: QWidget) -> None:
    splash.close()
    if hasattr(main_window, "show_maximized"):
        main_window.show_maximized()
    else:
        main_window.show()
        main_window.raise_()
        main_window.activateWindow()
