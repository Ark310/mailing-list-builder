"""Turn a saved list into the people it currently means.

One rule governs the whole module: the operator's explicit pins beat the
rule, and a pin-out beats a pin-in. Anything else would mean a list the
operator edited by hand could silently re-acquire someone they removed.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from dsml.core.model import MailingList, Member, Rule


def matches(member: Member, rule: Rule) -> bool:
    """Whether `member` satisfies `rule`. Department and search are AND, not OR."""
    if rule.departments and member.department not in rule.departments:
        return False
    if rule.search:
        needle = rule.search.casefold()
        haystack = (f"{member.display_name}\n{member.username}\n"
                    f"{member.email}").casefold()
        if needle not in haystack:
            return False
    return True


def resolve(roster: Sequence[Member], mailing_list: MailingList) -> list[Member]:
    """The members this list currently selects, sorted by display name.

    A pin naming somebody who has left the roster is ignored here rather than
    raising: the pin is real data about the operator's intent, and pruning it
    is a merge-time decision that reports itself (see core.merge). Resolution
    is asked for on every keystroke and must never be the thing that crashes.
    """
    added = set(mailing_list.added)
    removed = set(mailing_list.removed)
    selected = [
        member for member in roster
        if (matches(member, mailing_list.rule) or member.username in added)
        and member.username not in removed
    ]
    return sorted(selected, key=lambda m: (m.display_name.casefold(), m.username))


def departments_of(roster: Iterable[Member]) -> list[str]:
    """Every department present, sorted, without the blank one.

    Blank is not a department -- it means "not crawled yet" -- so offering it
    as a filter chip would invite the operator to mail a bucket that is really
    a to-do list.
    """
    return sorted({m.department for m in roster if m.department})
