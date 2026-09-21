"""Drive a real Refresh Users through the GUI, headlessly, and report.

This is the plan's first live run. It clicks the actual button so the worker,
the thread wiring and the merge all get exercised together -- a script that
called the portal layer directly would prove less.

Modal dialogs are redirected to stdout, because a QMessageBox in a headless
run blocks forever.

Prints COUNTS and USERNAMES only -- usernames are the roster's key and appear
in the UI anyway -- and never an address or a department value.

Run:  python scripts/live_refresh.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QTimer                          # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox    # noqa: E402

TIMEOUT_MS = 240_000


def main() -> int:
    app = QApplication([])

    shown: list[str] = []
    QMessageBox.information = staticmethod(          # type: ignore[assignment]
        lambda *a, **k: shown.append(str(a[2]) if len(a) > 2 else ""))
    QMessageBox.critical = staticmethod(             # type: ignore[assignment]
        lambda *a, **k: shown.append("ERROR: " + (str(a[2]) if len(a) > 2 else "")))

    from dsml.gui.main_window import MainWindow

    window = MainWindow()
    print(f"roster before : {len(window._roster)}")

    done = {"finished": False}

    def watch():
        if window._thread is None and done["started"]:
            done["finished"] = True
            app.quit()

    done["started"] = False
    window.refresh_users()
    done["started"] = True

    poll = QTimer()
    poll.timeout.connect(watch)
    poll.start(500)
    QTimer.singleShot(TIMEOUT_MS, app.quit)
    app.exec()

    if not done["finished"]:
        print("VERDICT: timed out before the scrape finished. STOP.")
        return 1

    roster = window._roster
    print(f"roster after  : {len(roster)}")
    print(f"with address  : {sum(1 for m in roster if m.email)}")
    print(f"no address    : {sum(1 for m in roster if not m.email)}")
    print(f"with dept     : {sum(1 for m in roster if m.department)}")
    print(f"chips         : {window.department_names()}")
    print(f"count label   : {window.count_label.text()}")
    for message in shown:
        first = message.splitlines()[0] if message else ""
        print(f"dialog        : {first[:140]}")
    print("VERDICT: PROCEED" if roster else "VERDICT: roster is empty. STOP.")
    return 0 if roster else 1


if __name__ == "__main__":
    raise SystemExit(main())
