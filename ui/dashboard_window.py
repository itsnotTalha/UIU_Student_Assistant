"""Modern sidebar-based application dashboard."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.constants import APP_DISPLAY_NAME
from ui.attendance_page import AttendancePage
from ui.marks_page import MarksPage
from ui.payment_page import PaymentPage


class DashboardWindow(QMainWindow):
    """Primary navigation shell shown only after a successful login."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_DISPLAY_NAME)
        self.setMinimumSize(960, 640)
        self.resize(1180, 760)
        self._navigation_buttons: list[QPushButton] = []
        self._build_ui()
        self._apply_theme()
        self._show_page(0)

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("dashboardRoot")
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("dashboardHeader")
        header.setFixedHeight(82)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(28, 0, 32, 0)

        brand = QLabel("🎓  UIU Student Assistant")
        brand.setObjectName("dashboardBrand")
        self.last_sync_label = QLabel("Last sync: Not synced yet")
        self.last_sync_label.setObjectName("lastSyncLabel")
        self.last_sync_label.setAlignment(Qt.AlignmentFlag.AlignRight)

        header_layout.addWidget(brand)
        header_layout.addStretch()
        header_layout.addWidget(self.last_sync_label)
        root_layout.addWidget(header)

        body = QWidget()
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("dashboardSidebar")
        sidebar.setFixedWidth(228)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(18, 28, 18, 24)
        sidebar_layout.setSpacing(8)

        navigation_label = QLabel("NAVIGATION")
        navigation_label.setObjectName("navigationLabel")
        sidebar_layout.addWidget(navigation_label)
        sidebar_layout.addSpacing(10)

        self.navigation_group = QButtonGroup(self)
        self.navigation_group.setExclusive(True)
        navigation_items = (
            ("Attendance", "●"),
            ("Marks", "◆"),
            ("Payment", "■"),
        )
        for index, (label, icon) in enumerate(navigation_items):
            button = QPushButton(f"{icon}   {label}")
            button.setObjectName("navigationButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            button.setAccessibleName(f"Open {label}")
            self.navigation_group.addButton(button, index)
            self._navigation_buttons.append(button)
            sidebar_layout.addWidget(button)

        sidebar_layout.addStretch()
        version_label = QLabel("UIU Student Assistant")
        version_label.setObjectName("sidebarFooter")
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sidebar_layout.addWidget(version_label)

        self.page_stack = QStackedWidget()
        self.page_stack.setObjectName("dashboardStack")
        self.page_stack.addWidget(AttendancePage())
        self.page_stack.addWidget(MarksPage())
        self.page_stack.addWidget(PaymentPage())

        self.navigation_group.idClicked.connect(self._show_page)
        body_layout.addWidget(sidebar)
        body_layout.addWidget(self.page_stack, 1)
        root_layout.addWidget(body, 1)
        self.setCentralWidget(root)

    @Slot(int)
    def _show_page(self, index: int) -> None:
        if not 0 <= index < self.page_stack.count():
            return
        self.page_stack.setCurrentIndex(index)
        self._navigation_buttons[index].setChecked(True)

    def set_last_sync(self, synced_at: datetime | None) -> None:
        """Update the header after the data services complete a real sync."""
        if synced_at is None:
            text = "Not synced yet"
        else:
            text = synced_at.astimezone().strftime("%d %b %Y · %I:%M %p")
        self.last_sync_label.setText(f"Last sync: {text}")

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            """
            QWidget#dashboardRoot, QWidget#pageContent, QStackedWidget#dashboardStack,
            QScrollArea#pageScrollArea, QScrollArea#pageScrollArea > QWidget > QWidget {
                background-color: #0b1120;
                color: #e5e7eb;
                font-family: "Noto Sans", "DejaVu Sans", sans-serif;
                font-size: 14px;
            }
            QFrame#dashboardHeader {
                background-color: #0f172a;
                border-bottom: 1px solid #1e293b;
            }
            QLabel#dashboardBrand {
                color: #f8fafc;
                font-size: 21px;
                font-weight: 700;
            }
            QLabel#lastSyncLabel { color: #94a3b8; font-size: 12px; }
            QFrame#dashboardSidebar {
                background-color: #0f172a;
                border-right: 1px solid #1e293b;
            }
            QLabel#navigationLabel {
                color: #64748b;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1px;
                padding-left: 12px;
            }
            QPushButton#navigationButton {
                min-height: 46px;
                padding: 0 15px;
                color: #94a3b8;
                background-color: transparent;
                border: none;
                border-radius: 10px;
                text-align: left;
                font-size: 14px;
                font-weight: 600;
            }
            QPushButton#navigationButton:hover {
                color: #e2e8f0;
                background-color: #172033;
            }
            QPushButton#navigationButton:checked {
                color: #dbeafe;
                background-color: #1e3a8a;
            }
            QLabel#sidebarFooter { color: #475569; font-size: 10px; }
            QLabel#pageTitle {
                color: #f8fafc;
                font-size: 28px;
                font-weight: 700;
            }
            QLabel#pageDescription { color: #94a3b8; font-size: 14px; }
            QLabel#sectionTitle { color: #f1f5f9; font-size: 19px; font-weight: 700; }
            QFrame#dashboardCard, QFrame#courseSelectorCard,
            QFrame#marksSelectorCard, QFrame#marksContextCard {
                min-height: 220px;
                background-color: #111827;
                border: 1px solid #263247;
                border-radius: 16px;
            }
            QFrame#courseSelectorCard { min-height: 135px; max-height: 165px; }
            QFrame#marksSelectorCard { min-height: 190px; max-height: 220px; }
            QFrame#marksContextCard { min-height: 155px; max-height: 185px; }
            QLabel#cardTitle { color: #f1f5f9; font-size: 16px; font-weight: 700; }
            QLabel#cardSubtitle { color: #64748b; font-size: 12px; }
            QLabel#metricValue { color: #f8fafc; font-size: 34px; font-weight: 700; }
            QLabel#metricCaption { color: #94a3b8; font-size: 12px; }
            QLabel#overallAttendanceValue {
                color: #f8fafc;
                font-size: 46px;
                font-weight: 800;
            }
            QLabel#overallAttendanceSuffix {
                color: #64748b;
                font-size: 23px;
                font-weight: 700;
                padding-bottom: 7px;
            }
            QLabel#courseAttendanceValue {
                color: #f8fafc;
                font-size: 30px;
                font-weight: 800;
            }
            QFrame#attendanceStat {
                background-color: #0f172a;
                border: 1px solid #263247;
                border-radius: 10px;
            }
            QLabel#attendanceStatValue { font-size: 18px; font-weight: 800; }
            QLabel#attendanceStatLabel { color: #64748b; font-size: 10px; }
            QLabel#fieldLabel { color: #cbd5e1; font-size: 12px; font-weight: 700; }
            QComboBox#courseDropdown, QComboBox#sessionDropdown {
                min-height: 46px;
                padding: 0 15px;
                color: #e2e8f0;
                background-color: #0f172a;
                border: 1px solid #334155;
                border-radius: 10px;
                font-size: 13px;
            }
            QComboBox#courseDropdown:hover, QComboBox#sessionDropdown:hover {
                border-color: #475569;
            }
            QComboBox#courseDropdown:focus, QComboBox#sessionDropdown:focus {
                border: 2px solid #3b82f6;
            }
            QComboBox#courseDropdown:disabled, QComboBox#sessionDropdown:disabled {
                color: #64748b;
            }
            QComboBox#courseDropdown::drop-down, QComboBox#sessionDropdown::drop-down {
                width: 34px;
                border: none;
            }
            QComboBox#courseDropdown QAbstractItemView,
            QComboBox#sessionDropdown QAbstractItemView {
                color: #e2e8f0;
                background-color: #111827;
                border: 1px solid #334155;
                selection-background-color: #1d4ed8;
                padding: 6px;
                outline: none;
            }
            QLabel#marksObtained { color: #60a5fa; font-size: 34px; font-weight: 800; }
            QLabel#marksDivider { color: #475569; font-size: 23px; font-weight: 600; }
            QLabel#marksTotal { color: #cbd5e1; font-size: 23px; font-weight: 700; }
            QFrame#marksStat {
                background-color: #0f172a;
                border: 1px solid #263247;
                border-radius: 10px;
            }
            QLabel#marksStatValue { color: #93c5fd; font-size: 22px; font-weight: 800; }
            QLabel#marksStatLabel { color: #64748b; font-size: 11px; }
            QLabel#emptyState {
                min-height: 110px;
                color: #64748b;
                font-size: 13px;
                line-height: 1.5;
            }
            QLabel#progressLabel { color: #94a3b8; font-size: 12px; }
            QLabel#progressValue { color: #cbd5e1; font-size: 12px; font-weight: 700; }
            QProgressBar#dashboardProgressBar {
                background-color: #1e293b;
                border: none;
                border-radius: 4px;
            }
            QProgressBar#dashboardProgressBar::chunk {
                background-color: #3b82f6;
                border-radius: 4px;
            }
            QScrollBar:vertical {
                width: 8px;
                background: transparent;
                margin: 3px;
            }
            QScrollBar::handle:vertical {
                min-height: 30px;
                background: #334155;
                border-radius: 4px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0;
            }
            """
        )
