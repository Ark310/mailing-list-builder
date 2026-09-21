"""The roster file, and the one-time seed from the Weekly Time Reports roster.

Every save leaves a timestamped backup. The sibling project lost its
hand-curated roster twice; the cost of a stale copy on disk is nothing next
to that.
"""
from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path

from dsml.core.model import Member
from dsml.store.paths import data_dir, write_json_atomic

WTR_ROSTER = "wtr_roster.json"


def roster_path() -> Path:
    return data_dir() / "mailing_roster.json"


def load_roster(path: Path | None = None) -> list[Member]:
    """Every stored member, or [] when there is no file yet."""
    path = path or roster_path()
    if not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [Member(**row) for row in payload.get("members", [])]


def save_roster(members: Sequence[Member], path: Path | None = None) -> None:
    """Write the roster atomically, backing up whatever was there before."""
    path = path or roster_path()
    _backup(path)
    write_json_atomic(path, {
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "members": [asdict(m) for m in members],
    })


def _backup(path: Path) -> None:
    if not path.is_file():
        return
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path.replace(path.with_name(f"{path.stem}.{stamp}.bak{path.suffix}"))


def seed_departments_from_wtr(members: Sequence[Member],
                              wtr_path: Path | None = None) -> list[Member]:
    """Fill blank departments from the Weekly Time Reports roster, once.

    Read-only, and tolerant of every way that file can be unavailable: it
    belongs to another project, which is free to move, rename or rewrite it.
    A seed that refuses to start the app because a sibling project changed is
    a seed that costs more than the 59 departments it saves.
    """
    path = wtr_path or (data_dir() / WTR_ROSTER)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        known = {row["username"]: row.get("department", "")
                 for row in payload.get("members", []) if row.get("username")}
    except (OSError, ValueError, KeyError, TypeError):
        return list(members)

    return [m if m.department else replace(m, department=known.get(m.username, ""))
            for m in members]
