from __future__ import annotations

import heapq
import errno
import json
import os
import tempfile
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from typing import TextIO

from .models import AppError, Transaction, category_name, positive_int, validate_month

DEFAULT_CATEGORIES = ("salary", "food", "transport", "shopping", "leisure", "etc")
LOCK_NAME = ".budget-app.lock"
LOG_NAME = "commands.log"


@contextmanager
def lock_data_directory(directory: Path) -> Iterator[None]:
    """동일 데이터 디렉터리에 대한 CLI 명령을 프로세스 간 배타적으로 실행한다."""
    directory = directory.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    # 파일 자체는 남겨 둔다. 삭제/재생성하면 서로 다른 inode를 잠글 위험이 있다.
    # 잠금은 운영체제가 관리하므로 프로세스가 강제 종료되어도 자동 해제된다.
    with (directory / LOCK_NAME).open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise AppError(
                    "동시 실행 충돌: 다른 프로세스에서 저장 폴더를 사용 중입니다.",
                    "다른 용돈기입장 명령이 끝난 뒤 다시 실행하세요. 잠금 파일을 삭제하지 마세요.",
                ) from None
            raise
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def atomic_write(path: Path, write: Callable[[TextIO], None]) -> None:
    """임시 파일에 기록하고 성공한 경우에만 원본과 교체한다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as output:
            temporary = Path(output.name)
            write(output)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def read_jsonl(path: Path) -> Iterator[dict]:
    """한 줄씩 읽고 딕셔너리로 변환하는 제너레이터."""
    with path.open(encoding="utf-8") as source:
        for line_no, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError
            except (ValueError, TypeError):
                raise AppError(f"{path.name} {line_no}번째 줄의 데이터가 손상되었습니다.",
                               "원본 파일을 백업한 뒤 JSONL 형식을 확인하세요.") from None
            yield row


def write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    def write(output: TextIO) -> None:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")
    atomic_write(path, write)


class TransactionRepository:
    """날짜 내림차순 JSONL을 유지하여 목록/검색을 스트리밍한다."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def iter_all(self) -> Iterator[Transaction]:
        previous_date = ""
        for row in read_jsonl(self.path):
            try:
                tx = Transaction.from_dict(row)
                if previous_date and tx.date > previous_date:
                    raise ValueError("unsorted transaction")
                previous_date = tx.date
            except (AppError, TypeError, ValueError, AttributeError):
                raise AppError("거래 파일의 형식 또는 정렬 순서가 올바르지 않습니다.",
                               "transactions.jsonl을 백업하고 거래 데이터를 확인하세요.") from None
            yield tx

    def get(self, tx_id: str) -> Transaction:
        for tx in self.iter_all():
            if tx.id == tx_id:
                return tx
        raise AppError(f"거래를 찾을 수 없습니다: {tx_id}", "list 명령에서 거래 ID를 확인하세요.")

    def _write(self, rows: Iterable[Transaction]) -> None:
        write_jsonl(self.path, (asdict(tx) for tx in rows))

    def add_many(self, incoming: Iterable[Transaction]) -> None:
        # 기존 저장 파일은 한 줄씩 읽는다. 새로 추가할 묶음만 정렬한다.
        new_rows = sorted(incoming, key=lambda tx: tx.date, reverse=True)
        merged = heapq.merge(new_rows, self.iter_all(), key=lambda tx: tx.date, reverse=True)
        self._write(merged)

    def update(self, replacement: Transaction) -> None:
        remaining = (tx for tx in self.iter_all() if tx.id != replacement.id)
        merged = heapq.merge([replacement], remaining, key=lambda tx: tx.date, reverse=True)
        self._write(merged)

    def delete(self, tx_id: str) -> None:
        def without_transaction() -> Iterator[Transaction]:
            found = False
            for tx in self.iter_all():
                if tx.id == tx_id:
                    found = True
                else:
                    yield tx
            if not found:
                raise AppError(f"거래를 찾을 수 없습니다: {tx_id}", "list 명령에서 거래 ID를 확인하세요.")
        self._write(without_transaction())


class CategoryStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def list(self) -> list[str]:
        try:
            return [category_name(row["name"]) for row in read_jsonl(self.path)]
        except (KeyError, TypeError, AttributeError):
            raise AppError("카테고리 파일의 형식이 잘못되었습니다.", "categories.jsonl의 name 필드를 확인하세요.") from None

    def save(self, names: Iterable[str]) -> None:
        write_jsonl(self.path, ({"name": name} for name in names))


class BudgetStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def all(self) -> dict[str, int]:
        try:
            return {validate_month(row["month"]): positive_int(row["amount"]) for row in read_jsonl(self.path)}
        except (KeyError, TypeError, AttributeError):
            raise AppError("예산 파일의 형식이 잘못되었습니다.", "budgets.jsonl의 month와 amount 필드를 확인하세요.") from None

    def set(self, month: str, amount: int) -> None:
        budgets = self.all()
        budgets[month] = amount
        write_jsonl(self.path, ({"month": key, "amount": value} for key, value in sorted(budgets.items())))

    def get(self, month: str) -> int | None:
        return self.all().get(month)


class DataStore:
    """기본 저장 파일과 반복 내역 파일을 초기화한다."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        self.transactions = TransactionRepository(directory / "transactions.jsonl")
        self.categories = CategoryStore(directory / "categories.jsonl")
        self.budgets = BudgetStore(directory / "budgets.jsonl")
        self.recurring_path = directory / "recurring.jsonl"
        for path in self.paths:
            if not path.exists():
                write_jsonl(path, [])
        if not self.categories.list():
            self.categories.save(DEFAULT_CATEGORIES)

    @property
    def paths(self) -> tuple[Path, ...]:
        return self.transactions.path, self.categories.path, self.budgets.path, self.recurring_path
