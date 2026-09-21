"""Where data lives, and how it gets written.

`~/.contoso/` deliberately, NOT the project folder: the project folder is
inside OneDrive and inside a git repository, and staff names, addresses and
departments belong in neither.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def data_dir() -> Path:
    """`~/.contoso/`, created if absent."""
    directory = Path.home() / ".contoso"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def write_json_atomic(path: Path, payload: Any) -> None:
    """Serialise, then replace, so a crash cannot truncate the real file.

    Serialising BEFORE touching the temp file matters: a payload that cannot
    be encoded must fail without having created anything. os.replace is atomic
    on Windows for same-directory paths, which is why the temp file is a
    sibling rather than in the system temp directory.
    """
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, path)
