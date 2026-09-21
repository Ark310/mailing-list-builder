"""Shared fixtures. Qt runs offscreen so the suite needs no display."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest


@pytest.fixture(scope="session")
def app():
    """One QApplication for the whole session. Qt permits exactly one."""
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])
