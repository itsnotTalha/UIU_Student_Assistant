"""UCAM session and credential lifecycle boundaries."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import keyring

from app.constants import KEYRING_SERVICE_NAME


@dataclass(slots=True)
class SessionManager:
    """Own the active Playwright context without exposing credentials."""

    browser_context: Any | None = None

    @property
    def is_authenticated(self) -> bool:
        return self.browser_context is not None

    def store_password(self, student_id: str, password: str) -> None:
        keyring.set_password(KEYRING_SERVICE_NAME, student_id, password)

    def load_password(self, student_id: str) -> str | None:
        return keyring.get_password(KEYRING_SERVICE_NAME, student_id)

    def clear_password(self, student_id: str) -> None:
        try:
            keyring.delete_password(KEYRING_SERVICE_NAME, student_id)
        except keyring.errors.PasswordDeleteError:
            pass

    def close(self) -> None:
        if self.browser_context is not None:
            self.browser_context.close()
            self.browser_context = None
