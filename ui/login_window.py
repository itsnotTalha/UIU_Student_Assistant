"""Modern, non-blocking UCAM login window."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

import keyring
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, Signal, Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.constants import APP_DISPLAY_NAME
from core.session_manager import SessionManager
from core.ucam_login import (
    LoginResult,
    UCAMBrowserError,
    UCAMConnectionError,
    UCAMLoginService,
    UCAMPageChangedError,
    UCAMTimeoutError,
)
from ui.dashboard_window import DashboardWindow


class LoginService(Protocol):
    """Interface accepted by the login window and its worker."""

    def login(self, student_id: str, password: str) -> bool: ...


class _LoginSignals(QObject):
    completed = Signal(object)
    failed = Signal(object)


class _LoginWorker(QRunnable):
    """Run Playwright authentication away from Qt's UI thread."""

    def __init__(
        self, service: LoginService, student_id: str, password: str
    ) -> None:
        super().__init__()
        self._service = service
        self._student_id = student_id
        self._password = password
        self.signals = _LoginSignals()

    @Slot()
    def run(self) -> None:
        try:
            result = self._service.login(self._student_id, self._password)
        except Exception as error:  # The integration layer owns concrete failures.
            self.signals.failed.emit(error)
        else:
            self.signals.completed.emit(result)
        finally:
            self._password = ""


