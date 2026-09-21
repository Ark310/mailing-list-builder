"""The window. Assembly and wiring only -- the rules live in core/.

Kept deliberately thin. The sibling project's main_window.py reached 43 KB
and became the file nobody wants to open; the table and the list sidebar own
their own state here so this file stays readable.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date, datetime

from PySide6.QtCore import Qt, QThread
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QFileDialog, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QMainWindow,
                               QMessageBox, QProgressBar, QPushButton, QSplitter,
                               QTableView, QVBoxLayout, QWidget)

from dsml import __version__
from dsml.core.export import addresses_string, csv_text, default_filename
from dsml.core.filtering import departments_of, resolve
from dsml.core.merge import apply_departments, merge_scan
from dsml.core.model import MailingList, Member, Rule
from dsml.gui import assets, palette
from dsml.gui.list_panel import ListPanel, derive_list
from dsml.gui.roster_table import RosterTableModel
from dsml.gui.splash import show_status
from dsml.gui.worker import ScrapeWorker
from dsml.store.lists import load_lists, save_lists
from dsml.store.roster import load_roster, save_roster, seed_departments_from_wtr
from dsml.store.settings import DEFAULT_USERNAME, load_settings, save_settings

PRODUCT = "Contoso Mailing Lists"


class MainWindow(QMainWindow):
    def __init__(self, splash=None) -> None:
        super().__init__()
        self.setWindowTitle(f"{PRODUCT}  v{__version__}")
        if (icon := assets.icon_path()) is not None:
            self.setWindowIcon(QIcon(str(icon)))
        self.setStyleSheet(palette.stylesheet())
        self.resize(1180, 720)

        self.settings = load_settings()
        self.username = self.settings.get("username", DEFAULT_USERNAME)
        self._roster: list[Member] = []
        self._thread: QThread | None = None
        self._worker: ScrapeWorker | None = None
        self._department_chips: dict[str, QCheckBox] = {}

        self.model = RosterTableModel()
        self.model.selection_changed.connect(self._refresh_counts)

        self._build_ui()

        show_status(splash, "Loading the roster…")
        self.set_roster(seed_departments_from_wtr(load_roster()))
        self.list_panel.set_lists(load_lists())
        self._refresh_counts()
        self._refresh_timestamps()

    # --- construction ------------------------------------------------------

    def _build_ui(self) -> None:
        header = QWidget()
        header.setObjectName("Header")
        header_row = QHBoxLayout(header)
        if (logo := assets.logo_path()) is not None:
            badge = QLabel()
            badge.setPixmap(QPixmap(str(logo)).scaledToHeight(
                34, Qt.TransformationMode.SmoothTransformation))
            header_row.addWidget(badge)
        title = QLabel(PRODUCT)
        title.setObjectName("HeaderTitle")
        header_row.addWidget(title)
        self.version_label = QLabel(f"v{__version__}")
        self.version_label.setObjectName("HeaderVersion")
        header_row.addWidget(self.version_label)
        header_row.addStretch(1)

        self.refresh_button = QPushButton("Refresh Users")
        self.refresh_button.clicked.connect(self.refresh_users)
        self.departments_button = QPushButton("Fetch Departments")
        self.departments_button.clicked.connect(self.fetch_departments)
        self.recheck_box = QCheckBox("Re-check everyone")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self._cancel)
        self.cancel_button.setVisible(False)
        for widget in (self.refresh_button, self.departments_button,
                       self.recheck_box, self.cancel_button):
            header_row.addWidget(widget)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search name, username or address…")
        self.search_box.textChanged.connect(self._apply_filter)
        self.chip_row = QHBoxLayout()
        select_all = QPushButton("Select all shown")
        select_all.clicked.connect(lambda: self.model.check_all_visible(True))
        select_none = QPushButton("Clear selection")
        select_none.clicked.connect(lambda: self.model.set_checked([]))

        filters = QHBoxLayout()
        filters.addWidget(self.search_box, 2)
        filters.addLayout(self.chip_row, 3)
        filters.addWidget(select_all)
        filters.addWidget(select_none)

        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False)

        self.count_label = QLabel("0 selected")
        self.copy_addresses_button = QPushButton("Copy addresses")
        self.copy_addresses_button.clicked.connect(self.copy_addresses)
        self.copy_csv_button = QPushButton("Copy as CSV")
        self.copy_csv_button.clicked.connect(self.copy_csv)
        self.save_csv_button = QPushButton("Save .csv…")
        self.save_csv_button.clicked.connect(self.save_csv)

        exports = QHBoxLayout()
        exports.addWidget(self.count_label)
        exports.addStretch(1)
        for button in (self.copy_addresses_button, self.copy_csv_button,
                       self.save_csv_button):
            exports.addWidget(button)

        right = QWidget()
        right_column = QVBoxLayout(right)
        right_column.addLayout(filters)
        right_column.addWidget(self.table, 1)
        right_column.addLayout(exports)

        self.list_panel = ListPanel()
        self.list_panel.list_selected.connect(self.apply_list)
        self.list_panel.new_button.clicked.connect(self._new_list)
        self.list_panel.save_button.clicked.connect(self._save_prompt)
        self.list_panel.rename_button.clicked.connect(self._rename_list)
        self.list_panel.duplicate_button.clicked.connect(self._duplicate_list)
        self.list_panel.delete_button.clicked.connect(self._delete_list)

        splitter = QSplitter()
        splitter.addWidget(self.list_panel)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 900])

        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(header)
        layout.addWidget(splitter, 1)
        self.setCentralWidget(body)

        self.refresh_stamp = QLabel("")
        self.refresh_stamp.setObjectName("HeaderVersion")
        self.departments_stamp = QLabel("")
        self.departments_stamp.setObjectName("HeaderVersion")
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.statusBar().addPermanentWidget(self.refresh_stamp)
        self.statusBar().addPermanentWidget(self.departments_stamp)
        self.statusBar().addPermanentWidget(self.progress)

    # --- roster ------------------------------------------------------------

    def set_roster(self, members: Sequence[Member]) -> None:
        self._roster = list(members)
        self.model.set_roster(self._roster)
        self._rebuild_chips()

    def department_names(self) -> list[str]:
        return list(self._department_chips)

    def _rebuild_chips(self) -> None:
        """Rebuild the department filter chips, preserving what was ticked.

        Losing the ticked chips on every refresh would silently widen the
        table the moment new people arrive, which is exactly when the
        operator is least likely to notice.
        """
        previously = {name for name, chip in self._department_chips.items()
                      if chip.isChecked()}
        while self.chip_row.count():
            item = self.chip_row.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self._department_chips = {}
        for name in departments_of(self._roster):
            chip = QCheckBox(name)
            chip.setChecked(name in previously)
            chip.stateChanged.connect(self._apply_filter)
            self._department_chips[name] = chip
            self.chip_row.addWidget(chip)
        self.chip_row.addStretch(1)

    def current_rule(self) -> Rule:
        return Rule(
            departments=tuple(n for n, c in self._department_chips.items()
                              if c.isChecked()),
            search=self.search_box.text().strip())

    def _apply_filter(self) -> None:
        self.model.set_filter(self.current_rule())
        self._refresh_counts()

    def _refresh_counts(self) -> None:
        selected = self.model.checked_members()
        _, skipped = addresses_string(selected)
        suffix = f", {skipped} without an address" if skipped else ""
        self.count_label.setText(
            f"{len(selected)} selected of {len(self.model.visible())} shown{suffix}")
        for button in (self.copy_addresses_button, self.copy_csv_button,
                       self.save_csv_button):
            button.setEnabled(bool(selected))

    def _refresh_timestamps(self) -> None:
        self.refresh_stamp.setText(
            f"Users: {self.settings.get('users_scanned_at', 'never')}   ")
        self.departments_stamp.setText(
            f"Departments: {self.settings.get('departments_scanned_at', 'never')}   ")

    # --- exports -----------------------------------------------------------

    def copy_addresses(self) -> None:
        text, skipped = addresses_string(self.model.checked_members())
        QApplication.clipboard().setText(text)
        note = f" ({skipped} skipped for a blank address)" if skipped else ""
        self.statusBar().showMessage(f"Addresses copied{note}", 6000)

    def copy_csv(self) -> None:
        QApplication.clipboard().setText(csv_text(self.model.checked_members()))
        self.statusBar().showMessage("CSV copied", 6000)

    def save_csv(self) -> None:
        current = self.list_panel.current()
        suggested = default_filename(current.name if current else "mailing-list",
                                     date.today().isoformat())
        path, _ = QFileDialog.getSaveFileName(self, "Save mailing list", suggested,
                                              "CSV files (*.csv)")
        if not path:
            return
        # utf-8-sig: Excel opens a plain utf-8 CSV as mojibake for any name
        # with an accent in it, and this roster has them.
        with open(path, "w", encoding="utf-8-sig", newline="") as handle:
            handle.write(csv_text(self.model.checked_members()))
        self.statusBar().showMessage(f"Saved {path}", 8000)

    # --- saved lists -------------------------------------------------------

    def apply_list(self, mailing_list: MailingList | None) -> None:
        if mailing_list is None:
            return
        for name, chip in self._department_chips.items():
            chip.blockSignals(True)
            chip.setChecked(name in mailing_list.rule.departments)
            chip.blockSignals(False)
        self.search_box.blockSignals(True)
        self.search_box.setText(mailing_list.rule.search)
        self.search_box.blockSignals(False)
        self.model.set_filter(mailing_list.rule)
        self.model.set_checked(m.username for m in resolve(self._roster, mailing_list))
        self._refresh_counts()

    def save_current_list(self, name: str) -> None:
        mailing_list = derive_list(name, self.current_rule(),
                                   self.model.checked_usernames(), self._roster)
        self.list_panel.upsert(mailing_list)
        save_lists(self.list_panel.lists())
        self.statusBar().showMessage(f"Saved list {name!r}", 6000)

    def _save_prompt(self) -> None:
        current = self.list_panel.current()
        suggested = current.name if current else self.list_panel.unique_name("New list")
        name, ok = QInputDialog.getText(self, "Save mailing list", "Name:",
                                        text=suggested)
        if ok and name.strip():
            self.save_current_list(name.strip())

    def _new_list(self) -> None:
        self.model.set_checked([])
        for chip in self._department_chips.values():
            chip.setChecked(False)
        self.search_box.clear()
        self._save_prompt()

    def _rename_list(self) -> None:
        current = self.list_panel.current()
        if current is None:
            return
        name, ok = QInputDialog.getText(self, "Rename list", "Name:",
                                        text=current.name)
        if not (ok and name.strip()):
            return
        self.list_panel.remove(current.name)
        self.list_panel.upsert(replace(current, name=name.strip()))
        save_lists(self.list_panel.lists())

    def _duplicate_list(self) -> None:
        current = self.list_panel.current()
        if current is None:
            return
        self.list_panel.upsert(replace(
            current, name=self.list_panel.unique_name(current.name)))
        save_lists(self.list_panel.lists())

    def _delete_list(self) -> None:
        current = self.list_panel.current()
        if current is None:
            return
        confirm = QMessageBox.question(
            self, "Delete list", f"Delete the list {current.name!r}?")
        if confirm == QMessageBox.StandardButton.Yes:
            self.list_panel.remove(current.name)
            save_lists(self.list_panel.lists())

    # --- scrapes -----------------------------------------------------------

    def _busy(self, busy: bool) -> None:
        self.refresh_button.setEnabled(not busy)
        self.departments_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        self.progress.setVisible(busy)

    def _start(self, method: str, *args) -> bool:
        """Spin up the worker thread. False when one is already running."""
        if self._thread is not None:
            return False
        self._busy(True)
        self._thread = QThread(self)
        self._worker = ScrapeWorker(self.username)
        self._worker.moveToThread(self._thread)
        self._worker.status.connect(self.statusBar().showMessage)
        self._worker.progress.connect(self._on_progress)
        self._worker.failed.connect(self._on_failed)
        worker, name = self._worker, method
        self._thread.started.connect(lambda: getattr(worker, name)(*args))
        self._thread.start()
        return True

    def _finish(self) -> None:
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
        self._thread = None
        self._worker = None
        self._busy(False)

    def _cancel(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self.statusBar().showMessage("Cancelling — keeping what has been read…")

    def _on_progress(self, done: int, total: int, username: str) -> None:
        self.progress.setMaximum(total)
        self.progress.setValue(done)
        self.statusBar().showMessage(f"Reading departments… {done} of {total}")

    def _on_failed(self, message: str) -> None:
        self._finish()
        QMessageBox.critical(self, "Portal", message)

    def refresh_users(self) -> None:
        def done(payload):
            users, issues = payload
            roster, lists, report = merge_scan(
                self._roster, users, self.list_panel.lists(),
                date.today().isoformat())
            save_roster(roster)
            self.list_panel.set_lists(lists)
            save_lists(lists)
            self.set_roster(roster)
            self.model.set_new(report.added)
            self._apply_filter()
            self._stamp("users_scanned_at")
            self._finish()
            self._report(report, issues)

        if self._start("run_refresh"):
            self._worker.finished.connect(done)

    def fetch_departments(self) -> None:
        recheck = self.recheck_box.isChecked()

        def done(payload):
            found, unread = payload
            roster, still_unread = apply_departments(self._roster, found)
            save_roster(roster)
            self.set_roster(roster)
            self._apply_filter()
            self._stamp("departments_scanned_at")
            self._finish()
            # still_unread names everyone apply_departments had no reading for,
            # which includes members this crawl never targeted. Only the ones
            # the crawl actually tried and failed on are news.
            missing = sorted(set(unread) & set(still_unread), key=str.casefold)
            detail = (f"\n\nNot read ({len(missing)}): {', '.join(missing[:12])}"
                      f"{'…' if len(missing) > 12 else ''}") if missing else ""
            QMessageBox.information(
                self, "Departments",
                f"Read {len(found)} department(s).{detail}")

        if self._start("run_departments", self._roster, recheck):
            self._worker.finished.connect(done)

    def _stamp(self, key: str) -> None:
        self.settings[key] = datetime.now().isoformat(timespec="minutes")
        self.settings["username"] = self.username
        save_settings(self.settings)
        self._refresh_timestamps()

    def _report(self, report, issues) -> None:
        if report.is_empty() and not issues:
            self.statusBar().showMessage("No changes.", 8000)
            return
        lines: list[str] = []
        if report.added:
            lines.append(f"Added ({len(report.added)}): {', '.join(report.added)}")
        if report.removed:
            lines.append(f"Removed ({len(report.removed)}): "
                         f"{', '.join(report.removed)}")
        if report.email_changed:
            lines.append(f"Address changed ({len(report.email_changed)}): "
                         f"{', '.join(report.email_changed)}")
        for list_name, username in report.pins_pruned:
            lines.append(f"Pin removed from {list_name!r}: {username}")
        no_address = [i.subject for i in issues
                      if i.kind in ("blank_email", "placeholder_email")]
        if no_address:
            lines.append(f"\nNo usable address ({len(no_address)}): "
                         f"{', '.join(no_address)}")
        for issue in issues:
            if issue.kind not in ("blank_email", "placeholder_email"):
                lines.append(f"{issue.subject}: {issue.detail}")
        QMessageBox.information(self, "Refresh complete", "\n".join(lines))
