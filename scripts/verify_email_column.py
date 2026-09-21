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

from dsml.portal.browser import PortalBrowser                    # noqa: E402
from dsml.portal.login import login                              # noqa: E402
from dsml.portal.paging import USERS_PAGER, cell, header_index   # noqa: E402
from dsml.portal.table import read_all_rows                      # noqa: E402
from dsml.store.creds import load_password                       # noqa: E402

BASE = "https://portal.contoso.example"
USERNAME = "portal.admin"
CONTOSO = "Contoso"


def mask(address: str) -> str:
    """a.person@example.com -> 'a*******@e**********' -- shape only, no identity."""
    if not address or "@" not in address:
        return repr(address)
    local, _, domain = address.partition("@")
    return (f"{local[:1]}{'*' * max(len(local) - 1, 0)}"
            f"@{domain[:1]}{'*' * max(len(domain) - 1, 0)}")


def main() -> int:
    password = load_password(USERNAME)
    with PortalBrowser(BASE, headless=False, slow_mo_ms=250) as browser:
        login(browser, USERNAME, password)
        page = browser.new_page()
        try:
            page.goto(f"{BASE}/admin/users", wait_until="domcontentloaded")
            headers, rows = read_all_rows(page, key_header="Username",
                                          pager=USERS_PAGER)
        finally:
            page.close()

    print(f"columns ({len(headers)}): {headers}")
    if "Email" not in headers:
        print("VERDICT: NO Email column. STOP -- the design does not hold.")
        return 1

    index = header_index(headers)
    contoso = [r for r in rows if cell(r, index, "Organization") == CONTOSO]
    active = [r for r in contoso if cell(r, index, "Active").casefold() == "active"]

    # A non-empty cell is not the same as an address. The first live run found
    # a literal "-" in this column, which a truthiness check counts as filled
    # and which would then be pasted into a To: field as if it were a person.
    real = [r for r in active if "@" in cell(r, index, "Email")]
    placeholder = [r for r in active
                   if cell(r, index, "Email") and "@" not in cell(r, index, "Email")]
    blank = [r for r in active if not cell(r, index, "Email")]

    print(f"rows scanned      : {len(rows)}")
    print(f"Contoso rows     : {len(contoso)}")
    print(f"  of those active : {len(active)}")
    print(f"real addresses    : {len(real)}")
    print(f"placeholders      : {len(placeholder)}  "
          f"{sorted({cell(r, index, 'Email') for r in placeholder})}")
    print(f"blank             : {len(blank)}")
    for row in real[:3]:
        print(f"  masked sample   : {mask(cell(row, index, 'Email'))}")
    print("VERDICT: PROCEED" if real
          else "VERDICT: column exists but holds no addresses. STOP.")
    return 0 if real else 1


if __name__ == "__main__":
    raise SystemExit(main())