class LoginWindow(QMainWindow):
    """Authenticate a student before creating the dashboard."""

    def __init__(
        self,
        login_service: LoginService | None = None,
        session_manager: SessionManager | None = None,
        dashboard_factory: Callable[[], QMainWindow] = DashboardWindow,
    ) -> None:
        super().__init__()
        self._login_service = login_service or UCAMLoginService()
        self._session_manager = session_manager or SessionManager()
        self._dashboard_factory = dashboard_factory
        self._thread_pool = QThreadPool.globalInstance()
        self._active_worker: _LoginWorker | None = None
        self.dashboard_window: QMainWindow | None = None

        self.setWindowTitle(APP_DISPLAY_NAME)
        self.setMinimumSize(760, 600)
        self.resize(920, 680)
        self._build_ui()
        self._apply_theme()

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(48, 48, 48, 48)

        card = QFrame()
        card.setObjectName("loginCard")
        card.setMaximumWidth(460)
        card.setMinimumWidth(400)

        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(48)
        shadow.setOffset(0, 16)
        shadow.setColor(QColor(0, 0, 0, 115))
        card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(44, 42, 44, 42)
        card_layout.setSpacing(0)

        title = QLabel("🎓  UIU Student Assistant")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel("Sign in with your UCAM account")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        student_label = QLabel("Student ID")
        student_label.setObjectName("fieldLabel")
        self.student_id_input = QLineEdit()
        self.student_id_input.setObjectName("studentIdInput")
        self.student_id_input.setPlaceholderText("e.g. 011XXXXXXXXX")
        self.student_id_input.setClearButtonEnabled(True)
        self.student_id_input.setAccessibleName("Student ID")
        self.student_id_input.returnPressed.connect(self.password_input_focus)

        password_label = QLabel("Password")
        password_label.setObjectName("fieldLabel")
        self.password_input = QLineEdit()
        self.password_input.setObjectName("passwordInput")
        self.password_input.setPlaceholderText("Enter your UCAM password")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setAccessibleName("Password")
        self.password_input.returnPressed.connect(self._attempt_login)

        self.remember_checkbox = QCheckBox("Remember securely with GNOME Keyring")
        self.remember_checkbox.setObjectName("rememberCheckbox")

        self.login_button = QPushButton("Login")
        self.login_button.setObjectName("loginButton")
        self.login_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.login_button.clicked.connect(self._attempt_login)

        self.loading_bar = QProgressBar()
        self.loading_bar.setObjectName("loadingBar")
        self.loading_bar.setRange(0, 0)
        self.loading_bar.setTextVisible(False)
        self.loading_bar.setFixedHeight(3)
        self.loading_bar.hide()

        self.status_label = QLabel()
        self.status_label.setObjectName("statusLabel")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setWordWrap(True)
        self.status_label.setMinimumHeight(42)
        self.status_label.setAccessibleName("Login status")

        privacy_note = QLabel(
            "Your password is sent only to UCAM and is never stored in the "
            "application database."
        )
        privacy_note.setObjectName("privacyNote")
        privacy_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        privacy_note.setWordWrap(True)

        card_layout.addWidget(title)
        card_layout.addSpacing(10)
        card_layout.addWidget(subtitle)
        card_layout.addSpacing(34)
        card_layout.addWidget(student_label)
        card_layout.addSpacing(8)
        card_layout.addWidget(self.student_id_input)
        card_layout.addSpacing(20)
        card_layout.addWidget(password_label)
        card_layout.addSpacing(8)
        card_layout.addWidget(self.password_input)
        card_layout.addSpacing(18)
        card_layout.addWidget(self.remember_checkbox)
        card_layout.addSpacing(24)
        card_layout.addWidget(self.login_button)
        card_layout.addWidget(self.loading_bar)
        card_layout.addSpacing(10)
        card_layout.addWidget(self.status_label)
        card_layout.addSpacing(10)
        card_layout.addWidget(privacy_note)

        root_layout.addStretch()
        root_layout.addWidget(card)
        root_layout.addStretch()
        self.setCentralWidget(root)

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            """
            QWidget#root {
                background-color: #0b1120;
                color: #e5e7eb;
                font-family: "Noto Sans", "DejaVu Sans", sans-serif;
                font-size: 14px;
            }
            QFrame#loginCard {
                background-color: #111827;
                border: 1px solid #263247;
                border-radius: 22px;
            }
            QLabel#title {
                color: #f8fafc;
                font-size: 25px;
                font-weight: 700;
            }
            QLabel#subtitle {
                color: #94a3b8;
                font-size: 14px;
            }
            QLabel#fieldLabel {
                color: #cbd5e1;
                font-size: 13px;
                font-weight: 600;
            }
            QLineEdit {
                min-height: 48px;
                padding: 0 15px;
                color: #f8fafc;
                background-color: #0f172a;
                border: 1px solid #334155;
                border-radius: 11px;
                selection-background-color: #2563eb;
            }
            QLineEdit:hover { border-color: #475569; }
            QLineEdit:focus {
                background-color: #111c32;
                border: 2px solid #3b82f6;
                padding: 0 14px;
            }
            QLineEdit:disabled { color: #64748b; background-color: #111827; }
            QCheckBox#rememberCheckbox { color: #94a3b8; spacing: 9px; }
            QCheckBox#rememberCheckbox::indicator {
                width: 17px;
                height: 17px;
                border: 1px solid #475569;
                border-radius: 5px;
                background-color: #0f172a;
            }
            QCheckBox#rememberCheckbox::indicator:checked {
                background-color: #2563eb;
                border-color: #3b82f6;
            }
            QPushButton#loginButton {
                min-height: 48px;
                color: white;
                background-color: #2563eb;
                border: none;
                border-radius: 11px;
                font-size: 15px;
                font-weight: 700;
            }
            QPushButton#loginButton:hover { background-color: #3b82f6; }
            QPushButton#loginButton:pressed { background-color: #1d4ed8; }
            QPushButton#loginButton:disabled { color: #bfdbfe; background-color: #1e40af; }
            QProgressBar#loadingBar {
                background: transparent;
                border: none;
                border-radius: 1px;
            }
            QProgressBar#loadingBar::chunk { background-color: #60a5fa; }
            QLabel#statusLabel { color: #f87171; font-size: 13px; }
            QLabel#privacyNote { color: #64748b; font-size: 11px; }
            """
        )

    @Slot()
    def password_input_focus(self) -> None:
        self.password_input.setFocus(Qt.FocusReason.TabFocusReason)

    @Slot()
    def _attempt_login(self) -> None:
        if self._active_worker is not None:
            return

        student_id = self.student_id_input.text().strip()
        password = self.password_input.text()
        if not student_id or not password:
            self._show_error("Enter your Student ID and password")
            return

        self._set_loading(True)
        worker = _LoginWorker(self._login_service, student_id, password)
        worker.signals.completed.connect(self._login_completed)
        worker.signals.failed.connect(self._login_failed)
        self._active_worker = worker
        self._thread_pool.start(worker)

    @Slot(object)
    def _login_completed(self, result: bool | LoginResult) -> None:
        self._active_worker = None
        success = result.success if isinstance(result, LoginResult) else result
        if not success:
            self.password_input.clear()
            self._set_loading(False)
            self._show_error("Invalid UCAM credentials")
            self.password_input.setFocus()
            return

        student_id = self.student_id_input.text().strip()
        if self.remember_checkbox.isChecked():
            try:
                self._session_manager.store_password(
                    student_id, self.password_input.text()
                )
            except keyring.errors.KeyringError:
                # Authentication succeeded; lack of a keyring must not block entry.
                pass

        self.password_input.clear()
        browser_context = getattr(self._login_service, "browser_context", None)
        if browser_context is not None:
            self._session_manager.browser_context = browser_context
        self.dashboard_window = self._dashboard_factory()
        set_last_sync = getattr(self.dashboard_window, "set_last_sync", None)
        if callable(set_last_sync):
            set_last_sync(getattr(self._login_service, "last_sync_at", None))
        self.dashboard_window.show()
        self.close()

    @Slot(object)
    def _login_failed(self, error: Exception) -> None:
        self._active_worker = None
        self.password_input.clear()
        self._set_loading(False)
        if isinstance(error, UCAMTimeoutError):
            message = "UCAM took too long to respond. Please try again."
        elif isinstance(error, UCAMConnectionError):
            message = "Unable to connect to UCAM. Check your connection."
        elif isinstance(error, UCAMBrowserError):
            message = "UCAM responded, but login could not be completed. Please retry."
        elif isinstance(error, UCAMPageChangedError):
            message = "UCAM login is temporarily unavailable."
        else:
            message = "Unable to connect to UCAM. Please try again."
        self._show_error(message)
        self.password_input.setFocus()

    def _set_loading(self, loading: bool) -> None:
        self.student_id_input.setDisabled(loading)
        self.password_input.setDisabled(loading)
        self.remember_checkbox.setDisabled(loading)
        self.login_button.setDisabled(loading)
        self.login_button.setText("Signing in…" if loading else "Login")
        self.status_label.clear()
        self.loading_bar.setVisible(loading)

    def _show_error(self, message: str) -> None:
        self.status_label.setText(message)
