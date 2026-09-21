"""Portal password lookup. Reads the keyring; never writes or logs a secret.

VENDORED from the Weekly Time Reports project on 2026-09-21, imports
rewritten wtr->dsml and otherwise unmodified. Fix bugs in both copies.
"""
from __future__ import annotations

import keyring

KEYRING_SERVICE = "ContosoKBScraper-TicketPortal"


class CredentialMissing(Exception):
    """No password in the keyring for this username."""


def load_password(username: str) -> str:
    """Return the portal password for `username` from the Windows keyring.

    Shares the keyring entry the KB and Incident scrapers already use, so the
    user never re-enters it. The value is returned to the caller and never
    written to disk, logged, or included in an exception message.
    """
    password = keyring.get_password(KEYRING_SERVICE, username)
    if not password:
        raise CredentialMissing(
            f"No password in the keyring for {username!r} under service "
            f"{KEYRING_SERVICE!r}. Store one before running.")
    return password
