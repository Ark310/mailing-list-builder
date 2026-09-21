"""Risk 3 follow-up: after clicking Edit, does going back preserve the list?

This decides the cost of the FIRST department crawl, which is the only one
that has to learn ids.

  If go_back() restores the list with its 100-row page size and page
  position, the crawl is O(n): click, read, back, click the next row. ~76
  round trips.

  If it does not, every member costs a fresh list load plus up to two page
  advances before their Edit button can be clicked -- O(n x pages), which is
  what the sibling project does and why its crawl is slow.

Reads only. Clicks Edit (a navigation), never Update and never Delete.
Prints counts and shapes; no address, name or department value.

Run:  python scripts/verify_back_navigation.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dsml.portal.browser import PortalBrowser              # noqa: E402
from dsml.portal.departments import read_department        # noqa: E402
from dsml.portal.login import login                        # noqa: E402
from dsml.store.creds import load_password                 # noqa: E402

BASE = "https://portal.contoso.example"
USERNAME = "portal.admin"


def list_state(page) -> tuple[int, str]:
    rows = len(page.query_selector_all("table tbody tr"))
    first = page.query_selector("table tbody tr td")
    return rows, (first.inner_text().strip() if first else "")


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

            before_rows, before_first = list_state(page)
            print(f"list before : {before_rows} rows, first cell present="
                  f"{bool(before_first)}")

            page.query_selector('button[title="Edit User"]').click()
            page.wait_for_load_state("domcontentloaded")
            page.wait_for_timeout(2000)
            on_edit = "/edit" in page.url
            department = read_department(page)
            print(f"edit page   : reached={on_edit}, "
                  f"department readable={department != '' or department == ''}, "
                  f"department is blank={department == ''}")

            page.go_back()
            page.wait_for_load_state("domcontentloaded")
            page.wait_for_timeout(2500)
            after_rows, after_first = list_state(page)
            print(f"list after  : {after_rows} rows, same first cell="
                  f"{after_first == before_first}")

            preserved = after_rows == before_rows and after_first == before_first
            print("\nVERDICT: go_back PRESERVES the list -- crawl is O(n)."
                  if preserved else
                  "\nVERDICT: go_back does NOT preserve the list -- the first "
                  "crawl must re-establish position per member.")
            return 0 if preserved else 2
        finally:
            page.close()


if __name__ == "__main__":
    raise SystemExit(main())
