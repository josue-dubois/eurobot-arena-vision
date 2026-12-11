"""Desktop application around arena_vision. Author: Claude."""

import sys

from PySide6.QtWidgets import QApplication

from .window import MainWindow


def main() -> None:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.resize(1280, 800)
    window.show()
    sys.exit(app.exec())
