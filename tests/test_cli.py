from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from pathlib import Path


class BudgetAppTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = self.root / "data"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def command(self, *args: str, stdin: str = "", expected: int = 0) -> subprocess.CompletedProcess:
        result = subprocess.run(
            [sys.executable, "-m", "budget_app", "-data-dir", str(self.data), *args],
            input=stdin, text=True, encoding="utf-8", capture_output=True,
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        if expected:
            self.assertIn("[오류]", result.stderr)
            self.assertIn("[힌트]", result.stderr)
        return result

    def add(self, date: str = "2026-01-15", type: str = "expense",
            category: str = "food", amount: str = "15000", memo: str = "점심", tags: str = "meal") -> str:
        output = self.command("add", stdin="\n".join((date, type, category, amount, memo, tags)) + "\n").stdout
        self.assertIn("[저장 완료]", output)
        self.assertRegex(output, r"id=TX-[0-9a-f]{32}")
        return re.search(r"id=(TX-[0-9a-f]{32})", output).group(1)

    def test_help_and_initialization(self) -> None:
        for command in (
            (), ("add",), ("list",), ("search",), ("summary",), ("budget",),
            ("budget", "set"), ("budget", "get"), ("category",), ("category", "add"),
            ("category", "list"), ("category", "remove"), ("update",), ("delete",), ("import",), ("export",),
            ("backup",), ("recurring",), ("recurring", "add"), ("recurring", "list"),
            ("recurring", "run"), ("recurring", "remove"),
        ):
            with self.subTest(command=command):
                self.assertIn("-help", self.command(*command, "-help").stdout)
        self.assertIn("표시할 데이터가 없습니다", self.command("list").stdout)
        for name in ("transactions.jsonl", "categories.jsonl", "budgets.jsonl", "recurring.jsonl"):
            self.assertTrue((self.data / name).is_file())
        self.assertIn("- food", self.command("category", "list").stdout)
        self.command("list", "--limit", "3", expected=1)

    def test_add_list_search_update_delete(self) -> None:
        later = self.add("2026-01-20", memo="저녁", tags="meal,family")
        earlier = self.add("2026-01-10", memo="점심")
        self.assertIn(later, self.command("list", "-limit", "1").stdout)
        self.assertNotIn(earlier, self.command("list", "-limit", "1").stdout)
        out = self.command("search", "-from", "2026-01-01", "-to", "2026-01-31", "-category", "food",
                           "-type", "expense", "-q", "저녁", "-tag", "family").stdout
        self.assertIn(later, out)
        self.assertNotIn(earlier, out)
        self.command("update", "-id", earlier, "-date", "2026-01-25", "-type", "income",
                     "-amount", "2000", "-category", "salary", "-memo", "용돈", "-tags", "pay")
        line = self.command("list", "-limit", "1").stdout
        self.assertIn(earlier, line)
        self.assertIn("2,000원", line)
        self.assertIn("용돈", line)
        self.command("delete", "-id", earlier)
        self.assertNotIn(earlier, self.command("list").stdout)
        self.assertIn(later, self.command("list").stdout)

    def test_errors_preserve_data(self) -> None:
        tx_id = self.add()
        file = self.data / "transactions.jsonl"
        original = file.read_bytes()
        bad = (
            "2026-02-30\nexpense\nfood\n100\n\n\n",
            "2026-01-01\nexpense\nfood\n0\n\n\n",
            "2026-01-01\nexpense\nfood\n-2\n\n\n",
            "2026-01-01\nwrong\nfood\n100\n\n\n",
            "2026-01-01\nexpense\nunknown\n100\n\n\n",
        )
        for inputs in bad:
            self.command("add", stdin=inputs, expected=1)
        self.command("update", "-id", "missing", "-amount", "100", expected=1)
        self.command("update", "-id", tx_id, "-amount", "0", expected=1)
        self.command("delete", "-id", "missing", expected=1)
        self.command("search", "-from", "2026-02-01", "-to", "2026-01-01", expected=1)
        self.assertEqual(file.read_bytes(), original)
        self.assertEqual(list(self.data.glob("*.tmp")), [])

    def test_summary_budget_categories(self) -> None:
        self.command("category", "add", stdin="books\n")
        self.assertIn("- books", self.command("category", "list").stdout)
        self.add(type="income", category="salary", amount="100000")
        self.add(category="books", amount="30000")
        self.add(category="food", amount="20000")
        self.command("category", "remove", stdin="books\n", expected=1)
        self.command("category", "add", stdin="unused\n")
        self.command("category", "remove", stdin="unused\n")
        self.assertNotIn("unused", self.command("category", "list").stdout)
        self.command("budget", "set", "-month", "2026-01", "-amount", "40000")
        self.assertIn("40,000원", self.command("budget", "get", "-month", "2026-01").stdout)
        out = self.command("summary", "-month", "2026-01", "-top", "1").stdout
        for expected in ("100,000원", "50,000원", "125.0%", "[경고]", "1) books 30,000원"):
            self.assertIn(expected, out)
        self.assertNotIn("2) food", out)
        self.assertIn("데이터 없음", self.command("summary", "-month", "2026-02").stdout)

    def test_import_export(self) -> None:
        self.add("2026-01-20")
        infile = self.root / "input.csv"
        outfile = self.root / "export.csv"
        infile.write_text(
            'date,type,category,amount,memo,tags\n2026-01-10,expense,food,5000,"커피, 간식","meal,coffee"\n'
            '2026-01-25,income,salary,100000,입금,pay\n2026-01-01,expense,food,-1,오류,\n',
            encoding="utf-8",
        )
        out = self.command("import", "-from", str(infile), expected=1).stdout
        self.assertIn("imported=2, skipped=1", out)
        self.assertIn("2026-01-25", self.command("list", "-limit", "1").stdout)
        self.assertIn("3 records", self.command("export", "-out", str(outfile), "-month", "2026-01").stdout)
        with outfile.open(encoding="utf-8", newline="") as source:
            reader = csv.DictReader(source)
            self.assertEqual(reader.fieldnames, ["date", "type", "category", "amount", "memo", "tags"])
            rows = list(reader)
        self.assertEqual([row["date"] for row in rows], ["2026-01-25", "2026-01-20", "2026-01-10"])
        self.assertEqual(rows[-1]["memo"], "커피, 간식")
        self.assertIn("1 records", self.command("export", "-out", str(outfile), "-from", "2026-01-25", "-to", "2026-01-25").stdout)
        self.command("export", "-out", str(outfile), expected=1)
        self.command("export", "-out", str(self.data / "transactions.jsonl"), "-month", "2026-01", expected=1)
        self.command("import", "-from", str(self.root / "missing.csv"), expected=1)

    def test_streaming_and_corrupt_file(self) -> None:
        tx_id = self.add()
        file = self.data / "transactions.jsonl"
        with file.open("a", encoding="utf-8") as output:
            output.write("not-json\n")
        # limit=1은 두 번째 줄을 읽지 않으므로 성공해야 한다.
        self.assertIn(tx_id, self.command("list", "-limit", "1").stdout)
        self.command("search", expected=1)
        original = file.read_bytes()
        self.command("delete", "-id", tx_id, expected=1)
        self.assertEqual(file.read_bytes(), original)


    def add_recurring(self, day: str, type: str, category: str, amount: str, memo: str = "", tags: str = "") -> str:
        out = self.command("recurring", "add", stdin="\n".join((day, type, category, amount, memo, tags)) + "\n").stdout
        self.assertRegex(out, r"id=R-[0-9a-f]{32}")
        return re.search(r"id=(R-[0-9a-f]{32})", out).group(1)

    def test_recurring_rules(self) -> None:
        self.command("category", "add", stdin="rent\n")
        salary = self.add_recurring("31", "income", "salary", "300000", "월급", "monthly")
        rent = self.add_recurring("1", "expense", "rent", "100000", "월세", "monthly")
        self.assertIn(salary, self.command("recurring", "list").stdout)
        self.command("category", "remove", stdin="rent\n", expected=1)
        first = self.command("recurring", "run", "-month", "2026-02").stdout
        self.assertIn("generated=2, skipped=0", first)
        self.assertIn("2026-02-28", self.command("search", "-type", "income", "-tag", "monthly").stdout)
        original = (self.data / "transactions.jsonl").read_bytes()
        second = self.command("recurring", "run", "-month", "2026-02").stdout
        self.assertIn("generated=0, skipped=2", second)
        self.assertEqual((self.data / "transactions.jsonl").read_bytes(), original)
        self.assertIn("200,000원", self.command("summary", "-month", "2026-02").stdout)
        self.assertIn("generated=2", self.command("recurring", "run", "-month", "2026-03").stdout)
        self.assertIn("2026-03-31", self.command("search", "-type", "income").stdout)
        self.command("recurring", "remove", "-id", rent)
        self.command("recurring", "remove", "-id", rent, expected=1)
        self.assertNotIn(rent, self.command("recurring", "list").stdout)
        self.assertIn("generated=1", self.command("recurring", "run", "-month", "2026-04").stdout)
        self.command("recurring", "add", stdin="32\nincome\nsalary\n100\n\n\n", expected=1)
        self.command("recurring", "run", "-month", "2026-13", expected=1)

    def test_backup_snapshot(self) -> None:
        self.add()
        self.add_recurring("25", "income", "salary", "100000")
        self.command("budget", "set", "-month", "2026-01", "-amount", "20000")
        self.assertIn("[백업 완료]", self.command("backup").stdout)
        first, = (self.data / "backups").glob("backup-*.zip")
        with ZipFile(first) as archive:
            self.assertIsNone(archive.testzip())
            names = {"transactions.jsonl", "categories.jsonl", "budgets.jsonl", "recurring.jsonl"}
            self.assertEqual(set(archive.namelist()), names)
            for name in names:
                self.assertEqual(archive.read(name), (self.data / name).read_bytes())
        self.command("backup")
        self.assertEqual(len(list((self.data / "backups").glob("backup-*.zip"))), 2)
        external = self.root / "custom-backups"
        self.command("backup", "-out-dir", str(external))
        self.assertEqual(len(list(external.glob("backup-*.zip"))), 1)

    def test_table_alignment(self) -> None:
        from budget_app.formatters import display_width, pad
        self.assertEqual(display_width("한글"), 4)
        self.assertEqual(display_width(pad("한글", 10)), 10)
        self.add(category="food", memo="한글 메모", amount="1200")
        self.add(category="transport", memo="버스", amount="12000")
        rows = self.command("list").stdout.splitlines()
        self.assertIn("거래 ID", rows[0])
        self.assertIn("카테고리", rows[0])
        for row in [rows[0], *rows[2:]]:
            fields = row.split(" | ")
            self.assertEqual([display_width(field) for field in fields[:5]], [35, 10, 7, 32, 14])

    def test_reopen_keeps_transactions_and_budget(self) -> None:
        tx_id = self.add()
        self.command("budget", "set", "-month", "2026-01", "-amount", "25000")
        original = {path.name: path.read_bytes() for path in self.data.glob("*.jsonl")}
        # command()는 매번 새로운 Python 프로세스를 시작한다.
        self.assertIn(tx_id, self.command("list").stdout)
        self.assertIn("25,000원", self.command("budget", "get", "-month", "2026-01").stdout)
        self.assertEqual(original, {path.name: path.read_bytes() for path in self.data.glob("*.jsonl")})

    def test_process_lock_conflict_and_crash_release(self) -> None:
        tx_id = self.add()
        original = {path.name: path.read_bytes() for path in self.data.glob("*.jsonl")}
        script = (
            "from pathlib import Path\n"
            "from budget_app.storage import lock_data_directory\n"
            "import sys\n"
            "with lock_data_directory(Path(sys.argv[1])):\n"
            "    print('locked', flush=True)\n"
            "    sys.stdin.read()\n"
        )
        with subprocess.Popen(
            [sys.executable, "-c", script, str(self.data)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"},
        ) as holder:
            try:
                self.assertEqual(holder.stdout.readline().strip(), "locked")
                for args in (("list",), ("update", "-id", tx_id, "-amount", "300"),
                             ("backup",)):
                    result = self.command(*args, expected=1)
                    self.assertIn("동시 실행 충돌", result.stderr)
                self.assertEqual(original, {path.name: path.read_bytes() for path in self.data.glob("*.jsonl")})
            finally:
                holder.kill()
                holder.communicate(timeout=10)
        # 강제 종료된 프로세스의 잠금은 운영체제가 해제한다.
        self.assertIn(tx_id, self.command("list").stdout)
        self.assertTrue((self.data / ".budget-app.lock").exists())

    def test_validation_and_command_log_are_independent(self) -> None:
        from budget_app.decorators import validate_inputs
        from budget_app.models import AppError
        called: list[int] = []

        def check(number: int) -> None:
            if number <= 0:
                raise AppError("invalid number", "positive integer")

        @validate_inputs(check)
        def operation(number: int) -> int:
            called.append(number)
            return number

        with self.assertRaises(AppError):
            operation(0)
        self.assertEqual(called, [])
        self.assertEqual(operation(1), 1)
        self.assertEqual(called, [1])
        self.command("list", "-limit", "0", expected=1)
        self.assertFalse((self.data / "transactions.jsonl").exists())
        self.add(memo="private-memo")
        self.command("summary", "-month", "2026-01")
        log = (self.data / "commands.log").read_text(encoding="utf-8")
        records = [json.loads(line) for line in log.splitlines()]
        self.assertEqual([r["status"] for r in records], ["error", "success", "success"])
        self.assertEqual([r["exit_code"] for r in records], [1, 0, 0])
        self.assertEqual(records[0]["error_type"], "AppError")
        self.assertNotIn("private-memo", log)
        self.assertNotIn("15000", log)
        self.command("export", "-out", str(self.data / ".budget-app.lock"), "-month", "2026-01", expected=1)
        self.command("export", "-out", str(self.data / "commands.log"), "-month", "2026-01", expected=1)

    def test_strict_import_and_fatal_csv_rollback(self) -> None:
        self.add()
        target = self.data / "transactions.jsonl"
        original = target.read_bytes()
        source = self.root / "mixed.csv"
        source.write_text(
            "date,type,category,amount,memo,tags\n"
            "2026-01-20,expense,food,1000,good,\n"
            "2026-01-21,expense,food,-1,bad,\n",
            encoding="utf-8",
        )
        out = self.command("import", "-from", str(source), "-strict", expected=1).stdout
        self.assertIn("imported=0, skipped=1", out)
        self.assertIn("[롤백]", out)
        self.assertEqual(target.read_bytes(), original)
        source.write_text(
            'date,type,category,amount,memo,tags\n2026-01-20,expense,food,1000,good,\n'
            '2026-01-21,expense,food,2000,"unterminated\n',
            encoding="utf-8",
        )
        self.command("import", "-from", str(source), expected=1)
        self.assertEqual(target.read_bytes(), original)
        source.write_text("date,type,category,amount,amount\n2026-01-20,expense,food,1000,2000\n",
                          encoding="utf-8")
        self.command("import", "-from", str(source), expected=1)
        self.assertEqual(target.read_bytes(), original)

    def test_atomic_write_rollback_on_replace_failure(self) -> None:
        from budget_app.storage import atomic_write
        target = self.root / "atomic.jsonl"
        target.write_bytes(b"original\n")
        with patch("budget_app.storage.os.replace", side_effect=OSError("simulated I/O failure")):
            with self.assertRaises(OSError):
                atomic_write(target, lambda output: output.write("replacement\n"))
        self.assertEqual(target.read_bytes(), b"original\n")
        self.assertEqual(list(self.root.glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
