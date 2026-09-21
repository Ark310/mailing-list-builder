"""Fold a portal scan into the stored roster, and say what moved.

Three rules, all carried over from the sibling project, all of which were
paid for:

1. The portal is authoritative for username, display name and email.
2. A blank portal department NEVER overwrites a known one. The measured case
   is a member with an empty portal field and a correct curated department;
   copying the blank across drops them out of their team's list silently.
3. A departure is reported, never silent -- including the saved-list pins it
   invalidates, named with the list they were on.

Note what this module does NOT do: it never sees inactive or non-Contoso
users. The portal parser drops those at the boundary (see dsml.portal.users),
so "absent from the scan" here means exactly one thing -- departure.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import NamedTuple

from dsml.core.model import ChangeReport, MailingList, Member


class ScannedUser(NamedTuple):
    """One row the portal gave us. Department is not on that page."""

    username: str
    display_name: str
    email: str


def merge_scan(existing: Sequence[Member], scanned: Sequence[ScannedUser],
               lists: Sequence[MailingList], today: str
               ) -> tuple[list[Member], list[MailingList], ChangeReport]:
    """Return (new roster, updated lists, what changed)."""
    by_username = {m.username: m for m in existing}
    seen = {s.username for s in scanned}

    roster: list[Member] = []
    added: list[str] = []
    email_changed: list[str] = []

    for row in scanned:
        previous = by_username.get(row.username)
        if previous is None:
            added.append(row.username)
            roster.append(Member(
                username=row.username, display_name=row.display_name,
                email=row.email, first_seen=today))
            continue
        if previous.email != row.email:
            email_changed.append(row.username)
        # replace() keeps department, user_id and first_seen untouched -- the
        # three fields the portal list does not carry and must not clear.
        roster.append(replace(previous, display_name=row.display_name,
                              email=row.email))

    removed = sorted((u for u in by_username if u not in seen), key=str.casefold)
    updated_lists, pruned = _prune_pins(lists, set(removed))

    roster.sort(key=lambda m: m.username.casefold())
    return roster, updated_lists, ChangeReport(
        added=tuple(sorted(added, key=str.casefold)),
        removed=tuple(removed),
        email_changed=tuple(sorted(email_changed, key=str.casefold)),
        pins_pruned=tuple(pruned))


def _prune_pins(lists: Sequence[MailingList], departed: set[str]
                ) -> tuple[list[MailingList], list[tuple[str, str]]]:
    """Drop pins naming departed members, recording each (list, username)."""
    updated: list[MailingList] = []
    pruned: list[tuple[str, str]] = []
    for mailing_list in lists:
        hits = sorted(
            (departed & set(mailing_list.added))
            | (departed & set(mailing_list.removed)),
            key=str.casefold)
        if not hits:
            updated.append(mailing_list)
            continue
        pruned.extend((mailing_list.name, username) for username in hits)
        updated.append(replace(
            mailing_list,
            added=tuple(u for u in mailing_list.added if u not in departed),
            removed=tuple(u for u in mailing_list.removed if u not in departed)))
    return updated, pruned


def apply_departments(roster: Sequence[Member],
                      found: dict[str, tuple[str, str]]
                      ) -> tuple[list[Member], tuple[str, ...]]:
    """Write crawled departments in. `found` maps username -> (department, user_id).

    Returns the new roster and the usernames the crawl never managed to read,
    so the caller can name them rather than leave the operator to notice.
    """
    roster_out: list[Member] = []
    unread: list[str] = []
    for member in roster:
        detail = found.get(member.username)
        if detail is None:
            unread.append(member.username)
            roster_out.append(member)
            continue
        department, user_id = detail
        roster_out.append(replace(
            member,
            # Rule 2: a blank reading leaves the known value alone.
            department=department or member.department,
            # The id is worth keeping even from a blank read -- it is what
            # makes the NEXT crawl a direct navigation instead of a search.
            user_id=user_id or member.user_id))
    return roster_out, tuple(unread)
