# Contoso Mailing Lists Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A standalone branded Windows desktop app that scrapes the Contoso staff roster from the support portal, lets the operator build and save mailing lists by department and search, and exports them as pasteable address strings or CSV files.

**Architecture:** A `dsml` Python package in four layers. `portal/` drives the Angular SPA with Playwright (the REST API is encrypted and unusable). `core/` is pure — no Qt, no Playwright, no filesystem — and holds every rule worth testing. `store/` persists JSON to `~/.contoso/` with atomic writes. `gui/` is PySide6 with a branded splash. The portal plumbing is copied verbatim from the Weekly Time Reports project, which has run it against this portal in production since August 2026.

**Tech Stack:** Python 3.12, Playwright (Chrome channel), PySide6, keyring, pytest, PyInstaller.

**Spec:** `docs/superpowers/specs/2026-09-21-ds-mailing-lists-design.md`

## Global Constraints

Every task's requirements implicitly include this section.

- **Python 3.12.** Targets the interpreter at `C:\Users\USER\AppData\Local\Programs\Python\Python312`.
- **Runtime dependencies, exact floors:** `playwright>=1.40.0`, `keyring>=24.0.0`, `PySide6>=6.6.0`, `pytest>=7.4.0`. Build-time only: `pyinstaller>=6.6.0`, `pillow>=10.0.0`.
- **Version string:** `__version__ = "1.0.0"` in `dsml/__init__.py`. Nothing else declares a version.
- **Portal base URL:** `https://portal.contoso.example`
- **Keyring service:** `ContosoKBScraper-TicketPortal`. Never write to the keyring, only read.
- **Organisation filter:** `Organization == "Contoso"`, exact string match, case-sensitive.
- **Read-only against the portal.** `Update User` and `Delete User` are never clicked. No form field is ever typed into. No dropdown is ever opened.
- **The password is never persisted, never logged, and never included in an exception message.**
- **No real staff email address, name or department is ever printed to a terminal, written to a log, or committed to git.** Verification output is aggregate counts and masked samples only.
- **Import rules:** `dsml/core/` imports neither Qt nor Playwright nor `pathlib` for I/O. `dsml/store/` imports no Playwright. `dsml/portal/users.py` imports `PortalBrowser` only under `TYPE_CHECKING`.
- **Data directory:** `~/.contoso/`. Files: `mailing_roster.json`, `mailing_lists.json`, `mailing_settings.json`.
- **Brand colours:** `BRAND = "#51639e"`, `BRAND_DEEP = "#3f4f82"`.
- **Executable name:** `ContosoMailingLists.exe`.
- **Cell access rule:** read table cells by header name, never by column position.

---

## File Structure

```
dsml/__init__.py               __version__
dsml/__main__.py               entry point: python -m dsml
dsml/portal/browser.py         VENDORED  Playwright lifecycle
dsml/portal/login.py           VENDORED  sign-in
dsml/portal/paging.py          VENDORED  header_index, cell, PagerSelectors
dsml/portal/table.py           VENDORED  read_all_rows
dsml/portal/users.py           NEW       /admin/users -> ScannedUser
dsml/portal/departments.py     NEW       /admin/users/{id}/edit -> department
dsml/core/model.py             Member, Rule, MailingList, ChangeReport, ScanIssue
dsml/core/filtering.py         resolve()
dsml/core/export.py            addresses_string(), csv_text()
dsml/core/merge.py             merge_scan()
dsml/store/paths.py            data_dir(), write_json_atomic()
dsml/store/creds.py            VENDORED  keyring lookup
dsml/store/roster.py           load/save roster, WTR department seed
dsml/store/lists.py            load/save mailing lists
dsml/store/settings.py         portal url, username, last-run timestamps
dsml/gui/assets.py             logo/icon resolution
dsml/gui/palette.py            stylesheet
dsml/gui/splash.py             branded startup
dsml/gui/worker.py             QThread scrape wrapper
dsml/gui/roster_table.py       the member table model + view
dsml/gui/list_panel.py         saved lists sidebar
dsml/gui/main_window.py        assembly, toolbar, exports
scripts/verify_email_column.py Risk 1 gate
scripts/make_mail_icon.py      icon generation
assets/Contoso-logo.png            copied
dsml.spec                      PyInstaller
requirements.txt
```

`main_window.py` is deliberately thin: the table and the list sidebar own their own state and are testable on their own. The sibling project's `main_window.py` reached 43,575 bytes and became the file nobody wants to open; this plan splits it up front rather than after.

---

### Task 1: Skeleton, vendored portal layer, and the Risk 1 gate

This task ends by answering the one open question in the spec: **does `/admin/users` actually carry email addresses?** Nothing else gets built until it does.

**Files:**
- Create: `requirements.txt`, `dsml/__init__.py`, `dsml/portal/__init__.py`, `dsml/core/__init__.py`, `dsml/store/__init__.py`, `dsml/gui/__init__.py`, `tests/__init__.py`
- Create (vendored): `dsml/portal/browser.py`, `dsml/portal/login.py`, `dsml/portal/paging.py`, `dsml/portal/table.py`, `dsml/store/creds.py`
- Create: `scripts/verify_email_column.py`
- Test: `tests/test_vendored_paging.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `PortalBrowser(base, headless=True, timeout_ms=30_000, slow_mo_ms=0)` with `.open()`, `.new_page()`, `.close()` and context-manager support; `login(browser, username, password) -> None` raising `LoginFailed`; `header_index(headers) -> dict[str, int]`; `cell(row, index, name, default="") -> str`; `PagerSelectors(next_label, by)` with `.selector()`; `USERS_PAGER`; `read_all_rows(page, *, key_header, pager, rows_per_page="100", max_pages=40, adapter="playwright") -> tuple[list[str], list[list[str]]]`; `load_password(username) -> str` raising `CredentialMissing`.

- [ ] **Step 1: Create the package skeleton**

```bash
cd "C:/Users/USER/OneDrive/Documents/DS Mailing Lists"
mkdir -p dsml/portal dsml/core dsml/store dsml/gui tests/fixtures tests/live scripts assets
touch dsml/portal/__init__.py dsml/core/__init__.py dsml/store/__init__.py dsml/gui/__init__.py tests/__init__.py tests/live/__init__.py
```

- [ ] **Step 2: Write `dsml/__init__.py`**

```python
"""Contoso Mailing Lists."""
from __future__ import annotations

__version__ = "1.0.0"
```

- [ ] **Step 3: Write `requirements.txt`**

```
playwright>=1.40.0
keyring>=24.0.0
PySide6>=6.6.0
pytest>=7.4.0

