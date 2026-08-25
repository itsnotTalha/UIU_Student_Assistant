"""Session-aware, card-based UCAM assessment marks page."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.marks_service import (
    MarkContext,
    MarkItem,
    get_courses,
    get_mark_context,
    get_marks,
    get_sessions,
)
from ui.components import CardWidget, ProgressBarWidget, StatusBadgeWidget


class MarksPage(QWidget):
    """Display UCAM's assessment-wise results for a selected session/course."""

    def __init__(
        self,
        marks_provider: Callable[[str], list[MarkItem]] = get_marks,
        courses: Sequence[str] | None = None,
        parent: QWidget | None = None,
        sessions: Sequence[str] | None = None,
        courses_provider: Callable[[str | None], list[str]] = get_courses,
        context_provider: Callable[[str], MarkContext | None] = get_mark_context,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("dashboardPage")
        self._marks_provider = marks_provider
        self._courses_provider = courses_provider
        self._context_provider = context_provider
        self.assessment_cards: list[CardWidget] = []
        self._build_ui()

        session_items = get_sessions() if sessions is None else list(sessions)
        course_items = get_courses() if courses is None else list(courses)
        self.set_sessions(session_items)
        self.set_courses(course_items)

    def _build_ui(self) -> None:
        page_content = QWidget()
        page_content.setObjectName("pageContent")
        layout = QVBoxLayout(page_content)
        layout.setContentsMargins(32, 30, 32, 36)
        layout.setSpacing(0)

        title = QLabel("Assessment-wise marks")
        title.setObjectName("pageTitle")
        description = QLabel("Published UCAM assessment details without final results.")
        description.setObjectName("pageDescription")
        layout.addWidget(title)
        layout.addSpacing(6)
        layout.addWidget(description)
        layout.addSpacing(26)

        selector_card = CardWidget(
            "Academic selection", "Choose a session, then select a course."
        )
        selector_card.setObjectName("marksSelectorCard")
        selector_row = QHBoxLayout()
        selector_row.setContentsMargins(0, 0, 0, 0)
        selector_row.setSpacing(18)

        session_layout = QVBoxLayout()
        session_layout.setContentsMargins(0, 0, 0, 0)
        session_layout.setSpacing(7)
        session_label = QLabel("Session")
        session_label.setObjectName("fieldLabel")
        self.session_dropdown = QComboBox()
        self.session_dropdown.setObjectName("sessionDropdown")
        self.session_dropdown.setMinimumHeight(48)
        self.session_dropdown.setAccessibleName("Select Session")
        self.session_dropdown.currentIndexChanged.connect(self._session_selected)
        session_layout.addWidget(session_label)
        session_layout.addWidget(self.session_dropdown)

        course_layout = QVBoxLayout()
        course_layout.setContentsMargins(0, 0, 0, 0)
        course_layout.setSpacing(7)
        course_label = QLabel("Course")
        course_label.setObjectName("fieldLabel")
        self.course_dropdown = QComboBox()
        self.course_dropdown.setObjectName("courseDropdown")
        self.course_dropdown.setMinimumHeight(48)
        self.course_dropdown.setAccessibleName("Select Course")
        self.course_dropdown.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.course_dropdown.setMinimumContentsLength(32)
        self.course_dropdown.currentIndexChanged.connect(self._course_selected)
        course_layout.addWidget(course_label)
        course_layout.addWidget(self.course_dropdown)

        selector_row.addLayout(session_layout, 1)
        selector_row.addLayout(course_layout, 3)
        selector_card.content_layout.addLayout(selector_row)
        layout.addWidget(selector_card)
        layout.addSpacing(24)

        self.context_card = CardWidget(
            "Class participation", "Attendance context shown with UCAM marks."
        )
        self.context_card.setObjectName("marksContextCard")
        context_stats = QHBoxLayout()
        context_stats.setContentsMargins(0, 0, 0, 0)
        context_stats.setSpacing(12)
        self.total_classes_value = QLabel("—")
        self.present_classes_value = QLabel("—")
        context_stats.addWidget(
            self._context_stat("Total classes", self.total_classes_value)
        )
        context_stats.addWidget(
            self._context_stat("Present", self.present_classes_value)
        )
        self.context_card.content_layout.addLayout(context_stats)
        self.context_card.hide()
        layout.addWidget(self.context_card)
        layout.addSpacing(24)

        section_row = QHBoxLayout()
        section_row.setContentsMargins(0, 0, 0, 0)
        section_title = QLabel("Assessment results")
        section_title.setObjectName("sectionTitle")
        self.assessment_count = StatusBadgeWidget("Select a course")
        section_row.addWidget(section_title)
        section_row.addStretch()
        section_row.addWidget(self.assessment_count)
        layout.addLayout(section_row)
        layout.addSpacing(6)

        section_description = QLabel(
            "Class tests, best-of totals, assignments, and other published items."
        )
        section_description.setObjectName("pageDescription")
        layout.addWidget(section_description)
        layout.addSpacing(18)

        self.assessment_grid = QGridLayout()
        self.assessment_grid.setContentsMargins(0, 0, 0, 0)
        self.assessment_grid.setHorizontalSpacing(20)
        self.assessment_grid.setVerticalSpacing(20)
        for column in range(3):
            self.assessment_grid.setColumnStretch(column, 1)
        layout.addLayout(self.assessment_grid)

        self.empty_state = CardWidget(
            "Select a course",
            "Assessment cards will appear here after you choose a course.",
        )
        self.empty_message = QLabel("Use the course menu above to get started.")
        self.empty_message.setObjectName("emptyState")
        self.empty_message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_state.add_widget(self.empty_message)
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

    def set_sessions(self, sessions: Sequence[str]) -> None:
        unique_sessions = list(
            dict.fromkeys(session.strip() for session in sessions if session.strip())
        )
        self.session_dropdown.blockSignals(True)
        self.session_dropdown.clear()
        self.session_dropdown.addItem("Select Session", None)
        for session in unique_sessions:
            self.session_dropdown.addItem(session, session)
        self.session_dropdown.setCurrentIndex(1 if unique_sessions else 0)
        self.session_dropdown.setEnabled(bool(unique_sessions))
        self.session_dropdown.blockSignals(False)

    def set_courses(self, courses: Sequence[str]) -> None:
        """Replace course options while preserving full readable names."""
        unique_courses = list(
            dict.fromkeys(course.strip() for course in courses if course.strip())
        )
        self.course_dropdown.blockSignals(True)
        self.course_dropdown.clear()
        self.course_dropdown.addItem("Select Course", None)
        for course in unique_courses:
            self.course_dropdown.addItem(course, course)
            self.course_dropdown.setItemData(
                self.course_dropdown.count() - 1, course, Qt.ItemDataRole.ToolTipRole
            )
        self.course_dropdown.setCurrentIndex(0)
        self.course_dropdown.setEnabled(bool(unique_courses))
        self.course_dropdown.blockSignals(False)
        self._clear_assessment_cards()
        self.set_mark_context(None)

        if unique_courses:
            self._show_empty_state(
                "Select a course",
                "Assessment cards will appear after you choose a course.",
                "Use the course menu above to get started.",
            )
            self.assessment_count.set_status("Select a course", "neutral")
        else:
            self._show_empty_state(
                "No courses available",
                "No courses were synchronized for this session.",
                "Choose the current session or sync with UCAM again.",
            )
            self.assessment_count.set_status("No courses", "neutral")

    @Slot(int)
    def _session_selected(self, index: int) -> None:
        session = self.session_dropdown.itemData(index)
        self.set_courses(self._courses_provider(str(session)) if session else [])

    @Slot(int)
    def _course_selected(self, index: int) -> None:
        course = self.course_dropdown.itemData(index)
        if not course:
            self.set_marks([])
            self.set_mark_context(None)
            self._show_empty_state(
                "Select a course",
                "Assessment cards will appear after you choose a course.",
                "Use the course menu above to get started.",
            )
            self.assessment_count.set_status("Select a course", "neutral")
            return

        try:
            marks = self._marks_provider(str(course))
            context = self._context_provider(str(course))
        except Exception:
            self.set_marks([])
            self.set_mark_context(None)
            self._show_empty_state(
                "Marks unavailable",
                f"Could not load published assessments for {course}.",
                "Try syncing with UCAM again.",
            )
            self.assessment_count.set_status("Unavailable", "danger")
            return
        self.set_mark_context(context)
        self.set_marks(marks)

    def set_mark_context(self, context: Mapping[str, object] | None) -> None:
        if context is None:
            self.context_card.hide()
            self.total_classes_value.setText("—")
            self.present_classes_value.setText("—")
            return
        self.total_classes_value.setText(str(int(context.get("total_classes", 0))))
        self.present_classes_value.setText(str(int(context.get("present_classes", 0))))
        self.context_card.show()

    def set_marks(self, marks: Sequence[Mapping[str, object] | MarkItem]) -> None:
        records = [self._normalize_mark(mark) for mark in marks]
        self._clear_assessment_cards()
        self.empty_state.setVisible(not records)

        if not records:
            selected_course = self.course_dropdown.currentData()
            if selected_course:
                self._show_empty_state(
                    "No published marks",
                    "No assessment values are available for this course yet.",
                    "Published results will appear here after the next sync.",
                )
                self.assessment_count.set_status("0 assessments", "neutral")
            return

        count = len(records)
        label = "assessment" if count == 1 else "assessments"
        self.assessment_count.set_status(f"{count} {label}", "info")
        for index, mark in enumerate(records):
            card = self._create_assessment_card(mark)
            self.assessment_cards.append(card)
            self.assessment_grid.addWidget(card, index // 3, index % 3)

    def _create_assessment_card(self, mark: MarkItem) -> CardWidget:
        obtained = float(mark["obtained"])
        total = float(mark["total"])
        percentage = round(obtained / total * 100) if total > 0 else 0

        card = CardWidget(mark["assessment"], "Published result")
        card.setMinimumHeight(225)
        score_row = QHBoxLayout()
        score_row.setContentsMargins(0, 0, 0, 0)
        obtained_label = QLabel(self._format_number(obtained))
        obtained_label.setObjectName("marksObtained")
        divider = QLabel("/")
        divider.setObjectName("marksDivider")
        total_label = QLabel(self._format_number(total))
        total_label.setObjectName("marksTotal")
        score_row.addWidget(obtained_label)
        score_row.addWidget(divider)
        score_row.addWidget(total_label)
        score_row.addStretch()
        card.content_layout.addLayout(score_row)
        card.add_widget(ProgressBarWidget(percentage, "Score", "info"))
        return card

    @staticmethod
    def _context_stat(label: str, value_label: QLabel) -> QFrame:
        tile = QFrame()
        tile.setObjectName("marksStat")
        tile_layout = QVBoxLayout(tile)
        tile_layout.setContentsMargins(16, 12, 16, 12)
        tile_layout.setSpacing(3)
        value_label.setObjectName("marksStatValue")
        caption = QLabel(label)
        caption.setObjectName("marksStatLabel")
        tile_layout.addWidget(value_label)
        tile_layout.addWidget(caption)
        return tile

    def _show_empty_state(self, title: str, subtitle: str, message: str) -> None:
        self.empty_state.title_label.setText(title)
        if self.empty_state.subtitle_label is not None:
            self.empty_state.subtitle_label.setText(subtitle)
        self.empty_message.setText(message)
        self.empty_state.show()

    def _clear_assessment_cards(self) -> None:
        self.assessment_cards.clear()
        while self.assessment_grid.count():
            item = self.assessment_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    @staticmethod
    def _normalize_mark(mark: Mapping[str, object]) -> MarkItem:
        return MarkItem(
            assessment=str(mark.get("assessment", "Assessment")),
            obtained=max(0.0, float(mark.get("obtained", 0))),
            total=max(0.0, float(mark.get("total", 0))),
        )

    @staticmethod
    def _format_number(value: float) -> str:
        if value.is_integer():
            return str(int(value))
        return f"{value:.2f}".rstrip("0").rstrip(".")
