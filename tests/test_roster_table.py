"""The table model: filtering, checking, and what survives a filter change."""
from __future__ import annotations

from dsml.core.model import Member, Rule
from dsml.gui.roster_table import COLUMNS, RosterTableModel


def m(username, name, dept, email=None):
    return Member(username=username, display_name=name,
                  email=email if email is not None else f"{username}@example.com",
                  department=dept)


ROSTER = [m("b.dev", "Bilal Dev", "Development"),
          m("a.sqa", "Aisha Sqa", "SQA"),
          m("c.sqa", "Chen Sqa", "SQA")]


def test_columns_are_the_four_the_spec_names(app):
    assert COLUMNS == ("Username", "Name", "Email", "Department")


def test_an_unfiltered_model_shows_everyone(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    assert model.rowCount() == 3


def test_a_department_filter_narrows_the_visible_rows(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.set_filter(Rule(departments=("SQA",)))
    assert [x.username for x in model.visible()] == ["a.sqa", "c.sqa"]


def test_checking_a_member_reports_them_as_checked(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.set_checked(["a.sqa"])
    assert [x.username for x in model.checked_members()] == ["a.sqa"]


def test_a_checked_member_stays_checked_when_filtered_out_of_view(app):
    """Filtering is a view operation. Narrowing the view must not silently
    drop people from a selection the operator has already made."""
    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.set_checked(["b.dev"])
    model.set_filter(Rule(departments=("SQA",)))
    assert [x.username for x in model.checked_members()] == ["b.dev"]


def test_check_all_visible_only_touches_the_filtered_rows(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.set_filter(Rule(departments=("SQA",)))
    model.check_all_visible(True)
    assert sorted(x.username for x in model.checked_members()) == ["a.sqa", "c.sqa"]


def test_unchecking_all_visible_leaves_hidden_checks_alone(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.set_checked(["b.dev", "a.sqa"])
    model.set_filter(Rule(departments=("SQA",)))
    model.check_all_visible(False)
    assert [x.username for x in model.checked_members()] == ["b.dev"]


def test_a_new_member_is_flagged_and_the_flag_clears(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.set_new(["a.sqa"])
    assert model.is_new("a.sqa") and not model.is_new("b.dev")
    model.set_new([])
    assert not model.is_new("a.sqa")


def test_selection_changed_fires_when_a_check_changes(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    seen = []
    model.selection_changed.connect(lambda: seen.append(1))
    model.set_checked(["a.sqa"])
    assert seen


def test_sorting_survives_a_later_filter_change(app):
    """A sort the operator chose must not silently revert when they type in
    the search box."""
    from PySide6.QtCore import Qt

    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.sort(1, Qt.SortOrder.DescendingOrder)
    assert [x.username for x in model.visible()] == ["c.sqa", "b.dev", "a.sqa"]
    model.set_filter(Rule(departments=("SQA",)))
    assert [x.username for x in model.visible()] == ["c.sqa", "a.sqa"]


def test_a_member_without_an_address_says_so_in_its_tooltip(app):
    from PySide6.QtCore import Qt

    model = RosterTableModel()
    model.set_roster([m("no.mail", "No Mail", "SQA", email="")])
    tip = model.data(model.index(0, 0), Qt.ItemDataRole.ToolTipRole)
    assert "No address" in tip


def test_checked_members_come_back_in_display_name_order(app):
    """Exports must not change order because the operator clicked a header."""
    from PySide6.QtCore import Qt

    model = RosterTableModel()
    model.set_roster(ROSTER)                    # insertion order: b.dev first
    model.set_checked(["b.dev", "a.sqa", "c.sqa"])
    assert [x.display_name for x in model.checked_members()] == [
        "Aisha Sqa", "Bilal Dev", "Chen Sqa"]
    model.sort(2, Qt.SortOrder.DescendingOrder)  # sort the VIEW by email desc
    assert [x.display_name for x in model.checked_members()] == [
        "Aisha Sqa", "Bilal Dev", "Chen Sqa"]
