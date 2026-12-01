# Mailing List Builder

> Build and maintain internal mailing lists straight from a support portal's user roster: filter by department, tick exceptions, save the rule, paste into Outlook.

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-read--only%20scraping-45ba4b?logo=playwright)
![Qt](https://img.shields.io/badge/PySide6-desktop%20GUI-41cd52?logo=qt)
![Tests](https://img.shields.io/badge/tests-145%20passing-0a9edc)
![Version](https://img.shields.io/badge/version-1.0.0-informational)
![License](https://img.shields.io/badge/license-MIT-green)
![Built with Claude Code](https://img.shields.io/badge/Built%20with-Claude%20Code-d97757?logo=anthropic)

<!-- showcase:banner:start -->
> 🧭 Part of **Abdul Raqeeb Khatri's portfolio**: [📂 Hub](https://github.com/Ark310/portfolio) · [🌐 Site](https://portfolio.khatris.ca) · [💼 Experience](https://github.com/Ark310/experience)
<!-- showcase:banner:end -->

## Overview

The company's people directory effectively lives in the support portal: every staff
member has an account with a name, an email and a department. Mailing lists ("all of
Development", "Dev + SQA", "everyone") were kept by hand and drifted every time someone
joined or left.

Mailing List Builder reads the portal roster (read-only), keeps a local copy, and lets you
define a list as a **rule plus exceptions**: a department filter and search, plus the
people you deliberately ticked in or out. Re-run it after a hire and the new person is
picked up automatically, while the people you excluded stay excluded.

<!-- showcase:why-impact:start -->
## 💡 Why I Built It

Internal mailing lists were kept by hand and drifted every time someone joined or left.

## 📈 Impact

- Lists are rules plus deliberate exceptions, so a new hire is picked up automatically on the next run.
- The first department crawl took 145 seconds instead of the estimated 8 to 10 minutes.
- Guards against silent mistakes: addresses without an @ are blanked, and filters can't quietly narrow who gets mailed.

`145 tests` · `76-person roster` · `145 s crawl`
<!-- showcase:why-impact:end -->

## Features

- **Refresh Users.** Reads the whole portal user list in about twenty seconds, keeping only
  your own organisation's active users (rows for the other organisations are dropped before
  anything is stored).
- **Fetch Departments.** Department is not on the user list, only on each member's edit
  page, and the list exposes no user ids. The crawler walks to each edit page once, stores
  the id it learns, and never walks to that person again. It can seed departments from a
  sibling tool's roster file to skip most of the crawl.
- **Saved lists = rule + overrides.** Pins beat the rule and removals beat additions, so a
  hand-edited list cannot silently re-acquire someone. Departures prune the pins that named
  them and are reported by list name.
- **Three exports.** Copy addresses (for an Outlook To: line), copy as CSV, or save a
  `.csv`. The selection count says how many selected people have no usable address.
- **Honest data handling.** An Email cell without an `@` (the portal uses `-`) is treated
  as blank, not pasted into a To: field. Service accounts are shown, not hard-coded away,
  because a baked-in exclusion list is how a real person quietly stops receiving mail.
- **Strictly read-only against the portal.** It never clicks Update User or Delete User,
  never types into a form and never opens a dropdown.
- **Accessible theme.** Contrast ratios are asserted in tests (the disabled-button pair is
  4.90:1), and the palette module is verified Qt-free via the AST.
- **Local, backed-up storage.** Roster, lists and settings live in `~/.contoso/`, outside
  the repo; every roster save leaves a timestamped backup. `save_settings` refuses to store
  a password.

## Tech Stack

| Layer | Technology |
|---|---|
| GUI | PySide6 (Qt): table model, sidebar, splash, QThread worker |
| Portal access | Playwright (sync API), headed Chrome, read-only |
| Credentials | `keyring` (Windows Credential Manager, entry shared with sibling portal tools) |
| Storage | JSON files with timestamped backups |
| Packaging | PyInstaller (`dsml.spec`), Pillow-generated icon |
| Testing | pytest, 145 tests, no portal and no display needed |

## Architecture

```mermaid
flowchart LR
    subgraph gui["dsml.gui (PySide6)"]
      MW["main_window"] --- RT["roster_table"] --- LP["list_panel"]
    end
    MW --> WK["worker (QThread)"]
    WK --> PT["dsml.portal<br/>users · departments · paging"]
    PT --> PORTAL[("Support portal<br/>/admin/users")]
    MW --> CORE["dsml.core (pure)<br/>model · filtering · merge · export"]
    WK --> ST["dsml.store<br/>roster · lists · settings · creds"]
    ST --> FS[("~/.contoso/*.json")]
```

`dsml/core/` is pure (no Qt, no Playwright, no filesystem) and holds every rule worth
arguing about; its tests run in about 70 ms. `scripts/verify_*.py` and `scripts/live_*.py`
are the probes that were run against the real portal before the design was committed.

## Getting Started

Requires Windows, Python 3.12 and Google Chrome.

```bash
git clone https://github.com/Ark310/mailing-list-builder.git
cd mailing-list-builder
pip install -r requirements.txt
python -m dsml
```

**Tests**

```bash
python -m pytest -q     # 145 tests
```

**Build the exe**

```bash
pip install pyinstaller pillow
pyinstaller dsml.spec --noconfirm   # -> dist/ContosoMailingLists.exe
```

See [`docs/USER-GUIDE.md`](docs/USER-GUIDE.md) for day-to-day use.

## Configuration

- **Portal URL and default username:** `PORTAL_URL` and `DEFAULT_USERNAME` in `dsml/store/settings.py`; the
  default URL `https://portal.contoso.example` is a placeholder.
- **Password:** read from Windows Credential Manager under the service name in
  `dsml/store/creds.py` (`KEYRING_SERVICE`). Store it once with
  `python -c "import keyring; keyring.set_password('<service>', '<username>', 'YOUR_PASSWORD_HERE')"`.
- **Organisation filter:** the organisation name kept from the roster is a constant in
  `dsml/portal/users.py`; change it to your own.
- **Data files:** `~/.contoso/mailing_roster.json`, `mailing_lists.json`,
  `mailing_settings.json`. They hold real people's names and addresses in use, so they are
  gitignored and live outside the repo.

## Project Journey

Built in a single afternoon (21 September 2026), in nine commits, as **v1.0.0**.

1. **Spec.** Six scope decisions settled up front (own-organisation roster only, two
   explicit rescan buttons, clipboard and file export, rule-plus-overrides lists, inactive
   users dropped, packaged exe). Portal facts were carried over from an earlier
   time-reporting tool rather than rediscovered.
2. **Plan.** 15 tasks, 97 steps. Task 1 was a hard gate: vendor the proven portal layer and
   read one live page to settle the spec's open risk (is the Email column really populated?).
3. **Gate finding.** Of 76 active users, 68 had a real address and 8 had a literal `-`.
   Plain truthiness would have pasted `-` into a To: line, so the parser now blanks any
   address without an `@`.
4. **Pure core.** Model, filtering, export and merge with 42 tests.
5. **Two live probes changed the design.** The user list has *no* ids (100 Edit buttons,
   0 links) and going back from an edit page resets the list to 10 rows. The planned
   one-sweep id harvest would have found nothing, so the crawl became two-phase: direct
   navigation when the id is known, a list walk (then remember the id) when it is not.
6. **GUI.** Checks are held by username independently of the filter, so "select all,
   filter, copy" cannot silently narrow who gets mailed. Tests caught export order depending
   on roster insertion order, and department chips being rebuilt empty on refresh.
7. **First real run.** 76 members, 69 with an address. The first department crawl took
   **145 s instead of the estimated 8 to 10 minutes**, because a seed file supplied 54 of the
   76 departments.

## 🤖 Built with AI

Built with [Claude Code](https://claude.com/claude-code) in **one** long session, following a
spec → plan → test-driven implementation workflow (spec and plan are in
[`docs/superpowers/`](docs/superpowers/)).

- **9** commits, every one co-authored with Claude in the original history
- **145** tests passing
- About **4,100** lines of Python
- Live probe scripts written and run by Claude against the real portal to check
  assumptions *before* the code depended on them; two of them overturned the planned design

The human role: settling the six scope decisions, approving each gate, and judging what
must never be automated away (for example, no hidden exclusion list).

## License

[MIT](LICENSE) © 2026 Abdul Raqeeb Khatri

<!-- showcase:footer:start -->
---

<p align="center"><a href="https://github.com/Ark310/portfolio">← Back to the portfolio hub</a> · <a href="https://portfolio.khatris.ca">Interactive site</a> · <a href="https://github.com/Ark310/experience">Experience</a></p>

**Related projects:** [Report Downloader](https://github.com/Ark310/report-downloader) · [Incident Report Scraper](https://github.com/Ark310/incident-report-scraper) · [Portal Account De-Activator](https://github.com/Ark310/portal-account-deactivator)
<!-- showcase:footer:end -->

## Author

**Abdul Raqeeb Khatri** · [GitHub @Ark310](https://github.com/Ark310)
