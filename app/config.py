"""Runtime configuration."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.constants import UCAM_LOGIN_URL, UCAM_STUDENT_HOME_URL


@dataclass(frozen=True, slots=True)
class UCAMSelectors:
    """Configurable selectors and signals for the current UCAM login flow."""

    username: tuple[str, ...] = (
        "#logMain_UserName",
        "input[name='logMain$UserName']",
        "input[placeholder*='Login Id' i]",
    )
    password: tuple[str, ...] = (
        "#logMain_Password",
        "input[name='logMain$Password']",
        "input[type='password']",
    )
    submit: tuple[str, ...] = (
        "#logMain_Button1",
        "input[name='logMain$Button1']",
        "input[type='submit'][value*='LOG IN' i]",
    )
    login_form: tuple[str, ...] = (
        "#frmLogIn",
        "form[action*='LogIn.aspx' i]",
    )
    authenticated: tuple[str, ...] = (
        "a[href*='logout' i]",
        "[id*='logout' i]",
        "input[value='logout' i]",
    )
    invalid_credentials: tuple[str, ...] = (
        ".validation-summary-errors",
        "[id*='loginerror' i]",
        "[id*='failuretext' i]",
    )


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Settings shared by the UI and UCAM integration layer."""

    ucam_login_url: str = UCAM_LOGIN_URL
    ucam_authenticated_probe_url: str = UCAM_STUDENT_HOME_URL
    browser_headless: bool = True
    request_timeout_ms: int = 30_000
    login_ready_timeout_ms: int = 5_000
    login_ready_cookie: str | None = "browserFingerprint"
    success_url_patterns: tuple[str, ...] = (
        r"/Security/StudentHome\.aspx(?:[?#].*)?$",
    )
    selectors: UCAMSelectors = field(default_factory=UCAMSelectors)


DEFAULT_CONFIG = AppConfig()
