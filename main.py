"""Entry point for the Farmer ID Card Generation Software."""

import sys

from PySide6.QtWidgets import QApplication

from app.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Farmer ID Card Generator")
    app.setOrganizationName("AgriRecord")

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
