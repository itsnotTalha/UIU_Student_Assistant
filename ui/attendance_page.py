"""Modern, card-based attendance dashboard page."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.attendance_service import AttendanceItem, get_attendance
from ui.components import CardWidget, ProgressBarWidget, StatusBadgeWidget


def attendance_status(percentage: int) -> tuple[str, str, str]:
    """Return badge text, semantic tone, and accent color for a percentage."""
    if percentage >= 90:
        return "Safe", "success", "#22c55e"
    if percentage >= 70:
        return "Warning", "warning", "#f59e0b"
    return "Danger", "danger", "#ef4444"


class AttendancePage(QWidget):
    """Display overall and per-course attendance without table layouts."""

    def __init__(
        self,
        attendance_provider: Callable[[], list[AttendanceItem]] = get_attendance,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("dashboardPage")
        self._attendance_provider = attendance_provider
        self.course_cards: list[CardWidget] = []
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        page_content = QWidget()
        page_content.setObjectName("pageContent")
        layout = QVBoxLayout(page_content)
        layout.setContentsMargins(32, 30, 32, 36)
        layout.setSpacing(0)

        title = QLabel("Attendance")
        title.setObjectName("pageTitle")
        description = QLabel("Track your attendance and course standing from UCAM.")
        description.setObjectName("pageDescription")
        layout.addWidget(title)
        layout.addSpacing(6)
        layout.addWidget(description)
        layout.addSpacing(26)

        self.overall_card = CardWidget(
            "Overall attendance", "Combined attendance across synchronized courses."
        )
        self.overall_card.setMinimumHeight(230)
        self.overall_badge = StatusBadgeWidget("Not synced")
        self.overall_card.set_header_widget(self.overall_badge)

        metric_row = QHBoxLayout()
        metric_row.setContentsMargins(0, 0, 0, 0)
        metric_row.setSpacing(10)
        self.overall_value = QLabel("—")
        self.overall_value.setObjectName("overallAttendanceValue")
        percent_suffix = QLabel("%")
        percent_suffix.setObjectName("overallAttendanceSuffix")
        percent_suffix.setAlignment(Qt.AlignmentFlag.AlignBottom)
        metric_row.addWidget(self.overall_value)
        metric_row.addWidget(percent_suffix)
        metric_row.addStretch()
        self.overall_card.content_layout.addLayout(metric_row)

        self.overall_progress = ProgressBarWidget(None, "Attendance", "neutral")
        self.overall_card.add_widget(self.overall_progress)
        layout.addWidget(self.overall_card)
        layout.addSpacing(30)

        section_title = QLabel("Course attendance")
        section_title.setObjectName("sectionTitle")
        section_description = QLabel(
            "Present, absent, and remaining classes for each course."
        )
        section_description.setObjectName("pageDescription")
        layout.addWidget(section_title)
        layout.addSpacing(5)
        layout.addWidget(section_description)
        layout.addSpacing(18)

        self.course_grid = QGridLayout()
        self.course_grid.setContentsMargins(0, 0, 0, 0)
        self.course_grid.setHorizontalSpacing(20)
        self.course_grid.setVerticalSpacing(20)
        self.course_grid.setColumnStretch(0, 1)
        self.course_grid.setColumnStretch(1, 1)
        layout.addLayout(self.course_grid)

        self.empty_state = CardWidget(
            "No attendance data",
            "Attendance cards will appear after a successful UCAM sync.",
        )
        empty_message = QLabel("Connect to UCAM to load your course attendance.")
        empty_message.setObjectName("emptyState")
        empty_message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_state.add_widget(empty_message)
        layout.addWidget(self.empty_state)
        layout.addStretch()

        scroll_area = QScrollArea()
        scroll_area.setObjectName("pageScrollArea")
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll_area.setWidget(page_content)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.addWidget(scroll_area)

    def refresh(self) -> None:
        """Load attendance through the configured service function."""
        self.set_attendance(self._attendance_provider())

    def set_attendance(
        self, records: Sequence[Mapping[str, object] | AttendanceItem]
    ) -> None:
        """Render synchronized attendance records returned by the service."""
        normalized_records = [self._normalize_record(record) for record in records]
        self._clear_course_cards()
        self.empty_state.setVisible(not normalized_records)

        if not normalized_records:
            self.overall_value.setText("—")
            self.overall_badge.set_status("Not synced", "neutral")
            self.overall_progress.set_tone("neutral")
            self.overall_progress.set_value(None)
            return

        overall_percentage = self._calculate_overall(normalized_records)
        status_text, tone, accent = attendance_status(overall_percentage)
        self.overall_value.setText(str(overall_percentage))
        self.overall_value.setStyleSheet(f"color: {accent};")
        self.overall_badge.set_status(status_text, tone)
        self.overall_progress.set_tone(tone)
        self.overall_progress.set_value(overall_percentage)

        for index, record in enumerate(normalized_records):
            card = self._create_course_card(record)
            self.course_cards.append(card)
            self.course_grid.addWidget(card, index // 2, index % 2)

    def _create_course_card(self, record: AttendanceItem) -> CardWidget:
        percentage = record["percentage"]
        status_text, tone, accent = attendance_status(percentage)
        card = CardWidget(record["course"], "Attendance performance")
        card.setMinimumHeight(310)
        card.set_header_widget(StatusBadgeWidget(status_text, tone))

        percentage_row = QHBoxLayout()
        percentage_row.setContentsMargins(0, 0, 0, 0)
        percentage_value = QLabel(f"{percentage}%")
        percentage_value.setObjectName("courseAttendanceValue")
        percentage_value.setStyleSheet(f"color: {accent};")
        percentage_label = QLabel("Attendance")
        percentage_label.setObjectName("metricCaption")
        percentage_label.setAlignment(Qt.AlignmentFlag.AlignBottom)
        percentage_row.addWidget(percentage_value)
        percentage_row.addWidget(percentage_label)
        percentage_row.addStretch()
        card.content_layout.addLayout(percentage_row)
        card.add_widget(ProgressBarWidget(percentage, "Attendance rate", tone))

        stats = QHBoxLayout()
        stats.setContentsMargins(0, 4, 0, 0)
        stats.setSpacing(10)
        stats.addWidget(self._stat_tile("Present", record["present"], "#86efac"))
        stats.addWidget(self._stat_tile("Absent", record["absent"], "#fca5a5"))
        stats.addWidget(self._stat_tile("Remaining", record["remaining"], "#93c5fd"))
        card.content_layout.addLayout(stats)
        return card

    @staticmethod
    def _stat_tile(label: str, value: int, color: str) -> QFrame:
        tile = QFrame()
        tile.setObjectName("attendanceStat")
        layout = QVBoxLayout(tile)
        layout.setContentsMargins(12, 11, 12, 11)
        layout.setSpacing(3)
        value_label = QLabel(str(value))
        value_label.setObjectName("attendanceStatValue")
        value_label.setStyleSheet(f"color: {color};")
        caption = QLabel(label)
        caption.setObjectName("attendanceStatLabel")
        layout.addWidget(value_label)
        layout.addWidget(caption)
        return tile

    def _clear_course_cards(self) -> None:
        self.course_cards.clear()
        while self.course_grid.count():
            item = self.course_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    @staticmethod
    def _normalize_record(record: Mapping[str, object]) -> AttendanceItem:
        return AttendanceItem(
            course=str(record.get("course", "Unknown course")),
            present=max(0, int(record.get("present", 0))),
            absent=max(0, int(record.get("absent", 0))),
            remaining=max(0, int(record.get("remaining", 0))),
            percentage=max(0, min(100, int(record.get("percentage", 0)))),
        )

    @staticmethod
    def _calculate_overall(records: Sequence[AttendanceItem]) -> int:
        present = sum(record["present"] for record in records)
        completed = present + sum(record["absent"] for record in records)
        if completed:
            return round(present / completed * 100)
        return round(sum(record["percentage"] for record in records) / len(records))
