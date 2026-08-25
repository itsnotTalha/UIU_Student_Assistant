"""Domain records stored in the local cache."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class AttendanceRecord:
    course_code: str
    course_title: str
    attended_classes: int
    total_classes: int


@dataclass(frozen=True, slots=True)
class MarkRecord:
    course_code: str
    assessment: str
    score: Decimal
    maximum_score: Decimal


@dataclass(frozen=True, slots=True)
class PaymentRecord:
    description: str
    amount: Decimal
    status: str
    due_date: str | None = None
