from __future__ import annotations

from calendar import monthrange
from dataclasses import asdict, dataclass, field
from pathlib import Path
from uuid import NAMESPACE_URL, uuid4, uuid5

from .models import (
    AppError, Transaction, category_name, parse_tags, positive_int,
    validate_month, validate_type,
)
from .storage import read_jsonl, write_jsonl


@dataclass
class RecurringRule:
    id: str
    day: int
    type: str
    category: str
    amount: int
    memo: str = ""
    tags: list[str] = field(default_factory=list)

    @staticmethod
    def validate_day(value: str | int) -> int:
        day = positive_int(value)
        if day > 31:
            raise AppError("반복일은 1일부터 31일까지입니다.", "예: 25 (매월 25일)")
        return day

    @classmethod
    def create(cls, day: str, type: str, category: str, amount: str,
               memo: str = "", tags: str = "") -> RecurringRule:
        return cls(
            "R-" + uuid4().hex,
            cls.validate_day(day),
            validate_type(type.strip()),
            category_name(category),
            positive_int(amount),
            memo.strip(),
            parse_tags(tags),
        )

    @classmethod
    def from_dict(cls, row: dict) -> RecurringRule:
        rule = cls(**row)
        if not isinstance(rule.id, str) or not rule.id or not isinstance(rule.memo, str):
            raise ValueError("invalid recurring rule")
        if type(rule.day) is not int or type(rule.amount) is not int:
            raise ValueError("invalid day or amount")
        if not isinstance(rule.tags, list) or not all(isinstance(tag, str) for tag in rule.tags):
            raise ValueError("invalid tags")
        cls.validate_day(rule.day)
        validate_type(rule.type)
        positive_int(rule.amount)
        if category_name(rule.category) != rule.category:
            raise ValueError("invalid category")
        return rule

    def transaction_for(self, month: str) -> Transaction:
        validate_month(month)
        year, number = map(int, month.split("-"))
        # 31일 규칙은 2월처럼 짧은 달의 마지막 날로 처리한다.
        day = min(self.day, monthrange(year, number)[1])
        # 규칙 ID와 월이 같으면 거래 ID도 항상 같다. 중복 생성 방지.
        tx_id = "TX-" + uuid5(NAMESPACE_URL, f"budget-app:{self.id}:{month}").hex
        return Transaction(
            tx_id, self.type, f"{month}-{day:02d}", self.amount,
            self.category, self.memo, list(self.tags),
        )


class RecurringStore:
    """반복 내역 규칙을 별도의 JSONL 파일로 관리한다."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def list(self) -> list[RecurringRule]:
        rules: list[RecurringRule] = []
        for row in read_jsonl(self.path):
            try:
                rules.append(RecurringRule.from_dict(row))
            except (AppError, TypeError, ValueError, AttributeError):
                raise AppError("반복 내역 파일의 형식이 잘못되었습니다.",
                               "recurring.jsonl을 백업한 뒤 내용을 확인하세요.") from None
        return rules

    def save(self, rules: list[RecurringRule]) -> None:
        write_jsonl(self.path, (asdict(rule) for rule in rules))
