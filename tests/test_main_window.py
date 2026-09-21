"""The window assembles, wires up, and exports what is actually ticked."""
from __future__ import annotations

import pytest

from dsml import __version__
from dsml.core.model import Member


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    """A window whose stores are redirected into tmp_path.

    Patched by module attribute rather than by path argument because the
    window calls these with no argument at all -- the real ones would write
    into the operator's ~/.contoso and clobber their roster.
    """
    from dsml.store import lists as lists_store
    from dsml.store import roster as roster_store
    from dsml.store import settings as settings_store

    monkeypatch.setattr(roster_store, "roster_path", lambda: tmp_path / "roster.json")
    monkeypatch.setattr(lists_store, "lists_path", lambda: tmp_path / "lists.json")
    monkeypatch.setattr(settings_store, "settings_path", lambda: tmp_path / "s.json")
    monkeypatch.setattr(roster_store, "seed_departments_from_wtr",
                        lambda members, wtr_path=None: list(members))

    from dsml.gui import main_window as mw
    monkeypatch.setattr(mw, "seed_departments_from_wtr",
                        lambda members, wtr_path=None: list(members))

    w = mw.MainWindow()
    w.set_roster([
        Member(username="b.dev", display_name="Bilal Dev",
               email="b.dev@example.com", department="Development"),
        Member(username="a.sqa", display_name="Aisha Sqa",
               email="a.sqa@example.com", department="SQA"),
    ])
    return w


def test_the_title_and_header_carry_the_version(window):
    assert __version__ in window.windowTitle()
    assert __version__ in window.version_label.text()


def test_department_chips_are_built_from_the_roster(window):
    assert set(window.department_names()) == {"Development", "SQA"}


def test_the_search_box_narrows_the_table(window):
    window.search_box.setText("aisha")
    assert [m.username for m in window.model.visible()] == ["a.sqa"]


def test_the_selection_count_tracks_the_ticks(window):
    window.model.set_checked(["a.sqa"])
    assert "1 selected" in window.count_label.text()


def test_exports_are_disabled_with_nothing_ticked(window):
    window.model.set_checked([])
    assert not window.copy_addresses_button.isEnabled()
    assert not window.save_csv_button.isEnabled()


def test_exports_enable_once_something_is_ticked(window):
    window.model.set_checked(["a.sqa"])
    assert window.copy_addresses_button.isEnabled()


def test_the_count_names_how_many_have_no_address(window):
    """A short paste must never be silent."""
    window.set_roster([
        Member(username="no.mail", display_name="No Mail", email="",
               department="SQA"),
    ])
    window.model.set_checked(["no.mail"])
    assert "1 without an address" in window.count_label.text()


def test_copy_addresses_puts_the_ticked_members_on_the_clipboard(window, app):
    from PySide6.QtWidgets import QApplication

    window.model.set_checked(["a.sqa", "b.dev"])
    window.copy_addresses()
    assert QApplication.clipboard().text() == "a.sqa@example.com; b.dev@example.com"


def test_copy_csv_puts_a_header_and_rows_on_the_clipboard(window, app):
    from PySide6.QtWidgets import QApplication

    window.model.set_checked(["a.sqa"])
    window.copy_csv()
    text = QApplication.clipboard().text()
    assert text.splitlines()[0] == "Username,Name,Email,Department"
    assert "a.sqa" in text


def test_saving_and_reopening_a_list_restores_the_same_ticks(window):
    window.model.set_checked(["a.sqa", "b.dev"])
    window.save_current_list("Both")
    window.model.set_checked([])
    window.apply_list(window.list_panel.lists()[0])
    assert sorted(window.model.checked_usernames()) == ["a.sqa", "b.dev"]


def test_a_saved_list_survives_a_restart(window, tmp_path):
    from dsml.store.lists import load_lists

    window.model.set_checked(["a.sqa"])
    window.save_current_list("SQA only")
    assert [ml.name for ml in load_lists(tmp_path / "lists.json")] == ["SQA only"]


def test_a_department_chip_stays_ticked_across_a_roster_refresh(window):
    """Losing it would silently widen the table exactly when new people
    arrive -- the moment the operator is least likely to notice."""
    window._department_chips["SQA"].setChecked(True)
    window.set_roster(list(window._roster))
    assert window._department_chips["SQA"].isChecked()


def test_applying_a_list_restores_its_filter_not_just_its_ticks(window):
    window._department_chips["SQA"].setChecked(True)
    window.model.check_all_visible(True)
    window.save_current_list("SQA")
    window._department_chips["SQA"].setChecked(False)
    window.apply_list(window.list_panel.lists()[0])
    assert window._department_chips["SQA"].isChecked()
