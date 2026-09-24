# Contoso Mailing Lists

Builds and maintains internal mailing lists from the support portal roster.

## Running

Double-click `dist/ContosoMailingLists.exe` (after building it), or from source:

    python -m dsml

## First use

The portal password is read from the Windows keyring under the service
`ContosoKBScraper-TicketPortal` — the same entry the KB, Incident and Weekly
Time Report tools use. If it is missing, the app says so and names the service.

1. **Refresh Users** — reads the portal user list. About twenty seconds. Run it
   whenever someone joins or leaves.
2. **Fetch Departments** — reads each member's department from their edit page.
   Defaults to people who have no department yet; tick **Re-check everyone**
   after a team change.

**Why the second button is slower than the first.** Department is not on the
user list; it exists only on each member's edit page. The list exposes no user
id either — every row's edit control is a button, not a link — so the only way
to learn an id is to click through, and coming back resets the list to ten
rows. The crawl therefore walks the list once per person who needs one, at
roughly six seconds each. It stores each id as it goes, so once someone has
been read they are never walked to again.

Measured on the first real run: 54 of 76 departments came free from the
Weekly Time Reports roster (see below), leaving 22 to read — **145 seconds**,
not the eight to ten minutes a cold 76-member crawl would cost.

**The seed.** On startup the app reads `~/.contoso/wtr_roster.json`, if it is
there, and fills in any department it does not already have. It is read-only
and never overwrites a department the app already knows, so it can only ever
add. A missing or corrupt file is not an error.

## Building a list

Filter by department chip and search, tick and untick, then **Save**. A saved
list stores the filter *and* your manual exceptions, so it picks up new hires in
that department automatically while still remembering anyone you left off.

Export with **Copy addresses** (paste into Outlook), **Copy as CSV**, or
**Save .csv…**. The selection count tells you how many of the selected have no
usable address, so a short paste is never silent.

## Things the roster contains that you may not want to mail

The portal's Contoso organisation includes service and test accounts
alongside people — `admin`, `TFS`, `portal_health`, `Contoso1`, `support` and
`qa_test` at the time of writing. They are kept rather than guessed away,
because a hard-coded exclusion list is how a real person quietly stops
receiving mail. Most have no address and so cannot land in a paste anyway;
untick the rest, save the list, and the exception sticks.

Four real people have no department on the portal (`j.lee`, `p.patel`, `s.rivera`,
`a.chen` at the time of writing). They appear in the table with an empty
Department and are reachable by search, but no department chip will find them
— fill the field on the portal and re-run Fetch Departments.

Addresses span two domains, `branch.contoso.example` and `contoso.example`. Search on
either to filter by office.

## Where data lives

`~/.contoso/mailing_roster.json`, `mailing_lists.json` and
`mailing_settings.json` — outside OneDrive and outside this repository. No
password is ever written to any of them; `save_settings` refuses one outright.
Every roster save leaves a timestamped backup beside it.

## Safety

The app only ever reads the portal. It never clicks Update User or Delete User,
never types into a form, and never opens a dropdown. Rows belonging to the other
29 organisations are dropped before anything is retained, and the department
crawl re-checks a row's organisation before touching its edit button.

## Development

    python -m pytest -q          # 145 tests, no portal and no display needed

`dsml/core/` is pure — no Qt, no Playwright, no filesystem — and holds every
rule worth arguing about. The scripts in `scripts/` prefixed `verify_` and
`live_` are the probes that were run against the real portal; their findings
are recorded in `superpowers/specs/`.

Build the exe with:

    python -m pip install pyinstaller
    pyinstaller dsml.spec --noconfirm
