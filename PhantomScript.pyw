"""
PhantomScript — Floating teleprompter overlay for Windows.

Entry point.  Run with:
    python main.py
"""

import sys


import traceback

def main():
    try:
        import logging
        from PyQt6.QtWidgets import QApplication
        from phantomscript.app import PhantomApp

        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        )

        app = QApplication(sys.argv)
        app.setApplicationName("PhantomScript")
        app.setApplicationVersion("0.1.0")

        phantom = PhantomApp(app)                          # noqa: F841

        sys.exit(app.exec())
    except Exception as e:
        with open("crash.log", "w", encoding="utf-8") as f:
            traceback.print_exc(file=f)
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, f"Критическая ошибка запуска PhantomScript!\n\n{str(e)}\n\nПодробности сохранены в файл crash.log", "PhantomScript - Ошибка", 0x10)

if __name__ == "__main__":
    main()
