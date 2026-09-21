# Contoso Mailing Lists — design

**Version:** 1.0.0
**Date:** 2026-09-21
**Author:** Abdul Khatri, with Claude
**Status:** approved for planning

## 1. Purpose

A standalone Windows desktop app that keeps a current roster of Contoso staff
read from the support portal, lets the operator select people by department and
free-text search, saves those selections as reusable mailing lists, and exports
them as pasteable address strings or CSV files.

It exists because assembling a mailing list today means reading the portal's
user table by hand, and the portal's own list carries no department, so there is
no way to answer "everyone in SQA" without knowing the team by memory.

## 2. Decisions

Six scope questions were settled before design. Each is recorded with its
consequence, so a later reader does not reopen a closed question.

| # | Question | Decision | Consequence |
|---|---|---|---|
| 1 | Which users? | **Contoso only** (`Organization == "Contoso"`, exact match) | ~78 of the portal's 298 users. The other 29 organisations are never retained. No organisation column in the UI. |
| 2 | Rescan shape | **Two explicit buttons** | `Refresh Users` (fast) and `Fetch Departments` (slow) are separate, operator-triggered actions. Neither runs automatically. |
| 3 | Export form | **Both** clipboard and file | Three exports: `Copy addresses`, `Copy as CSV`, `Save .csv`. Clipboard and file serve different uses; neither replaces the other. |
| 4 | Saved list semantics | **Rule + manual overrides** | A list stores a filter *and* explicit pin-in / pin-out sets. Department lists stay current by themselves; exceptions still stick. |
| 5 | Inactive users | **Dropped entirely** | The roster holds only Active Contoso users. Convenient, because the portal's user list already hides inactive users by default. |
| 6 | Delivery | **Packaged `.exe`** | PySide6 + PyInstaller, single file in `dist/`, branded splash, double-click to launch. |

## 3. Source system

The portal is `https://portal.contoso.example`, an Angular SPA. These facts are
carried over from the Weekly Time Reports recon of 2026-07-29 and from its
working, validated code — they are observed, not assumed.

- **The REST API cannot be called directly.** Report execution uses an AES-GCM
  encrypted envelope with anti-replay fields, and plain endpoints return 401 for
  cookie-only requests because the app sends a bearer token that is not a
  readable JWT. Driving the UI with Playwright and letting the app make its own
  authenticated calls is the only viable route. Reimplementing their crypto is
  explicitly out of scope — it is deliberate hardening and would break on rotation.
- **Roster page:** `/admin/users`. Fourteen columns: `Username | Name |
  Organization | Email | Admin | Project Admin | Active | External | Forced
  Project | Default Query | Notifications | Last Login | Created By | Actions`.
  There is no Organization filter on the table, so the Contoso filter is applied
  client-side.
- **Pagination:** this table's next button is `button[title="Next"]`. The leaves
  table elsewhere in the portal uses `title="Next page"`. Selectors are per-page
  adapters, never one shared assumption.
- **Department is not on the user list.** It lives only on the per-user edit
  route `/admin/users/{id}/edit`, as a custom button dropdown with no `<select>`.
  Its placeholder is styled grey, and the placeholder text must be distinguished
  from a real value or the literal string "Select Department" gets stored as
  somebody's department.
- **Observed flakiness:** a first request returning 500 and the retry returning
  200 has been seen on this portal. Extraction retries with backoff.
- **Credentials:** Windows keyring, service `ContosoKBScraper-TicketPortal`.
  Shared with the KB, Incident and Weekly Time Report tools, so the operator
  never re-enters it.

## 4. Architecture

A standalone package. The portal plumbing is **copied** from Weekly Time
Reports, not imported — the app must survive that project being deleted.

