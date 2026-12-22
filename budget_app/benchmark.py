"""100,000개 합성 거래로 전체 로딩과 스트리밍 합산을 비교한다 (실제 데이터 미사용)."""
from __future__ import annotations

import json
import tempfile
import tracemalloc
from collections.abc import Callable
from pathlib import Path
from time import perf_counter

from .storage import TransactionRepository


def measure(operation: Callable[[], int]) -> tuple[int, float, float]:
    tracemalloc.start()
    start = perf_counter()
    try:
        result = operation()
        elapsed = perf_counter() - start
        _, peak = tracemalloc.get_traced_memory()
        return result, elapsed, peak / (1024 * 1024)
    finally:
        tracemalloc.stop()


def main() -> None:
    count = 100_000
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "transactions.jsonl"
        with path.open("w", encoding="utf-8") as output:
            for index in range(count):
                row = {
                    "id": f"TX-{index:032x}", "type": "expense", "date": "2026-01-15",
                    "amount": 1000, "category": "food", "memo": "synthetic",
                    "tags": ["benchmark"],
                }
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
        repository = TransactionRepository(path)
        print(f"records={count:,}, file={path.stat().st_size / (1024 * 1024):.2f} MiB", flush=True)

        def materialized_total() -> int:
            transactions = list(repository.iter_all())
            return sum(tx.amount for tx in transactions)

        def streaming_total() -> int:
            return sum(tx.amount for tx in repository.iter_all())

        for name, operation in (("list", materialized_total), ("stream", streaming_total)):
            total, seconds, peak = measure(operation)
            if total != count * 1000:
                raise RuntimeError("Benchmark totals differ")
            print(f"{name}: total={total:,}, elapsed={seconds:.2f}s, peak={peak:.3f} MiB", flush=True)


if __name__ == "__main__":
    main()
