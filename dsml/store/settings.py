"""Small operator settings: portal URL, username, last-run timestamps.

No password. Ever. The password lives in the Windows keyring and is read
through dsml.store.creds.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dsml.store.paths import data_dir, write_json_atomic

PORTAL_URL = "https://portal.contoso.example"
DEFAULT_USERNAME = "portal.admin"


def settings_path() -> Path:
    return data_dir() / "mailing_settings.json"


def load_settings(path: Path | None = None) -> dict[str, Any]:
    path = path or settings_path()
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return {}


def save_settings(settings: dict[str, Any], path: Path | None = None) -> None:
    if "password" in settings:
        raise ValueError("refusing to persist a password; it belongs in the keyring")
    write_json_atomic(path or settings_path(), settings)
