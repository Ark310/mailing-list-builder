"""Read the Contoso user list from /admin/users.

Observed 14 columns: Username | Name | Organization | Email | Admin |
Project Admin | Active | External | Forced Project | Default Query |
Notifications | Last Login | Created By | Actions. There is NO Organization
filter on the table, so the Contoso filter is applied here, client-side.

SAFETY: the row actions are "Edit User" and "Delete User". This module clicks
NEITHER -- it reads the list only. Every retained row is checked for
Organization == "Contoso" (exact) first, because the table holds ~190 other
people's staff across 29 other organisations who must never be retained.

This is also where INACTIVE users are dropped, per the design's decision 5.
Doing it here rather than downstream means dsml.core.merge can treat "absent
from the scan" as meaning exactly one thing: departure.

Department is NOT on this page -- see dsml.portal.departments.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from dsml.core.merge import ScannedUser
from dsml.core.model import ScanIssue
from dsml.portal.paging import USERS_PAGER, cell, header_index
from dsml.portal.table import read_all_rows

if TYPE_CHECKING:
    # Type-only: fetch_users() never constructs a PortalBrowser, only calls
    # methods on one it is handed. A real import would drag Playwright into
    # every caller of this module, including the parser tests, which read
    # fixture rows and need no browser at all.
    from dsml.portal.browser import PortalBrowser

USERS_PATH = "/admin/users"
CONTOSO = "Contoso"


def normalise_email(raw: str) -> tuple[str, str]:
    """Return (address, placeholder). An address must contain an "@".

    MEASURED on the live portal 2026-09-21: 8 of 76 active Contoso users
    carry the literal string "-" here. A truthiness check calls that an
    address, and those eight would have had a dash pasted into a To: field as
    though it were them. Anything without an "@" is not an address; it is
    returned as the placeholder instead, so the caller can report what the
    portal actually holds rather than just saying "blank".
    """
    value = (raw or "").strip()
    if not value:
        return "", ""
    return (value, "") if "@" in value else ("", value)


def parse_user_rows(rows: Sequence[Sequence[str]], headers: Sequence[str]
                    ) -> tuple[list[ScannedUser], list[ScanIssue]]:
    """Return the Active Contoso users. Everyone else is dropped."""
    index = header_index(headers)
    users: list[ScannedUser] = []
    issues: list[ScanIssue] = []

    if "Email" not in index:
        # Reported once, not per row: 76 identical lines would bury it.
        issues.append(ScanIssue(
            "missing_email_column", USERS_PATH,
            "the user table has no Email column; every address will be blank"))

    for row in rows:
        if cell(row, index, "Organization") != CONTOSO:
            continue                            # another company's staff
        if cell(row, index, "Active").casefold() != "active":
            continue                            # decision 5: dropped entirely
        username = cell(row, index, "Username")
        if not username:
            issues.append(ScanIssue(
                "blank_username", "user row",
                "a Contoso row had a blank Username; skipped"))
            continue
        email, placeholder = normalise_email(cell(row, index, "Email"))
        if placeholder:
            issues.append(ScanIssue(
                "placeholder_email", username,
                f"the portal holds {placeholder!r} instead of an address; "
                f"excluded from address exports"))
        elif not email and "Email" in index:
            issues.append(ScanIssue(
                "blank_email", username,
                "no address on the portal; excluded from address exports"))
        users.append(ScannedUser(username=username,
                                 display_name=cell(row, index, "Name"),
                                 email=email))
    return users, issues


def fetch_users(browser: PortalBrowser) -> tuple[list[ScannedUser], list[ScanIssue]]:
    """Page the whole user list and return the Active Contoso rows.

    Reads the table only -- never clicks Edit User or Delete User.
    """
    page = browser.new_page()
    try:
        page.goto(f"{browser.base}{USERS_PATH}", wait_until="domcontentloaded")
        headers, rows = read_all_rows(page, key_header="Username", pager=USERS_PAGER)
    finally:
        page.close()
    return parse_user_rows(rows, headers)
