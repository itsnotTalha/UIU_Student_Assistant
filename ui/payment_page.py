"""Payment summary dashboard page."""

from __future__ import annotations

from collections.abc import Callable, Mapping

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from core.payment_service import PaymentSummary, get_payment
from ui.components import CardWidget, StatusBadgeWidget


class PaymentPage(QWidget):
    def __init__(
        self,
        payment_provider: Callable[[], PaymentSummary | None] = get_payment,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("dashboardPage")

        page_content = QWidget()
        page_content.setObjectName("pageContent")
        layout = QVBoxLayout(page_content)
        layout.setContentsMargins(32, 30, 32, 32)
        layout.setSpacing(24)

        title = QLabel("Payment")
        title.setObjectName("pageTitle")
        description = QLabel("View your current UCAM account balance.")
        description.setObjectName("pageDescription")
        layout.addWidget(title)
        layout.addWidget(description)

        cards = QGridLayout()
        cards.setHorizontalSpacing(20)
        cards.setVerticalSpacing(20)
        cards.setColumnStretch(0, 1)
        cards.setColumnStretch(1, 2)

        balance = CardWidget("Account overview", "Current UCAM payment status.")
        self.status_badge = StatusBadgeWidget("Not synced")
        balance.set_header_widget(self.status_badge)
        self.amount_value = QLabel("BDT —")
        self.amount_value.setObjectName("metricValue")
        amount_caption = QLabel("Current balance")
        amount_caption.setObjectName("metricCaption")
        self.balance_note = QLabel("Negative balance means advance payment.")
        self.balance_note.setObjectName("cardSubtitle")
        balance.add_widget(self.amount_value)
        balance.add_widget(amount_caption)
        balance.add_widget(self.balance_note)

        history = CardWidget("Payment history", "Recent payment records from UCAM.")
        empty_state = QLabel(
            "Transaction history is not synchronized yet.\n"
            "Your current balance is shown from Student Home."
        )
        empty_state.setObjectName("emptyState")
        empty_state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        history.add_widget(empty_state, 1)

        cards.addWidget(balance, 0, 0)
        cards.addWidget(history, 0, 1)
        layout.addLayout(cards)
        layout.addStretch()

        scroll_area = QScrollArea()
        scroll_area.setObjectName("pageScrollArea")
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll_area.setWidget(page_content)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.addWidget(scroll_area)
        self.set_payment(payment_provider())

    def set_payment(self, summary: Mapping[str, object] | None) -> None:
        if summary is None:
            self.amount_value.setText("BDT —")
            self.status_badge.set_status("Not synced", "neutral")
            return

        balance = float(summary.get("current_balance", 0))
        currency = str(summary.get("currency", "BDT"))
        self.amount_value.setText(f"{currency} {balance:,.2f}")
        if balance > 0:
            self.status_badge.set_status("Balance due", "warning")
        elif balance < 0:
            self.status_badge.set_status("Advance", "success")
        else:
            self.status_badge.set_status("Clear", "success")
