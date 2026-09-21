"""The data the app moves around. No behaviour beyond `is_empty()`.

Everything here is frozen: the roster is rebuilt from a scan rather than
mutated in place, and a frozen record makes an accidental in-place edit a
crash instead of a silently divergent roster.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Member:
    """One Active Contoso user. Inactive and other-org users never become one."""

    username: str               # portal key, case-sensitive as the portal writes it
    display_name: str
    email: str
    department: str = ""        # "" until a department crawl fills it
    user_id: str = ""           # "" until first crawl; enables direct navigation
    first_seen: str = ""        # ISO date this member first appeared in a scan


@dataclass(frozen=True, slots=True)
class Rule:
    """What a saved list selects before pins are applied."""

    departments: tuple[str, ...] = ()   # empty means every department
    search: str = ""                    # case-insensitive substring


@dataclass(frozen=True, slots=True)
class MailingList:
    """A rule plus the operator's explicit exceptions.

    `added` and `removed` hold usernames. They are not resolved to Members
    here, because a pinned member can leave the company and the pin has to
    survive long enough to be reported as pruned.
    """

    name: str
    rule: Rule
    added: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ChangeReport:
    """What one refresh did. Shown to the operator; never swallowed."""

    added: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()
    email_changed: tuple[str, ...] = ()
    pins_pruned: tuple[tuple[str, str], ...] = ()   # (list name, username)

    def is_empty(self) -> bool:
        return not (self.added or self.removed or self.email_changed
                    or self.pins_pruned)


@dataclass(frozen=True, slots=True)
class ScanIssue:
    """Anything the operator must see about a scan. Never swallow one."""

    kind: str                   # e.g. "blank_username", "placeholder_email"
    subject: str
    detail: str
