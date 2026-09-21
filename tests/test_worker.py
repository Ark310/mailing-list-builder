"""Error messages the operator actually sees. None of them may leak a secret."""
from __future__ import annotations

from dsml.gui.worker import friendly_error
from dsml.portal.login import LoginFailed
from dsml.store.creds import CredentialMissing


def test_a_missing_credential_names_the_service_and_what_to_do():
    message = friendly_error(CredentialMissing("no password for 'portal.admin'"))
    assert "ContosoKBScraper-TicketPortal" in message
    assert "keyring" in message.casefold()


def test_a_failed_login_does_not_echo_a_password():
    message = friendly_error(LoginFailed("Still on the sign-in page as 'portal.admin'"))
    assert "hunter2" not in message
    assert "sign" in message.casefold()


def test_a_missing_chrome_is_named_rather_than_shown_as_a_stack_trace():
    message = friendly_error(Exception(
        "Looks like you launched a headed browser without having a XServer "
        "running, or Chrome is not installed: channel 'chrome'"))
    assert "Chrome" in message


def test_a_missing_playwright_browser_is_named():
    message = friendly_error(Exception(
        "Executable doesn't exist at ...chromium-1234; run `playwright install`"))
    assert "playwright install" in message


def test_an_unrecognised_error_still_returns_a_string_not_none():
    message = friendly_error(ValueError("something odd"))
    assert isinstance(message, str) and message.strip()


def test_no_message_is_empty_for_any_of_the_known_cases():
    for exc in (CredentialMissing("x"), LoginFailed("y"), Exception("z")):
        assert friendly_error(exc).strip()


def test_the_worker_starts_uncancelled_and_latches_on_cancel():
    from dsml.gui.worker import ScrapeWorker

    worker = ScrapeWorker("portal.admin")
    assert not worker._should_cancel()
    worker.cancel()
    assert worker._should_cancel()
