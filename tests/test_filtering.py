"""Rule resolution. Pins always beat the rule, and removed beats added."""
from __future__ import annotations

from dsml.core.filtering import departments_of, matches, resolve
from dsml.core.model import MailingList, Member, Rule


def m(username, name, dept, email=None):
    return Member(username=username, display_name=name,
                  email=email if email is not None else f"{username}@example.com",
                  department=dept)


ROSTER = [
    m("b.dev", "Bilal Dev", "Development"),
    m("a.sqa", "Aisha Sqa", "SQA"),
    m("c.sqa", "Chen Sqa", "SQA"),
    m("d.none", "Dana None", ""),
]


def test_empty_rule_matches_every_member():
    assert len(resolve(ROSTER, MailingList("all", Rule()))) == 4


def test_department_rule_selects_that_department():
    got = resolve(ROSTER, MailingList("sqa", Rule(departments=("SQA",))))
    assert [x.username for x in got] == ["a.sqa", "c.sqa"]


def test_multiple_departments_are_a_union():
    got = resolve(ROSTER, MailingList("two", Rule(departments=("SQA", "Development"))))
    assert [x.username for x in got] == ["a.sqa", "b.dev", "c.sqa"]


def test_search_is_case_insensitive_across_name_username_and_email():
    assert matches(m("x.y", "Zara Quinn", "SQA"), Rule(search="zara"))
    assert matches(m("x.y", "Zara Quinn", "SQA"), Rule(search="X.Y"))
    assert matches(m("x.y", "Zara Quinn", "SQA"), Rule(search="x.y@example"))
    assert not matches(m("x.y", "Zara Quinn", "SQA"), Rule(search="nobody"))


def test_search_and_department_are_an_and_not_an_or():
    rule = Rule(departments=("SQA",), search="chen")
    assert [x.username for x in resolve(ROSTER, MailingList("n", rule))] == ["c.sqa"]


def test_added_pins_someone_the_rule_rejects():
    ml = MailingList("sqa+1", Rule(departments=("SQA",)), added=("b.dev",))
    assert [x.username for x in resolve(ROSTER, ml)] == ["a.sqa", "b.dev", "c.sqa"]


def test_removed_pins_out_someone_the_rule_accepts():
    ml = MailingList("sqa-1", Rule(departments=("SQA",)), removed=("a.sqa",))
    assert [x.username for x in resolve(ROSTER, ml)] == ["c.sqa"]


def test_removed_beats_added_when_a_username_is_in_both():
    ml = MailingList("conflict", Rule(), added=("b.dev",), removed=("b.dev",))
    assert "b.dev" not in [x.username for x in resolve(ROSTER, ml)]


def test_a_pin_for_someone_no_longer_in_the_roster_is_ignored_not_fatal():
    ml = MailingList("ghost", Rule(departments=("SQA",)), added=("departed.person",))
    assert [x.username for x in resolve(ROSTER, ml)] == ["a.sqa", "c.sqa"]


def test_results_sort_by_display_name_case_insensitively():
    roster = [m("z", "aaron lower", "X"), m("y", "Bea Upper", "X"),
              m("x", "Zed Last", "X")]
    got = resolve(roster, MailingList("n", Rule()))
    assert [x.display_name for x in got] == ["aaron lower", "Bea Upper", "Zed Last"]


def test_departments_of_is_sorted_unique_and_drops_blanks():
    assert departments_of(ROSTER) == ["Development", "SQA"]