```
dsml/
  __init__.py            __version__ = "1.0.0"
  portal/
    browser.py           vendored, unchanged   Playwright lifecycle, one shared context
    login.py             vendored, unchanged   keyring credentials, never logs a secret
    paging.py            vendored              header-name cell access, USERS_PAGER
    table.py             vendored              read_all_rows
    users.py             NEW                   /admin/users, keeps Email
    departments.py       NEW                   /admin/users/{id}/edit, read-only
  core/                  PURE — no Qt, no Playwright, no filesystem
    model.py             Member, Rule, MailingList
    filtering.py         resolve(rule, roster) -> members
    merge.py             scan + roster -> roster + ChangeReport
    export.py            addresses_string(), csv_text()
  store/
    creds.py             vendored              keyring lookup
    roster.py            ~/.contoso/mailing_roster.json
    lists.py             ~/.contoso/mailing_lists.json
  gui/
    splash.py            branded startup, context-managed
    assets.py            logo/icon resolution, PyInstaller-aware
    palette.py           brand colours and stylesheet
    main_window.py       roster table, filters, list panel, exports
    worker.py            QThread wrapper so scrapes never freeze the UI
assets/
  Contoso-logo.png           copied from Weekly Time Reports
  mail_icon.ico          generated
dsml.spec                PyInstaller -> dist/ContosoMailingLists.exe
```

`core/` is pure by rule, not by accident. Rule resolution, merging and export are
where the defects will be, and all three must be testable with no browser, no
display and no disk.

Three module-level import rules, carried over because they were learned by
breaking: `core/` imports neither Qt nor Playwright; `store/` imports no
Playwright; and `portal/users.py` uses a `TYPE_CHECKING` import for
`PortalBrowser` so that importing the parser does not drag Playwright into
processes that only need to read a fixture.

## 5. Data model

```python
@dataclass(frozen=True)
class Member:
    username: str          # portal key, case-sensitive as the portal writes it
    display_name: str
    email: str
    department: str        # "" when not yet crawled
    user_id: str           # "" until first department crawl; enables direct nav
    first_seen: str        # ISO date the member first appeared in a scan

@dataclass(frozen=True)
class Rule:
    departments: tuple[str, ...] = ()   # empty means every department
    search: str = ""                    # case-insensitive, matches name/username/email

@dataclass(frozen=True)
class MailingList:
    name: str
    rule: Rule
    added: tuple[str, ...] = ()         # usernames pinned in regardless of rule
    removed: tuple[str, ...] = ()       # usernames pinned out regardless of rule
```

`organization` is not a field. Decision 1 makes it a constant.

**Resolution** is one expression, and pins always beat the rule:

```
members = (rule_matches(roster, rule) | set(added)) - set(removed)
```

sorted by `display_name`, case-insensitively.

## 6. Scrape flows

Both flows run on a `QThread` worker, report progress to the UI, and are
cancellable. Both are read-only.

### 6.1 Refresh Users — seconds

1. Load the password from the keyring; fail with a clear message if absent.
2. Open one browser context, log in once.
3. Navigate to `/admin/users`, set 100 rows per page, page through with
   `button[title="Next"]`, waiting for the first row's key to **change** rather
   than sleeping a fixed interval.
4. Read cells **by header name**, never by position.
5. Keep rows where `Organization == "Contoso"` exactly and the row is Active.
6. Merge into the stored roster per section 7 and present a change report.

Expected cost: three pages, roughly 20 seconds.

### 6.2 Fetch Departments — minutes

Defaults to members whose department is blank. A **Re-check everyone** checkbox
forces the full pass, which is what the operator uses after a team change.

For each target:

- If `user_id` is known, navigate straight to `/admin/users/{id}/edit`.
- Otherwise find the row on the list and click `Edit User`, then capture
  `user_id` from the resulting URL so this cost is paid once per person.
- Read the Department control's text, treating the grey-styled placeholder as
  blank.
- **Never type into a field, never open a dropdown, never click `Update User`,
  never touch `Delete User`.**

Expected cost, revised against measurement (see Risk 3): roughly eight to ten
minutes for a first crawl of 76 members, because each one needs a list load, a
re-applied page size and up to two page advances before their Edit button can
be clicked. Every later crawl is direct navigation only -- two to three
minutes -- and a single new hire costs one list walk rather than 76.