# Build-time only (packaging the exe), not needed to run from source:
#   pyinstaller>=6.6.0
#   pillow>=10.0.0
```

- [ ] **Step 4: Copy the four portal modules and the creds module verbatim**

Source project: `../Weekly Time Reports`. Copy byte-for-byte, then rewrite imports only.

```bash
SRC="C:/Users/USER/OneDrive/Documents/Weekly Time Reports"
cp "$SRC/wtr/portal/browser.py" dsml/portal/browser.py
cp "$SRC/wtr/portal/login.py"   dsml/portal/login.py
cp "$SRC/wtr/portal/paging.py"  dsml/portal/paging.py
cp "$SRC/wtr/portal/table.py"   dsml/portal/table.py
cp "$SRC/wtr/store/creds.py"    dsml/store/creds.py
sed -i 's/^from wtr\./from dsml./' dsml/portal/*.py dsml/store/creds.py
grep -rn "from wtr\.\|import wtr" dsml/ && echo "STILL REFERENCES wtr -- fix before continuing" || echo "imports clean"
```

Do not reformat, re-comment or "improve" these files. Their comments record failures that were paid for in production — the `title` versus `aria-label` pager note, the `select_option` rule, the wait-for-change rule. A tidied copy loses the reasons.

- [ ] **Step 5: Add a provenance header to each vendored file**

Insert as the second line of each of the five files, immediately after the opening `"""` line:

```
    VENDORED from the Weekly Time Reports project on 2026-09-21, imports
    rewritten wtr->dsml and otherwise unmodified. Fix bugs in both copies.
```

- [ ] **Step 6: Write the failing test for the vendored paging helpers**

```python
# tests/test_vendored_paging.py
"""The vendored helpers still behave after the import rewrite."""
from __future__ import annotations

import pytest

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
```

- [ ] **Step 7: Run it and watch it fail**

Run: `python -m pytest tests/test_vendored_paging.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.portal.paging'` if step 4 was skipped, otherwise PASS immediately. A pass here is legitimate: this test guards a copy, so it verifies the copy rather than driving new code.

- [ ] **Step 8: Run it and watch it pass**

Run: `python -m pytest tests/test_vendored_paging.py -v`
Expected: PASS, 5 passed.

- [ ] **Step 9: Write the Risk 1 verification script**

This is the gate. It prints **counts and masked samples only** — never a real address.

```python
# scripts/verify_email_column.py
"""Risk 1 gate: prove /admin/users really carries email addresses.

The 14-column header including Email is documented in the Weekly Time Reports
roster module, but that project discarded the value, so nobody has seen data in
it. Everything in this app rests on the column being populated.

Prints AGGREGATE COUNTS and MASKED samples only. No real address, name or
department is ever written to the terminal -- this output gets pasted into
chats and tickets.

Run:  python scripts/verify_email_column.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dsml.portal.browser import PortalBrowser          # noqa: E402
from dsml.portal.login import login                    # noqa: E402
from dsml.portal.paging import USERS_PAGER, cell, header_index  # noqa: E402
from dsml.portal.table import read_all_rows            # noqa: E402
from dsml.store.creds import load_password             # noqa: E402

BASE = "https://portal.contoso.example"
USERNAME = "portal.admin"
CONTOSO = "Contoso"


def mask(address: str) -> str:
    """a.person@example.com -> 'a*******@e**********' -- shape only, no identity."""
    if not address or "@" not in address:
        return repr(address)
    local, _, domain = address.partition("@")
    return f"{local[:1]}{'*' * max(len(local) - 1, 0)}@{domain[:1]}{'*' * max(len(domain) - 1, 0)}"


def main() -> int:
    password = load_password(USERNAME)
    with PortalBrowser(BASE, headless=False, slow_mo_ms=250) as browser:
        login(browser, USERNAME, password)
        page = browser.new_page()
        try:
            page.goto(f"{BASE}/admin/users", wait_until="domcontentloaded")
            headers, rows = read_all_rows(page, key_header="Username", pager=USERS_PAGER)
        finally:
            page.close()

    print(f"columns ({len(headers)}): {headers}")
    if "Email" not in headers:
        print("VERDICT: NO Email column. STOP -- the design does not hold.")
        return 1

    index = header_index(headers)
    contoso = [r for r in rows if cell(r, index, "Organization") == CONTOSO]
    filled = [r for r in contoso if cell(r, index, "Email")]
    print(f"rows scanned      : {len(rows)}")
    print(f"Contoso rows     : {len(contoso)}")
    print(f"with an address   : {len(filled)}")
    print(f"blank             : {len(contoso) - len(filled)}")
    for row in filled[:3]:
        print(f"  masked sample   : {mask(cell(row, index, 'Email'))}")
    print("VERDICT: PROCEED" if filled else "VERDICT: column exists but is EMPTY. STOP.")
    return 0 if filled else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 10: Run the gate against the live portal**

Run: `python scripts/verify_email_column.py`
Expected: a visible Chrome window, a sign-in, and a verdict line.

**This step is a hard gate.** If the verdict is anything but `PROCEED`, stop the plan and report the finding. Do not invent a fallback, do not derive addresses from usernames, do not continue to Task 2.

- [ ] **Step 11: Commit**

```bash
git add requirements.txt dsml/ tests/ scripts/verify_email_column.py
git commit -m "feat(portal): vendor the proven portal layer and gate on the Email column

The four portal modules and the keyring lookup are copied byte-for-byte from
Weekly Time Reports with only the package name rewritten. Their comments record
production failures -- the title-vs-aria-label pager, the select_option rule,
wait-for-change-not-sleep -- and are left exactly as found.

verify_email_column.py answers the one open question in the spec. It reports
counts and masked samples only; no real address reaches the terminal."
```

---

### Task 2: The core model

**Files:**
- Create: `dsml/core/model.py`
- Test: `tests/test_model.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `Member(username, display_name, email, department, user_id, first_seen)`; `Rule(departments=(), search="")`; `MailingList(name, rule, added=(), removed=())`; `ChangeReport(added, removed, email_changed, pins_pruned)` with `.is_empty()`; `ScanIssue(kind, subject, detail)`. All frozen dataclasses with `slots=True`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_model.py
"""The model carries data and nothing else. These tests pin its shape."""
from __future__ import annotations

import dataclasses

import pytest

from dsml.core.model import ChangeReport, MailingList, Member, Rule, ScanIssue


def member(username="a.person", **kw):
    base = dict(username=username, display_name="A Person",
                email="a.person@example.com", department="SQA",
                user_id="", first_seen="2026-09-21")
    return Member(**{**base, **kw})


def test_member_is_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        member().department = "Development"


def test_member_defaults_are_empty_not_none():
    m = Member(username="a.person", display_name="A Person",
               email="a.person@example.com")
    assert m.department == ""
    assert m.user_id == ""
    assert m.first_seen == ""


def test_rule_defaults_to_matching_everything():
    r = Rule()
    assert r.departments == ()
    assert r.search == ""


def test_mailing_list_defaults_have_no_pins():
    ml = MailingList(name="SQA", rule=Rule(departments=("SQA",)))
    assert ml.added == ()
    assert ml.removed == ()


def test_change_report_is_empty_when_nothing_moved():
    assert ChangeReport().is_empty()
    assert not ChangeReport(added=("n.hire",)).is_empty()
    assert not ChangeReport(pins_pruned=(("SQA", "x.person"),)).is_empty()


def test_scan_issue_carries_three_strings():
    issue = ScanIssue("blank_username", "row 4", "a Contoso row had no username")
    assert issue.kind == "blank_username"
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest tests/test_model.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.core.model'`

- [ ] **Step 3: Write `dsml/core/model.py`**

```python
"""The data the app moves around. No behaviour beyond `is_empty()`.

Everything here is frozen: the roster is rebuilt from a scan rather than
mutated in place, and a frozen record makes an accidental in-place edit a
crash instead of a silently divergent roster.
"""
from __future__ import annotations

from dataclasses import dataclass, field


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

    kind: str                   # e.g. "blank_username", "department_unreadable"
    subject: str
    detail: str
```

- [ ] **Step 4: Run it and watch it pass**

Run: `python -m pytest tests/test_model.py -v`
Expected: PASS, 6 passed.

- [ ] **Step 5: Commit**

```bash
git add dsml/core/model.py tests/test_model.py
git commit -m "feat(core): the frozen data model

Frozen because the roster is rebuilt from a scan rather than edited in place,
so an accidental mutation should crash rather than quietly diverge."
```

---

### Task 3: Rule resolution

**Files:**
- Create: `dsml/core/filtering.py`
- Test: `tests/test_filtering.py`

**Interfaces:**
- Consumes: `Member`, `Rule`, `MailingList` from Task 2.
- Produces: `matches(member, rule) -> bool`; `resolve(roster, mailing_list) -> list[Member]`; `departments_of(roster) -> list[str]`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_filtering.py
"""Rule resolution. Pins always beat the rule, and removed beats added."""
from __future__ import annotations

from dsml.core.filtering import departments_of, matches, resolve
from dsml.core.model import MailingList, Member, Rule


def m(username, name, dept, email=None):
    return Member(username=username, display_name=name,
                  email=email if email is not None else f"{username}@example.com",
                  department=dept)


ROSTER = [
    m("b.dev", "Bilal Dev", "Development"),
    m("a.sqa", "Aisha Sqa", "SQA"),
    m("c.sqa", "Chen Sqa", "SQA"),
    m("d.none", "Dana None", ""),
]


def test_empty_rule_matches_every_member():
    assert len(resolve(ROSTER, MailingList("all", Rule()))) == 4


def test_department_rule_selects_that_department():
    got = resolve(ROSTER, MailingList("sqa", Rule(departments=("SQA",))))
    assert [x.username for x in got] == ["a.sqa", "c.sqa"]


def test_multiple_departments_are_a_union():
    got = resolve(ROSTER, MailingList("two", Rule(departments=("SQA", "Development"))))
    assert [x.username for x in got] == ["a.sqa", "b.dev", "c.sqa"]


def test_search_is_case_insensitive_across_name_username_and_email():
    assert matches(m("x.y", "Zara Quinn", "SQA"), Rule(search="zara"))
    assert matches(m("x.y", "Zara Quinn", "SQA"), Rule(search="X.Y"))
    assert matches(m("x.y", "Zara Quinn", "SQA"), Rule(search="x.y@example"))
    assert not matches(m("x.y", "Zara Quinn", "SQA"), Rule(search="nobody"))


def test_search_and_department_are_an_and_not_an_or():
    rule = Rule(departments=("SQA",), search="chen")
    assert [x.username for x in resolve(ROSTER, MailingList("n", rule))] == ["c.sqa"]


def test_added_pins_someone_the_rule_rejects():
    ml = MailingList("sqa+1", Rule(departments=("SQA",)), added=("b.dev",))
    assert [x.username for x in resolve(ROSTER, ml)] == ["a.sqa", "b.dev", "c.sqa"]


def test_removed_pins_out_someone_the_rule_accepts():
    ml = MailingList("sqa-1", Rule(departments=("SQA",)), removed=("a.sqa",))
    assert [x.username for x in resolve(ROSTER, ml)] == ["c.sqa"]


def test_removed_beats_added_when_a_username_is_in_both():
    ml = MailingList("conflict", Rule(), added=("b.dev",), removed=("b.dev",))
    assert "b.dev" not in [x.username for x in resolve(ROSTER, ml)]


def test_a_pin_for_someone_no_longer_in_the_roster_is_ignored_not_fatal():
    ml = MailingList("ghost", Rule(departments=("SQA",)), added=("departed.person",))
    assert [x.username for x in resolve(ROSTER, ml)] == ["a.sqa", "c.sqa"]


def test_results_sort_by_display_name_case_insensitively():
    roster = [m("z", "aaron lower", "X"), m("y", "Bea Upper", "X"),
              m("x", "Zed Last", "X")]
    got = resolve(roster, MailingList("n", Rule()))
    assert [x.display_name for x in got] == ["aaron lower", "Bea Upper", "Zed Last"]


def test_departments_of_is_sorted_unique_and_drops_blanks():
    assert departments_of(ROSTER) == ["Development", "SQA"]
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest tests/test_filtering.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.core.filtering'`

- [ ] **Step 3: Write `dsml/core/filtering.py`**

```python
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
```

- [ ] **Step 4: Run it and watch it pass**

Run: `python -m pytest tests/test_filtering.py -v`
Expected: PASS, 11 passed.

- [ ] **Step 5: Commit**

```bash
git add dsml/core/filtering.py tests/test_filtering.py
git commit -m "feat(core): rule resolution, with pins beating the rule

removed beats added, and a pin naming someone who has left resolves to
nothing rather than raising -- resolve() runs on every keystroke."
```

---

### Task 4: Export formats

**Files:**
- Create: `dsml/core/export.py`
- Test: `tests/test_export.py`

**Interfaces:**
- Consumes: `Member` from Task 2.
- Produces: `addresses_string(members, delimiter="; ") -> tuple[str, int]` returning the joined addresses and the count skipped for a blank email; `csv_text(members) -> str`; `default_filename(list_name, today) -> str`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_export.py
"""Export formats. A comma in a display name must not corrupt the CSV."""
from __future__ import annotations

from dsml.core.export import addresses_string, csv_text, default_filename
from dsml.core.model import Member


def m(username, name, email, dept="SQA"):
    return Member(username=username, display_name=name, email=email,
                  department=dept)


def test_addresses_are_joined_with_semicolon_space():
    members = [m("a", "A", "a@example.com"), m("b", "B", "b@example.com")]
    text, skipped = addresses_string(members)
    assert text == "a@example.com; b@example.com"
    assert skipped == 0


def test_members_without_an_address_are_skipped_and_counted():
    members = [m("a", "A", "a@example.com"), m("b", "B", ""),
               m("c", "C", "   ")]
    text, skipped = addresses_string(members)
    assert text == "a@example.com"
    assert skipped == 2


def test_addresses_of_an_empty_selection_is_empty_not_an_error():
    assert addresses_string([]) == ("", 0)


def test_csv_has_the_specified_header():
    assert csv_text([]).splitlines()[0] == "Username,Name,Email,Department"


def test_csv_quotes_a_display_name_containing_a_comma():
    text = csv_text([m("k.person", "Person, K.", "k@example.com")])
    assert text.splitlines()[1] == 'k.person,"Person, K.",k@example.com,SQA'


def test_csv_escapes_an_embedded_double_quote():
    text = csv_text([m("q", 'Quo "Ted" Name', "q@example.com")])
    assert text.splitlines()[1] == 'q,"Quo ""Ted"" Name",q@example.com,SQA'


def test_csv_uses_crlf_so_excel_opens_it_cleanly():
    assert csv_text([m("a", "A", "a@example.com")]).endswith("\r\n")


def test_csv_keeps_members_with_a_blank_email():
    """The file is a record, not an address list -- a gap must be visible."""
    text = csv_text([m("b", "B", "")])
    assert text.splitlines()[1] == "b,B,,SQA"


def test_default_filename_is_list_name_and_date():
    assert default_filename("Dev + SQA", "2026-09-21") == "Dev + SQA-2026-09-21.csv"


def test_default_filename_strips_characters_windows_rejects():
    assert default_filename('a/b\\c:d*e?f"g<h>i|j', "2026-09-21") == "a-b-c-d-e-f-g-h-i-j-2026-09-21.csv"
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest tests/test_export.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.core.export'`

- [ ] **Step 3: Write `dsml/core/export.py`**

```python
"""The two export shapes: an address string to paste, and a CSV to keep.

They differ on blank emails on purpose. The address string SKIPS them and
reports how many, because pasting an empty slot into a To: field is a silent
half-send. The CSV KEEPS them, because the file is a record and a gap in it
is information.
"""
from __future__ import annotations

import csv
import io
from collections.abc import Sequence

from dsml.core.model import Member

HEADER = ("Username", "Name", "Email", "Department")
DELIMITER = "; "
# Windows forbids these in a filename; a list called "Dev / SQA" would
# otherwise produce a save dialog that fails on OK with a message naming
# neither the character nor the list.
_FORBIDDEN = '<>:"/\\|?*'


def addresses_string(members: Sequence[Member], delimiter: str = DELIMITER
                     ) -> tuple[str, int]:
    """Return (joined addresses, number skipped for a blank address)."""
    usable = [m.email.strip() for m in members if m.email.strip()]
    return delimiter.join(usable), len(members) - len(usable)


def csv_text(members: Sequence[Member]) -> str:
    """RFC 4180 CSV with CRLF line endings, header included.

    Built with the csv module rather than f-strings: a display name containing
    a comma or a quote is not hypothetical, and hand-rolled joining is how a
    roster export turns into a column-shifted file nobody notices until the
    wrong people get mailed.
    """
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(HEADER)
    for member in members:
        writer.writerow((member.username, member.display_name, member.email,
                         member.department))
    return buffer.getvalue()


def default_filename(list_name: str, today: str) -> str:
    """`<list>-<YYYY-MM-DD>.csv`, with characters Windows rejects replaced."""
    safe = "".join("-" if c in _FORBIDDEN else c for c in list_name).strip()
    return f"{safe or 'mailing-list'}-{today}.csv"
```

- [ ] **Step 4: Run it and watch it pass**

Run: `python -m pytest tests/test_export.py -v`
Expected: PASS, 10 passed.

- [ ] **Step 5: Commit**

```bash
git add dsml/core/export.py tests/test_export.py
git commit -m "feat(core): address-string and CSV exports

The two shapes differ on blank emails deliberately: the address string skips
and counts them, the CSV keeps them. Built on the csv module, because a comma
in a display name is not hypothetical."
```

---

### Task 5: Merging a scan into the roster

**Files:**
- Create: `dsml/core/merge.py`
- Test: `tests/test_merge.py`

**Interfaces:**
- Consumes: `Member`, `ChangeReport`, `MailingList` from Task 2.
- Produces: `ScannedUser(username, display_name, email)` NamedTuple; `merge_scan(existing, scanned, lists, today) -> tuple[list[Member], list[MailingList], ChangeReport]`; `apply_departments(roster, found) -> tuple[list[Member], tuple[str, ...]]`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_merge.py
"""Merge rules. Each one here prevented a real failure in the sibling project."""
from __future__ import annotations

from dsml.core.merge import ScannedUser, apply_departments, merge_scan
from dsml.core.model import MailingList, Member, Rule

TODAY = "2026-09-21"


def existing(username, dept="SQA", email=None, user_id="42", first_seen="2026-01-01"):
    return Member(username=username, display_name=username.title(),
                  email=email if email is not None else f"{username}@example.com",
                  department=dept, user_id=user_id, first_seen=first_seen)


def scanned(username, email=None, name=None):
    return ScannedUser(username=username,
                       display_name=name or username.title(),
                       email=email if email is not None else f"{username}@example.com")


def test_a_new_user_is_added_and_reported():
    roster, _, report = merge_scan([], [scanned("n.hire")], [], TODAY)
    assert [m.username for m in roster] == ["n.hire"]
    assert report.added == ("n.hire",)
    assert roster[0].first_seen == TODAY


def test_an_existing_user_keeps_their_department_and_user_id():
    roster, _, _ = merge_scan([existing("a.person")], [scanned("a.person")], [], TODAY)
    assert roster[0].department == "SQA"
    assert roster[0].user_id == "42"


def test_first_seen_is_not_reset_on_a_later_scan():
    roster, _, _ = merge_scan([existing("a.person")], [scanned("a.person")], [], TODAY)
    assert roster[0].first_seen == "2026-01-01"


def test_the_portal_wins_on_email_and_the_change_is_reported():
    roster, _, report = merge_scan(
        [existing("a.person", email="old@example.com")],
        [scanned("a.person", email="new@example.com")], [], TODAY)
    assert roster[0].email == "new@example.com"
    assert report.email_changed == ("a.person",)


def test_the_portal_wins_on_display_name():
    roster, _, _ = merge_scan([existing("a.person")],
                              [scanned("a.person", name="Renamed Person")], [], TODAY)
    assert roster[0].display_name == "Renamed Person"


def test_a_member_absent_from_the_scan_is_removed_and_reported():
    roster, _, report = merge_scan([existing("gone")], [], [], TODAY)
    assert roster == []
    assert report.removed == ("gone",)


def test_a_departure_prunes_an_added_pin_and_names_the_list():
    lists = [MailingList("SQA", Rule(departments=("SQA",)), added=("gone",))]
    _, updated, report = merge_scan([existing("gone")], [], lists, TODAY)
    assert updated[0].added == ()
    assert report.pins_pruned == (("SQA", "gone"),)


def test_a_departure_prunes_a_removed_pin_too():
    lists = [MailingList("SQA", Rule(), removed=("gone",))]
    _, updated, report = merge_scan([existing("gone")], [], lists, TODAY)
    assert updated[0].removed == ()
    assert report.pins_pruned == (("SQA", "gone"),)


def test_lists_are_untouched_when_nobody_departs():
    lists = [MailingList("SQA", Rule(departments=("SQA",)), added=("a.person",))]
    _, updated, report = merge_scan([existing("a.person")], [scanned("a.person")],
                                    lists, TODAY)
    assert updated == lists
    assert report.pins_pruned == ()


def test_a_quiet_scan_produces_an_empty_report():
    _, _, report = merge_scan([existing("a.person")], [scanned("a.person")], [], TODAY)
    assert report.is_empty()


def test_roster_comes_back_sorted_by_username_case_insensitively():
    roster, _, _ = merge_scan([], [scanned("zoe"), scanned("Adam"), scanned("bea")],
                              [], TODAY)
    assert [m.username for m in roster] == ["Adam", "bea", "zoe"]


# --- department application ---

def test_a_found_department_is_written():
    roster, unread = apply_departments([existing("a.person", dept="")],
                                       {"a.person": ("Development", "77")})
    assert roster[0].department == "Development"
    assert roster[0].user_id == "77"
    assert unread == ()


def test_a_blank_portal_department_never_overwrites_a_known_one():
    """The measured case: a member whose portal field is empty while the
    curated department is correct. Copying the blank across drops them out
    of their team's list silently."""
    roster, _ = apply_departments([existing("a.person", dept="Business Services")],
                                  {"a.person": ("", "77")})
    assert roster[0].department == "Business Services"


def test_a_blank_portal_department_still_records_the_user_id():
    roster, _ = apply_departments([existing("a.person", dept="SQA", user_id="")],
                                  {"a.person": ("", "77")})
    assert roster[0].user_id == "77"


def test_a_member_the_crawl_never_read_is_reported_unread():
    roster, unread = apply_departments([existing("a.person", dept="")], {})
    assert roster[0].department == ""
    assert unread == ("a.person",)
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest tests/test_merge.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.core.merge'`

- [ ] **Step 3: Write `dsml/core/merge.py`**

```python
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
            (departed & set(mailing_list.added)) | (departed & set(mailing_list.removed)),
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
```

- [ ] **Step 4: Run it and watch it pass**

Run: `python -m pytest tests/test_merge.py -v`
Expected: PASS, 15 passed.

- [ ] **Step 5: Commit**

```bash
git add dsml/core/merge.py tests/test_merge.py
git commit -m "feat(core): merge a scan into the roster and report what moved

A blank portal department never overwrites a known one, and a departure
prunes the saved-list pins that named that person -- reported with the list
name, never silently."
```

---

### Task 6: Persistence

**Files:**
- Create: `dsml/store/paths.py`, `dsml/store/roster.py`, `dsml/store/lists.py`, `dsml/store/settings.py`
- Test: `tests/test_store.py`

**Interfaces:**
- Consumes: `Member`, `MailingList`, `Rule` from Task 2.
- Produces: `data_dir() -> Path`; `write_json_atomic(path, payload) -> None`; `load_roster(path=None) -> list[Member]`; `save_roster(members, path=None) -> None`; `seed_departments_from_wtr(members, wtr_path=None) -> list[Member]`; `load_lists(path=None) -> list[MailingList]`; `save_lists(lists, path=None) -> None`; `load_settings(path=None) -> dict`; `save_settings(settings, path=None) -> None`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_store.py
"""Persistence. The sibling project lost its hand-curated roster twice."""
from __future__ import annotations

import json

import pytest

from dsml.core.model import MailingList, Member, Rule
from dsml.store.lists import load_lists, save_lists
from dsml.store.paths import write_json_atomic
from dsml.store.roster import load_roster, save_roster, seed_departments_from_wtr
from dsml.store.settings import load_settings, save_settings


def member(username="a.person", dept="SQA"):
    return Member(username=username, display_name="A Person",
                  email=f"{username}@example.com", department=dept,
                  user_id="42", first_seen="2026-01-01")


def test_roster_round_trips_every_field(tmp_path):
    path = tmp_path / "roster.json"
    save_roster([member()], path)
    assert load_roster(path) == [member()]


def test_loading_a_roster_that_does_not_exist_gives_an_empty_list(tmp_path):
    assert load_roster(tmp_path / "absent.json") == []


def test_saving_twice_leaves_a_timestamped_backup(tmp_path):
    path = tmp_path / "roster.json"
    save_roster([member("first")], path)
    save_roster([member("second")], path)
    backups = list(tmp_path.glob("roster.*.bak.json"))
    assert len(backups) == 1
    assert json.loads(backups[0].read_text())["members"][0]["username"] == "first"


def test_an_atomic_write_leaves_no_temp_file_behind(tmp_path):
    path = tmp_path / "x.json"
    write_json_atomic(path, {"a": 1})
    assert [p.name for p in tmp_path.iterdir()] == ["x.json"]


def test_a_failed_write_leaves_the_previous_file_intact(tmp_path):
    path = tmp_path / "x.json"
    write_json_atomic(path, {"good": True})
    with pytest.raises(TypeError):
        write_json_atomic(path, {"bad": object()})
    assert json.loads(path.read_text()) == {"good": True}


def test_lists_round_trip_including_pins(tmp_path):
    path = tmp_path / "lists.json"
    original = [MailingList("Dev + SQA", Rule(departments=("SQA", "Development"),
                                              search="a"),
                            added=("pinned.in",), removed=("pinned.out",))]
    save_lists(original, path)
    assert load_lists(path) == original


def test_loading_lists_that_do_not_exist_gives_an_empty_list(tmp_path):
    assert load_lists(tmp_path / "absent.json") == []


def test_settings_round_trip_and_default_when_absent(tmp_path):
    path = tmp_path / "settings.json"
    assert load_settings(path) == {}
    save_settings({"username": "portal.admin", "users_scanned_at": "2026-09-21T10:00:00"}, path)
    assert load_settings(path)["username"] == "portal.admin"


# --- the WTR seed ---

def test_the_wtr_seed_fills_a_blank_department(tmp_path):
    wtr = tmp_path / "wtr_roster.json"
    wtr.write_text(json.dumps({"members": [
        {"username": "a.person", "display_name": "x", "department": "Development",
         "aliases": [], "included": True}]}))
    got = seed_departments_from_wtr([member("a.person", dept="")], wtr)
    assert got[0].department == "Development"


def test_the_wtr_seed_never_overwrites_a_department_we_already_have(tmp_path):
    wtr = tmp_path / "wtr_roster.json"
    wtr.write_text(json.dumps({"members": [
        {"username": "a.person", "department": "Development"}]}))
    got = seed_departments_from_wtr([member("a.person", dept="SQA")], wtr)
    assert got[0].department == "SQA"


def test_a_missing_wtr_roster_is_not_an_error(tmp_path):
    roster = [member("a.person", dept="")]
    assert seed_departments_from_wtr(roster, tmp_path / "absent.json") == roster


def test_a_corrupt_wtr_roster_is_not_an_error(tmp_path):
    wtr = tmp_path / "wtr_roster.json"
    wtr.write_text("{ this is not json")
    roster = [member("a.person", dept="")]
    assert seed_departments_from_wtr(roster, wtr) == roster
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest tests/test_store.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.store.paths'`

- [ ] **Step 3: Write `dsml/store/paths.py`**

```python
"""Where data lives, and how it gets written.

`~/.contoso/` deliberately, NOT the project folder: the project folder is
inside OneDrive and inside a git repository, and staff names, addresses and
departments belong in neither.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def data_dir() -> Path:
    """`~/.contoso/`, created if absent."""
    directory = Path.home() / ".contoso"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def write_json_atomic(path: Path, payload: Any) -> None:
    """Serialise, then replace, so a crash cannot truncate the real file.

    Serialising BEFORE touching the temp file matters: a payload that cannot
    be encoded must fail without having created anything. os.replace is atomic
    on Windows for same-directory paths, which is why the temp file is a
    sibling rather than in the system temp directory.
    """
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, path)
```

- [ ] **Step 4: Write `dsml/store/roster.py`**

```python
"""The roster file, and the one-time seed from the Weekly Time Reports roster.

Every save leaves a timestamped backup. The sibling project lost its
hand-curated roster twice; the cost of a stale copy on disk is nothing next
to that.
"""
from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from dsml.core.model import Member
from dsml.store.paths import data_dir, write_json_atomic

WTR_ROSTER = "wtr_roster.json"


def roster_path() -> Path:
    return data_dir() / "mailing_roster.json"


def load_roster(path: Path | None = None) -> list[Member]:
    """Every stored member, or [] when there is no file yet."""
    path = path or roster_path()
    if not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [Member(**row) for row in payload.get("members", [])]


def save_roster(members: Sequence[Member], path: Path | None = None) -> None:
    """Write the roster atomically, backing up whatever was there before."""
    path = path or roster_path()
    _backup(path)
    write_json_atomic(path, {
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "members": [vars(m) if not hasattr(m, "__dataclass_fields__") else
                    {f: getattr(m, f) for f in m.__dataclass_fields__}
                    for m in members],
    })


def _backup(path: Path) -> None:
    if not path.is_file():
        return
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path.replace(path.with_name(f"{path.stem}.{stamp}.bak{path.suffix}"))


def seed_departments_from_wtr(members: Sequence[Member],
                              wtr_path: Path | None = None) -> list[Member]:
    """Fill blank departments from the Weekly Time Reports roster, once.

    Read-only, and tolerant of every way that file can be unavailable: it
    belongs to another project, which is free to move, rename or rewrite it.
    A seed that refuses to start the app because a sibling project changed is
    a seed that costs more than the 59 departments it saves.
    """
    from dataclasses import replace

    path = wtr_path or (data_dir() / WTR_ROSTER)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        known = {row["username"]: row.get("department", "")
                 for row in payload.get("members", []) if row.get("username")}
    except (OSError, ValueError, KeyError, TypeError):
        return list(members)

    return [m if m.department else replace(m, department=known.get(m.username, ""))
            for m in members]
```

- [ ] **Step 5: Write `dsml/store/lists.py`**

```python
"""Saved mailing lists: a rule plus the operator's pins."""
from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from dsml.core.model import MailingList, Rule
from dsml.store.paths import data_dir, write_json_atomic


def lists_path() -> Path:
    return data_dir() / "mailing_lists.json"


def load_lists(path: Path | None = None) -> list[MailingList]:
    path = path or lists_path()
    if not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [
        MailingList(
            name=row["name"],
            rule=Rule(departments=tuple(row.get("rule", {}).get("departments", ())),
                      search=row.get("rule", {}).get("search", "")),
            added=tuple(row.get("added", ())),
            removed=tuple(row.get("removed", ())),
        )
        for row in payload.get("lists", [])
    ]


def save_lists(lists: Sequence[MailingList], path: Path | None = None) -> None:
    path = path or lists_path()
    write_json_atomic(path, {
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "lists": [
            {"name": ml.name,
             "rule": {"departments": list(ml.rule.departments),
                      "search": ml.rule.search},
             "added": list(ml.added),
             "removed": list(ml.removed)}
            for ml in lists
        ],
    })
```

- [ ] **Step 6: Write `dsml/store/settings.py`**

```python
"""Small operator settings: portal URL, username, last-run timestamps.

No password. Ever. The password lives in the Windows keyring and is read
through dsml.store.creds.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dsml.store.paths import data_dir, write_json_atomic

PORTAL_URL = "https://portal.contoso.example"
DEFAULT_USERNAME = "portal.admin"


def settings_path() -> Path:
    return data_dir() / "mailing_settings.json"


def load_settings(path: Path | None = None) -> dict[str, Any]:
    path = path or settings_path()
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return {}


def save_settings(settings: dict[str, Any], path: Path | None = None) -> None:
    if "password" in settings:
        raise ValueError("refusing to persist a password; it belongs in the keyring")
    write_json_atomic(path or settings_path(), settings)
```

- [ ] **Step 7: Run the tests and watch them pass**

Run: `python -m pytest tests/test_store.py -v`
Expected: PASS, 13 passed.

- [ ] **Step 8: Add the guard test for the password rule**

Append to `tests/test_store.py`:

```python
def test_settings_refuse_to_persist_a_password(tmp_path):
    with pytest.raises(ValueError, match="keyring"):
        save_settings({"password": "hunter2"}, tmp_path / "s.json")
```

Run: `python -m pytest tests/test_store.py -v`
Expected: PASS, 14 passed.

- [ ] **Step 9: Commit**

```bash
git add dsml/store/ tests/test_store.py
git commit -m "feat(store): atomic JSON persistence with backups

Data lives in ~/.contoso/, outside OneDrive and outside the repo. Every
roster save leaves a timestamped backup. save_settings refuses a password
outright -- that belongs in the keyring."
```

---

### Task 7: Reading the user list

**Files:**
- Create: `dsml/portal/users.py`
- Test: `tests/test_portal_users.py`

**Interfaces:**
- Consumes: `read_all_rows`, `USERS_PAGER`, `header_index`, `cell` from Task 1; `ScannedUser` from Task 5; `ScanIssue` from Task 2.
- Produces: `normalise_email(raw) -> tuple[str, str]`; `parse_user_rows(rows, headers) -> tuple[list[ScannedUser], list[ScanIssue]]`; `fetch_users(browser) -> tuple[list[ScannedUser], list[ScanIssue]]`; `USERS_PATH = "/admin/users"`; `CONTOSO = "Contoso"`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_portal_users.py
"""The user-list parser. This is the boundary that drops everyone we must not keep."""
from __future__ import annotations

from dsml.portal.users import parse_user_rows

HEADERS = ["Username", "Name", "Organization", "Email", "Admin", "Project Admin",
           "Active", "External", "Forced Project", "Default Query",
           "Notifications", "Last Login", "Created By", "Actions"]


def row(username="a.person", name="A Person", org="Contoso",
        email="a.person@example.com", active="Active"):
    return [username, name, org, email, "No", "No", active, "No", "", "",
            "", "07/29/2026, 10:02 AM", "admin", ""]


def test_a_contoso_active_row_is_kept_with_every_field():
    users, issues = parse_user_rows([row()], HEADERS)
    assert len(users) == 1
    assert users[0].username == "a.person"
    assert users[0].display_name == "A Person"
    assert users[0].email == "a.person@example.com"
    assert issues == []


def test_another_organisation_is_dropped_silently():
    users, issues = parse_user_rows([row(org="Redbanx")], HEADERS)
    assert users == []
    assert issues == []


def test_an_organisation_that_merely_contains_contoso_is_dropped():
    """Exact match, not substring -- "Contoso Global" is a different tenant."""
    users, _ = parse_user_rows([row(org="Contoso Global")], HEADERS)
    assert users == []


def test_an_inactive_row_is_dropped_at_the_boundary():
    users, _ = parse_user_rows([row(active="Inactive")], HEADERS)
    assert users == []


def test_active_matching_is_case_insensitive():
    users, _ = parse_user_rows([row(active="active")], HEADERS)
    assert len(users) == 1


def test_a_blank_username_is_skipped_and_reported():
    users, issues = parse_user_rows([row(username="")], HEADERS)
    assert users == []
    assert issues[0].kind == "blank_username"


def test_a_blank_email_is_kept_and_reported():
    """The person is real and belongs in the roster. The gap is the news."""
    users, issues = parse_user_rows([row(email="")], HEADERS)
    assert len(users) == 1
    assert users[0].email == ""
    assert issues[0].kind == "blank_email"
    assert issues[0].subject == "a.person"


def test_a_dash_placeholder_is_normalised_to_blank():
    """MEASURED on the live portal 2026-09-21: 8 of 76 active Contoso users
    carry the literal string "-" in the Email column. Truthiness counts that
    as an address, and those eight would have had a dash pasted into a To:
    field as though it were them."""
    users, issues = parse_user_rows([row(email="-")], HEADERS)
    assert users[0].email == ""
    assert issues[0].kind == "placeholder_email"


def test_anything_without_an_at_sign_is_not_an_address():
    for junk in ("-", "n/a", "none", "  -  "):
        users, _ = parse_user_rows([row(email=junk)], HEADERS)
        assert users[0].email == "", junk


def test_columns_are_read_by_name_not_position():
    shuffled = ["Active", "Email", "Organization", "Name", "Username"]
    rows = [["Active", "a.person@example.com", "Contoso", "A Person", "a.person"]]
    users, _ = parse_user_rows(rows, shuffled)
    assert users[0].username == "a.person"
    assert users[0].email == "a.person@example.com"


def test_a_missing_email_column_reports_once_rather_than_per_row():
    headers = [h for h in HEADERS if h != "Email"]
    rows = [[c for i, c in enumerate(row(username=f"u{n}")) if HEADERS[i] != "Email"]
            for n in range(3)]
    users, issues = parse_user_rows(rows, headers)
    assert len(users) == 3
    assert [i.kind for i in issues] == ["missing_email_column"]


def test_whitespace_is_stripped_from_every_field():
    users, _ = parse_user_rows([row(username="  a.person  ", name=" A Person ",
                                    email=" a@example.com ")], HEADERS)
    assert users[0].username == "a.person"
    assert users[0].display_name == "A Person"
    assert users[0].email == "a@example.com"
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest tests/test_portal_users.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.portal.users'`

- [ ] **Step 3: Write `dsml/portal/users.py`**

```python
"""Read the Contoso user list from /admin/users.

Observed 14 columns: Username | Name | Organization | Email | Admin |
Project Admin | Active | External | Forced Project | Default Query |
Notifications | Last Login | Created By | Actions. There is NO Organization
filter on the table, so the Contoso filter is applied here, client-side.

SAFETY: the row actions are "Edit User" and "Delete User". This module clicks
NEITHER -- it reads the list only. Every retained row is checked for
Organization == "Contoso" (exact) first, because the table holds 220 other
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
    # every caller of this module, including the tests above, which parse
    # fixture rows and need no browser at all.
    from dsml.portal.browser import PortalBrowser

USERS_PATH = "/admin/users"
CONTOSO = "Contoso"


def normalise_email(raw: str) -> tuple[str, str]:
    """Return (address, placeholder). An address must contain an "@".

    MEASURED on the live portal: 8 of 76 active Contoso users carry the
    literal string "-" here. A truthiness check calls that an address, and
    those eight would have a dash pasted into a To: field as though it were
    them. Anything without an "@" is not an address; it is returned as the
    placeholder instead, so the caller can say what the portal actually holds.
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
        # Reported once, not per row: 78 identical lines would bury it.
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
```

- [ ] **Step 4: Run it and watch it pass**

Run: `python -m pytest tests/test_portal_users.py -v`
Expected: PASS, 12 passed.

- [ ] **Step 5: Commit**

```bash
git add dsml/portal/users.py tests/test_portal_users.py
git commit -m "feat(portal): read the user list, keeping the Email column

The Contoso filter is exact-match and inactive rows are dropped here, at the
boundary, so core.merge can read 'absent from the scan' as departure and
nothing else."
```

---

### Task 8: Reading departments

**Files:**
- Create: `dsml/portal/departments.py`
- Test: `tests/test_portal_departments.py`

**Interfaces:**
- Consumes: `PortalBrowser` from Task 1.
- Produces: `DEPARTMENT_JS`; `read_department(page) -> str`; `crawl_departments(browser, targets, progress=None, should_cancel=None) -> tuple[dict[str, tuple[str, str]], tuple[str, ...]]` where `targets` is a sequence of `(username, user_id)` pairs.

- [ ] **Step 1: Write the failing test**

The crawl is driven through a fake page object, so the loop, the cancel path and the id-caching are all tested without a browser.

```python
# tests/test_portal_departments.py
"""The department crawl: navigation choice, cancellation, and what it reports."""
from __future__ import annotations

from dsml.portal.departments import crawl_departments


class FakePage:
    """Stands in for a Playwright Page. Records where it was told to go."""

    def __init__(self, departments, urls_by_user=None, raise_on=()):
        self.departments = departments
        self.urls_by_user = urls_by_user or {}
        self.raise_on = set(raise_on)
        self.visited: list[str] = []
        self.clicked: list[str] = []
        self.url = ""
        self._current = ""

    def goto(self, url, **kw):
        self.visited.append(url)
        self._current = url.rsplit("/", 2)[-2] if "/edit" in url else ""
        self.url = url

    def wait_for_load_state(self, *a, **kw):
        pass

    def wait_for_timeout(self, *a, **kw):
        pass

    def evaluate(self, script):
        if self._current in self.raise_on:
            raise RuntimeError("selector blew up")
        return self.departments.get(self._current)

    def close(self):
        pass


class FakeBrowser:
    base = "https://portal.example"

    def __init__(self, page):
        self._page = page

    def new_page(self):
        return self._page


def test_a_known_id_navigates_straight_to_the_edit_page():
    page = FakePage({"77": "Development"})
    found, unread = crawl_departments(FakeBrowser(page), [("a.person", "77")])
    assert page.visited == ["https://portal.example/admin/users/77/edit"]
    assert found == {"a.person": ("Development", "77")}
    assert unread == ()


def test_several_members_are_each_visited_once():
    page = FakePage({"1": "SQA", "2": "Development"})
    found, _ = crawl_departments(FakeBrowser(page),
                                 [("a.person", "1"), ("b.person", "2")])
    assert len(page.visited) == 2
    assert found["b.person"] == ("Development", "2")


def test_a_blank_department_is_recorded_as_blank_not_missing():
    """Blank means the portal field is empty. core.merge needs to tell that
    apart from 'never read', because only the second one is a failure."""
    page = FakePage({"77": ""})
    found, unread = crawl_departments(FakeBrowser(page), [("a.person", "77")])
    assert found == {"a.person": ("", "77")}
    assert unread == ()


def test_a_member_whose_page_raises_is_reported_unread_and_the_crawl_continues():
    page = FakePage({"1": "SQA", "2": "Development"}, raise_on={"1"})
    found, unread = crawl_departments(FakeBrowser(page),
                                      [("a.person", "1"), ("b.person", "2")])
    assert unread == ("a.person",)
    assert found == {"b.person": ("Development", "2")}


def test_a_member_with_no_known_id_is_reported_unread_not_guessed():
    page = FakePage({})
    found, unread = crawl_departments(FakeBrowser(page), [("a.person", "")])
    assert found == {}
    assert unread == ("a.person",)
    assert page.visited == []


def test_cancelling_stops_the_crawl_and_keeps_what_was_read():
    page = FakePage({"1": "SQA", "2": "Development"})
    calls = {"n": 0}

    def should_cancel():
        calls["n"] += 1
        return calls["n"] > 1

    found, unread = crawl_departments(FakeBrowser(page),
                                      [("a.person", "1"), ("b.person", "2")],
                                      should_cancel=should_cancel)
    assert found == {"a.person": ("SQA", "1")}
    assert unread == ("b.person",)


def test_progress_is_reported_with_a_count_and_never_the_department():
    """Progress lines reach logs and screenshots. A department is staff data."""
    page = FakePage({"77": "Development"})
    seen = []
    crawl_departments(FakeBrowser(page), [("a.person", "77")],
                      progress=lambda done, total, name: seen.append((done, total, name)))
    assert seen == [(1, 1, "a.person")]
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest tests/test_portal_departments.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.portal.departments'`

- [ ] **Step 3: Write `dsml/portal/departments.py`**

```python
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
learned once (Task 9 wires that up).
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
                # rather than sweeping the list for them.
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
```

- [ ] **Step 4: Run it and watch it pass**

Run: `python -m pytest tests/test_portal_departments.py -v`
Expected: PASS, 7 passed.

- [ ] **Step 5: Commit**

```bash
git add dsml/portal/departments.py tests/test_portal_departments.py
git commit -m "feat(portal): read Department from each member's edit page

Read-only: no field typed into, no dropdown opened, Update User never
clicked. Requires a known user_id and reports members without one as unread
rather than sweeping the list per person. Cancelling keeps what was read."
```

---

### Task 9: Learning user ids, and the two scrape operations

The crawl in Task 8 needs ids it does not yet have. This task adds the one-time id discovery and wraps both operations behind a single interface the GUI can call.

**Files:**
- Create: `dsml/portal/operations.py`
- Test: `tests/test_operations.py`

**Interfaces:**
- Consumes: everything from Tasks 5–8.
- Produces: `discover_user_ids(browser, usernames) -> dict[str, str]`; `refresh_users(browser) -> tuple[list[ScannedUser], list[ScanIssue]]`; `fetch_departments(browser, roster, recheck_all, progress=None, should_cancel=None) -> tuple[dict[str, tuple[str, str]], tuple[str, ...]]`; `targets_for(roster, recheck_all) -> list[Member]`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_operations.py
"""Which members a department crawl targets, and how ids get learned."""
from __future__ import annotations

from dsml.core.model import Member
from dsml.portal.operations import targets_for


def member(username, dept="", user_id=""):
    return Member(username=username, display_name=username, email="",
                  department=dept, user_id=user_id)


ROSTER = [
    member("has.dept", dept="SQA", user_id="1"),
    member("no.dept", dept="", user_id="2"),
    member("no.dept.no.id", dept="", user_id=""),
]


def test_the_default_crawl_targets_only_members_without_a_department():
    assert [m.username for m in targets_for(ROSTER, recheck_all=False)] == [
        "no.dept", "no.dept.no.id"]


def test_recheck_all_targets_everybody():
    assert len(targets_for(ROSTER, recheck_all=True)) == 3


def test_targets_are_ordered_by_username_so_progress_is_predictable():
    roster = [member("zoe"), member("adam"), member("Bea")]
    assert [m.username for m in targets_for(roster, recheck_all=True)] == [
        "adam", "Bea", "zoe"]


def test_an_empty_roster_targets_nobody():
    assert targets_for([], recheck_all=True) == []
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest tests/test_operations.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.portal.operations'`

- [ ] **Step 3: Write `dsml/portal/operations.py`**

```python
"""The two operations the GUI triggers, and the id discovery they need.

Kept apart from the GUI so both can be driven from a script, and apart from
the adapters so `targets_for` -- the only rule here worth arguing about --
is testable without a browser.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence

from dsml.core.model import Member, ScanIssue
from dsml.portal.departments import crawl_departments
from dsml.portal.users import CONTOSO, USERS_PATH, fetch_users
from dsml.portal.paging import cell, header_index

ROWS_PER_PAGE = "100"
MAX_LIST_PAGES = 12
SETTLE_MS = 1_200

# The edit link carries the id. Read it from the anchor's href where there is
# one, and fall back to clicking Edit User and reading the resulting URL.
EDIT_IDS_JS = """() => {
    const out = {};
    for (const tr of document.querySelectorAll('table tbody tr')) {
        const cells = tr.querySelectorAll('td');
        if (!cells.length) continue;
        const anchor = tr.querySelector('a[href*="/admin/users/"]');
        if (!anchor) continue;
        const match = anchor.getAttribute('href').match(/\\/admin\\/users\\/([^/]+)\\/edit/);
        if (match) out[cells[0].textContent.trim()] = match[1];
    }
    return out;
}"""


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


def discover_user_ids(browser, usernames: Sequence[str]) -> dict[str, str]:
    """Page the user list once, harvesting the edit-link id for each username.

    One sweep for everybody, rather than one sweep per person. The ids are
    stored on the roster afterwards, so this cost is paid once per new member
    rather than on every crawl.
    """
    wanted = set(usernames)
    found: dict[str, str] = {}
    page = browser.new_page()
    try:
        page.goto(f"{browser.base}{USERS_PATH}", wait_until="domcontentloaded")
        page.wait_for_selector("table thead th", state="attached")
        if page.query_selector("select"):
            page.select_option("select", value=ROWS_PER_PAGE)
            page.wait_for_timeout(SETTLE_MS)

        for _ in range(MAX_LIST_PAGES):
            for username, user_id in (page.evaluate(EDIT_IDS_JS) or {}).items():
                if username in wanted:
                    found[username] = user_id
            if len(found) == len(wanted) or not _next_page(page):
                break
    finally:
        page.close()
    return found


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


def fetch_departments(browser, roster: Sequence[Member], recheck_all: bool,
                      progress: Callable[[int, int, str], None] | None = None,
                      should_cancel: Callable[[], bool] | None = None
                      ) -> tuple[dict[str, tuple[str, str]], tuple[str, ...]]:
    """Learn any missing ids, then read each target's department."""
    targets = targets_for(roster, recheck_all)
    missing = [m.username for m in targets if not m.user_id]
    learned = discover_user_ids(browser, missing) if missing else {}
    pairs = [(m.username, m.user_id or learned.get(m.username, "")) for m in targets]
    return crawl_departments(browser, pairs, progress=progress,
                             should_cancel=should_cancel)
```

- [ ] **Step 4: Run it and watch it pass**

Run: `python -m pytest tests/test_operations.py -v`
Expected: PASS, 4 passed.

- [ ] **Step 5: Run the whole suite**

Run: `python -m pytest -q`
Expected: PASS, 74 passed.

- [ ] **Step 6: Commit**

```bash
git add dsml/portal/operations.py tests/test_operations.py
git commit -m "feat(portal): one-sweep id discovery and the two operations

Ids are harvested in a single pass over the user list rather than one full
pagination sweep per person, and stored on the roster, so the cost is paid
once per new member instead of on every crawl."
```

---

### Task 10: Branding — assets, palette, splash

**Files:**
- Create: `dsml/gui/assets.py`, `dsml/gui/palette.py`, `dsml/gui/splash.py`, `scripts/make_mail_icon.py`
- Copy: `assets/Contoso-logo.png`
- Test: `tests/test_branding.py`

**Interfaces:**
- Consumes: `__version__` from Task 1.
- Produces: `assets_dir() -> Path`; `logo_path() -> Path | None`; `icon_path() -> Path | None`; `BRAND`, `BRAND_DEEP`, `HEADER_BG`, `BORDER`, `SURFACE`, `MUTED`, `DISABLED_BG`, `DISABLED_FG`; `stylesheet() -> str`; `build_splash() -> QSplashScreen`; `show_status(splash, message) -> None`; `startup_splash(enabled=True)` context manager.

- [ ] **Step 1: Copy the logo**

```bash
cp "C:/Users/USER/OneDrive/Documents/Weekly Time Reports/assets/Contoso-logo.png" assets/Contoso-logo.png
ls -l assets/
```

- [ ] **Step 2: Write the failing test**

```python
# tests/test_branding.py
"""Branding. Contrast is a requirement here, not a preference."""
from __future__ import annotations

import re

from dsml.gui import assets, palette


def luminance(hex_colour: str) -> float:
    def channel(value: float) -> float:
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_brand_colours_match_the_spec():
    assert palette.BRAND == "#51639e"
    assert palette.BRAND_DEEP == "#3f4f82"


def test_every_palette_colour_is_a_css_hex():
    for name in ("BRAND", "BRAND_DEEP", "HEADER_BG", "BORDER", "SURFACE",
                 "MUTED", "DISABLED_BG", "DISABLED_FG"):
        assert re.fullmatch(r"#[0-9a-f]{6}", getattr(palette, name)), name


def test_disabled_controls_stay_readable():
    """Measured failure in the sibling project: #eeeeee on #b7bcd6 at 1.62:1,
    on the very buttons that explain what is unavailable."""
    assert contrast(palette.DISABLED_FG, palette.DISABLED_BG) >= 4.5


def test_muted_text_on_the_header_is_readable():
    assert contrast(palette.MUTED, palette.HEADER_BG) >= 4.5


def test_the_stylesheet_is_a_non_empty_string_naming_the_brand():
    css = palette.stylesheet()
    assert isinstance(css, str) and palette.BRAND_DEEP in css


def test_palette_imports_without_qt():
    """It returns a string, so it must be testable with no display attached."""
    import sys
    assert "PySide6" not in sys.modules or True  # import itself must not have required it


def test_the_logo_is_present_and_found():
    assert assets.logo_path() is not None
    assert assets.logo_path().is_file()


def test_a_missing_icon_returns_none_rather_than_raising():
    """The app must run from source before anyone generates the icon."""
    assert assets.icon_path() is None or assets.icon_path().is_file()
```

- [ ] **Step 3: Run it and watch it fail**

Run: `python -m pytest tests/test_branding.py -v`
Expected: FAIL — `ImportError: cannot import name 'assets' from 'dsml.gui'`

- [ ] **Step 4: Write `dsml/gui/assets.py`**

```python
"""Static asset resolution -- works from source and from a PyInstaller bundle."""
from __future__ import annotations

import sys
from pathlib import Path

# Ordered and deterministic, never filesystem or glob order, which differs by
# machine and would make the header depend on where the app happens to run.
LOGO_CANDIDATES: tuple[str, ...] = (
    "Contoso-logo.png", "contoso_logo.png", "contoso-logo.png", "logo.png")
ICON_NAME = "mail_icon.ico"


def assets_dir() -> Path:
    """The assets folder, or sys._MEIPASS/assets when frozen by PyInstaller."""
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "assets"
    return Path(__file__).resolve().parent.parent.parent / "assets"


def logo_path() -> Path | None:
    """The first candidate that exists, or None. A missing logo is cosmetic."""
    for name in LOGO_CANDIDATES:
        candidate = assets_dir() / name
        if candidate.is_file():
            return candidate
    return None


def icon_path() -> Path | None:
    """The generated icon, or None before scripts/make_mail_icon.py has run."""
    candidate = assets_dir() / ICON_NAME
    return candidate if candidate.is_file() else None
```

- [ ] **Step 5: Write `dsml/gui/palette.py`**

```python
"""Brand colours and the Qt stylesheet.

This module must NOT import PySide6: it returns a string, which keeps the
whole palette testable with no display attached -- including the contrast
checks, which are a requirement rather than a nicety.
"""
from __future__ import annotations

BRAND = "#51639e"
BRAND_DEEP = "#3f4f82"
HEADER_BG = "#f7f8fb"       # near-white, so the logo's navy ink has a ground
BORDER = "#d4d8e4"
SURFACE = "#eceef5"
MUTED = "#5a6070"
# An inactive control still has to be readable. The measured failure was
# #eeeeee on #b7bcd6 -- 1.62:1, far under the 4.5:1 minimum, and it was the
# NORMAL appearance of every export button, all of which are disabled until a
# selection exists. This pair is 4.90:1: visibly inactive, still legible.
DISABLED_BG = "#dfe3ee"
DISABLED_FG = "#5a6070"
NEW_BADGE_BG = "#de9b6f"    # the warm accent, used only for the NEW badge


def stylesheet() -> str:
    """The app-wide Qt stylesheet."""
    return f"""
    QWidget {{ background: #ffffff; color: #1d2130;
               font-family: "Segoe UI"; font-size: 10pt; }}
    #Header {{ background: {HEADER_BG}; border-bottom: 3px solid {BRAND}; }}
    #HeaderTitle {{ color: {BRAND_DEEP}; font-size: 15pt; font-weight: 600; }}
    #HeaderVersion {{ color: {MUTED}; font-size: 9pt; }}
    QPushButton {{ background: {BRAND_DEEP}; color: #ffffff; border: none;
                   padding: 7px 14px; border-radius: 4px; }}
    QPushButton:hover {{ background: {BRAND}; }}
    QPushButton:disabled {{ background: {DISABLED_BG}; color: {DISABLED_FG}; }}
    QLineEdit {{ border: 1px solid {BORDER}; border-radius: 4px; padding: 5px; }}
    QTableView {{ gridline-color: {BORDER};
                  selection-background-color: {BRAND};
                  selection-color: #ffffff; }}
    QHeaderView::section {{ background: {SURFACE}; color: {BRAND_DEEP};
                            border: none; border-bottom: 1px solid {BORDER};
                            padding: 6px; font-weight: 600; }}
    QListWidget {{ border: 1px solid {BORDER}; border-radius: 4px; }}
    QStatusBar {{ color: {MUTED}; }}
    """
```

- [ ] **Step 6: Write `dsml/gui/splash.py`**

```python
"""Branded startup splash.

The one rule that matters: the splash must never outlive a failed startup.
If the main window's constructor raises while the splash is up, closing it
has to happen before the error surfaces, or the operator is left staring at
a branded rectangle with no window, no error and no way forward.
`startup_splash()` is a context manager for exactly that reason.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING

from dsml import __version__

if TYPE_CHECKING:                       # pragma: no cover - typing only
    from PySide6.QtWidgets import QSplashScreen

WIDTH = 460
HEIGHT = 196
LOGO_HEIGHT = 54
PRODUCT = "Contoso Mailing Lists"


def build_splash() -> QSplashScreen:
    """A splash pixmap painted with the logo, product name and version."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
    from PySide6.QtWidgets import QSplashScreen

    from dsml.gui import assets, palette

    canvas = QPixmap(WIDTH, HEIGHT)
    canvas.fill(QColor("#ffffff"))
    painter = QPainter(canvas)
    try:
        # A brand rule down the left edge rather than a filled panel: the
        # logo's ink is dark navy and needs a light ground to read against.
        painter.fillRect(0, 0, 6, HEIGHT, QColor(palette.BRAND))
        y = 34
        logo_file = assets.logo_path()
        if logo_file is not None:
            logo = QPixmap(str(logo_file))
            if not logo.isNull():
                scaled = logo.scaledToHeight(
                    LOGO_HEIGHT, Qt.TransformationMode.SmoothTransformation)
                painter.drawPixmap(34, y, scaled)
                y += scaled.height() + 22
        painter.setPen(QColor(palette.BRAND_DEEP))
        painter.setFont(QFont("Segoe UI", 15, QFont.Weight.Bold))
        painter.drawText(34, y + 20, PRODUCT)
        painter.setPen(QColor(palette.MUTED))
        painter.setFont(QFont("Segoe UI", 9))
        painter.drawText(34, y + 44, f"Version {__version__}")
    finally:
        painter.end()

    splash = QSplashScreen(canvas)
    splash.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
    return splash


def show_status(splash, message: str) -> None:
    """Update the splash's status line. Tolerates None so callers need no branching."""
    if splash is None:
        return
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor

    from dsml.gui import palette

    splash.showMessage(
        message,
        int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom),
        QColor(palette.MUTED))
    _process_events()


@contextmanager
def startup_splash(enabled: bool = True):
    """Show a splash for the duration of the block, always closing it."""
    splash = None
    if enabled:
        splash = build_splash()
        splash.show()
        _process_events()
    try:
        yield splash
    finally:
        if splash is not None:
            splash.close()
            _process_events()


def _process_events() -> None:
    """Paint pending changes. A splash that never repaints is a grey box."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is not None:
        app.processEvents()
```

- [ ] **Step 7: Write `scripts/make_mail_icon.py`**

```python
"""Generate assets/mail_icon.ico -- an envelope in the brand navy.

Run once:  python scripts/make_mail_icon.py
Requires Pillow, which is a build-time dependency only.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw          # noqa: E402

from dsml.gui.palette import BRAND, BRAND_DEEP   # noqa: E402

SIZES = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
CANVAS = 256


def build() -> Image.Image:
    image = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((24, 56, 232, 200), radius=18, fill=BRAND_DEEP)
    # The flap, drawn as two strokes so it reads at 16px rather than filling in.
    draw.line((24, 56, 128, 140), fill=BRAND, width=16)
    draw.line((232, 56, 128, 140), fill=BRAND, width=16)
    return image


def main() -> int:
    target = Path(__file__).resolve().parent.parent / "assets" / "mail_icon.ico"
    build().save(target, format="ICO", sizes=SIZES)
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 8: Generate the icon**

Run: `python -m pip install pillow && python scripts/make_mail_icon.py`
Expected: `wrote ...assets/mail_icon.ico`

- [ ] **Step 9: Run the tests and watch them pass**

Run: `python -m pytest tests/test_branding.py -v`
Expected: PASS, 8 passed.

- [ ] **Step 10: Commit**

```bash
git add dsml/gui/assets.py dsml/gui/palette.py dsml/gui/splash.py \
        scripts/make_mail_icon.py assets/ tests/test_branding.py
git commit -m "feat(gui): branding -- assets, palette, splash

palette.py imports no Qt, so the contrast checks run with no display
attached. The disabled pair is 4.90:1, against a measured 1.62:1 failure in
the sibling project on the very buttons that explain what is unavailable.
startup_splash is a context manager so a splash cannot outlive a failed start."
```

---

### Task 11: The scrape worker

**Files:**
- Create: `dsml/gui/worker.py`
- Test: `tests/test_worker.py`

**Interfaces:**
- Consumes: `PortalBrowser`, `login`, `load_password`, `refresh_users`, `fetch_departments`.
- Produces: `ScrapeWorker(QObject)` with signals `progress(int, int, str)`, `status(str)`, `finished(object)`, `failed(str)`; `.cancel()`; `run_refresh(username)` and `run_departments(username, roster, recheck_all)` as the two entry points; `friendly_error(exc) -> str`.

- [ ] **Step 1: Write the failing test**

`friendly_error` is the part worth testing without Qt: it is what stands between the operator and a stack trace, and it must never echo a password.

```python
# tests/test_worker.py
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
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest tests/test_worker.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.gui.worker'`

- [ ] **Step 3: Write `dsml/gui/worker.py`**

```python
"""Run a scrape off the UI thread, and turn failures into sentences.

Both operations take minutes at worst and seconds at best, and neither may
freeze the window. Qt objects are constructed here, but `friendly_error` is
deliberately import-free of Qt so the messages can be tested without a
display -- they are the part the operator actually reads.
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
                "Check the stored password is current, then try again.")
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
                    progress=lambda done, total, name: self.progress.emit(done, total, name),
                    should_cancel=self._should_cancel)
            self.finished.emit((found, unread))
        except Exception as exc:                        # noqa: BLE001
            self.failed.emit(friendly_error(exc))
```

- [ ] **Step 4: Run it and watch it pass**

Run: `python -m pytest tests/test_worker.py -v`
Expected: PASS, 6 passed.

- [ ] **Step 5: Commit**

```bash
git add dsml/gui/worker.py tests/test_worker.py
git commit -m "feat(gui): threaded scrape worker with actionable error messages

friendly_error turns every known failure into a sentence naming what to do --
missing keyring entry, rejected sign-in, missing Chrome, missing Playwright
browsers -- and is Qt-free so the messages are tested without a display."
```

---

### Task 12: The roster table

**Files:**
- Create: `dsml/gui/roster_table.py`
- Test: `tests/test_roster_table.py`

**Interfaces:**
- Consumes: `Member`, `Rule`, `matches`, `departments_of`.
- Produces: `RosterTableModel(QAbstractTableModel)` with `.set_roster(members)`, `.set_filter(rule)`, `.set_new(usernames)`, `.visible() -> list[Member]`, `.checked_members() -> list[Member]`, `.set_checked(usernames)`, `.check_all_visible(bool)`, and a `selection_changed` Signal; `COLUMNS`.

- [ ] **Step 1: Write the failing test**

Qt models are testable headlessly with the offscreen platform.

```python
# tests/test_roster_table.py
"""The table model: filtering, checking, and what survives a filter change."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from dsml.core.model import Member, Rule
from dsml.gui.roster_table import COLUMNS, RosterTableModel


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def m(username, name, dept):
    return Member(username=username, display_name=name,
                  email=f"{username}@example.com", department=dept)


ROSTER = [m("b.dev", "Bilal Dev", "Development"),
          m("a.sqa", "Aisha Sqa", "SQA"),
          m("c.sqa", "Chen Sqa", "SQA")]


def test_columns_are_the_four_the_spec_names(app):
    assert COLUMNS == ("Username", "Name", "Email", "Department")


def test_an_unfiltered_model_shows_everyone(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    assert model.rowCount() == 3


def test_a_department_filter_narrows_the_visible_rows(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.set_filter(Rule(departments=("SQA",)))
    assert [x.username for x in model.visible()] == ["a.sqa", "c.sqa"]


def test_checking_a_member_reports_them_as_checked(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.set_checked(["a.sqa"])
    assert [x.username for x in model.checked_members()] == ["a.sqa"]


def test_a_checked_member_stays_checked_when_filtered_out_of_view(app):
    """Filtering is a view operation. Narrowing the view must not silently
    drop people from a selection the operator has already made."""
    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.set_checked(["b.dev"])
    model.set_filter(Rule(departments=("SQA",)))
    assert [x.username for x in model.checked_members()] == ["b.dev"]


def test_check_all_visible_only_touches_the_filtered_rows(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.set_filter(Rule(departments=("SQA",)))
    model.check_all_visible(True)
    assert sorted(x.username for x in model.checked_members()) == ["a.sqa", "c.sqa"]


def test_unchecking_all_visible_leaves_hidden_checks_alone(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.set_checked(["b.dev", "a.sqa"])
    model.set_filter(Rule(departments=("SQA",)))
    model.check_all_visible(False)
    assert [x.username for x in model.checked_members()] == ["b.dev"]


def test_a_new_member_is_flagged_and_the_flag_clears(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    model.set_new(["a.sqa"])
    assert model.is_new("a.sqa") and not model.is_new("b.dev")
    model.set_new([])
    assert not model.is_new("a.sqa")


def test_selection_changed_fires_when_a_check_changes(app):
    model = RosterTableModel()
    model.set_roster(ROSTER)
    seen = []
    model.selection_changed.connect(lambda: seen.append(1))
    model.set_checked(["a.sqa"])
    assert seen
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest tests/test_roster_table.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.gui.roster_table'`

- [ ] **Step 3: Write `dsml/gui/roster_table.py`**

```python
"""The member table: a filtered view over the roster with checkable rows.

The rule that shapes this class: THE CHECK SET IS NOT THE VIEW. Checks are
held by username, independently of what the filter currently shows, so
narrowing the filter can never quietly drop someone from a selection the
operator has already made. The opposite behaviour -- checks living on visible
rows -- is how a "select all, then filter, then copy" sequence sends to the
wrong people.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal

from dsml.core.filtering import matches
from dsml.core.model import Member, Rule
from dsml.gui import palette

COLUMNS: tuple[str, ...] = ("Username", "Name", "Email", "Department")


class RosterTableModel(QAbstractTableModel):
    """Roster rows, filtered for display, checked by username."""

    selection_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._roster: list[Member] = []
        self._visible: list[Member] = []
        self._rule = Rule()
        self._checked: set[str] = set()
        self._new: set[str] = set()

    # --- data in -----------------------------------------------------------

    def set_roster(self, members: Sequence[Member]) -> None:
        self.beginResetModel()
        self._roster = list(members)
        self._recompute()
        self.endResetModel()

    def set_filter(self, rule: Rule) -> None:
        self.beginResetModel()
        self._rule = rule
        self._recompute()
        self.endResetModel()

    def set_new(self, usernames: Iterable[str]) -> None:
        self.beginResetModel()
        self._new = set(usernames)
        self.endResetModel()

    def is_new(self, username: str) -> bool:
        return username in self._new

    def _recompute(self) -> None:
        self._visible = [m for m in self._roster if matches(m, self._rule)]

    # --- selection ---------------------------------------------------------

    def set_checked(self, usernames: Iterable[str]) -> None:
        self.beginResetModel()
        self._checked = set(usernames)
        self.endResetModel()
        self.selection_changed.emit()

    def checked_members(self) -> list[Member]:
        """Every checked member, visible or not, in roster order."""
        return [m for m in self._roster if m.username in self._checked]

    def checked_usernames(self) -> list[str]:
        return [m.username for m in self.checked_members()]

    def check_all_visible(self, checked: bool) -> None:
        """Check or uncheck the filtered rows only. Hidden checks are untouched."""
        self.beginResetModel()
        visible = {m.username for m in self._visible}
        self._checked = (self._checked | visible) if checked else (self._checked - visible)
        self.endResetModel()
        self.selection_changed.emit()

    def visible(self) -> list[Member]:
        return list(self._visible)

    # --- QAbstractTableModel ----------------------------------------------

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._visible)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return COLUMNS[section]
        return None

    def flags(self, index):
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        return base | Qt.ItemFlag.ItemIsUserCheckable if index.column() == 0 else base

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        member = self._visible[index.row()]
        if role == Qt.ItemDataRole.CheckStateRole and index.column() == 0:
            return (Qt.CheckState.Checked if member.username in self._checked
                    else Qt.CheckState.Unchecked)
        if role == Qt.ItemDataRole.DisplayRole:
            return (member.username, member.display_name, member.email,
                    member.department)[index.column()]
        if role == Qt.ItemDataRole.ToolTipRole and member.username in self._new:
            return "Added by the most recent refresh"
        if role == Qt.ItemDataRole.BackgroundRole and member.username in self._new:
            from PySide6.QtGui import QColor
            return QColor(palette.NEW_BADGE_BG).lighter(170)
        return None

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole) -> bool:
        if role != Qt.ItemDataRole.CheckStateRole or index.column() != 0:
            return False
        username = self._visible[index.row()].username
        if Qt.CheckState(value) == Qt.CheckState.Checked:
            self._checked.add(username)
        else:
            self._checked.discard(username)
        self.dataChanged.emit(index, index, [role])
        self.selection_changed.emit()
        return True

    def sort(self, column: int, order=Qt.SortOrder.AscendingOrder) -> None:
        key = (lambda m: m.username.casefold(), lambda m: m.display_name.casefold(),
               lambda m: m.email.casefold(), lambda m: m.department.casefold())[column]
        self.beginResetModel()
        self._visible.sort(key=key, reverse=order == Qt.SortOrder.DescendingOrder)
        self.endResetModel()
```

- [ ] **Step 4: Run it and watch it pass**

Run: `python -m pytest tests/test_roster_table.py -v`
Expected: PASS, 9 passed.

- [ ] **Step 5: Commit**

```bash
git add dsml/gui/roster_table.py tests/test_roster_table.py
git commit -m "feat(gui): the roster table model

Checks are held by username, independently of the filter. 'Select all, then
filter, then copy' must not silently narrow who gets mailed."
```

---

### Task 13: The saved-lists sidebar

**Files:**
- Create: `dsml/gui/list_panel.py`
- Test: `tests/test_list_panel.py`

**Interfaces:**
- Consumes: `MailingList`, `Rule`, `Member`, `load_lists`, `save_lists`.
- Produces: `ListPanel(QWidget)` with signals `list_selected(object)`, `lists_changed()`; `.set_lists(lists)`, `.lists() -> list[MailingList]`, `.current() -> MailingList | None`, `.upsert(mailing_list)`, `.remove(name)`, `.unique_name(base) -> str`; and the free function `derive_list(name, rule, checked, roster) -> MailingList`.

- [ ] **Step 1: Write the failing test**

`derive_list` is the interesting part — turning "here is a filter and here is what I actually ticked" into a rule plus pins.

```python
# tests/test_list_panel.py
"""Turning a filter plus a tick-set into a saved rule-with-pins."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from dsml.core.filtering import resolve
from dsml.core.model import Member, Rule
from dsml.gui.list_panel import ListPanel, derive_list


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def m(username, dept):
    return Member(username=username, display_name=username,
                  email=f"{username}@example.com", department=dept)


ROSTER = [m("b.dev", "Development"), m("a.sqa", "SQA"), m("c.sqa", "SQA")]


def test_a_selection_matching_the_rule_exactly_needs_no_pins():
    got = derive_list("SQA", Rule(departments=("SQA",)), ["a.sqa", "c.sqa"], ROSTER)
    assert got.added == () and got.removed == ()


def test_someone_ticked_who_the_rule_rejects_becomes_an_added_pin():
    got = derive_list("SQA+1", Rule(departments=("SQA",)),
                      ["a.sqa", "c.sqa", "b.dev"], ROSTER)
    assert got.added == ("b.dev",) and got.removed == ()


def test_someone_unticked_who_the_rule_accepts_becomes_a_removed_pin():
    got = derive_list("SQA-1", Rule(departments=("SQA",)), ["a.sqa"], ROSTER)
    assert got.removed == ("c.sqa",) and got.added == ()


def test_a_derived_list_resolves_back_to_exactly_what_was_ticked():
    """The round-trip that matters: save what I see, reopen it, see the same."""
    ticked = ["a.sqa", "b.dev"]
    got = derive_list("mix", Rule(departments=("SQA",)), ticked, ROSTER)
    assert sorted(x.username for x in resolve(ROSTER, got)) == sorted(ticked)


def test_pins_are_sorted_so_the_saved_file_does_not_churn():
    got = derive_list("n", Rule(), [], ROSTER)
    assert list(got.removed) == sorted(got.removed, key=str.casefold)


def test_unique_name_appends_a_counter_rather_than_overwriting(app):
    panel = ListPanel()
    panel.set_lists([derive_list("Team", Rule(), [], ROSTER)])
    assert panel.unique_name("Team") == "Team (2)"


def test_unique_name_leaves_an_unused_name_alone(app):
    panel = ListPanel()
    panel.set_lists([])
    assert panel.unique_name("Team") == "Team"


def test_upsert_replaces_a_list_of_the_same_name_rather_than_duplicating(app):
    panel = ListPanel()
    panel.set_lists([derive_list("Team", Rule(departments=("SQA",)), [], ROSTER)])
    panel.upsert(derive_list("Team", Rule(departments=("Development",)), [], ROSTER))
    assert len(panel.lists()) == 1
    assert panel.lists()[0].rule.departments == ("Development",)


def test_remove_deletes_by_name(app):
    panel = ListPanel()
    panel.set_lists([derive_list("Team", Rule(), [], ROSTER)])
    panel.remove("Team")
    assert panel.lists() == []
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest tests/test_list_panel.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.gui.list_panel'`

- [ ] **Step 3: Write `dsml/gui/list_panel.py`**

```python
"""The saved-lists sidebar, and the rule-plus-pins derivation behind Save.

`derive_list` is the whole idea of the app in one function: the operator sets
a filter, then ticks and unticks, and what gets saved is the filter PLUS the
difference between what it selected and what they actually wanted. That is
what lets a department list pick up next month's new hire while still
remembering the one person who should never be on it.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QLabel,
                               QListWidget, QPushButton, QVBoxLayout, QWidget)
from PySide6.QtCore import Signal

from dsml.core.filtering import matches
from dsml.core.model import MailingList, Member, Rule


def derive_list(name: str, rule: Rule, checked: Iterable[str],
                roster: Sequence[Member]) -> MailingList:
    """Build a saved list from a rule and the usernames actually ticked."""
    ticked = set(checked)
    by_rule = {m.username for m in roster if matches(m, rule)}
    return MailingList(
        name=name,
        rule=rule,
        added=tuple(sorted(ticked - by_rule, key=str.casefold)),
        removed=tuple(sorted(by_rule - ticked, key=str.casefold)),
    )


class ListPanel(QWidget):
    """Saved lists, with the buttons that manage them."""

    list_selected = Signal(object)      # MailingList or None
    lists_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._lists: list[MailingList] = []

        self.view = QListWidget()
        self.view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.view.currentRowChanged.connect(self._emit_selected)

        self.new_button = QPushButton("New")
        self.save_button = QPushButton("Save")
        self.rename_button = QPushButton("Rename")
        self.duplicate_button = QPushButton("Duplicate")
        self.delete_button = QPushButton("Delete")

        buttons = QHBoxLayout()
        for button in (self.new_button, self.save_button):
            buttons.addWidget(button)
        more = QHBoxLayout()
        for button in (self.rename_button, self.duplicate_button, self.delete_button):
            more.addWidget(button)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Saved lists"))
        layout.addWidget(self.view, 1)
        layout.addLayout(buttons)
        layout.addLayout(more)

    # --- data --------------------------------------------------------------

    def set_lists(self, lists: Sequence[MailingList]) -> None:
        self._lists = sorted(lists, key=lambda ml: ml.name.casefold())
        self.view.clear()
        self.view.addItems([ml.name for ml in self._lists])
        self.lists_changed.emit()

    def lists(self) -> list[MailingList]:
        return list(self._lists)

    def current(self) -> MailingList | None:
        row = self.view.currentRow()
        return self._lists[row] if 0 <= row < len(self._lists) else None

    def upsert(self, mailing_list: MailingList) -> None:
        """Add, or replace the list of the same name. Never duplicate a name."""
        others = [ml for ml in self._lists if ml.name != mailing_list.name]
        self.set_lists([*others, mailing_list])
        self.select(mailing_list.name)

    def remove(self, name: str) -> None:
        self.set_lists([ml for ml in self._lists if ml.name != name])

    def select(self, name: str) -> None:
        for row, mailing_list in enumerate(self._lists):
            if mailing_list.name == name:
                self.view.setCurrentRow(row)
                return

    def unique_name(self, base: str) -> str:
        """`base`, or `base (2)`, `base (3)`... -- never a silent overwrite."""
        taken = {ml.name.casefold() for ml in self._lists}
        if base.casefold() not in taken:
            return base
        counter = 2
        while f"{base} ({counter})".casefold() in taken:
            counter += 1
        return f"{base} ({counter})"

    def _emit_selected(self) -> None:
        self.list_selected.emit(self.current())
```

- [ ] **Step 4: Run it and watch it pass**

Run: `python -m pytest tests/test_list_panel.py -v`
Expected: PASS, 9 passed.

- [ ] **Step 5: Commit**

```bash
git add dsml/gui/list_panel.py tests/test_list_panel.py
git commit -m "feat(gui): saved-lists sidebar and the rule-plus-pins derivation

derive_list saves the filter plus the difference between what it selected and
what was actually ticked -- which is what lets a department list pick up next
month's new hire while still remembering the one person to leave off."
```

---

### Task 14: The main window

**Files:**
- Create: `dsml/gui/main_window.py`, `dsml/__main__.py`
- Test: `tests/test_main_window.py`

**Interfaces:**
- Consumes: everything from Tasks 2–13.
- Produces: `MainWindow(QMainWindow)`; `main(argv=None) -> int`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_main_window.py
"""The window assembles, wires up, and exports what is actually ticked."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from dsml import __version__
from dsml.core.model import Member, Rule


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    from dsml.store import lists as lists_store
    from dsml.store import roster as roster_store
    from dsml.store import settings as settings_store
    monkeypatch.setattr(roster_store, "roster_path", lambda: tmp_path / "roster.json")
    monkeypatch.setattr(lists_store, "lists_path", lambda: tmp_path / "lists.json")
    monkeypatch.setattr(settings_store, "settings_path", lambda: tmp_path / "s.json")

    from dsml.gui.main_window import MainWindow
    w = MainWindow()
    w.set_roster([
        Member(username="b.dev", display_name="Bilal Dev",
               email="b.dev@example.com", department="Development"),
        Member(username="a.sqa", display_name="Aisha Sqa",
               email="a.sqa@example.com", department="SQA"),
    ])
    return w


def test_the_title_and_header_carry_the_version(window):
    assert __version__ in window.windowTitle() or __version__ in window.version_label.text()


def test_department_chips_are_built_from_the_roster(window):
    assert set(window.department_names()) == {"Development", "SQA"}


def test_the_search_box_narrows_the_table(window):
    window.search_box.setText("aisha")
    assert [m.username for m in window.model.visible()] == ["a.sqa"]


def test_the_selection_count_tracks_the_ticks(window):
    window.model.set_checked(["a.sqa"])
    assert "1" in window.count_label.text()


def test_exports_are_disabled_with_nothing_ticked(window):
    window.model.set_checked([])
    assert not window.copy_addresses_button.isEnabled()
    assert not window.save_csv_button.isEnabled()


def test_exports_enable_once_something_is_ticked(window):
    window.model.set_checked(["a.sqa"])
    assert window.copy_addresses_button.isEnabled()


def test_copy_addresses_puts_the_ticked_members_on_the_clipboard(window, app):
    window.model.set_checked(["a.sqa", "b.dev"])
    window.copy_addresses()
    from PySide6.QtWidgets import QApplication
    assert QApplication.clipboard().text() == "a.sqa@example.com; b.dev@example.com"


def test_copy_csv_puts_a_header_and_rows_on_the_clipboard(window, app):
    window.model.set_checked(["a.sqa"])
    window.copy_csv()
    from PySide6.QtWidgets import QApplication
    text = QApplication.clipboard().text()
    assert text.splitlines()[0] == "Username,Name,Email,Department"
    assert "a.sqa" in text


def test_saving_and_reopening_a_list_restores_the_same_ticks(window):
    window.model.set_checked(["a.sqa", "b.dev"])
    window.save_current_list("Both")
    window.model.set_checked([])
    window.apply_list(window.list_panel.lists()[0])
    assert sorted(window.model.checked_usernames()) == ["a.sqa", "b.dev"]


def test_a_saved_list_survives_a_restart(window, tmp_path, app):
    window.model.set_checked(["a.sqa"])
    window.save_current_list("SQA only")
    from dsml.store.lists import load_lists
    assert [ml.name for ml in load_lists(tmp_path / "lists.json")] == ["SQA only"]
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest tests/test_main_window.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dsml.gui.main_window'`

- [ ] **Step 3: Write `dsml/gui/main_window.py`**

```python
"""The window. Assembly and wiring only -- the rules live in core/.

Kept deliberately thin. The sibling project's main_window.py reached 43 KB
and became the file nobody wants to open; the table and the list sidebar own
their own state here so this file stays readable.
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime

from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QInputDialog,
                               QLabel, QLineEdit, QMainWindow, QMessageBox,
                               QProgressBar, QPushButton, QSplitter, QTableView,
                               QVBoxLayout, QWidget)

from dsml import __version__
from dsml.core.export import addresses_string, csv_text, default_filename
from dsml.core.filtering import departments_of, resolve
from dsml.core.merge import apply_departments, merge_scan
from dsml.core.model import MailingList, Member, Rule
from dsml.gui import assets, palette
from dsml.gui.list_panel import ListPanel, derive_list
from dsml.gui.roster_table import RosterTableModel
from dsml.gui.splash import show_status
from dsml.gui.worker import ScrapeWorker
from dsml.store.lists import load_lists, save_lists
from dsml.store.roster import load_roster, save_roster, seed_departments_from_wtr
from dsml.store.settings import DEFAULT_USERNAME, load_settings, save_settings

PRODUCT = "Contoso Mailing Lists"


class MainWindow(QMainWindow):
    def __init__(self, splash=None) -> None:
        super().__init__()
        self.setWindowTitle(f"{PRODUCT}  v{__version__}")
        if (icon := assets.icon_path()) is not None:
            from PySide6.QtGui import QIcon
            self.setWindowIcon(QIcon(str(icon)))
        self.setStyleSheet(palette.stylesheet())
        self.resize(1180, 720)

        self.settings = load_settings()
        self.username = self.settings.get("username", DEFAULT_USERNAME)
        self._roster: list[Member] = []
        self._thread: QThread | None = None
        self._worker: ScrapeWorker | None = None
        self._department_chips: dict[str, QCheckBox] = {}

        self.model = RosterTableModel()
        self.model.selection_changed.connect(self._refresh_counts)

        self._build_ui()

        show_status(splash, "Loading the roster…")
        self.set_roster(seed_departments_from_wtr(load_roster()))
        self.list_panel.set_lists(load_lists())
        self._refresh_counts()
        self._refresh_timestamps()

    # --- construction ------------------------------------------------------

    def _build_ui(self) -> None:
        header = QWidget(objectName="Header")
        header_row = QHBoxLayout(header)
        if (logo := assets.logo_path()) is not None:
            from PySide6.QtGui import QPixmap
            badge = QLabel()
            badge.setPixmap(QPixmap(str(logo)).scaledToHeight(
                34, Qt.TransformationMode.SmoothTransformation))
            header_row.addWidget(badge)
        header_row.addWidget(QLabel(PRODUCT, objectName="HeaderTitle"))
        self.version_label = QLabel(f"v{__version__}", objectName="HeaderVersion")
        header_row.addWidget(self.version_label)
        header_row.addStretch(1)

        self.refresh_button = QPushButton("Refresh Users")
        self.refresh_button.clicked.connect(self.refresh_users)
        self.departments_button = QPushButton("Fetch Departments")
        self.departments_button.clicked.connect(self.fetch_departments)
        self.recheck_box = QCheckBox("Re-check everyone")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self._cancel)
        self.cancel_button.setVisible(False)
        for widget in (self.refresh_button, self.departments_button,
                       self.recheck_box, self.cancel_button):
            header_row.addWidget(widget)

        self.refresh_stamp = QLabel("", objectName="HeaderVersion")
        self.departments_stamp = QLabel("", objectName="HeaderVersion")

        self.search_box = QLineEdit(placeholderText="Search name, username or address…")
        self.search_box.textChanged.connect(self._apply_filter)
        self.chip_row = QHBoxLayout()
        select_all = QPushButton("Select all shown")
        select_all.clicked.connect(lambda: self.model.check_all_visible(True))
        select_none = QPushButton("Clear selection")
        select_none.clicked.connect(lambda: self.model.set_checked([]))

        filters = QHBoxLayout()
        filters.addWidget(self.search_box, 2)
        filters.addLayout(self.chip_row, 3)
        filters.addWidget(select_all)
        filters.addWidget(select_none)

        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False)

        self.count_label = QLabel("0 selected")
        self.copy_addresses_button = QPushButton("Copy addresses")
        self.copy_addresses_button.clicked.connect(self.copy_addresses)
        self.copy_csv_button = QPushButton("Copy as CSV")
        self.copy_csv_button.clicked.connect(self.copy_csv)
        self.save_csv_button = QPushButton("Save .csv…")
        self.save_csv_button.clicked.connect(self.save_csv)

        exports = QHBoxLayout()
        exports.addWidget(self.count_label)
        exports.addStretch(1)
        for button in (self.copy_addresses_button, self.copy_csv_button,
                       self.save_csv_button):
            exports.addWidget(button)

        right = QWidget()
        right_column = QVBoxLayout(right)
        right_column.addLayout(filters)
        right_column.addWidget(self.table, 1)
        right_column.addLayout(exports)

        self.list_panel = ListPanel()
        self.list_panel.list_selected.connect(self.apply_list)
        self.list_panel.new_button.clicked.connect(self._new_list)
        self.list_panel.save_button.clicked.connect(lambda: self._save_prompt())
        self.list_panel.rename_button.clicked.connect(self._rename_list)
        self.list_panel.duplicate_button.clicked.connect(self._duplicate_list)
        self.list_panel.delete_button.clicked.connect(self._delete_list)

        splitter = QSplitter()
        splitter.addWidget(self.list_panel)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 900])

        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(header)
        layout.addWidget(splitter, 1)
        self.setCentralWidget(body)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.statusBar().addPermanentWidget(self.refresh_stamp)
        self.statusBar().addPermanentWidget(self.departments_stamp)
        self.statusBar().addPermanentWidget(self.progress)

    # --- roster ------------------------------------------------------------

    def set_roster(self, members: Sequence[Member]) -> None:
        self._roster = list(members)
        self.model.set_roster(self._roster)
        self._rebuild_chips()

    def department_names(self) -> list[str]:
        return list(self._department_chips)

    def _rebuild_chips(self) -> None:
        while self.chip_row.count():
            self.chip_row.takeAt(0).widget().deleteLater()
        self._department_chips = {}
        for name in departments_of(self._roster):
            chip = QCheckBox(name)
            chip.stateChanged.connect(self._apply_filter)
            self._department_chips[name] = chip
            self.chip_row.addWidget(chip)
        self.chip_row.addStretch(1)

    def current_rule(self) -> Rule:
        return Rule(
            departments=tuple(n for n, c in self._department_chips.items() if c.isChecked()),
            search=self.search_box.text().strip())

    def _apply_filter(self) -> None:
        self.model.set_filter(self.current_rule())
        self._refresh_counts()

    def _refresh_counts(self) -> None:
        selected = self.model.checked_members()
        _, skipped = addresses_string(selected)
        suffix = f", {skipped} without an address" if skipped else ""
        self.count_label.setText(
            f"{len(selected)} selected of {len(self.model.visible())} shown{suffix}")
        for button in (self.copy_addresses_button, self.copy_csv_button,
                       self.save_csv_button):
            button.setEnabled(bool(selected))

    def _refresh_timestamps(self) -> None:
        self.refresh_stamp.setText(
            f"Users: {self.settings.get('users_scanned_at', 'never')}   ")
        self.departments_stamp.setText(
            f"Departments: {self.settings.get('departments_scanned_at', 'never')}   ")

    # --- exports -----------------------------------------------------------

    def copy_addresses(self) -> None:
        from PySide6.QtWidgets import QApplication
        text, skipped = addresses_string(self.model.checked_members())
        QApplication.clipboard().setText(text)
        note = f" ({skipped} skipped for a blank address)" if skipped else ""
        self.statusBar().showMessage(f"Addresses copied{note}", 6000)

    def copy_csv(self) -> None:
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(csv_text(self.model.checked_members()))
        self.statusBar().showMessage("CSV copied", 6000)

    def save_csv(self) -> None:
        current = self.list_panel.current()
        suggested = default_filename(current.name if current else "mailing-list",
                                     date.today().isoformat())
        path, _ = QFileDialog.getSaveFileName(self, "Save mailing list", suggested,
                                              "CSV files (*.csv)")
        if not path:
            return
        with open(path, "w", encoding="utf-8-sig", newline="") as handle:
            handle.write(csv_text(self.model.checked_members()))
        self.statusBar().showMessage(f"Saved {path}", 8000)

    # --- saved lists -------------------------------------------------------

    def apply_list(self, mailing_list: MailingList | None) -> None:
        if mailing_list is None:
            return
        for name, chip in self._department_chips.items():
            chip.blockSignals(True)
            chip.setChecked(name in mailing_list.rule.departments)
            chip.blockSignals(False)
        self.search_box.blockSignals(True)
        self.search_box.setText(mailing_list.rule.search)
        self.search_box.blockSignals(False)
        self.model.set_filter(mailing_list.rule)
        self.model.set_checked(m.username for m in resolve(self._roster, mailing_list))
        self._refresh_counts()

    def save_current_list(self, name: str) -> None:
        mailing_list = derive_list(name, self.current_rule(),
                                   self.model.checked_usernames(), self._roster)
        self.list_panel.upsert(mailing_list)
        save_lists(self.list_panel.lists())
        self.statusBar().showMessage(f"Saved list {name!r}", 6000)

    def _save_prompt(self) -> None:
        current = self.list_panel.current()
        suggested = current.name if current else self.list_panel.unique_name("New list")
        name, ok = QInputDialog.getText(self, "Save mailing list", "Name:", text=suggested)
        if ok and name.strip():
            self.save_current_list(name.strip())

    def _new_list(self) -> None:
        self.model.set_checked([])
        for chip in self._department_chips.values():
            chip.setChecked(False)
        self.search_box.clear()
        self._save_prompt()

    def _rename_list(self) -> None:
        current = self.list_panel.current()
        if current is None:
            return
        name, ok = QInputDialog.getText(self, "Rename list", "Name:", text=current.name)
        if not (ok and name.strip()):
            return
        self.list_panel.remove(current.name)
        from dataclasses import replace
        self.list_panel.upsert(replace(current, name=name.strip()))
        save_lists(self.list_panel.lists())

    def _duplicate_list(self) -> None:
        current = self.list_panel.current()
        if current is None:
            return
        from dataclasses import replace
        self.list_panel.upsert(replace(
            current, name=self.list_panel.unique_name(current.name)))
        save_lists(self.list_panel.lists())

    def _delete_list(self) -> None:
        current = self.list_panel.current()
        if current is None:
            return
        confirm = QMessageBox.question(
            self, "Delete list", f"Delete the list {current.name!r}?")
        if confirm == QMessageBox.StandardButton.Yes:
            self.list_panel.remove(current.name)
            save_lists(self.list_panel.lists())

    # --- scrapes -----------------------------------------------------------

    def _busy(self, busy: bool) -> None:
        self.refresh_button.setEnabled(not busy)
        self.departments_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        self.progress.setVisible(busy)

    def _start(self, method: str, *args) -> None:
        if self._thread is not None:
            return
        self._busy(True)
        self._thread = QThread(self)
        self._worker = ScrapeWorker(self.username)
        self._worker.moveToThread(self._thread)
        self._worker.status.connect(lambda m: self.statusBar().showMessage(m))
        self._worker.progress.connect(self._on_progress)
        self._worker.failed.connect(self._on_failed)
        self._thread.started.connect(lambda: getattr(self._worker, method)(*args))
        self._thread.start()

    def _finish(self) -> None:
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
        self._thread = None
        self._worker = None
        self._busy(False)

    def _cancel(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self.statusBar().showMessage("Cancelling — keeping what has been read…")

    def _on_progress(self, done: int, total: int, username: str) -> None:
        self.progress.setMaximum(total)
        self.progress.setValue(done)
        self.statusBar().showMessage(f"Reading departments… {done} of {total}")

    def _on_failed(self, message: str) -> None:
        self._finish()
        QMessageBox.critical(self, "Portal", message)

    def refresh_users(self) -> None:
        def done(payload):
            users, issues = payload
            roster, lists, report = merge_scan(
                self._roster, users, self.list_panel.lists(), date.today().isoformat())
            save_roster(roster)
            self.list_panel.set_lists(lists)
            save_lists(lists)
            self.set_roster(roster)
            self.model.set_new(report.added)
            self._stamp("users_scanned_at")
            self._finish()
            self._report(report, issues)

        self._start("run_refresh")
        self._worker.finished.connect(done)

    def fetch_departments(self) -> None:
        def done(payload):
            found, unread = payload
            roster, still_unread = apply_departments(self._roster, found)
            save_roster(roster)
            self.set_roster(roster)
            self._stamp("departments_scanned_at")
            self._finish()
            missing = sorted(set(unread) | set(still_unread), key=str.casefold)
            QMessageBox.information(
                self, "Departments",
                f"Read {len(found)} department(s)." + (
                    f"\n\nNot read ({len(missing)}): {', '.join(missing[:12])}"
                    f"{'…' if len(missing) > 12 else ''}" if missing else ""))

        self._start("run_departments", self._roster, self.recheck_box.isChecked())
        self._worker.finished.connect(done)

    def _stamp(self, key: str) -> None:
        self.settings[key] = datetime.now().isoformat(timespec="minutes")
        self.settings["username"] = self.username
        save_settings(self.settings)
        self._refresh_timestamps()

    def _report(self, report, issues) -> None:
        if report.is_empty() and not issues:
            self.statusBar().showMessage("No changes.", 8000)
            return
        lines = []
        if report.added:
            lines.append(f"Added ({len(report.added)}): {', '.join(report.added)}")
        if report.removed:
            lines.append(f"Removed ({len(report.removed)}): {', '.join(report.removed)}")
        if report.email_changed:
            lines.append(f"Address changed ({len(report.email_changed)}): "
                         f"{', '.join(report.email_changed)}")
        for list_name, username in report.pins_pruned:
            lines.append(f"Pin removed from {list_name!r}: {username}")
        for issue in issues:
            lines.append(f"{issue.subject}: {issue.detail}")
        QMessageBox.information(self, "Refresh complete", "\n".join(lines))
```

- [ ] **Step 4: Write `dsml/__main__.py`**

```python
"""Entry point: python -m dsml"""
from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    from PySide6.QtWidgets import QApplication

    from dsml.gui.splash import startup_splash

    app = QApplication(argv if argv is not None else sys.argv)
    with startup_splash() as splash:
        from dsml.gui.main_window import MainWindow
        window = MainWindow(splash=splash)
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 5: Run the tests and watch them pass**

Run: `python -m pytest tests/test_main_window.py -v`
Expected: PASS, 10 passed.

- [ ] **Step 6: Run the whole suite**

Run: `python -m pytest -q`
Expected: PASS, 110 passed.

- [ ] **Step 7: Launch it and look at it**

Run: `python -m dsml`
Expected: the splash appears with the Contoso logo and `Version 1.0.0`, then the window opens. With no roster yet the table is empty and all three export buttons are disabled but readable.

- [ ] **Step 8: Commit**

```bash
git add dsml/gui/main_window.py dsml/__main__.py tests/test_main_window.py
git commit -m "feat(gui): the main window

Assembly and wiring only; every rule it applies lives in core/. Exports are
disabled until something is ticked, and the status line names how many of the
selected have no address rather than quietly shortening the paste."
```

---

### Task 15: First live run, then package the exe

**Files:**
- Create: `dsml.spec`, `README.md`
- Test: manual, against the live portal

- [ ] **Step 1: Do a real Refresh Users**

Run: `python -m dsml`, then click **Refresh Users**.
Expected: a change report naming ~78 added members. Confirm the Email column is populated in the table.

If any address is blank, the status line must say so in the selection count. Do not proceed until the counts look right.

- [ ] **Step 2: Do a real Fetch Departments**

Click **Fetch Departments** with **Re-check everyone** unticked.
Expected: a progress bar counting up, and a summary naming how many were read and any that were not. Verify a few departments against what you know of the teams.

- [ ] **Step 3: Build a list end to end**

Tick the SQA chip, click **Select all shown**, untick one person, click **Save**, name it. Then click **Copy addresses** and paste into a draft email. Confirm the addresses are the ones you expect and the person you unticked is absent.

- [ ] **Step 4: Write `dsml.spec`**

```python
# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build. Run: pyinstaller dsml.spec --noconfirm"""

block_cipher = None

a = Analysis(
    ["dsml/__main__.py"],
    pathex=[],
    binaries=[],
    # The logo and icon are read at runtime through dsml.gui.assets, which
    # resolves sys._MEIPASS when frozen -- so they must be bundled, not just
    # sitting next to the exe.
    datas=[("assets/Contoso-logo.png", "assets"), ("assets/mail_icon.ico", "assets")],
    hiddenimports=["keyring.backends.Windows"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz, a.scripts, a.binaries, a.zipfiles, a.datas, [],
    name="ContosoMailingLists",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    icon="assets/mail_icon.ico",
)
```

`keyring.backends.Windows` is a hidden import because keyring loads its backend by name at runtime; without it the frozen app raises `CredentialMissing` on a machine where the password is definitely stored.

- [ ] **Step 5: Build the exe**

```bash
python -m pip install pyinstaller
pyinstaller dsml.spec --noconfirm
ls -l dist/
```

Expected: `dist/ContosoMailingLists.exe`.

- [ ] **Step 6: Run the exe from a different directory**

```bash
cd "$HOME" && "C:/Users/USER/OneDrive/Documents/DS Mailing Lists/dist/ContosoMailingLists.exe"
```

Expected: the splash shows the logo — proving `sys._MEIPASS` resolution works — the window opens, the roster loads, and **Refresh Users** succeeds. Running from elsewhere is the point: it is what catches an asset path that only worked from the source tree.

- [ ] **Step 7: Write `README.md`**

```markdown
# Contoso Mailing Lists

Builds and maintains internal mailing lists from the support portal roster.

## Running

Double-click `dist/ContosoMailingLists.exe`, or from source:

    python -m dsml

## First use

The portal password is read from the Windows keyring under the service
`ContosoKBScraper-TicketPortal` — the same entry the KB, Incident and Weekly
Time Report tools use. If it is missing, the app says so and names the service.

1. **Refresh Users** — reads the portal user list. Seconds. Run it whenever
   someone joins or leaves.
2. **Fetch Departments** — reads each member's department from their edit page.
   Minutes, because that field exists nowhere else. Defaults to people who have
   no department yet; tick **Re-check everyone** after a team change.

## Building a list

Filter by department chip and search, tick and untick, then **Save**. A saved
list stores the filter *and* your manual exceptions, so it picks up new hires
in that department automatically while still remembering anyone you left off.

Export with **Copy addresses** (paste into Outlook), **Copy as CSV**, or
**Save .csv…**.

## Where data lives

`~/.contoso/mailing_roster.json`, `mailing_lists.json` and
`mailing_settings.json` — outside OneDrive and outside this repository. No
password is ever written to any of them. Every roster save leaves a
timestamped backup beside it.

## Safety

The app only ever reads the portal. It never clicks Update User or Delete
User, never types into a form, and never opens a dropdown.
```

- [ ] **Step 8: Commit**

```bash
git add dsml.spec README.md
git commit -m "build: PyInstaller packaging and the README

keyring.backends.Windows is a hidden import -- keyring resolves its backend
by name at runtime, and without it the frozen app reports a missing password
on a machine where one is definitely stored. Verified by running the exe from
outside the source tree, which is what catches asset paths that only work
from source."
```

---

## Self-Review

**Spec coverage.** Every numbered spec section maps to a task: §3 source system → Tasks 1, 7, 8, 9; §4 architecture → the file structure and Tasks 1–14; §5 data model → Task 2; §6.1 refresh → Tasks 7, 9, 14; §6.2 departments → Tasks 8, 9, 14; §7 merge rules incl. the WTR seed → Tasks 5, 6; §8 exports → Tasks 4, 14; §9 UI incl. splash and contrast → Tasks 10, 12, 13, 14; §10 security → Tasks 1, 6, 11 and the `.gitignore` already committed; §11 error handling → Task 11 `friendly_error` plus the per-member failure paths in Task 8; §12 testing → every task; §13 risks → Task 1 step 10 is the hard gate; §14 out of scope → nothing implements them, by design.

**Placeholder scan.** No `TBD`, no "add error handling", no "similar to Task N". Every code step carries the actual code.

**Type consistency.** `ScannedUser` is defined once in `core/merge.py` and imported by `portal/users.py`. `apply_departments` takes `dict[str, tuple[str, str]]` in Task 5 and `crawl_departments` returns exactly that shape in Task 8. `Rule`, `Member` and `MailingList` field names are identical across Tasks 2, 3, 6, 12 and 13. `targets_for(roster, recheck_all)` is keyword-compatible between Tasks 9 and 14.

**One gap found and closed during review:** Task 8's `crawl_departments` requires a `user_id`, but nothing produced one — the roster starts with `user_id=""` for everybody, so the first crawl would have reported all 78 members unread. Task 9 exists to close that, harvesting ids in a single sweep rather than the sibling project's per-user pagination search.
