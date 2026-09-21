"""The model carries data and nothing else. These tests pin its shape."""
from __future__ import annotations

import dataclasses

import pytest

from dsml.core.model import ChangeReport, MailingList, Member, Rule, ScanIssue


def member(username="a.person", **kw):
    base = dict(username=username, display_name="A Person",
                email="a.person@example.com", department="SQA",
                user_id="", first_seen="2026-09-21")
    return Member(**{**base, **kw})


def test_member_is_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        member().department = "Development"


def test_member_defaults_are_empty_not_none():
    m = Member(username="a.person", display_name="A Person",
               email="a.person@example.com")
    assert m.department == ""
    assert m.user_id == ""
    assert m.first_seen == ""


def test_rule_defaults_to_matching_everything():
    r = Rule()
    assert r.departments == ()
    assert r.search == ""


def test_mailing_list_defaults_have_no_pins():
    ml = MailingList(name="SQA", rule=Rule(departments=("SQA",)))
    assert ml.added == ()
    assert ml.removed == ()


def test_change_report_is_empty_when_nothing_moved():
    assert ChangeReport().is_empty()
    assert not ChangeReport(added=("n.hire",)).is_empty()
    assert not ChangeReport(pins_pruned=(("SQA", "x.person"),)).is_empty()


def test_scan_issue_carries_three_strings():
    issue = ScanIssue("blank_username", "row 4", "a Contoso row had no username")
    assert issue.kind == "blank_username"
