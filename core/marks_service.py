"""Marks synchronization from UCAM's assessment-wise results page."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, TypedDict

from app.constants import UCAM_MARKS_URL

if TYPE_CHECKING:
    from playwright.sync_api import Page, Response


class MarkItem(TypedDict):
    assessment: str
    obtained: int | float
    total: int | float


class MarkContext(TypedDict):
    total_classes: int
    present_classes: int


class MarksService:
    """Cache current-session course options and assessment results."""

    SESSION_SELECTOR = "#ctl00_MainContainer_ddlAcaCalBatch"
    COURSE_SELECTOR = "#ctl00_MainContainer_ddlCourse"
    RESULTS_SELECTOR = "#ctl00_MainContainer_pnStudentMarkDisEntryView"

    def __init__(self) -> None:
        self._sessions: list[str] = []
        self._active_session: str | None = None
        self._courses: list[str] = []
        self._marks: dict[str, list[MarkItem]] = {}
        self._contexts: dict[str, MarkContext] = {}

    def get_sessions(self) -> list[str]:
        return list(self._sessions)

    def get_courses(self, session: str | None = None) -> list[str]:
        if session is not None and session != self._active_session:
            return []
        return list(self._courses)

    def get_marks(self, course: str) -> list[MarkItem]:
        return [mark.copy() for mark in self._marks.get(course, [])]

    def get_mark_context(self, course: str) -> MarkContext | None:
        context = self._contexts.get(course)
        return context.copy() if context is not None else None

    def clear(self) -> None:
        self._sessions.clear()
        self._active_session = None
        self._courses.clear()
        self._marks.clear()
        self._contexts.clear()

    def sync_from_ucam(self, page: Page) -> list[str]:
        """Select the latest session and preload available course results."""
        response = page.goto(UCAM_MARKS_URL, wait_until="domcontentloaded")
        if response is None or response.status >= 400:
            raise RuntimeError("UCAM marks page could not be loaded.")
        if page.locator("#frmLogIn, #logMain_UserName").count():
            raise RuntimeError("UCAM session expired while loading marks.")

        sessions = self._select_options(page, self.SESSION_SELECTOR)
        if not sessions:
            self.clear()
            return []
        self._sessions = [self._session_label(option["text"]) for option in sessions]
        self._active_session = self._sessions[0]
        self._postback_select(page, self.SESSION_SELECTOR, sessions[0]["value"])

        course_options = self._select_options(page, self.COURSE_SELECTOR)
        self._courses = []
        self._marks = {}
        self._contexts = {}
        used_labels: set[str] = set()
        for option in course_options:
            label = self._course_label(option["text"])
            if label in used_labels:
                label = option["text"].strip()
            used_labels.add(label)
            self._courses.append(label)

            self._postback_select(page, self.COURSE_SELECTOR, option["value"])
            tables = page.locator(f"{self.RESULTS_SELECTOR} table").evaluate_all(
                """
                tables => tables.map(table => ({
                    headers: Array.from(table.querySelectorAll("tr"))
                        .filter(row => row.querySelectorAll("th").length)
                        .map(row => Array.from(row.querySelectorAll("th")).map(cell => ({
                            text: cell.innerText.trim(),
                            colspan: Number(cell.getAttribute("colspan") || 1),
                            rowspan: Number(cell.getAttribute("rowspan") || 1)
                        }))),
                    rows: Array.from(table.querySelectorAll("tr"))
                        .filter(row => row.querySelectorAll("td").length)
                        .map(row => Array.from(row.querySelectorAll("td"))
                            .map(cell => cell.innerText.trim()))
                }))
                """
            )
            context, marks = self.parse_tables(tables)
            self._contexts[label] = context
            self._marks[label] = marks
        return self.get_courses()

    def _postback_select(self, page: Page, selector: str, value: str) -> None:
        with page.expect_response(self._is_marks_post_response) as response_info:
            page.locator(selector).select_option(value=value, no_wait_after=True)
        if response_info.value.status >= 500:
            raise RuntimeError(
                f"UCAM marks request failed: {response_info.value.status}"
            )
        page.wait_for_timeout(500)

    @staticmethod
    def _select_options(page: Page, selector: str) -> list[dict[str, str]]:
        return page.locator(f"{selector} option").evaluate_all(
            """
            options => options
                .filter(option => option.value && option.value !== "0")
                .map(option => ({
                    value: option.value,
                    text: option.textContent.trim()
                }))
            """
        )

    @staticmethod
    def _is_marks_post_response(response: Response) -> bool:
        return (
            response.request.method.upper() == "POST"
            and "itemwisedetailsmarksforstudent.aspx" in response.url.lower()
        )

    @staticmethod
    def _course_label(text: str) -> str:
        normalized = " ".join(text.split())
        match = re.search(r"\b([A-Z]{2,5})\s*[- ]?\s*(\d{3,4})\b", normalized.upper())
        if not match:
            return normalized

        code = f"{match.group(1)} {match.group(2)}"
        remainder = normalized[match.end() :]
        repeated_code = re.compile(
            rf"^\s*[:\-–—]?\s*{re.escape(match.group(1))}\s*[- ]?\s*{match.group(2)}",
            re.IGNORECASE,
        )
        while repeated_code.search(remainder):
            remainder = repeated_code.sub("", remainder, count=1)
        remainder = re.sub(r"^\s*[:\-–—]+\s*", "", remainder).strip()

        credit_match = re.search(r"\s+(\d+(?:\.\d+)?)\s*$", remainder)
        credit = credit_match.group(1) if credit_match else None
        if credit_match:
            remainder = remainder[: credit_match.start()].strip()
        if not remainder:
            return code
        credit_text = f" · {credit} credits" if credit else ""
        return f"{code} — {remainder}{credit_text}"

    @staticmethod
    def _session_label(text: str) -> str:
        return " ".join(text.split())

    @classmethod
    def parse_tables(cls, tables: object) -> tuple[MarkContext, list[MarkItem]]:
        """Parse UCAM's grouped multi-row assessment headers."""
        empty_context = MarkContext(total_classes=0, present_classes=0)
        if not isinstance(tables, list):
            return empty_context, []

        best_context = empty_context
        best_marks: list[MarkItem] = []
        for table in tables:
            if not isinstance(table, dict):
                continue
            headers = table.get("headers")
            rows = table.get("rows")
            if not isinstance(headers, list) or not isinstance(rows, list) or not rows:
                continue
            paths = cls._expand_header_paths(headers)
            data_row = max(
                (row for row in rows if isinstance(row, list)),
                key=len,
                default=[],
            )
            context = MarkContext(total_classes=0, present_classes=0)
            marks: list[MarkItem] = []
            for index, raw_value in enumerate(data_row):
                if index >= len(paths):
                    continue
                labels = paths[index]
                label_text = " ".join(labels).lower()
                value = cls._first_number(str(raw_value))
                if value is None:
                    continue
                if "total class" in label_text:
                    context["total_classes"] = round(value)
                    continue
                if any(label.strip().lower() == "present" for label in labels):
                    context["present_classes"] = round(value)
                    continue

                assessment = labels[-1] if labels else "Assessment"
                total = cls._assessment_total(labels)
                if total is None or total <= 0:
                    continue
                marks.append(
                    MarkItem(
                        assessment=assessment,
                        obtained=max(0, value),
                        total=total,
                    )
                )
            if len(marks) > len(best_marks):
                best_context, best_marks = context, marks
        return best_context, best_marks

    @staticmethod
    def _expand_header_paths(headers: list[object]) -> list[list[str]]:
        grid: list[list[str | None]] = []
        for row_index, raw_row in enumerate(headers):
            if not isinstance(raw_row, list):
                continue
            while len(grid) <= row_index:
                grid.append([])
            column = 0
            for raw_cell in raw_row:
                if not isinstance(raw_cell, dict):
                    continue
                while column < len(grid[row_index]) and grid[row_index][column] is not None:
                    column += 1
                text = str(raw_cell.get("text", "")).strip()
                colspan = max(1, int(raw_cell.get("colspan", 1)))
                rowspan = max(1, int(raw_cell.get("rowspan", 1)))
                for target_row in range(row_index, row_index + rowspan):
                    while len(grid) <= target_row:
                        grid.append([])
                    needed = column + colspan
                    if len(grid[target_row]) < needed:
                        grid[target_row].extend([None] * (needed - len(grid[target_row])))
                    for target_column in range(column, needed):
                        grid[target_row][target_column] = text
                column += colspan

        width = max((len(row) for row in grid), default=0)
        paths: list[list[str]] = []
        for column in range(width):
            labels: list[str] = []
            for row in grid:
                label = row[column] if column < len(row) else None
                if label and label not in labels:
                    labels.append(label)
            paths.append(labels)
        return paths

    @staticmethod
    def _assessment_total(labels: list[str]) -> float | None:
        for label in reversed(labels):
            match = re.search(r"\(\s*(\d+(?:\.\d+)?)\s*\)", label)
            if match:
                return float(match.group(1))
        return None

    @staticmethod
    def _first_number(value: str) -> float | None:
        match = re.search(r"-?\d+(?:\.\d+)?", value.replace(",", ""))
        return float(match.group(0)) if match else None

    @classmethod
    def parse_rows(cls, rows: object) -> list[MarkItem]:
        """Parse common UCAM assessment table layouts into mark records."""
        if not isinstance(rows, list):
            return []
        clean_rows = [
            [str(cell).strip() for cell in row if str(cell).strip()]
            for row in rows
            if isinstance(row, list)
        ]
        clean_rows = [row for row in clean_rows if row]
        if not clean_rows:
            return []

        headers = [cell.lower() for cell in clean_rows[0]]
        assessment_index = cls._header_index(
            headers, ("assessment", "item", "component", "exam")
        )
        obtained_index = cls._header_index(
            headers, ("obtained", "achieved", "score", "marks")
        )
        total_index = cls._header_index(headers, ("total", "full", "maximum", "max"))
        data_rows = clean_rows[1:] if assessment_index is not None else clean_rows

        parsed: list[MarkItem] = []
        for row in data_rows:
            result = cls._parse_row(
                row, assessment_index, obtained_index, total_index
            )
            if result is not None:
                parsed.append(result)
        return parsed

    @classmethod
    def _parse_row(
        cls,
        row: list[str],
        assessment_index: int | None,
        obtained_index: int | None,
        total_index: int | None,
    ) -> MarkItem | None:
        joined = " | ".join(row)
        fraction = re.search(r"(-?\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)", joined)

        if assessment_index is not None and assessment_index < len(row):
            assessment = row[assessment_index]
        else:
            assessment = next(
                (cell for cell in row if re.search(r"[A-Za-z]", cell)), "Assessment"
            )

        if fraction:
            obtained = float(fraction.group(1))
            total = float(fraction.group(2))
        else:
            obtained = cls._number_at(row, obtained_index)
            total = cls._number_at(row, total_index)
            if obtained is None or total is None:
                numbers = [
                    float(number)
                    for cell in row
                    for number in re.findall(r"-?\d+(?:\.\d+)?", cell)
                ]
                if len(numbers) < 2:
                    return None
                obtained, total = numbers[-2], numbers[-1]

        if total <= 0:
            return None
        return MarkItem(
            assessment=assessment,
            obtained=max(0, obtained),
            total=total,
        )

    @staticmethod
    def _header_index(headers: list[str], candidates: tuple[str, ...]) -> int | None:
        return next(
            (
                index
                for index, header in enumerate(headers)
                if any(candidate in header for candidate in candidates)
            ),
            None,
        )

    @staticmethod
    def _number_at(row: list[str], index: int | None) -> float | None:
        if index is None or index >= len(row):
            return None
        match = re.search(r"-?\d+(?:\.\d+)?", row[index])
        return float(match.group(0)) if match else None


_default_service = MarksService()


def get_sessions() -> list[str]:
    return _default_service.get_sessions()


def get_courses(session: str | None = None) -> list[str]:
    return _default_service.get_courses(session)


def get_marks(course: str) -> list[MarkItem]:
    return _default_service.get_marks(course)


def get_mark_context(course: str) -> MarkContext | None:
    return _default_service.get_mark_context(course)


def sync_marks(page: Page) -> list[str]:
    return _default_service.sync_from_ucam(page)


def clear_marks() -> None:
    _default_service.clear()
