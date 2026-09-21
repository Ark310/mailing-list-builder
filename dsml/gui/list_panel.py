"""The saved-lists sidebar, and the rule-plus-pins derivation behind Save.

`derive_list` is the whole idea of the app in one function: the operator sets
a filter, then ticks and unticks, and what gets saved is the filter PLUS the
difference between what it selected and what they actually wanted. That is
what lets a department list pick up next month's new hire while still
remembering the one person who should never be on it.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QLabel,
                               QListWidget, QPushButton, QVBoxLayout, QWidget)

from dsml.core.filtering import matches
from dsml.core.model import MailingList, Member, Rule


def derive_list(name: str, rule: Rule, checked: Iterable[str],
                roster: Sequence[Member]) -> MailingList:
    """Build a saved list from a rule and the usernames actually ticked."""
    ticked = set(checked)
    by_rule = {m.username for m in roster if matches(m, rule)}
    return MailingList(
        name=name,
        rule=rule,
        added=tuple(sorted(ticked - by_rule, key=str.casefold)),
        removed=tuple(sorted(by_rule - ticked, key=str.casefold)),
    )


class ListPanel(QWidget):
    """Saved lists, with the buttons that manage them."""

    list_selected = Signal(object)      # MailingList or None
    lists_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._lists: list[MailingList] = []

        self.view = QListWidget()
        self.view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.view.currentRowChanged.connect(self._emit_selected)

        self.new_button = QPushButton("New")
        self.save_button = QPushButton("Save")
        self.rename_button = QPushButton("Rename")
        self.duplicate_button = QPushButton("Duplicate")
        self.delete_button = QPushButton("Delete")

        primary = QHBoxLayout()
        for button in (self.new_button, self.save_button):
            primary.addWidget(button)
        secondary = QHBoxLayout()
        for button in (self.rename_button, self.duplicate_button,
                       self.delete_button):
            secondary.addWidget(button)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Saved lists"))
        layout.addWidget(self.view, 1)
        layout.addLayout(primary)
        layout.addLayout(secondary)

    # --- data --------------------------------------------------------------

    def set_lists(self, lists: Sequence[MailingList]) -> None:
        self._lists = sorted(lists, key=lambda ml: ml.name.casefold())
        self.view.blockSignals(True)
        self.view.clear()
        self.view.addItems([ml.name for ml in self._lists])
        self.view.blockSignals(False)
        self.lists_changed.emit()

    def lists(self) -> list[MailingList]:
        return list(self._lists)

    def current(self) -> MailingList | None:
        row = self.view.currentRow()
        return self._lists[row] if 0 <= row < len(self._lists) else None

    def upsert(self, mailing_list: MailingList) -> None:
        """Add, or replace the list of the same name. Never duplicate a name."""
        others = [ml for ml in self._lists if ml.name != mailing_list.name]
        self.set_lists([*others, mailing_list])
        self.select(mailing_list.name)

    def remove(self, name: str) -> None:
        self.set_lists([ml for ml in self._lists if ml.name != name])

    def select(self, name: str) -> None:
        for row, mailing_list in enumerate(self._lists):
            if mailing_list.name == name:
                self.view.setCurrentRow(row)
                return

    def unique_name(self, base: str) -> str:
        """`base`, or `base (2)`, `base (3)`... -- never a silent overwrite."""
        taken = {ml.name.casefold() for ml in self._lists}
        if base.casefold() not in taken:
            return base
        counter = 2
        while f"{base} ({counter})".casefold() in taken:
            counter += 1
        return f"{base} ({counter})"

    def _emit_selected(self) -> None:
        self.list_selected.emit(self.current())
