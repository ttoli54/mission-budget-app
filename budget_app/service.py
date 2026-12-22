from __future__ import annotations

import csv
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TextIO

from .models import (
    AppError, Transaction, category_name, parse_tags, positive_int,
    validate_date, validate_month, validate_type,
)
from .storage import DataStore, LOCK_NAME, LOG_NAME, atomic_write
from .recurring import RecurringRule, RecurringStore

CSV_FIELDS = ("date", "type", "category", "amount", "memo", "tags")
CSV_REQUIRED = set(CSV_FIELDS[:4])


@dataclass
class Summary:
    count: int
    income: int
    expense: int
    top: list[tuple[str, int]]
    budget: int | None

    @property
    def balance(self) -> int:
        return self.income - self.expense


@dataclass
class Filters:
    start: str | None = None
    end: str | None = None
    category: str | None = None
    type: str | None = None
    query: str | None = None
    tag: str | None = None
    month: str | None = None

    def __post_init__(self) -> None:
        if self.start:
            self.start = validate_date(self.start)
        if self.end:
            self.end = validate_date(self.end)
        if self.start and self.end and self.start > self.end:
            raise AppError("조회 시작일이 종료일보다 늦습니다.", "-from과 -to를 확인하세요.")
        if self.month:
            self.month = validate_month(self.month)
        if self.type:
            self.type = validate_type(self.type)
        if self.category:
            self.category = category_name(self.category)

    def matches(self, tx: Transaction) -> bool:
        return (
            (not self.start or tx.date >= self.start)
            and (not self.end or tx.date <= self.end)
            and (not self.month or tx.date.startswith(self.month + "-"))
            and (not self.category or tx.category == self.category)
            and (not self.type or tx.type == self.type)
            and (not self.query or self.query.casefold() in tx.memo.casefold())
            and (not self.tag or self.tag.casefold() in {tag.casefold() for tag in tx.tags})
        )


