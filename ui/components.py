"""Reusable presentation components for dashboard pages."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)


class CardWidget(QFrame):
    """A titled dashboard surface with a reusable content layout."""

    def __init__(
        self,
        title: str,
        subtitle: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("dashboardCard")

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(24, 22, 24, 24)
        outer_layout.setSpacing(0)

        self.header_layout = QHBoxLayout()
        self.header_layout.setContentsMargins(0, 0, 0, 0)
        self.header_layout.setSpacing(12)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(5)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("cardTitle")
        text_layout.addWidget(self.title_label)

        self.subtitle_label: QLabel | None = None
        if subtitle:
            self.subtitle_label = QLabel(subtitle)
            self.subtitle_label.setObjectName("cardSubtitle")
            self.subtitle_label.setWordWrap(True)
            text_layout.addWidget(self.subtitle_label)

        self.header_layout.addLayout(text_layout)
        self.header_layout.addStretch()
        outer_layout.addLayout(self.header_layout)
        outer_layout.addSpacing(22)

        self.content_layout = QVBoxLayout()
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(14)
        outer_layout.addLayout(self.content_layout)

    def set_header_widget(self, widget: QWidget) -> None:
        """Place a status or action widget at the right of the card header."""
        self.header_layout.addWidget(widget, alignment=Qt.AlignmentFlag.AlignTop)

    def add_widget(self, widget: QWidget, stretch: int = 0) -> None:
        self.content_layout.addWidget(widget, stretch)


class ProgressBarWidget(QWidget):
    """A compact labeled progress indicator with an optional unknown state."""

    def __init__(
        self,
        value: int | None = None,
        label: str = "Progress",
        tone: str = "info",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("progressWidget")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)

        labels = QHBoxLayout()
        labels.setContentsMargins(0, 0, 0, 0)
        self.label = QLabel(label)
        self.label.setObjectName("progressLabel")
        self.value_label = QLabel()
        self.value_label.setObjectName("progressValue")
        labels.addWidget(self.label)
        labels.addStretch()
        labels.addWidget(self.value_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("dashboardProgressBar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(9)

        layout.addLayout(labels)
        layout.addWidget(self.progress_bar)
        self.set_tone(tone)
        self.set_value(value)

    def set_tone(self, tone: str) -> None:
        """Set the semantic color of the progress fill."""
        colors = {
            "neutral": "#64748b",
            "info": "#3b82f6",
            "success": "#22c55e",
            "warning": "#f59e0b",
            "danger": "#ef4444",
        }
        color = colors.get(tone, colors["info"])
        self.progress_bar.setStyleSheet(
            "QProgressBar#dashboardProgressBar {"
            "background-color: #1e293b; border: none; border-radius: 4px;"
            "}"
            "QProgressBar#dashboardProgressBar::chunk {"
            f"background-color: {color}; border-radius: 4px;"
            "}"
        )

    def set_value(self, value: int | None) -> None:
        """Update progress, using ``None`` when no synchronized value exists."""
        if value is None:
            self.progress_bar.setValue(0)
            self.value_label.setText("—")
            self.setProperty("hasValue", False)
        else:
            normalized_value = max(0, min(100, int(value)))
            self.progress_bar.setValue(normalized_value)
            self.value_label.setText(f"{normalized_value}%")
            self.setProperty("hasValue", True)
        self.style().unpolish(self)
        self.style().polish(self)


class StatusBadgeWidget(QLabel):
    """Small semantic status pill used throughout the dashboard."""

    _COLORS = {
        "neutral": ("#94a3b8", "#1e293b", "#334155"),
        "info": ("#93c5fd", "#172554", "#1d4ed8"),
        "success": ("#86efac", "#052e16", "#166534"),
        "warning": ("#fde68a", "#422006", "#854d0e"),
        "danger": ("#fca5a5", "#450a0a", "#991b1b"),
    }

    def __init__(
        self,
        text: str,
        status: str = "neutral",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("statusBadge")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setContentsMargins(10, 5, 10, 5)
        self.set_status(text, status)

    def set_status(self, text: str, status: str = "neutral") -> None:
        foreground, background, border = self._COLORS.get(
            status, self._COLORS["neutral"]
        )
        self.setText(text)
        self.setStyleSheet(
            "QLabel#statusBadge {"
            f"color: {foreground}; background-color: {background};"
            f"border: 1px solid {border}; border-radius: 11px;"
            "font-size: 11px; font-weight: 700;"
            "}"
        )
