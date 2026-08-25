"""Attendance synchronization from the authenticated UCAM Student Home."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from playwright.sync_api import Page


class AttendanceItem(TypedDict):
    """Serializable attendance record consumed by the UI."""

    course: str
    present: int
    absent: int
    remaining: int
    percentage: int


class AttendanceService:
    """Fetch and retain the current student's attendance summary."""

    def __init__(self) -> None:
        self._records: list[AttendanceItem] = []

    def get_attendance(self) -> list[AttendanceItem]:
        return [record.copy() for record in self._records]

    def clear(self) -> None:
        self._records.clear()

    def sync_from_ucam(self, page: Page) -> list[AttendanceItem]:
        """Call UCAM's authenticated attendance summary web method."""
        student_id = page.locator("#ctl00_lbtnUserName").inner_text().strip()
        if not student_id:
            raise RuntimeError("UCAM did not expose the authenticated student ID.")

        payload = page.evaluate(
            """
            async ({ studentId }) => {
                const response = await fetch(
                    new URL(
                        "/Security/StudentHome.aspx/GetStudentAttendanceSummary",
                        window.location.origin
                    ),
                    {
                        method: "POST",
                        credentials: "same-origin",
                        headers: { "Content-Type": "application/json; charset=utf-8" },
                        body: JSON.stringify({ roll: studentId })
                    }
                );
                if (!response.ok) {
                    throw new Error(`Attendance request failed: ${response.status}`);
                }
                return await response.json();
            }
            """,
            {"studentId": student_id},
        )
        self._records = self.parse_payload(payload)
        return self.get_attendance()

    @classmethod
    def parse_payload(cls, payload: object) -> list[AttendanceItem]:
        """Normalize the ASP.NET ``{d: [...]}`` response into UI records."""
        data = payload.get("d", []) if isinstance(payload, dict) else payload
        if isinstance(data, str):
            data = json.loads(data)
        if not isinstance(data, list):
            raise ValueError("Unexpected UCAM attendance response.")

        records: list[AttendanceItem] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            present = cls._to_int(item.get("PresentCount"))
            absent = cls._to_int(item.get("AbsentCount"))
            remaining = cls._to_int(item.get("RemainClass"))
            completed = present + absent
            percentage_value = item.get("AttendancePercent")
            percentage = (
                cls._to_int(percentage_value)
                if percentage_value not in (None, "")
                else round(present / completed * 100) if completed else 0
            )

            formal_code = str(
                item.get("FormalCode") or item.get("CourseCode") or "Course"
            ).strip()
            section = str(item.get("SectionName") or "").strip()
            course = formal_code
            if section and section.lower() not in formal_code.lower():
                course = f"{formal_code} · {section}"

            records.append(
                AttendanceItem(
                    course=course,
                    present=present,
                    absent=absent,
                    remaining=remaining,
                    percentage=max(0, min(100, percentage)),
                )
            )
        return records

    @staticmethod
    def _to_int(value: object) -> int:
        try:
            return max(0, round(float(str(value or 0).replace(",", ""))))
        except (TypeError, ValueError):
            return 0


_default_service = AttendanceService()


def get_attendance() -> list[AttendanceItem]:
    """Return the most recently synchronized attendance snapshot."""
    return _default_service.get_attendance()


def sync_attendance(page: Page) -> list[AttendanceItem]:
    """Synchronize the module-level attendance snapshot."""
    return _default_service.sync_from_ucam(page)


def clear_attendance() -> None:
    _default_service.clear()
