"""Application entry point for UIU Student Assistant."""

from __future__ import annotations

import sys

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from app.constants import APP_DISPLAY_NAME, ORGANIZATION_NAME
from ui.login_window import LoginWindow


def create_application(argv: list[str] | None = None) -> QApplication:
    """Create and configure the Qt application."""
    application = QApplication(argv if argv is not None else sys.argv)
    application.setApplicationName(APP_DISPLAY_NAME)
    application.setOrganizationName(ORGANIZATION_NAME)
    application.setStyle("Fusion")
    application.setFont(QFont("Noto Sans", 10))
    return application


def main() -> int:
    """Start the application at the login window."""
    application = create_application()
    login_window = LoginWindow()
    login_window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