Cancelling saves what has been read so far. A partial crawl that discards its
results wastes four minutes and teaches the operator not to cancel.

## 7. Merge rules

1. **The portal is authoritative** for username, display name, email and active
   status.
2. **A blank portal department never overwrites a known one.** The proven case is
   `mesum`, whose portal field is empty while the curated department is correct.
   Copying the blank across would silently drop a person out of their team's list.
3. **Departures are reported, never silent.** A member who is no longer Active or
   no longer Contoso is removed from the roster, and any saved list that pinned
   them via `added` has that pin pruned. The change report names them.
4. **Only the fields being merged are touched.** A refresh does not alter saved
   lists beyond rule 3, and does not clear `user_id` or `first_seen`.

**First-run seed.** On first launch the app reads
`~/.contoso/wtr_roster.json` once, read-only, and seeds departments from it —
59 of its 80 entries already carry a hand-corrected department. That file is
never written to, and its absence is not an error.

## 8. Export formats

**Copy addresses** places the selected members' addresses on the clipboard,
semicolon-separated, in display-name order:

```
first.user@example.com; second.user@example.com; third.user@example.com
```

Members with a blank email are skipped and their count is reported in the status
line, so a silently short list is impossible.

**Copy as CSV** places the full CSV text on the clipboard. **Save .csv** writes
the same text to a chosen file, defaulting to `<ListName>-YYYY-MM-DD.csv`.
Both use RFC 4180 quoting, so a display name containing a comma survives. The
header is:

```
Username,Name,Email,Department
```

## 9. User interface

**Splash.** Contoso logo, the product name, `Version 1.0.0`, and a status line.
Built and torn down by a context manager, because a splash that outlives a
failed startup leaves a branded rectangle with no window behind it and no error
visible.

**Main window.**

- Header: logo, title, version.
- Left: saved lists — New, Rename, Duplicate, Delete.
- Centre: the roster table — checkbox, Username, Name, Email, Department —
  sortable on every column.
- Above the table: department filter chips, a search box, and Select all / none.
- Below: live selection count and the three export buttons.
- Toolbar: `Refresh Users` and `Fetch Departments`, each showing the timestamp
  of its own last successful run so staleness is visible without asking.
- Members added by the most recent refresh carry a **NEW** badge until dismissed.
  The badge is driven by the usernames named in the stored change report of the
  last refresh, not by comparing `first_seen` to today — two refreshes on one day
  must not make the first one's arrivals disappear from the badge set.

Disabled controls must remain legible. The measured failure in the sibling
project was `#eeeeee` on `#b7bcd6` at 1.62:1 — unreadable, on the very buttons
that explain what is unavailable. The palette's disabled pair is 4.90:1.

## 10. Security and data handling

- **Read-only against the portal.** `Update User` and `Delete User` are never
  clicked. Only the user list and the Department field are read.
- **The password is never persisted.** It is fetched from the Windows keyring,
  used, and discarded. It is never written to disk, never logged, and never
  included in an exception message.
- **Staff data stays local.** The roster and saved lists live in `~/.contoso/`,
  outside OneDrive and outside the repository. `.gitignore` excludes `*.csv`,
  the roster and the list files, so no name, address or department is ever
  committed.
- **The roster write is atomic** — temp file then replace — with a timestamped
  `.bak`. The sibling project lost its hand-curated roster twice; this one does
  not get to.

## 11. Error handling

| Failure | Behaviour |
|---|---|
| No keyring entry | Dialog naming the service and username to store. No stack trace. |
| Login rejected | Dialog: sign-in failed for that username. The password is not echoed. |
| Chrome or Playwright missing | Explicit dialog naming what to install. This has actually happened; `channel="chrome"` needs a real Chrome install separate from `playwright install`. |
| Portal 500 | Retry with backoff. A first-call 500 followed by a 200 retry is observed behaviour on this portal. |
| Timeout mid-crawl | Partial results saved, the unread members listed by name. |
| Department control not found | That member is reported as unread. Nothing is written for them. Never a guessed value. |
| Blank email on a selected member | Excluded from the address string, counted in the status line. |

