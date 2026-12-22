from __future__ import annotations

import csv
import json
import sys
from argparse import Namespace
from collections.abc import Callable
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from time import perf_counter
from typing import ParamSpec, TypeVar

from .models import AppError
from .storage import LOG_NAME

P = ParamSpec("P")
R = TypeVar("R")


def validate_inputs(validator: Callable[P, None]) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """검증 실패 시 본 함수가 실행되지 않도록 입력 검증을 독립시킨다."""
    def decorate(function: Callable[P, R]) -> Callable[P, R]:
        @wraps(function)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            validator(*args, **kwargs)
            return function(*args, **kwargs)
        return wrapper
    return decorate


def _append_command_log(args: Namespace, record: dict[str, object]) -> None:
    try:
        with (Path(args.data_dir) / LOG_NAME).open("a", encoding="utf-8") as output:
            output.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        # 진단 로그 실패가 정상 거래의 성공/실패 상태를 바꾸지 않도록 한다.
        print("[경고] 명령 실행 로그를 기록하지 못했습니다.", file=sys.stderr)


def log_command(function: Callable[[Namespace], int]) -> Callable[[Namespace], int]:
    """명령과 결과만 기록한다. 거래 ID, 금액, 메모, 입력값 및 경로는 기록하지 않는다."""
    @wraps(function)
    def wrapper(args: Namespace) -> int:
        start = perf_counter()
        record: dict[str, object] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "command": args.command,
            "action": getattr(args, "action", None),
        }
        try:
            code = function(args)
            record.update(status="success" if code == 0 else "partial_or_error", exit_code=code)
            return code
        except (Exception, KeyboardInterrupt) as error:
            record.update(status="error", exit_code=1, error_type=type(error).__name__)
            raise
        finally:
            record["duration_ms"] = round((perf_counter() - start) * 1000, 2)
            _append_command_log(args, record)
    return wrapper


def handle_errors(function: Callable[P, int]) -> Callable[P, int]:
    """여러 명령에서 공통으로 발생하는 오류와 종료 코드를 한 곳에서 처리."""

    @wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return function(*args, **kwargs)
        except AppError as error:
            message, hint = str(error), error.hint
        except FileNotFoundError as error:
            message, hint = f"파일을 찾을 수 없습니다: {error.filename}", "경로와 파일 이름을 확인하세요."
        except PermissionError:
            message, hint = "파일에 접근할 권한이 없습니다.", "파일을 닫고 쓰기 권한을 확인하세요."
        except (UnicodeError, csv.Error):
            message, hint = "파일 형식을 읽을 수 없습니다.", "UTF-8 인코딩과 CSV 형식을 확인하세요."
        except (EOFError, KeyboardInterrupt):
            message, hint = "입력이 중단되었습니다.", "명령을 다시 실행하세요."
        except OSError as error:
            message, hint = f"파일 작업에 실패했습니다: {error}", "저장 공간과 파일 경로를 확인하세요."
        except Exception as error:
            message, hint = f"예상하지 못한 오류가 발생했습니다: {type(error).__name__}", "입력과 데이터 파일을 확인하세요."
        print(f"[오류] {message}\n[힌트] {hint}", file=sys.stderr)
        return 1

    return wrapper
