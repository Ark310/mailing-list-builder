"""Read Department from each member's edit page.

The user list has no Department column and the list API returns an encrypted
payload, so the per-user edit page is genuinely the only place this can be
read. `/admin/users/{id}/edit` is a route, not a modal, so we leave by
navigating away.

SAFETY, and this is the whole risk surface of the module: no field is typed
into, no dropdown is opened, and `Update User` is NEVER clicked. The only
operation is a read of one label's sibling text.

This module requires a known user_id. Members without one are reported unread
rather than searched for -- the sibling project's search-the-list-per-user
approach costs a full pagination sweep per person, and the id only has to be
learned once (see dsml.portal.operations).
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dsml.portal.browser import PortalBrowser

EDIT_PATH = "/admin/users/{user_id}/edit"
SETTLE_MS = 1_600

# Department is a custom button dropdown with no <select>. The placeholder is
# styled grey -- without that check, the literal string "Select Department"
# gets written into the roster as somebody's department.
DEPARTMENT_JS = """() => {
    const label = [...document.querySelectorAll('label')]
        .find(l => l.textContent.trim().startsWith('Department'));
    if (!label) return null;
    const field = label.closest('.form-field') || label.parentElement;
    const span = field.querySelector('button span');
    if (!span) return null;
    return span.className.includes('text-gray-400') ? '' : span.textContent.trim();
}"""


def read_department(page) -> str:
    """The department shown on an already-open edit page, or "" if unset."""
    return page.evaluate(DEPARTMENT_JS) or ""


def crawl_departments(
    browser: PortalBrowser,
    targets: Sequence[tuple[str, str]],
    progress: Callable[[int, int, str], None] | None = None,
    should_cancel: Callable[[], bool] | None = None,
) -> tuple[dict[str, tuple[str, str]], tuple[str, ...]]:
    """Read each target's department.

    `targets` is (username, user_id) pairs. Returns a mapping of
    username -> (department, user_id) for everyone read, and a tuple of the
    usernames that could not be read.

    Cancelling keeps what has already been read. A partial crawl that discards
    its results wastes four minutes and teaches the operator never to cancel.
    """
    found: dict[str, tuple[str, str]] = {}
    unread: list[str] = []
    page = browser.new_page()
    try:
        for number, (username, user_id) in enumerate(targets, start=1):
            if should_cancel is not None and should_cancel():
                unread.extend(u for u, _ in targets[number - 1:])
                break
            if not user_id:
                # No id means we have never opened this person's page. Say so
                # rather than sweeping the whole list looking for them.
                unread.append(username)
                continue
            try:
                page.goto(f"{browser.base}{EDIT_PATH.format(user_id=user_id)}",
                          wait_until="domcontentloaded")
                page.wait_for_load_state("domcontentloaded")
                page.wait_for_timeout(SETTLE_MS)
                found[username] = (read_department(page), user_id)
            except Exception:
                # One unreadable page must not end the crawl; the operator gets
                # the name and can re-run for the stragglers.
                unread.append(username)
                continue
            if progress is not None:
                progress(number, len(targets), username)
    finally:
        page.close()
    return found, tuple(unread)
