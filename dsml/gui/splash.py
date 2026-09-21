"""Branded startup splash.

The one rule that matters: the splash must never outlive a failed startup.
If the main window's constructor raises while the splash is up, closing it
has to happen before the error surfaces, or the operator is left staring at
a branded rectangle with no window, no error and no way forward.
`startup_splash()` is a context manager for exactly that reason.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING

from dsml import __version__

if TYPE_CHECKING:                       # pragma: no cover - typing only
    from PySide6.QtWidgets import QSplashScreen

WIDTH = 460
HEIGHT = 196          # tight to the content; the bottom strip is the status line
LOGO_HEIGHT = 54
PRODUCT = "Contoso Mailing Lists"


def build_splash() -> QSplashScreen:
    """A splash pixmap painted with the logo, product name and version."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
    from PySide6.QtWidgets import QSplashScreen

    from dsml.gui import assets, palette

    canvas = QPixmap(WIDTH, HEIGHT)
    canvas.fill(QColor("#ffffff"))
    painter = QPainter(canvas)
    try:
        # A brand rule down the left edge rather than a filled panel: the
        # logo's ink is dark navy and needs a light ground to read against.
        painter.fillRect(0, 0, 6, HEIGHT, QColor(palette.BRAND))
        y = 34
        logo_file = assets.logo_path()
        if logo_file is not None:
            logo = QPixmap(str(logo_file))
            if not logo.isNull():
                scaled = logo.scaledToHeight(
                    LOGO_HEIGHT, Qt.TransformationMode.SmoothTransformation)
                painter.drawPixmap(34, y, scaled)
                y += scaled.height() + 22
        painter.setPen(QColor(palette.BRAND_DEEP))
        painter.setFont(QFont("Segoe UI", 15, QFont.Weight.Bold))
        painter.drawText(34, y + 20, PRODUCT)
        painter.setPen(QColor(palette.MUTED))
        painter.setFont(QFont("Segoe UI", 9))
        painter.drawText(34, y + 44, f"Version {__version__}")
    finally:
        painter.end()

    splash = QSplashScreen(canvas)
    splash.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
    return splash


def show_status(splash, message: str) -> None:
    """Update the splash's status line, if there is a splash at all.

    Tolerates None so callers need no branching -- the tests construct no
    splash, and a status update must never be the thing that breaks them.
    """
    if splash is None:
        return
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor

    from dsml.gui import palette

    splash.showMessage(
        message,
        int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom),
        QColor(palette.MUTED))
    _process_events()


@contextmanager
def startup_splash(enabled: bool = True):
    """Show a splash for the duration of the block, always closing it."""
    splash = None
    if enabled:
        splash = build_splash()
        splash.show()
        _process_events()
    try:
        yield splash
    finally:
        if splash is not None:
            splash.close()
            _process_events()


def _process_events() -> None:
    """Paint pending changes. A splash that never repaints is a grey box."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is not None:
        app.processEvents()
