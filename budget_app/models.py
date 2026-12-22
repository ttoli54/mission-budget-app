from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date as calendar_date
from uuid import uuid4


class AppError(Exception):
    """사용자에게 원인과 해결 방법을 함께 전달하는 오류."""

    def __init__(self, message: str, hint: str) -> None:
        super().__init__(message)
        self.hint = hint


def validate_date(value: str) -> str:
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError
        return calendar_date.fromisoformat(value).isoformat()
    except ValueError:
        raise AppError("날짜 형식이 올바르지 않습니다.", "YYYY-MM-DD 형식의 실제 날짜를 입력하세요.") from None


def validate_month(value: str) -> str:
    validate_date(value + "-01")
    return value


def positive_int(value: str | int) -> int:
    if not re.fullmatch(r"[0-9]+", str(value)) or int(value) <= 0:
        raise AppError("금액 또는 개수는 양의 정수여야 합니다.", "예: 15000 (쉼표 없이 입력)")
    return int(value)


def validate_type(value: str) -> str:
    if value not in {"income", "expense"}:
        raise AppError("허용되지 않은 거래 유형입니다.", "income(수입) 또는 expense(지출)를 입력하세요.")
    return value


def category_name(value: str) -> str:
    name = value.strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", name):
        raise AppError("카테고리 이름이 올바르지 않습니다.", "영문자로 시작하고 영문 소문자, 숫자, _, -를 사용하세요.")
    return name


def parse_tags(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


@dataclass
class Transaction:
    id: str
    type: str
    date: str
    amount: int
    category: str
    memo: str = ""
    tags: list[str] = field(default_factory=list)

    @classmethod
    def create(cls, date: str, type: str, category: str, amount: str | int,
               memo: str = "", tags: str = "") -> Transaction:
        return cls(
            id="TX-" + uuid4().hex,
            type=validate_type(type.strip()),
            date=validate_date(date.strip()),
            amount=positive_int(amount),
            category=category_name(category),
            memo=memo.strip(),
            tags=parse_tags(tags),
        )

    @classmethod
    def from_dict(cls, row: dict) -> Transaction:
        tx = cls(**row)
        if not isinstance(tx.id, str) or not tx.id or not isinstance(tx.memo, str):
            raise ValueError("invalid transaction")
        if not isinstance(tx.tags, list) or not all(isinstance(tag, str) for tag in tx.tags):
            raise ValueError("invalid tags")
        if type(tx.amount) is not int:
            raise ValueError("invalid amount")
        validate_date(tx.date)
        validate_type(tx.type)
        positive_int(tx.amount)
        if category_name(tx.category) != tx.category:
            raise ValueError("invalid category")
        return tx
