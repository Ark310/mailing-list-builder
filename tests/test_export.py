"""Export formats. A comma in a display name must not corrupt the CSV."""
from __future__ import annotations

from dsml.core.export import addresses_string, csv_text, default_filename
from dsml.core.model import Member


def m(username, name, email, dept="SQA"):
    return Member(username=username, display_name=name, email=email,
                  department=dept)


def test_addresses_are_joined_with_semicolon_space():
    members = [m("a", "A", "a@example.com"), m("b", "B", "b@example.com")]
    text, skipped = addresses_string(members)
    assert text == "a@example.com; b@example.com"
    assert skipped == 0


def test_members_without_an_address_are_skipped_and_counted():
    members = [m("a", "A", "a@example.com"), m("b", "B", ""),
               m("c", "C", "   ")]
    text, skipped = addresses_string(members)
    assert text == "a@example.com"
    assert skipped == 2


def test_addresses_of_an_empty_selection_is_empty_not_an_error():
    assert addresses_string([]) == ("", 0)


def test_csv_has_the_specified_header():
    assert csv_text([]).splitlines()[0] == "Username,Name,Email,Department"


def test_csv_quotes_a_display_name_containing_a_comma():
    text = csv_text([m("k.person", "Person, K.", "k@example.com")])
    assert text.splitlines()[1] == 'k.person,"Person, K.",k@example.com,SQA'


def test_csv_escapes_an_embedded_double_quote():
    text = csv_text([m("q", 'Quo "Ted" Name', "q@example.com")])
    assert text.splitlines()[1] == 'q,"Quo ""Ted"" Name",q@example.com,SQA'


def test_csv_uses_crlf_so_excel_opens_it_cleanly():
    assert csv_text([m("a", "A", "a@example.com")]).endswith("\r\n")


def test_csv_keeps_members_with_a_blank_email():
    """The file is a record, not an address list -- a gap must be visible."""
    text = csv_text([m("b", "B", "")])
    assert text.splitlines()[1] == "b,B,,SQA"


def test_default_filename_is_list_name_and_date():
    assert default_filename("Dev + SQA", "2026-09-21") == "Dev + SQA-2026-09-21.csv"


def test_default_filename_strips_characters_windows_rejects():
    assert default_filename('a/b\\c:d*e?f"g<h>i|j', "2026-09-21") == \
        "a-b-c-d-e-f-g-h-i-j-2026-09-21.csv"
