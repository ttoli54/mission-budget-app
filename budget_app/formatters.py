from __future__ import annotations

from collections.abc import Iterable
from unicodedata import combining, east_asian_width

from .models import Transaction


def display_width(text: str) -> int:
    """한글처럼 칸을 두 개 차지하는 문자도 고려한다."""
    return sum(0 if combining(char) else 2 if east_asian_width(char) in {"W", "F"} else 1
               for char in text)


def pad(text: str, width: int, right: bool = False) -> str:
    spaces = " " * max(0, width - display_width(text))
    return spaces + text if right else text + spaces


def one_line(text: str) -> str:
    """메모 안의 줄바꿈과 탭이 표의 행을 깨지 않도록 표시한다."""
    return text.replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")


def print_transactions(transactions: Iterable[Transaction]) -> None:
    """고정 최소 열 너비를 사용하여 한 줄씩 출력한다."""
    widths = (35, 10, 7, 32, 14)
    header = ("거래 ID", "날짜", "구분", "카테고리", "금액")
    printed = False
    for tx in transactions:
        if not printed:
            print(" | ".join(pad(value, width, index == 4)
                             for index, (value, width) in enumerate(zip(header, widths))) + " | 메모 / 태그")
            print("-" * 122)
            printed = True
        values = (tx.id, tx.date, tx.type, tx.category, f"{tx.amount:,}원")
        row = " | ".join(pad(value, width, index == 4)
                         for index, (value, width) in enumerate(zip(values, widths)))
        print(f"{row} | {one_line(tx.memo)} / {one_line(','.join(tx.tags))}")
    if not printed:
        print("표시할 데이터가 없습니다.")
