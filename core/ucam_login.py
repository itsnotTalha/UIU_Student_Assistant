"""Playwright-backed authentication for the UIU UCAM portal."""

from __future__ import annotations

import re
import time
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from playwright.sync_api import (
    Browser,
    BrowserContext,
    Error as PlaywrightError,
    Locator,
    Page,
    Playwright,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

from app.config import AppConfig, DEFAULT_CONFIG
from core.attendance_service import clear_attendance, sync_attendance
from core.marks_service import clear_marks, sync_marks
from core.payment_service import clear_payment, sync_payment

if TYPE_CHECKING:
    from playwright.sync_api import Response


logger = logging.getLogger(__name__)


class UCAMLoginError(RuntimeError):
    """Base error for UCAM authentication failures other than credentials."""


class UCAMTimeoutError(UCAMLoginError):
    """Raised when UCAM does not respond within the configured timeout."""


class UCAMConnectionError(UCAMLoginError):
    """Raised when the UCAM page cannot be reached or loaded."""


class UCAMBrowserError(UCAMLoginError):
    """Raised when browser automation fails after UCAM is reachable."""


class UCAMPageChangedError(UCAMLoginError):
    """Raised when the page no longer exposes a recognizable login outcome."""


# Compatibility with the exception name exposed by the initial scaffold.
UCAMLoginNotImplementedError = UCAMPageChangedError


@dataclass(frozen=True, slots=True)
class LoginResult:
    """Compatibility result used by callers of :meth:`authenticate`."""

    success: bool
    message: str = ""


class UCAMLoginService:
    """Log in to UCAM and retain the authenticated Playwright session.

    A successful call leaves ``browser_context`` and ``page`` open for the
    attendance, marks, and payment services. Call :meth:`close` when the user
    logs out or the application exits.
    """

    def __init__(self, config: AppConfig = DEFAULT_CONFIG) -> None:
        self.config = config
        self.playwright: Playwright | None = None
        self.browser: Browser | None = None
        self.browser_context: BrowserContext | None = None
        self.page: Page | None = None
        self.last_error: str | None = None
        self.last_sync_at: datetime | None = None
        self.sync_errors: dict[str, str] = {}

    @property
    def is_authenticated(self) -> bool:
        return self.browser_context is not None and self.page is not None

    def login(self, student_id: str, password: str) -> bool:
        """Authenticate against UCAM, returning ``True`` only on verified success.

        Invalid credentials return ``False``. Network failures, timeouts, and an
        unrecognized UCAM page raise the corresponding ``UCAMLoginError`` subtype.
        """
        student_id = student_id.strip()
        if not student_id or not password:
            return False

        self.close()
        self.last_error = None
        self.last_sync_at = None
        self.sync_errors.clear()
        clear_attendance()
        clear_marks()
        clear_payment()
        try:
            self._start_browser()
            assert self.page is not None

            response = self.page.goto(
                self.config.ucam_login_url,
                wait_until="load",
                timeout=self.config.request_timeout_ms,
            )
            self._validate_response(response)

            username_field = self._visible_locator(self.config.selectors.username)
            password_field = self._visible_locator(self.config.selectors.password)
            submit_button = self._visible_locator(self.config.selectors.submit)
            self._wait_until_login_ready()

            username_field.fill(student_id)
            password_field.fill(password)
            # UCAM uses an ASP.NET postback. Waiting for its POST response is more
            # reliable than Playwright's navigation waiter because a successful
            # login can replace/redirect the page while the click is still waiting.
            try:
                with self.page.expect_response(
                    self._is_login_post_response,
                    timeout=self.config.request_timeout_ms,
                ) as response_info:
                    submit_button.click(
                        timeout=self.config.request_timeout_ms,
                        no_wait_after=True,
                    )
                submission_response = response_info.value
                if submission_response.status >= 500:
                    raise UCAMConnectionError(
                        f"UCAM returned HTTP status {submission_response.status}."
                    )

                # Allow the response's redirect or document replacement to settle.
                self.page.wait_for_timeout(400)
                self._select_active_page()
            except (PlaywrightTimeoutError, PlaywrightError):
                recovered_result = self._recover_submitted_session()
                if recovered_result is not None:
                    if recovered_result:
                        self._sync_dashboard_data()
                    else:
                        self.close()
                    return recovered_result
                raise

            if self._authentication_succeeded():
                self._sync_dashboard_data()
                return True

            if self._has_explicit_rejection():
                self.close()
                return False

            if self._login_form_is_visible():
                # UCAM can finish its postback on the login URL. Probe a protected
                # page with the same context before calling the credentials invalid.
                if self._probe_authenticated_session():
                    self._sync_dashboard_data()
                    return True
                self.close()
                return False

            raise UCAMPageChangedError(
                "UCAM returned an unrecognized page after login submission."
            )
        except PlaywrightTimeoutError as error:
            self.last_error = str(error)
            logger.warning("UCAM login timed out: %s", error)
            self.close()
            raise UCAMTimeoutError(
                "UCAM did not respond before the login timeout."
            ) from error
        except PlaywrightError as error:
            self.last_error = str(error)
            logger.warning("UCAM browser operation failed: %s", error)
            self.close()
            if self._is_network_error(error):
                raise UCAMConnectionError(
                    "Unable to connect to UCAM."
                ) from error
            raise UCAMBrowserError(
                "UCAM was reachable, but browser automation could not complete."
            ) from error
        except UCAMLoginError:
            self.close()
            raise
        except Exception:
            self.close()
            raise

    def authenticate(self, student_id: str, password: str) -> LoginResult:
        """Compatibility adapter for the original login-window contract."""
        success = self.login(student_id, password)
        message = "" if success else "Invalid UCAM credentials"
        return LoginResult(success=success, message=message)

    def _start_browser(self) -> None:
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            headless=self.config.browser_headless
        )
        self.browser_context = self.browser.new_context()
        self.page = self.browser_context.new_page()
        self.page.set_default_timeout(self.config.request_timeout_ms)

    def _visible_locator(self, selectors: tuple[str, ...]) -> Locator:
        assert self.page is not None
        locator = self.page.locator(", ".join(selectors)).first
        locator.wait_for(state="visible", timeout=self.config.request_timeout_ms)
        return locator

    def _authentication_succeeded(self) -> bool:
        assert self.page is not None
        if self._login_form_is_visible():
            return False
        current_url = self.page.url
        if any(
            re.search(pattern, current_url, flags=re.IGNORECASE)
            for pattern in self.config.success_url_patterns
        ):
            return True
        return self._any_visible(self.config.selectors.authenticated)

    def _has_explicit_rejection(self) -> bool:
        assert self.page is not None
        return self._any_visible(self.config.selectors.invalid_credentials)

    def _login_form_is_visible(self) -> bool:
        assert self.page is not None
        return self._any_visible(self.config.selectors.login_form)

    def _probe_authenticated_session(self) -> bool:
        assert self.page is not None
        response = self.page.goto(
            self.config.ucam_authenticated_probe_url,
            wait_until="load",
            timeout=self.config.request_timeout_ms,
        )
        self._validate_response(response)
        return self._authentication_succeeded()

    def _sync_dashboard_data(self) -> None:
        """Collect UI snapshots while still on Playwright's owning thread."""
        assert self.page is not None
        if "studenthome.aspx" not in self.page.url.lower():
            response = self.page.goto(
                self.config.ucam_authenticated_probe_url,
                wait_until="domcontentloaded",
                timeout=self.config.request_timeout_ms,
            )
            self._validate_response(response)
        if self._login_form_is_visible():
            raise UCAMPageChangedError("UCAM session expired before synchronization.")

        synchronized_sections = 0
        for section, synchronizer in (
            ("attendance", sync_attendance),
            ("payment", sync_payment),
            ("marks", sync_marks),
        ):
            try:
                synchronizer(self.page)
                synchronized_sections += 1
            except Exception as error:
                self.sync_errors[section] = str(error)
                logger.warning("UCAM %s synchronization failed: %s", section, error)

        if synchronized_sections:
            self.last_sync_at = datetime.now().astimezone()

    def _recover_submitted_session(self) -> bool | None:
        """Recover when UCAM's postback interrupts Playwright navigation.

        ``True`` means the protected page verified the session, ``False`` means
        it redirected to login, and ``None`` means recovery itself was impossible.
        """
        try:
            if not self._select_active_page():
                return None

            if self._authentication_succeeded():
                return True
            return self._probe_authenticated_session()
        except (PlaywrightTimeoutError, PlaywrightError, UCAMLoginError) as error:
            logger.warning("Could not recover UCAM postback session: %s", error)
            return None

    def _select_active_page(self) -> bool:
        """Select the newest open page after UCAM redirects or opens a new tab."""
        if self.browser_context is None:
            return False
        open_pages = [page for page in self.browser_context.pages if not page.is_closed()]
        if not open_pages:
            return False
        self.page = open_pages[-1]
        self.page.set_default_timeout(self.config.request_timeout_ms)
        return True

    @staticmethod
    def _is_login_post_response(response: Response) -> bool:
        return (
            response.request.method.upper() == "POST"
            and "login.aspx" in response.url.lower()
        )

    def _wait_until_login_ready(self) -> None:
        """Wait for UCAM's client-side browser fingerprint initialization."""
        cookie_name = self.config.login_ready_cookie
        if cookie_name is None:
            return
        assert self.browser_context is not None
        assert self.page is not None

        deadline = time.monotonic() + self.config.login_ready_timeout_ms / 1000
        while time.monotonic() < deadline:
            cookies = self.browser_context.cookies()
            if any(cookie["name"] == cookie_name for cookie in cookies):
                return
            self.page.wait_for_timeout(100)

        raise UCAMPageChangedError(
            "UCAM did not initialize its browser fingerprint for login."
        )

    def _any_visible(self, selectors: tuple[str, ...]) -> bool:
        assert self.page is not None
        for selector in selectors:
            locator = self.page.locator(selector)
            try:
                if locator.count() and locator.first.is_visible():
                    return True
            except PlaywrightError:
                continue
        return False

    @staticmethod
    def _validate_response(response: Response | None) -> None:
        if response is None:
            raise UCAMConnectionError("UCAM returned no response.")
        if response.status >= 400:
            raise UCAMConnectionError(
                f"UCAM returned HTTP status {response.status}."
            )

    @staticmethod
    def _is_network_error(error: PlaywrightError) -> bool:
        message = str(error).lower()
        network_markers = (
            "err_connection_refused",
            "err_connection_reset",
            "err_connection_closed",
            "err_name_not_resolved",
            "err_internet_disconnected",
            "err_network_changed",
            "err_proxy_connection_failed",
            "err_tunnel_connection_failed",
            "err_address_unreachable",
            "err_ssl_protocol_error",
            "err_cert_",
        )
        return any(marker in message for marker in network_markers)

    def close(self) -> None:
        """Close all browser resources owned by this service."""
        for resource_name in ("page", "browser_context", "browser"):
            resource = getattr(self, resource_name)
            if resource is not None:
                try:
                    resource.close()
                except PlaywrightError:
                    pass
                setattr(self, resource_name, None)

        if self.playwright is not None:
            try:
                self.playwright.stop()
            except PlaywrightError:
                pass
            self.playwright = None


# Backward-compatible name for code built against the initial scaffold.
UCAMLogin = UCAMLoginService
