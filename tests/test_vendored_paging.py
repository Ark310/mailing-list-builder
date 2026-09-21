"""The vendored helpers still behave after the import rewrite."""
from __future__ import annotations

from dsml.portal.paging import USERS_PAGER, PagerSelectors, cell, header_index


def test_header_index_trims_and_positions():
    assert header_index([" Username ", "Name", "", "Email"]) == {
        "Username": 0, "Name": 1, "Email": 3}


def test_cell_reads_by_name_not_position():
    headers = ["Organization", "Username", "Email"]
    index = header_index(headers)
    row = ["Contoso", "a.person", "a.person@example.com"]
    assert cell(row, index, "Username") == "a.person"


def test_cell_returns_default_for_absent_column():
    index = header_index(["Username"])
    assert cell(["a.person"], index, "Email") == ""
    assert cell(["a.person"], index, "Email", "-") == "-"


def test_cell_returns_default_for_short_row():
    index = header_index(["Username", "Email"])
    assert cell(["a.person"], index, "Email") == ""


def test_users_pager_keys_on_title_next():
    assert USERS_PAGER == PagerSelectors(next_label="Next", by="title")
    assert USERS_PAGER.selector() == 'button[title="Next"]'