class BudgetService:
    """입력 규칙, 거래 처리 및 리포트를 담당한다."""

    def __init__(self, store: DataStore) -> None:
        self.store = store
        self.recurring = RecurringStore(store.recurring_path)

    @staticmethod
    def check_category(name: str, categories: list[str]) -> None:
        if name not in categories:
            raise AppError(f"등록되지 않은 카테고리입니다: {name}", "category list로 확인하거나 category add로 먼저 등록하세요.")

    def add(self, date: str, type: str, category: str, amount: str, memo: str, tags: str) -> Transaction:
        tx = Transaction.create(date, type, category, amount, memo, tags)
        self.check_category(tx.category, self.store.categories.list())
        self.store.transactions.add_many([tx])
        return tx

    def search(self, filters: Filters) -> Iterator[Transaction]:
        for tx in self.store.transactions.iter_all():
            if filters.matches(tx):
                yield tx

    def update(self, tx_id: str, changes: dict[str, str]) -> Transaction:
        current = self.store.transactions.get(tx_id)
        if not changes:
            raise AppError("수정할 항목을 입력하지 않았습니다.", "-date, -type, -category, -amount, -memo, -tags 중 수정할 항목을 지정하세요.")
        validators = {
            "date": validate_date, "type": validate_type, "category": category_name,
            "amount": positive_int, "memo": str.strip, "tags": parse_tags,
        }
        updated = replace(current, **{name: validators[name](value) for name, value in changes.items()})
        self.check_category(updated.category, self.store.categories.list())
        self.store.transactions.update(updated)
        return updated

    def delete(self, tx_id: str) -> None:
        self.store.transactions.delete(tx_id)

    def summary(self, month: str, top: int) -> Summary:
        filters = Filters(month=month)
        count = income = expense = 0
        totals: Counter[str] = Counter()
        for tx in self.search(filters):
            count += 1
            if tx.type == "income":
                income += tx.amount
            else:
                expense += tx.amount
                totals[tx.category] += tx.amount
        return Summary(count, income, expense, totals.most_common(top), self.store.budgets.get(month))

    def add_category(self, name: str) -> str:
        name = category_name(name)
        categories = self.store.categories.list()
        if name in categories:
            raise AppError(f"이미 등록된 카테고리입니다: {name}", "다른 이름을 입력하세요.")
        self.store.categories.save([*categories, name])
        return name

    def remove_category(self, name: str) -> str:
        name = category_name(name)
        categories = self.store.categories.list()
        self.check_category(name, categories)
        if any(tx.category == name for tx in self.store.transactions.iter_all()):
            raise AppError(f"사용 중인 카테고리는 삭제할 수 없습니다: {name}", "해당 거래를 수정하거나 삭제한 뒤 다시 시도하세요.")
        if any(rule.category == name for rule in self.recurring.list()):
            raise AppError(f"반복 내역이 사용하는 카테고리는 삭제할 수 없습니다: {name}",
                           "해당 반복 내역을 먼저 제거하세요.")
        self.store.categories.save(category for category in categories if category != name)
        return name

    def add_recurring(self, day: str, type: str, category: str, amount: str,
                      memo: str, tags: str) -> RecurringRule:
        rule = RecurringRule.create(day, type, category, amount, memo, tags)
        self.check_category(rule.category, self.store.categories.list())
        self.recurring.save([*self.recurring.list(), rule])
        return rule

    def remove_recurring(self, rule_id: str) -> None:
        rules = self.recurring.list()
        remaining = [rule for rule in rules if rule.id != rule_id]
        if len(remaining) == len(rules):
            raise AppError(f"반복 내역을 찾을 수 없습니다: {rule_id}", "recurring list로 ID를 확인하세요.")
        self.recurring.save(remaining)

    def run_recurring(self, month: str) -> tuple[int, int]:
        validate_month(month)
        categories = self.store.categories.list()
        rules = self.recurring.list()
        for rule in rules:
            self.check_category(rule.category, categories)
        candidates = [rule.transaction_for(month) for rule in rules]
        if not candidates:
            return 0, 0
        candidate_ids = {tx.id for tx in candidates}
        existing_ids = {tx.id for tx in self.store.transactions.iter_all() if tx.id in candidate_ids}
        incoming = [tx for tx in candidates if tx.id not in existing_ids]
        if incoming:
            self.store.transactions.add_many(incoming)
        return len(incoming), len(candidates) - len(incoming)

    def import_csv(self, path: Path, *, strict: bool = False) -> tuple[int, list[str]]:
        incoming: list[Transaction] = []
        issues: list[str] = []
        categories = self.store.categories.list()
        with path.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source, strict=True)
            if not reader.fieldnames or not CSV_REQUIRED.issubset(reader.fieldnames):
                raise AppError("CSV 필수 헤더가 없습니다.", "date,type,category,amount 헤더를 포함하세요.")
            if len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise AppError("CSV에 중복 헤더가 있습니다.", "각 컬럼 이름은 한 번씩만 사용하세요.")
            for row in reader:
                try:
                    if None in row:
                        raise AppError("열 개수가 헤더보다 많습니다.", "쉼표가 포함된 값은 큰따옴표로 감싸세요.")
                    tx = Transaction.create(
                        (row.get("date") or "").strip(),
                        (row.get("type") or "").strip(),
                        (row.get("category") or "").strip(),
                        (row.get("amount") or "").strip(),
                        row.get("memo") or "",
                        row.get("tags") or "",
                    )
                    self.check_category(tx.category, categories)
                    incoming.append(tx)
                except AppError as error:
                    issues.append(f"줄 {reader.line_num}: {error} / [힌트] {error.hint}")
        # 파일 전체를 성공적으로 읽은 뒤 단 한 번 저장한다. 치명적 파싱/읽기 오류는
        # 여기까지 도달하지 않아 기존 거래가 유지된다. strict에서는 행 오류도 전체 취소한다.
        if strict and issues:
            return 0, issues
        if incoming:
            self.store.transactions.add_many(incoming)
        return len(incoming), issues

    def export_csv(self, path: Path, filters: Filters) -> int:
        if not filters.month and not (filters.start and filters.end):
            raise AppError("내보내기 기간이 필요합니다.", "-month YYYY-MM 또는 -from YYYY-MM-DD -to YYYY-MM-DD를 지정하세요.")
        protected = (*self.store.paths, self.store.directory / LOCK_NAME, self.store.directory / LOG_NAME)
        if any(path.resolve() == saved.resolve() for saved in protected):
            raise AppError("저장 파일을 내보내기 대상으로 지정할 수 없습니다.", "별도의 CSV 경로를 지정하세요.")
        count = 0

        def write(output: TextIO) -> None:
            nonlocal count
            writer = csv.DictWriter(output, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for tx in self.search(filters):
                writer.writerow({
                    "date": tx.date, "type": tx.type, "category": tx.category,
                    "amount": tx.amount, "memo": tx.memo, "tags": ",".join(tx.tags),
                })
                count += 1

        atomic_write(path, write)
        return count
