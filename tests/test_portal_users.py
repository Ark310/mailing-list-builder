"""The user-list parser. This is the boundary that drops everyone we must not keep."""
from __future__ import annotations

from dsml.portal.users import parse_user_rows

HEADERS = ["Username", "Name", "Organization", "Email", "Admin", "Project Admin",
           "Active", "External", "Forced Project", "Default Query",
           "Notifications", "Last Login", "Created By", "Actions"]


def row(username="a.person", name="A Person", org="Contoso",
        email="a.person@example.com", active="Active"):
    return [username, name, org, email, "No", "No", active, "No", "", "",
            "", "07/29/2026, 10:02 AM", "admin", ""]


def test_a_contoso_active_row_is_kept_with_every_field():
    users, issues = parse_user_rows([row()], HEADERS)
    assert len(users) == 1
    assert users[0].username == "a.person"
    assert users[0].display_name == "A Person"
    assert users[0].email == "a.person@example.com"
    assert issues == []


def test_another_organisation_is_dropped_silently():
    users, issues = parse_user_rows([row(org="Redbanx")], HEADERS)
    assert users == []
    assert issues == []


def test_an_organisation_that_merely_contains_contoso_is_dropped():
    """Exact match, not substring -- "Contoso Global" is a different tenant."""
    users, _ = parse_user_rows([row(org="Contoso Global")], HEADERS)
    assert users == []


def test_an_inactive_row_is_dropped_at_the_boundary():
    users, _ = parse_user_rows([row(active="Inactive")], HEADERS)
    assert users == []


def test_active_matching_is_case_insensitive():
    users, _ = parse_user_rows([row(active="active")], HEADERS)
    assert len(users) == 1


def test_a_blank_username_is_skipped_and_reported():
    users, issues = parse_user_rows([row(username="")], HEADERS)
    assert users == []
    assert issues[0].kind == "blank_username"


def test_a_blank_email_is_kept_and_reported():
    """The person is real and belongs in the roster. The gap is the news."""
    users, issues = parse_user_rows([row(email="")], HEADERS)
    assert len(users) == 1
    assert users[0].email == ""
    assert issues[0].kind == "blank_email"
    assert issues[0].subject == "a.person"


def test_a_dash_placeholder_is_normalised_to_blank():
    """MEASURED on the live portal 2026-09-21: 8 of 76 active Contoso users
    carry the literal string "-" in the Email column. Truthiness counts that
    as an address, and those eight would have had a dash pasted into a To:
    field as though it were them."""
    users, issues = parse_user_rows([row(email="-")], HEADERS)
    assert users[0].email == ""
    assert issues[0].kind == "placeholder_email"


def test_anything_without_an_at_sign_is_not_an_address():
    for junk in ("-", "n/a", "none", "  -  "):
        users, _ = parse_user_rows([row(email=junk)], HEADERS)
        assert users[0].email == "", junk


def test_columns_are_read_by_name_not_position():
    shuffled = ["Active", "Email", "Organization", "Name", "Username"]
    rows = [["Active", "a.person@example.com", "Contoso", "A Person", "a.person"]]
    users, _ = parse_user_rows(rows, shuffled)
    assert users[0].username == "a.person"
    assert users[0].email == "a.person@example.com"


def test_a_missing_email_column_reports_once_rather_than_per_row():
    headers = [h for h in HEADERS if h != "Email"]
    rows = [[c for i, c in enumerate(row(username=f"u{n}")) if HEADERS[i] != "Email"]
            for n in range(3)]
    users, issues = parse_user_rows(rows, headers)
    assert len(users) == 3
    assert [i.kind for i in issues] == ["missing_email_column"]


def test_whitespace_is_stripped_from_every_field():
    users, _ = parse_user_rows([row(username="  a.person  ", name=" A Person ",
                                    email=" a@example.com ")], HEADERS)
    assert users[0].username == "a.person"
    assert users[0].display_name == "A Person"
    assert users[0].email == "a@example.com"
