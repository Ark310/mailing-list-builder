"""Merge rules. Each one here prevented a real failure in the sibling project."""
from __future__ import annotations

from dsml.core.merge import ScannedUser, apply_departments, merge_scan
from dsml.core.model import MailingList, Member, Rule

TODAY = "2026-09-21"


def existing(username, dept="SQA", email=None, user_id="42", first_seen="2026-01-01"):
    return Member(username=username, display_name=username.title(),
                  email=email if email is not None else f"{username}@example.com",
                  department=dept, user_id=user_id, first_seen=first_seen)


def scanned(username, email=None, name=None):
    return ScannedUser(username=username,
                       display_name=name or username.title(),
                       email=email if email is not None else f"{username}@example.com")


def test_a_new_user_is_added_and_reported():
    roster, _, report = merge_scan([], [scanned("n.hire")], [], TODAY)
    assert [m.username for m in roster] == ["n.hire"]
    assert report.added == ("n.hire",)
    assert roster[0].first_seen == TODAY


def test_an_existing_user_keeps_their_department_and_user_id():
    roster, _, _ = merge_scan([existing("a.person")], [scanned("a.person")], [], TODAY)
    assert roster[0].department == "SQA"
    assert roster[0].user_id == "42"


def test_first_seen_is_not_reset_on_a_later_scan():
    roster, _, _ = merge_scan([existing("a.person")], [scanned("a.person")], [], TODAY)
    assert roster[0].first_seen == "2026-01-01"


def test_the_portal_wins_on_email_and_the_change_is_reported():
    roster, _, report = merge_scan(
        [existing("a.person", email="old@example.com")],
        [scanned("a.person", email="new@example.com")], [], TODAY)
    assert roster[0].email == "new@example.com"
    assert report.email_changed == ("a.person",)


def test_the_portal_wins_on_display_name():
    roster, _, _ = merge_scan([existing("a.person")],
                              [scanned("a.person", name="Renamed Person")], [], TODAY)
    assert roster[0].display_name == "Renamed Person"


def test_a_member_absent_from_the_scan_is_removed_and_reported():
    roster, _, report = merge_scan([existing("gone")], [], [], TODAY)
    assert roster == []
    assert report.removed == ("gone",)


def test_a_departure_prunes_an_added_pin_and_names_the_list():
    lists = [MailingList("SQA", Rule(departments=("SQA",)), added=("gone",))]
    _, updated, report = merge_scan([existing("gone")], [], lists, TODAY)
    assert updated[0].added == ()
    assert report.pins_pruned == (("SQA", "gone"),)


def test_a_departure_prunes_a_removed_pin_too():
    lists = [MailingList("SQA", Rule(), removed=("gone",))]
    _, updated, report = merge_scan([existing("gone")], [], lists, TODAY)
    assert updated[0].removed == ()
    assert report.pins_pruned == (("SQA", "gone"),)


def test_lists_are_untouched_when_nobody_departs():
    lists = [MailingList("SQA", Rule(departments=("SQA",)), added=("a.person",))]
    _, updated, report = merge_scan([existing("a.person")], [scanned("a.person")],
                                    lists, TODAY)
    assert updated == lists
    assert report.pins_pruned == ()


def test_a_quiet_scan_produces_an_empty_report():
    _, _, report = merge_scan([existing("a.person")], [scanned("a.person")], [], TODAY)
    assert report.is_empty()


def test_roster_comes_back_sorted_by_username_case_insensitively():
    roster, _, _ = merge_scan([], [scanned("zoe"), scanned("Adam"), scanned("bea")],
                              [], TODAY)
    assert [m.username for m in roster] == ["Adam", "bea", "zoe"]


# --- department application ---

def test_a_found_department_is_written():
    roster, unread = apply_departments([existing("a.person", dept="")],
                                       {"a.person": ("Development", "77")})
    assert roster[0].department == "Development"
    assert roster[0].user_id == "77"
    assert unread == ()


def test_a_blank_portal_department_never_overwrites_a_known_one():
    """The measured case: a member whose portal field is empty while the
    curated department is correct. Copying the blank across drops them out
    of their team's list silently."""
    roster, _ = apply_departments([existing("a.person", dept="Business Services")],
                                  {"a.person": ("", "77")})
    assert roster[0].department == "Business Services"


def test_a_blank_portal_department_still_records_the_user_id():
    roster, _ = apply_departments([existing("a.person", dept="SQA", user_id="")],
                                  {"a.person": ("", "77")})
    assert roster[0].user_id == "77"


def test_a_member_the_crawl_never_read_is_reported_unread():
    roster, unread = apply_departments([existing("a.person", dept="")], {})
    assert roster[0].department == ""
    assert unread == ("a.person",)
