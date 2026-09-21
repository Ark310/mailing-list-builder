"""Brand colours and the Qt stylesheet.

This module must NOT import PySide6: it returns a string, which keeps the
whole palette testable with no display attached -- including the contrast
checks, which are a requirement rather than a nicety.
"""
from __future__ import annotations

BRAND = "#51639e"
BRAND_DEEP = "#3f4f82"
HEADER_BG = "#f7f8fb"       # near-white, so the logo's navy ink has a ground
BORDER = "#d4d8e4"
SURFACE = "#eceef5"
MUTED = "#5a6070"
# An inactive control still has to be readable. The measured failure in the
# sibling project was #eeeeee on #b7bcd6 -- 1.62:1, far under the 4.5:1
# minimum, and it was the NORMAL appearance of every export button, all of
# which are disabled until a selection exists. This pair is 4.90:1: visibly
# inactive, still legible.
DISABLED_BG = "#dfe3ee"
DISABLED_FG = "#5a6070"
NEW_BADGE_BG = "#de9b6f"    # the warm accent, used only for the NEW highlight


def stylesheet() -> str:
    """The app-wide Qt stylesheet."""
    return f"""
    QWidget {{ background: #ffffff; color: #1d2130;
               font-family: "Segoe UI"; font-size: 10pt; }}
    QWidget#Header {{ background: {HEADER_BG}; border-bottom: 3px solid {BRAND}; }}
    QLabel#HeaderTitle {{ color: {BRAND_DEEP}; font-size: 15pt; font-weight: 600; }}
    QLabel#HeaderVersion {{ color: {MUTED}; font-size: 9pt; }}
    QPushButton {{ background: {BRAND_DEEP}; color: #ffffff; border: none;
                   padding: 7px 14px; border-radius: 4px; }}
    QPushButton:hover {{ background: {BRAND}; }}
    QPushButton:disabled {{ background: {DISABLED_BG}; color: {DISABLED_FG}; }}
    QLineEdit {{ border: 1px solid {BORDER}; border-radius: 4px; padding: 5px; }}
    QTableView {{ gridline-color: {BORDER};
                  selection-background-color: {BRAND};
                  selection-color: #ffffff; }}
    QHeaderView::section {{ background: {SURFACE}; color: {BRAND_DEEP};
                            border: none; border-bottom: 1px solid {BORDER};
                            padding: 6px; font-weight: 600; }}
    QListWidget {{ border: 1px solid {BORDER}; border-radius: 4px; }}
    QStatusBar {{ color: {MUTED}; }}
    QProgressBar {{ border: 1px solid {BORDER}; border-radius: 4px;
                    text-align: center; max-width: 220px; }}
    QProgressBar::chunk {{ background: {NEW_BADGE_BG}; }}
    """
