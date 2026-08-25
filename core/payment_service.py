"""Payment summary synchronization from UCAM Student Home."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from playwright.sync_api import Page


class PaymentSummary(TypedDict):
    current_balance: float
    currency: str


class PaymentService:
    """Fetch and retain the current UCAM account balance."""

    BALANCE_SELECTOR = "#ctl00_MainContainer_FI_CurrentBalance"

    def __init__(self) -> None:
        self._summary: PaymentSummary | None = None

    def get_payment(self) -> PaymentSummary | None:
        return self._summary.copy() if self._summary is not None else None

    def clear(self) -> None:
        self._summary = None

    def sync_from_ucam(self, page: Page) -> PaymentSummary:
        text = page.locator(self.BALANCE_SELECTOR).inner_text().strip()
        match = re.search(r"[-+]?\d[\d,]*(?:\.\d+)?", text)
        if match is None:
            raise ValueError("UCAM current balance could not be parsed.")
        balance = float(match.group(0).replace(",", ""))
        self._summary = PaymentSummary(current_balance=balance, currency="BDT")
        return self._summary.copy()


_default_service = PaymentService()


def get_payment() -> PaymentSummary | None:
    return _default_service.get_payment()


def sync_payment(page: Page) -> PaymentSummary:
    return _default_service.sync_from_ucam(page)


def clear_payment() -> None:
    _default_service.clear()
