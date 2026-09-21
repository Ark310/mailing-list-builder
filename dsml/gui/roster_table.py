"""The member table: a filtered view over the roster with checkable rows.

The rule that shapes this class: THE CHECK SET IS NOT THE VIEW. Checks are
held by username, independently of what the filter currently shows, so
narrowing the filter can never quietly drop someone from a selection the
operator has already made. The opposite behaviour -- checks living on visible
rows -- is how a "select all, then filter, then copy" sequence sends to the
wrong people.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor

from dsml.core.filtering import matches
from dsml.core.model import Member, Rule
from dsml.gui import palette

COLUMNS: tuple[str, ...] = ("Username", "Name", "Email", "Department")
_SORT_KEYS = (
    lambda m: m.username.casefold(),
    lambda m: m.display_name.casefold(),
    lambda m: m.email.casefold(),
    lambda m: m.department.casefold(),
)


class RosterTableModel(QAbstractTableModel):
    """Roster rows, filtered for display, checked by username."""

    selection_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._roster: list[Member] = []
        self._visible: list[Member] = []
        self._rule = Rule()
        self._checked: set[str] = set()
        self._new: set[str] = set()
        self._sort: tuple[int, bool] | None = None

    # --- data in -----------------------------------------------------------

    def set_roster(self, members: Sequence[Member]) -> None:
        self.beginResetModel()
        self._roster = list(members)
        self._recompute()
        self.endResetModel()

    def set_filter(self, rule: Rule) -> None:
        self.beginResetModel()
        self._rule = rule
        self._recompute()
        self.endResetModel()

    def set_new(self, usernames: Iterable[str]) -> None:
        self.beginResetModel()
        self._new = set(usernames)
        self.endResetModel()

    def is_new(self, username: str) -> bool:
        return username in self._new

    def _recompute(self) -> None:
        self._visible = [m for m in self._roster if matches(m, self._rule)]
        if self._sort is not None:
            column, descending = self._sort
            self._visible.sort(key=_SORT_KEYS[column], reverse=descending)

    # --- selection ---------------------------------------------------------

    def set_checked(self, usernames: Iterable[str]) -> None:
        self.beginResetModel()
        self._checked = set(usernames)
        self.endResetModel()
        self.selection_changed.emit()

    def checked_members(self) -> list[Member]:
        """Every checked member, visible or not, in display-name order.

        Sorted with the same key as core.filtering.resolve, deliberately, and
        NOT in whatever order the table is currently sorted by. An export is
        a thing the operator pastes and re-reads later; it should not come out
        differently because they happened to click the Email header first.
        """
        return sorted((m for m in self._roster if m.username in self._checked),
                      key=lambda m: (m.display_name.casefold(), m.username))

    def checked_usernames(self) -> list[str]:
        return [m.username for m in self.checked_members()]

    def check_all_visible(self, checked: bool) -> None:
        """Check or uncheck the filtered rows only. Hidden checks are untouched."""
        self.beginResetModel()
        visible = {m.username for m in self._visible}
        self._checked = ((self._checked | visible) if checked
                         else (self._checked - visible))
        self.endResetModel()
        self.selection_changed.emit()

    def visible(self) -> list[Member]:
        return list(self._visible)

    # --- QAbstractTableModel ----------------------------------------------

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._visible)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if (role == Qt.ItemDataRole.DisplayRole
                and orientation == Qt.Orientation.Horizontal):
            return COLUMNS[section]
        return None

    def flags(self, index):
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if index.column() == 0:
            return base | Qt.ItemFlag.ItemIsUserCheckable
        return base

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        member = self._visible[index.row()]
        if role == Qt.ItemDataRole.CheckStateRole and index.column() == 0:
            return (Qt.CheckState.Checked if member.username in self._checked
                    else Qt.CheckState.Unchecked)
        if role == Qt.ItemDataRole.DisplayRole:
            return (member.username, member.display_name, member.email,
                    member.department)[index.column()]
        if role == Qt.ItemDataRole.ToolTipRole:
            if not member.email:
                return "No address on the portal — excluded from address exports"
            if member.username in self._new:
                return "Added by the most recent refresh"
        if role == Qt.ItemDataRole.BackgroundRole and member.username in self._new:
            return QColor(palette.NEW_BADGE_BG).lighter(170)
        return None

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole) -> bool:
        if role != Qt.ItemDataRole.CheckStateRole or index.column() != 0:
            return False
        username = self._visible[index.row()].username
        if Qt.CheckState(value) == Qt.CheckState.Checked:
            self._checked.add(username)
        else:
            self._checked.discard(username)
        self.dataChanged.emit(index, index, [role])
        self.selection_changed.emit()
        return True

    def sort(self, column: int, order=Qt.SortOrder.AscendingOrder) -> None:
        self.beginResetModel()
        self._sort = (column, order == Qt.SortOrder.DescendingOrder)
        self._recompute()
        self.endResetModel()