The governing principle: fail loudly and name what happened. A silent partial
result is worse than an error, because it reads as success.

## 12. Testing

Test-driven, pure core first.

**Pure (`core/`)** — rule resolution; `added` beating the rule; `removed` beating
`added`; the blank-department merge rule; pin pruning when a member departs; the
change report naming added and removed members; CSV quoting for a name
containing a comma; address joining with blank emails present.

Note the division of labour these tests must respect: **the parser drops
inactive and non-Contoso rows** at the portal boundary, so `core/merge.py` never
sees them. What `merge` handles is the *departure* case — a member already in the
roster who is absent from the new scan.

**Parsers (`portal/`)** — `parse_user_rows` against fixture tables: the
fourteen-column header, a blank-email row, a non-Contoso row, an inactive row,
a row with a blank username, and a header in an unexpected column order (the
header-name rule must survive it).

**Store** — round-trip, atomic write, backup creation, seeding from a WTR roster
fixture, and correct behaviour when no WTR roster exists.

**GUI** — state and widget tests with no live portal and no display dependency.

**Live** — quarantined under `tests/live/`, never part of the default run.

## 13. Risks

1. ~~**The Email column is documented but its contents are unverified.**~~
   **CLOSED 2026-09-21 by `scripts/verify_email_column.py`, run live.** The
   fourteen-column header is confirmed exactly as documented. Of 76 active
   Contoso users: **68 carry a real address, 8 carry the literal string `-`,
   and 0 are empty.**

   The `-` is the finding. A truthiness check treats it as an address, so eight
   people would have had a dash pasted into a `To:` field as though it were
   them. **An Email cell without an `@` is therefore normalised to blank at the
   parser boundary and reported as a `placeholder_email` issue** — see §12's
   parser tests. The address export already skips blanks and counts them, so
   those eight surface in the selection count rather than corrupting a paste.
2. **The department extractor is a DOM heuristic** — it locates a label, walks to
   the form field, reads a `button span`, and tests for the grey placeholder
   class. Proven as of August 2026 and fragile to a portal redesign. It reports
   a member as unread rather than writing a wrong value.
3. ~~**The first department crawl is slow**~~ **CONFIRMED and worse than
   estimated, 2026-09-21, by `scripts/verify_user_ids.py` and
   `scripts/verify_back_navigation.py`.** Two measurements:

   - **The user list exposes no id at all.** Every row's edit control is a
     `button[title="Edit User"]`: 100 buttons, **0 anchors, 0 hrefs**. Nothing
     in the DOM carries `/admin/users/{id}/edit`. The id exists only in the URL
     reached *after* clicking. The original plan harvested ids from anchor
     hrefs in one sweep; that would have found nothing and reported all 76
     members unread.
   - **Going back from an edit page resets the list to its default 10 rows.**
     Page size and position are not preserved, so each member of the expensive
     path costs a fresh list load, a re-applied page size, and up to two page
     advances before their Edit button can be clicked.

   Consequence, now designed for rather than discovered late: the crawl runs in
   **two phases**. Phase 1 navigates directly for every member whose `user_id`
   is already stored. Phase 2 walks the list for the rest, capturing the
   department **and** the id in the same visit, so the expensive path is paid
   once per person for the life of the roster. A first crawl of 76 members is
   roughly 8–10 minutes; every later crawl is direct navigation only, and a
   single new hire costs one list walk rather than 76.

   `DEPARTMENT_JS` itself is confirmed working against a live edit page.

## 14. Out of scope for 1.0.0

Named here so they are recognised as deferred rather than forgotten: other
organisations' users; Team and Location filters, though the edit page exposes
both and they could be captured in the same crawl; a configurable address
delimiter, fixed at `; ` for now; sending mail from the app; scheduled or
automatic rescans; and any write operation against the portal.
