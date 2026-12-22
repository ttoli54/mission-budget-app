from __future__ import annotations

import argparse
import sys
from itertools import islice
from pathlib import Path

from .decorators import handle_errors, log_command, validate_inputs
from .models import AppError, positive_int, validate_month
from .backup import create_backup
from .formatters import print_transactions
from .service import BudgetService, Filters
from .storage import DataStore, lock_data_directory


class Parser(argparse.ArgumentParser):
    """모든 명령의 도움말 표기를 -help로 통일한다."""

    def __init__(self, *args, **kwargs) -> None:
        kwargs["add_help"] = False
        kwargs["allow_abbrev"] = False
        super().__init__(*args, **kwargs)
        self.add_argument("-help", action="help", help="이 도움말 표시")

    def error(self, message: str) -> None:
        raise AppError(f"명령 또는 옵션 오류: {message}", f"{self.prog} -help 를 실행하세요.")


def add_period(parser: Parser) -> None:
    parser.add_argument("-from", dest="start", metavar="YYYY-MM-DD")
    parser.add_argument("-to", dest="end", metavar="YYYY-MM-DD")


def build_parser() -> Parser:
    parser = Parser(prog="python -m budget_app", description="나만의 용돈 기입장")
    parser.add_argument("-data-dir", type=Path, default=Path("data"), help="저장 폴더")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("add", help="대화형 거래 추가")
    listing = commands.add_parser("list", help="최신 거래 목록")
    listing.add_argument("-limit", default="20", help="출력 개수 (기본 20)")
    search = commands.add_parser("search", help="조건별 거래 검색")
    add_period(search)
    search.add_argument("-category")
    search.add_argument("-type")
    search.add_argument("-q", help="메모 검색어")
    search.add_argument("-tag")
    summary = commands.add_parser("summary", help="월별 요약")
    summary.add_argument("-month", required=True)
    summary.add_argument("-top", default="5")
    budget = commands.add_parser("budget", help="월별 예산 관리")
    budget_commands = budget.add_subparsers(dest="action", required=True)
    budget_set = budget_commands.add_parser("set", help="예산 저장")
    budget_set.add_argument("-month", required=True)
    budget_set.add_argument("-amount", required=True)
    budget_get = budget_commands.add_parser("get", help="예산 조회")
    budget_get.add_argument("-month", required=True)
    category = commands.add_parser("category", help="카테고리 관리")
    category_commands = category.add_subparsers(dest="action", required=True)
    category_commands.add_parser("add", help="카테고리 추가 (대화형)")
    category_commands.add_parser("list", help="카테고리 목록")
    category_commands.add_parser("remove", help="카테고리 삭제 (대화형)")
    update = commands.add_parser("update", help="옵션 기반 거래 수정")
    update.add_argument("-id", required=True)
    for name in ("date", "type", "category", "amount", "memo", "tags"):
        update.add_argument(f"-{name}")
    delete = commands.add_parser("delete", help="거래 삭제")
    delete.add_argument("-id", required=True)
    importing = commands.add_parser("import", help="CSV 가져오기")
    importing.add_argument("-from", dest="source", type=Path, required=True)
    importing.add_argument("-strict", action="store_true", help="한 행이라도 오류가 있으면 전체 가져오기 취소")
    exporting = commands.add_parser("export", help="CSV 내보내기")
    exporting.add_argument("-out", type=Path, required=True)
    exporting.add_argument("-month")
    add_period(exporting)
    backup = commands.add_parser("backup", help="저장 파일을 타임스탬프 ZIP으로 백업")
    backup.add_argument("-out-dir", type=Path, help="백업 폴더 (기본 data/backups)")
    recurring = commands.add_parser("recurring", help="반복 내역 관리")
    recurring_commands = recurring.add_subparsers(dest="action", required=True)
    recurring_commands.add_parser("add", help="반복 내역 등록 (대화형)")
    recurring_commands.add_parser("list", help="반복 내역 목록")
    recurring_run = recurring_commands.add_parser("run", help="특정 월에 반복 거래 생성")
    recurring_run.add_argument("-month", required=True)
    recurring_remove = recurring_commands.add_parser("remove", help="반복 내역 규칙 삭제")
    recurring_remove.add_argument("-id", required=True)
    return parser


def interactive_add(service: BudgetService) -> None:
    print("\n[등록 가능한 카테고리] " + ", ".join(service.store.categories.list()))
    tx = service.add(
        input("날짜(YYYY-MM-DD): ").strip(),
        input("타입(income/expense): ").strip(),
        input("카테고리: ").strip(),
        input("금액(양수): ").strip(),
        input("메모(선택): "),
        input("태그(쉼표로 구분, 없으면 엔터): "),
    )
    print(f"[저장 완료] id={tx.id}")


def print_summary(service: BudgetService, month: str, top: int) -> None:
    result = service.summary(month, top)
    print(f"[{month} 월별 요약]")
    if not result.count:
        print("데이터 없음")
    print(f"총 수입: {result.income:,}원")
    print(f"총 지출: {result.expense:,}원")
    print(f"잔액: {result.balance:,}원")
    if result.budget is not None:
        rate = result.expense / result.budget * 100
        print(f"예산: {result.budget:,}원 (사용률 {rate:.1f}%)")
        if result.expense > result.budget:
            print("[경고] 예산을 초과했습니다!")
        else:
            print("예산 이내입니다.")
    else:
        print("설정된 예산이 없습니다.")
    print(f"\n지출 TOP {top}")
    if not result.top:
        print("지출 없음")
    for index, (category, amount) in enumerate(result.top, 1):
        print(f"{index}) {category} {amount:,}원")


