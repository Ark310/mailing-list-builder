"""Run a scrape off the UI thread, and turn failures into sentences.

Both operations take minutes at worst and seconds at best, and neither may
freeze the window. `friendly_error` is deliberately free of Qt so the
messages -- the part the operator actually reads -- are tested without a
display.
"""
from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QObject, Signal

from dsml.core.model import Member
from dsml.portal.browser import PortalBrowser
from dsml.portal.login import LoginFailed, login
from dsml.portal.operations import fetch_departments, refresh_users
from dsml.store.creds import KEYRING_SERVICE, CredentialMissing, load_password
from dsml.store.settings import PORTAL_URL


def friendly_error(exc: Exception) -> str:
    """A sentence the operator can act on. Never contains a secret."""
    if isinstance(exc, CredentialMissing):
        return (f"No portal password is stored for this account.\n\n"
                f"Add one to the Windows keyring under the service "
                f"{KEYRING_SERVICE!r}, then try again.")
    if isinstance(exc, LoginFailed):
        return ("The portal rejected the sign-in.\n\n"
                "Check that the stored password is current, then try again.")
    text = str(exc)
    if "playwright install" in text or "Executable doesn't exist" in text:
        return ("Playwright's browser files are missing.\n\n"
                "Run `playwright install chromium` and try again.")
    if "chrome" in text.casefold():
        return ("Google Chrome could not be launched.\n\n"
                "This app drives real Chrome, which is a separate install from "
                "Playwright's own browsers.")
    return f"The scrape failed.\n\n{type(exc).__name__}: {text}"


class ScrapeWorker(QObject):
    """One scrape, on its own thread. Moved onto a QThread by the caller."""

    progress = Signal(int, int, str)     # done, total, username
    status = Signal(str)
    finished = Signal(object)            # the operation's result payload
    failed = Signal(str)

    def __init__(self, username: str) -> None:
        super().__init__()
        self.username = username
        self._cancelled = False

    def cancel(self) -> None:
        """Ask the running crawl to stop at its next member."""
        self._cancelled = True

    def _should_cancel(self) -> bool:
        return self._cancelled

    def run_refresh(self) -> None:
        """The fast scan. Emits (users, issues)."""
        try:
            password = load_password(self.username)
            self.status.emit("Signing in…")
            with PortalBrowser(PORTAL_URL, headless=True) as browser:
                login(browser, self.username, password)
                self.status.emit("Reading the user list…")
                users, issues = refresh_users(browser)
            self.finished.emit((users, issues))
        except Exception as exc:                        # noqa: BLE001
            self.failed.emit(friendly_error(exc))

    def run_departments(self, roster: Sequence[Member], recheck_all: bool) -> None:
        """The slow crawl. Emits (found, unread)."""
        try:
            password = load_password(self.username)
            self.status.emit("Signing in…")
            with PortalBrowser(PORTAL_URL, headless=True) as browser:
                login(browser, self.username, password)
                self.status.emit("Reading departments…")
                found, unread = fetch_departments(
                    browser, roster, recheck_all,
                    progress=lambda done, total, name: self.progress.emit(
                        done, total, name),
                    should_cancel=self._should_cancel)
            self.finished.emit((found, unread))
        except Exception as exc:                        # noqa: BLE001
            self.failed.emit(friendly_error(exc))
