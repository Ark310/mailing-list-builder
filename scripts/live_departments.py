"""Drive a real Fetch Departments through the GUI, headlessly, and report.

The first crawl is the expensive path for every member, because no user_id is
known yet and the portal exposes none in the list. Expect eight to ten
minutes for a full roster. Every later crawl navigates directly.

Prints counts and usernames only -- never a department value, which is staff
data, and never an address.

Run:  python scripts/live_departments.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QTimer                          # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox    # noqa: E402

TIMEOUT_MS = 1_800_000          # 30 minutes; the first crawl is the slow one


def main() -> int:
    app = QApplication([])

    shown: list[str] = []
    QMessageBox.information = staticmethod(          # type: ignore[assignment]
        lambda *a, **k: shown.append(str(a[2]) if len(a) > 2 else ""))
    QMessageBox.critical = staticmethod(             # type: ignore[assignment]
        lambda *a, **k: shown.append("ERROR: " + (str(a[2]) if len(a) > 2 else "")))

    from dsml.gui.main_window import MainWindow

    window = MainWindow()
    before = sum(1 for m in window._roster if m.department)
    print(f"roster        : {len(window._roster)} members, {before} with a department",
          flush=True)

    started = time.monotonic()
    state = {"finished": False, "last": -1}

    def watch():
        value = window.progress.value()
        if value != state["last"]:
            state["last"] = value
            print(f"  progress    : {value}/{window.progress.maximum()} "
                  f"({time.monotonic() - started:.0f}s)", flush=True)
        if window._thread is None:
            state["finished"] = True
            app.quit()

    window.fetch_departments()
    poll = QTimer()
    poll.timeout.connect(watch)
    poll.start(5_000)
    QTimer.singleShot(TIMEOUT_MS, app.quit)
    app.exec()

    if not state["finished"]:
        print("VERDICT: timed out before the crawl finished.")
        return 1

    roster = window._roster
    filled = [m for m in roster if m.department]
    with_id = [m for m in roster if m.user_id]
    print(f"elapsed       : {time.monotonic() - started:.0f}s")
    print(f"with dept     : {len(filled)} of {len(roster)}")
    print(f"with user_id  : {len(with_id)}  (these make the next crawl direct)")
    print(f"chips         : {window.department_names()}")
    missing = sorted(m.username for m in roster if not m.department)
    print(f"no dept ({len(missing)}) : {', '.join(missing)}")
    for message in shown:
        print(f"dialog        : {message.splitlines()[0][:160] if message else ''}")
    print("VERDICT: PROCEED" if filled else "VERDICT: nothing was read. STOP.")
    return 0 if filled else 1


if __name__ == "__main__":
    raise SystemExit(main())