def manage_budget(service: BudgetService, args: argparse.Namespace) -> None:
    month = args.month
    if args.action == "set":
        amount = args.amount
        service.store.budgets.set(month, amount)
        print(f"[저장 완료] {month} 예산 {amount:,}원")
    else:
        amount = service.store.budgets.get(month)
        print(f"{month} 예산: {amount:,}원" if amount is not None else "설정된 예산이 없습니다.")


def manage_category(service: BudgetService, args: argparse.Namespace) -> None:
    if args.action == "list":
        for name in service.store.categories.list():
            print(f"- {name}")
    elif args.action == "add":
        name = service.add_category(input("카테고리명(영문): "))
        print(f"[저장 완료] category={name}")
    else:
        name = service.remove_category(input("삭제할 카테고리명: "))
        print(f"[삭제 완료] category={name}")


def manage_recurring(service: BudgetService, args: argparse.Namespace) -> None:
    if args.action == "add":
        print("[등록 가능한 카테고리] " + ", ".join(service.store.categories.list()))
        rule = service.add_recurring(
            input("매월 반복일(1~31): ").strip(),
            input("타입(income/expense): ").strip(),
            input("카테고리: ").strip(),
            input("금액(양수): ").strip(),
            input("메모(선택): "),
            input("태그(쉼표로 구분, 없으면 엔터): "),
        )
        print(f"[저장 완료] id={rule.id}")
    elif args.action == "list":
        rules = service.recurring.list()
        if not rules:
            print("등록된 반복 내역이 없습니다.")
        for rule in rules:
            print(f"{rule.id} | 매월 {rule.day}일 | {rule.type} | {rule.category} | {rule.amount:,}원 | {rule.memo}")
    elif args.action == "run":
        generated, skipped = service.run_recurring(args.month)
        print(f"[완료] {args.month} generated={generated}, skipped={skipped}")
    else:
        service.remove_recurring(args.id)
        print(f"[삭제 완료] id={args.id}")


def validate_cli_options(args: argparse.Namespace) -> None:
    """CLI 옵션의 날짜·양수·검색 조건을 명령 실행 전 검증하고 정규화한다."""
    if args.command == "list":
        args.limit = positive_int(args.limit)
    elif args.command == "search":
        args.filters = Filters(args.start, args.end, args.category, args.type, args.q, args.tag)
    elif args.command == "summary":
        args.month = validate_month(args.month)
        args.top = positive_int(args.top)
    elif args.command == "budget":
        args.month = validate_month(args.month)
        if args.action == "set":
            args.amount = positive_int(args.amount)
    elif args.command == "export":
        args.filters = Filters(start=args.start, end=args.end, month=args.month)
        if not args.filters.month and not (args.filters.start and args.filters.end):
            raise AppError("내보내기 기간이 필요합니다.", "-month YYYY-MM 또는 -from YYYY-MM-DD -to YYYY-MM-DD를 지정하세요.")
    elif args.command == "recurring" and args.action == "run":
        args.month = validate_month(args.month)


@log_command
@validate_inputs(validate_cli_options)
def execute_command(args: argparse.Namespace) -> int:
    service = BudgetService(DataStore(args.data_dir))
    if args.command == "add":
        interactive_add(service)
    elif args.command == "list":
        print_transactions(islice(service.store.transactions.iter_all(), args.limit))
    elif args.command == "search":
        print_transactions(service.search(args.filters))
    elif args.command == "summary":
        print_summary(service, args.month, args.top)
    elif args.command == "budget":
        manage_budget(service, args)
    elif args.command == "category":
        manage_category(service, args)
    elif args.command == "update":
        changes = {name: getattr(args, name) for name in ("date", "type", "category", "amount", "memo", "tags")
                   if getattr(args, name) is not None}
        service.update(args.id, changes)
        print(f"[수정 완료] id={args.id}")
    elif args.command == "delete":
        service.delete(args.id)
        print(f"[삭제 완료] id={args.id}")
    elif args.command == "import":
        count, issues = service.import_csv(args.source, strict=args.strict)
        print(f"[완료] imported={count}, skipped={len(issues)}")
        if args.strict and issues:
            print("[롤백] 오류 행이 있어 정상 행도 저장하지 않았습니다.")
        for issue in issues:
            print(f"[오류] {issue}", file=sys.stderr)
        return 1 if issues else 0
    elif args.command == "export":
        count = service.export_csv(args.out, args.filters)
        print(f"[완료] {args.out} ({count} records)")
    elif args.command == "backup":
        path = create_backup(service.store, args.out_dir)
        print(f"[백업 완료] {path}")
    elif args.command == "recurring":
        manage_recurring(service, args)
    return 0


@handle_errors
def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    # 초기화, 입력 대기, 무결성 검사, 저장, 백업 및 로그까지 하나의 잠금으로 보호.
    with lock_data_directory(args.data_dir):
        return execute_command(args)
