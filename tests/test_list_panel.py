"""Turning a filter plus a tick-set into a saved rule-with-pins."""
from __future__ import annotations

from dsml.core.filtering import resolve
from dsml.core.model import Member, Rule
from dsml.gui.list_panel import ListPanel, derive_list


def m(username, dept):
    return Member(username=username, display_name=username,
                  email=f"{username}@example.com", department=dept)


ROSTER = [m("b.dev", "Development"), m("a.sqa", "SQA"), m("c.sqa", "SQA")]


def test_a_selection_matching_the_rule_exactly_needs_no_pins():
    got = derive_list("SQA", Rule(departments=("SQA",)), ["a.sqa", "c.sqa"], ROSTER)
    assert got.added == () and got.removed == ()


def test_someone_ticked_who_the_rule_rejects_becomes_an_added_pin():
    got = derive_list("SQA+1", Rule(departments=("SQA",)),
                      ["a.sqa", "c.sqa", "b.dev"], ROSTER)
    assert got.added == ("b.dev",) and got.removed == ()


def test_someone_unticked_who_the_rule_accepts_becomes_a_removed_pin():
    got = derive_list("SQA-1", Rule(departments=("SQA",)), ["a.sqa"], ROSTER)
    assert got.removed == ("c.sqa",) and got.added == ()


def test_a_derived_list_resolves_back_to_exactly_what_was_ticked():
    """The round-trip that matters: save what I see, reopen it, see the same."""
    ticked = ["a.sqa", "b.dev"]
    got = derive_list("mix", Rule(departments=("SQA",)), ticked, ROSTER)
    assert sorted(x.username for x in resolve(ROSTER, got)) == sorted(ticked)


def test_an_empty_selection_round_trips_to_nobody():
    got = derive_list("none", Rule(departments=("SQA",)), [], ROSTER)
    assert resolve(ROSTER, got) == []


def test_pins_are_sorted_so_the_saved_file_does_not_churn():
    got = derive_list("n", Rule(), [], ROSTER)
    assert list(got.removed) == sorted(got.removed, key=str.casefold)


def test_unique_name_appends_a_counter_rather_than_overwriting(app):
    panel = ListPanel()
    panel.set_lists([derive_list("Team", Rule(), [], ROSTER)])
    assert panel.unique_name("Team") == "Team (2)"


def test_unique_name_leaves_an_unused_name_alone(app):
    panel = ListPanel()
    panel.set_lists([])
    assert panel.unique_name("Team") == "Team"


def test_upsert_replaces_a_list_of_the_same_name_rather_than_duplicating(app):
    panel = ListPanel()
    panel.set_lists([derive_list("Team", Rule(departments=("SQA",)), [], ROSTER)])
    panel.upsert(derive_list("Team", Rule(departments=("Development",)), [], ROSTER))
    assert len(panel.lists()) == 1
    assert panel.lists()[0].rule.departments == ("Development",)


def test_remove_deletes_by_name(app):
    panel = ListPanel()
    panel.set_lists([derive_list("Team", Rule(), [], ROSTER)])
    panel.remove("Team")
    assert panel.lists() == []


def test_lists_are_shown_in_a_stable_case_insensitive_order(app):
    panel = ListPanel()
    panel.set_lists([derive_list(n, Rule(), [], ROSTER)
                     for n in ("zeta", "Alpha", "beta")])
    assert [ml.name for ml in panel.lists()] == ["Alpha", "beta", "zeta"]
