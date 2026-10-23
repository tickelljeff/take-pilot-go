"""Dark theme styling for the application."""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

DARK_STYLESHEET = """
QWidget {
    background-color: #1e1e1e;
    color: #e8e8e8;
    selection-background-color: #3d5afe;
    selection-color: #ffffff;
}

QComboBox {
    background-color: #2b2b2b;
    border: 1px solid #404040;
    border-radius: 4px;
    padding: 4px 8px;
    min-height: 24px;
}

QComboBox:hover {
    border-color: #5a5a5a;
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QComboBox QAbstractItemView {
    background-color: #2b2b2b;
    color: #e8e8e8;
    border: 1px solid #404040;
    selection-background-color: #3d5afe;
}

QProgressBar {
    background-color: #2b2b2b;
    border: 1px solid #404040;
    border-radius: 4px;
}

QProgressBar::chunk {
    background-color: #43a047;
    border-radius: 3px;
}

QListWidget {
    background-color: #252525;
    border: 1px solid #404040;
    border-radius: 4px;
    outline: none;
}

QListWidget::item {
    padding: 2px;
}

QListWidget::item:selected {
    background-color: #333c66;
}

QListWidget::item:alternate {
    background-color: #2a2a2a;
}

QPushButton {
    background-color: #333333;
    color: #e8e8e8;
    border: 1px solid #505050;
    border-radius: 4px;
    padding: 4px 8px;
}

QPushButton:hover {
    background-color: #404040;
}

QPushButton:pressed {
    background-color: #2a2a2a;
}

QPushButton:disabled {
    background-color: #2a2a2a;
    color: #777777;
    border-color: #3a3a3a;
}

QLineEdit, QSpinBox {
    background-color: #2b2b2b;
    border: 1px solid #404040;
    border-radius: 4px;
    padding: 4px 8px;
    min-height: 24px;
}

QGroupBox {
    border: 1px solid #404040;
    border-radius: 4px;
    margin-top: 12px;
    padding-top: 12px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
    color: #bdbdbd;
}

QLabel#hintLabel {
    color: #888888;
}

QLabel#sessionLabel {
    color: #aaaaaa;
}

QScrollArea {
    border: none;
    background-color: transparent;
}
"""


def apply_dark_theme(app: QApplication) -> None:
    app.setStyle("Fusion")

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#1e1e1e"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#e8e8e8"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#252525"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#2a2a2a"))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#2b2b2b"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#e8e8e8"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#e8e8e8"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#333333"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#e8e8e8"))
    palette.setColor(QPalette.ColorRole.BrightText, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.Link, QColor("#6ea8fe"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#3d5afe"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#777777"))
    app.setPalette(palette)
    app.setStyleSheet(DARK_STYLESHEET)
