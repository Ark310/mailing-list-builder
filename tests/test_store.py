"""Persistence. The sibling project lost its hand-curated roster twice."""
from __future__ import annotations

import json

import pytest

from dsml.core.model import MailingList, Member, Rule
from dsml.store.lists import load_lists, save_lists
from dsml.store.paths import write_json_atomic
from dsml.store.roster import load_roster, save_roster, seed_departments_from_wtr
from dsml.store.settings import load_settings, save_settings


def member(username="a.person", dept="SQA"):
    return Member(username=username, display_name="A Person",
                  email=f"{username}@example.com", department=dept,
                  user_id="42", first_seen="2026-01-01")


def test_roster_round_trips_every_field(tmp_path):
    path = tmp_path / "roster.json"
    save_roster([member()], path)
    assert load_roster(path) == [member()]


def test_loading_a_roster_that_does_not_exist_gives_an_empty_list(tmp_path):
    assert load_roster(tmp_path / "absent.json") == []


def test_saving_twice_leaves_a_timestamped_backup(tmp_path):
    path = tmp_path / "roster.json"
    save_roster([member("first")], path)
    save_roster([member("second")], path)
    backups = list(tmp_path.glob("roster.*.bak.json"))
    assert len(backups) == 1
    assert json.loads(backups[0].read_text())["members"][0]["username"] == "first"


def test_an_atomic_write_leaves_no_temp_file_behind(tmp_path):
    path = tmp_path / "x.json"
    write_json_atomic(path, {"a": 1})
    assert [p.name for p in tmp_path.iterdir()] == ["x.json"]


def test_a_failed_write_leaves_the_previous_file_intact(tmp_path):
    path = tmp_path / "x.json"
    write_json_atomic(path, {"good": True})
    with pytest.raises(TypeError):
        write_json_atomic(path, {"bad": object()})
    assert json.loads(path.read_text()) == {"good": True}


def test_lists_round_trip_including_pins(tmp_path):
    path = tmp_path / "lists.json"
    original = [MailingList("Dev + SQA", Rule(departments=("SQA", "Development"),
                                              search="a"),
                            added=("pinned.in",), removed=("pinned.out",))]
    save_lists(original, path)
    assert load_lists(path) == original


def test_loading_lists_that_do_not_exist_gives_an_empty_list(tmp_path):
    assert load_lists(tmp_path / "absent.json") == []


def test_settings_round_trip_and_default_when_absent(tmp_path):
    path = tmp_path / "settings.json"
    assert load_settings(path) == {}
    save_settings({"username": "portal.admin",
                   "users_scanned_at": "2026-09-21T10:00:00"}, path)
    assert load_settings(path)["username"] == "portal.admin"


def test_settings_refuse_to_persist_a_password(tmp_path):
    with pytest.raises(ValueError, match="keyring"):
        save_settings({"password": "hunter2"}, tmp_path / "s.json")


# --- the WTR seed ---

def test_the_wtr_seed_fills_a_blank_department(tmp_path):
    wtr = tmp_path / "wtr_roster.json"
    wtr.write_text(json.dumps({"members": [
        {"username": "a.person", "display_name": "x", "department": "Development",
         "aliases": [], "included": True}]}))
    got = seed_departments_from_wtr([member("a.person", dept="")], wtr)
    assert got[0].department == "Development"


def test_the_wtr_seed_never_overwrites_a_department_we_already_have(tmp_path):
    wtr = tmp_path / "wtr_roster.json"
    wtr.write_text(json.dumps({"members": [
        {"username": "a.person", "department": "Development"}]}))
    got = seed_departments_from_wtr([member("a.person", dept="SQA")], wtr)
    assert got[0].department == "SQA"


def test_a_missing_wtr_roster_is_not_an_error(tmp_path):
    roster = [member("a.person", dept="")]
    assert seed_departments_from_wtr(roster, tmp_path / "absent.json") == roster


def test_a_corrupt_wtr_roster_is_not_an_error(tmp_path):
    wtr = tmp_path / "wtr_roster.json"
    wtr.write_text("{ this is not json")
    roster = [member("a.person", dept="")]
    assert seed_departments_from_wtr(roster, wtr) == roster
