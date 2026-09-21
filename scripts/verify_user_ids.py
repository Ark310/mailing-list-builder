"""Risk 3 probe: can we learn each user's id without clicking Edit per person?

dsml.portal.operations.EDIT_IDS_JS assumes the edit control exposes the route
`/admin/users/{id}/edit` somewhere in the row. The sibling project only ever
CLICKED a `button[title="Edit User"]`, so nobody has checked whether an href
exists at all. If it does not, id discovery finds nothing and every
department crawl reports every member unread.

This probe reports counts and the shape of what it found. It prints no
address and no department. It clicks Edit ONCE, on the first row, purely to
learn the URL shape -- and never clicks Update or Delete.

Run:  python scripts/verify_user_ids.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dsml.portal.browser import PortalBrowser              # noqa: E402
from dsml.portal.login import login                        # noqa: E402
from dsml.portal.operations import EDIT_IDS_JS             # noqa: E402
from dsml.store.creds import load_password                 # noqa: E402

BASE = "https://portal.contoso.example"
USERNAME = "portal.admin"


def main() -> int:
    password = load_password(USERNAME)
    with PortalBrowser(BASE, headless=False, slow_mo_ms=150) as browser:
        login(browser, USERNAME, password)
        page = browser.new_page()
        try:
            page.goto(f"{BASE}/admin/users", wait_until="domcontentloaded")
            page.wait_for_selector("table thead th", state="attached")
            if page.query_selector("select"):
                page.select_option("select", value="100")
                page.wait_for_timeout(1500)

            rows = len(page.query_selector_all("table tbody tr"))
            ids = page.evaluate(EDIT_IDS_JS) or {}
            print(f"rows on page 1        : {rows}")
            print(f"ids found by EDIT_IDS : {len(ids)}")

            anchors = len(page.query_selector_all('table tbody a[href*="/admin/users/"]'))
            buttons = len(page.query_selector_all('table tbody button[title="Edit User"]'))
            print(f"edit anchors with href: {anchors}")
            print(f"edit BUTTONS          : {buttons}")

            if not ids:
                print("\nno ids in the DOM -- clicking Edit once to learn the URL shape")
                button = page.query_selector('button[title="Edit User"]')
                if button is None:
                    print("VERDICT: no Edit control found at all. STOP.")
                    return 1
                button.click()
                page.wait_for_load_state("domcontentloaded")
                page.wait_for_timeout(2000)
                url = page.url
                shape = url.replace(BASE, "")
                # The id is not a secret, but print the SHAPE not the value.
                parts = [p for p in shape.split("/") if p]
                print(f"  edit URL shape      : /{'/'.join(
                    'ID' if p not in ('admin', 'users', 'edit') else p
                    for p in parts)}")
                print(f"  id length/charset   : {len(parts[-2])} chars, "
                      f"{'hex-ish' if all(c in '0123456789abcdef-' for c in parts[-2].lower()) else 'other'}")
                print("VERDICT: ids are reachable ONLY by clicking. "
                      "EDIT_IDS_JS must be replaced with a click-once-per-new-member path.")
                return 2

            sample = next(iter(ids.items()))
            print(f"  sample id length    : {len(sample[1])} chars")
            print("VERDICT: PROCEED -- ids are readable from the DOM without clicking.")
            return 0
        finally:
            page.close()


if __name__ == "__main__":
    raise SystemExit(main())
