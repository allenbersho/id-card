"""Entry point for Alen CardStudio."""

import ctypes
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.main_window import MainWindow
from app.paths import APP_ICON_PATH


def _set_windows_app_id() -> None:
    """Ensure Windows taskbar displays Alen CardStudio's icon instead of Python's."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AlenNetCenter.AlenCardStudio.1.0")
        except Exception:
            pass


def main() -> int:
    _set_windows_app_id()

    app = QApplication(sys.argv)
    app.setApplicationName("Alen CardStudio")
    app.setOrganizationName("Alen Net Center")
    if APP_ICON_PATH.exists():
        app.setWindowIcon(QIcon(str(APP_ICON_PATH)))

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
  