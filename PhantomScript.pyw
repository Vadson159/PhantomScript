"""
PhantomScript — Floating teleprompter overlay for Windows.

Entry point.  Run with:
    pythonw PhantomScript.pyw
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path


def main():
    root_dir = (
        Path(sys.executable).resolve().parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent
    )
    try:
        import logging
        from PyQt6.QtWidgets import QApplication
        from phantomscript import __version__
        from phantomscript.app import PhantomApp

        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        )

        app = QApplication(sys.argv)
        app.setApplicationName("PhantomScript")
        app.setApplicationVersion(__version__)

        phantom = PhantomApp(app)  # noqa: F841
        sys.exit(app.exec())
    except Exception as exc:
        crash_file = root_dir / "crash.log"
        try:
            with open(crash_file, "w", encoding="utf-8") as fh:
                traceback.print_exc(file=fh)
        except OSError:
            pass
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                f"Критическая ошибка запуска PhantomScript!\n\n{exc}\n\nПодробности сохранены в файл:\n{crash_file}",
                "PhantomScript - Ошибка",
                0x10,
            )


if __name__ == "__main__":
    main()
