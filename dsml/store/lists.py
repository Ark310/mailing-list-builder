"""Saved mailing lists: a rule plus the operator's pins."""
from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from dsml.core.model import MailingList, Rule
from dsml.store.paths import data_dir, write_json_atomic


def lists_path() -> Path:
    return data_dir() / "mailing_lists.json"


def load_lists(path: Path | None = None) -> list[MailingList]:
    path = path or lists_path()
    if not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [
        MailingList(
            name=row["name"],
            rule=Rule(departments=tuple(row.get("rule", {}).get("departments", ())),
                      search=row.get("rule", {}).get("search", "")),
            added=tuple(row.get("added", ())),
            removed=tuple(row.get("removed", ())),
        )
        for row in payload.get("lists", [])
    ]


def save_lists(lists: Sequence[MailingList], path: Path | None = None) -> None:
    path = path or lists_path()
    write_json_atomic(path, {
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "lists": [
            {"name": ml.name,
             "rule": {"departments": list(ml.rule.departments),
                      "search": ml.rule.search},
             "added": list(ml.added),
             "removed": list(ml.removed)}
            for ml in lists
        ],
    })
