"""Static asset resolution -- works from source and from a PyInstaller bundle."""
from __future__ import annotations

import sys
from pathlib import Path

# Ordered and deterministic, never filesystem or glob order, which differs by
# machine and would make the header depend on where the app happens to run.
LOGO_CANDIDATES: tuple[str, ...] = (
    "Contoso-logo.png", "contoso_logo.png", "contoso-logo.png", "logo.png")
ICON_NAME = "mail_icon.ico"


def assets_dir() -> Path:
    """The assets folder, or sys._MEIPASS/assets when frozen by PyInstaller.

    A packaged exe unpacks its data files into a temporary bundle directory
    rather than leaving them next to the source tree, so the frozen path is
    not merely a nicety -- without it the splash loses its logo in the only
    build anyone actually runs.
    """
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "assets"
    return Path(__file__).resolve().parent.parent.parent / "assets"


def logo_path() -> Path | None:
    """The first candidate that exists, or None. A missing logo is cosmetic."""
    for name in LOGO_CANDIDATES:
        candidate = assets_dir() / name
        if candidate.is_file():
            return candidate
    return None


def icon_path() -> Path | None:
    """The generated icon, or None before scripts/make_mail_icon.py has run.

    None rather than an exception, so the app runs from a fresh checkout
    before anyone has generated it -- refusing to start over a window icon
    would be absurd.
    """
    candidate = assets_dir() / ICON_NAME
    return candidate if candidate.is_file() else None
