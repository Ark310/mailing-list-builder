"""Entry point: python -m dsml"""
from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    from PySide6.QtWidgets import QApplication

    from dsml.gui.splash import startup_splash

    app = QApplication(argv if argv is not None else sys.argv)
    # The splash closes in the context manager's finally, so a MainWindow
    # constructor that raises cannot leave a branded rectangle on screen with
    # no window behind it and no error visible.
    with startup_splash() as splash:
        from dsml.gui.main_window import MainWindow

        window = MainWindow(splash=splash)
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
