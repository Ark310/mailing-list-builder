"""The two operations the GUI triggers, and the id discovery they need.

Kept apart from the GUI so both can be driven from a script, and apart from
the adapters so `targets_for` and `id_from_url` -- the rules worth arguing
about -- are testable without a browser.

**How ids are learned, and why it costs what it costs.** Two things were
measured against the live portal on 2026-09-21:

1. The user list exposes NO id. Every row's edit control is a
   `button[title="Edit User"]`; there are zero anchors and zero hrefs, so
   nothing in the DOM carries `/admin/users/{id}/edit`. The id exists only
   in the URL you land on AFTER clicking.
2. Going back from an edit page returns the list at its DEFAULT 10-row page
   size, not the 100 it was set to. Position is not preserved.

Together those mean the first crawl must re-establish the list for each
member whose id is unknown: load, set 100 rows, advance to their page, click
Edit. That is the expensive path, and it is paid ONCE per person, because the
id is captured alongside the department and stored on the roster. Every later
crawl navigates straight to `/admin/users/{id}/edit`.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence

from dsml.core.model import Member, ScanIssue
from dsml.portal.departments import crawl_departments, read_department
from dsml.portal.users import CONTOSO, USERS_PATH, fetch_users

ROWS_PER_PAGE = "100"
MAX_LIST_PAGES = 12
SETTLE_MS = 1_200
EDIT_SETTLE_MS = 1_800


def refresh_users(browser) -> tuple[list, list[ScanIssue]]:
    """The fast scan: the whole user list, Contoso and Active only."""
    return fetch_users(browser)


def targets_for(roster: Sequence[Member], recheck_all: bool) -> list[Member]:
    """Who a department crawl should visit, in a predictable order.

    Default is everyone without a department -- new arrivals and the members
    whose portal field was blank last time. `recheck_all` is what the operator
    uses after a team change, when a department that is already filled is
    exactly the thing that might be wrong.
    """
    chosen = roster if recheck_all else [m for m in roster if not m.department]
    return sorted(chosen, key=lambda m: m.username.casefold())


def id_from_url(url: str) -> str:
    """`https://host/admin/users/1234/edit` -> `1234`. "" if it is not that shape.

    Measured shape: a short numeric id. Parsed rather than pattern-matched on
    length, so a portal that widens its ids does not silently start returning
    blanks -- which would make every crawl re-pay the expensive path forever.
    """
    parts = [p for p in url.split("?")[0].rstrip("/").split("/") if p]
    if len(parts) < 2 or parts[-1] != "edit":
        return ""
    return parts[-2]


def _goto_list(page, base: str) -> None:
    """Load the user list at 100 rows a page.

    The page size must be re-applied every time: returning from an edit page
    resets it to 10, measured.
    """
    page.goto(f"{base}{USERS_PATH}", wait_until="domcontentloaded")
    page.wait_for_selector("table thead th", state="attached")
    if page.query_selector("select"):
        page.select_option("select", value=ROWS_PER_PAGE)
        page.wait_for_timeout(SETTLE_MS)


def _next_page(page) -> bool:
    """Advance one page, waiting for the first cell to CHANGE, never sleeping."""
    button = page.query_selector('button[title="Next"]')
    if button is None or not button.is_enabled():
        return False
    first = page.query_selector("table tbody tr td")
    before = first.inner_text().strip() if first else ""
    button.click()
    for _ in range(60):
        page.wait_for_timeout(250)
        current = page.query_selector("table tbody tr td")
        if current and current.inner_text().strip() != before:
            return True
    return False


def _column_indexes(page) -> tuple[int, int]:
    """(username column, organization column), read by header NAME."""
    headers = page.eval_on_selector_all(
        "table thead th", "els => els.map(e => e.textContent.trim())")
    index = {h: i for i, h in enumerate(headers)}
    return index.get("Username", 0), index.get("Organization", 2)


def _find_row(page, username: str, u_col: int, o_col: int):
    """The row for `username` on the current page.

    Returns the row handle, the string "__not-contoso__" if the row belongs
    to another organisation, or None if it is not on this page. The
    organisation check is a hard safety gate: this function's caller CLICKS
    what it returns, and the table holds ~190 other companies' staff whose
    edit pages we have no business opening.
    """
    for row in page.query_selector_all("table tbody tr"):
        cells = row.query_selector_all("td")
        if len(cells) <= max(u_col, o_col):
            continue
        if cells[u_col].inner_text().strip() != username:
            continue
        if cells[o_col].inner_text().strip() != CONTOSO:
            return "__not-contoso__"
        return row
    return None


def crawl_via_list(browser, usernames: Sequence[str],
                   progress: Callable[[int, int, str], None] | None = None,
                   should_cancel: Callable[[], bool] | None = None,
                   done_offset: int = 0, grand_total: int | None = None
                   ) -> tuple[dict[str, tuple[str, str]], tuple[str, ...]]:
    """The expensive path: find each member on the list and click their Edit.

    Captures the department AND the id in one visit, so this is paid once per
    person for the life of the roster. `done_offset` and `grand_total` let the
    caller report progress across both phases as one number.
    """
    found: dict[str, tuple[str, str]] = {}
    unread: list[str] = []
    remaining = list(usernames)
    total = grand_total if grand_total is not None else len(usernames)

    page = browser.new_page()
    try:
        for number, username in enumerate(remaining, start=1):
            if should_cancel is not None and should_cancel():
                unread.extend(remaining[number - 1:])
                break
            try:
                _goto_list(page, browser.base)
                u_col, o_col = _column_indexes(page)
                row = _find_row(page, username, u_col, o_col)
                for _ in range(MAX_LIST_PAGES):
                    if row is not None or not _next_page(page):
                        break
                    row = _find_row(page, username, u_col, o_col)

                if row is None or row == "__not-contoso__":
                    unread.append(username)
                    continue

                row.query_selector('button[title="Edit User"]').click()
                page.wait_for_load_state("domcontentloaded")
                page.wait_for_timeout(EDIT_SETTLE_MS)
                found[username] = (read_department(page), id_from_url(page.url))
            except Exception:
                unread.append(username)
                continue
            if progress is not None:
                progress(done_offset + number, total, username)
    finally:
        page.close()
    return found, tuple(unread)


def fetch_departments(browser, roster: Sequence[Member], recheck_all: bool,
                      progress: Callable[[int, int, str], None] | None = None,
                      should_cancel: Callable[[], bool] | None = None
                      ) -> tuple[dict[str, tuple[str, str]], tuple[str, ...]]:
    """Read each target's department, cheaply where we can and slowly where we must.

    Phase 1 is direct navigation for everyone whose id is already known.
    Phase 2 is the list walk for everyone else. Splitting them this way means
    a roster that has been crawled once never pays the expensive path again,
    and a single new hire costs one list walk rather than 76.
    """
    targets = targets_for(roster, recheck_all)
    known = [(m.username, m.user_id) for m in targets if m.user_id]
    unknown = [m.username for m in targets if not m.user_id]
    total = len(targets)

    found: dict[str, tuple[str, str]] = {}
    unread: list[str] = []

    if known:
        got, missed = crawl_departments(
            browser, known,
            progress=(lambda done, _t, name: progress(done, total, name))
            if progress else None,
            should_cancel=should_cancel)
        found.update(got)
        unread.extend(missed)

    if unknown and not (should_cancel is not None and should_cancel()):
        got, missed = crawl_via_list(
            browser, unknown, progress=progress, should_cancel=should_cancel,
            done_offset=len(known), grand_total=total)
        found.update(got)
        unread.extend(missed)

    return found, tuple(unread)
