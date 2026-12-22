from __future__ import annotations

import csv
import sys
from collections.abc import Callable
from functools import wraps
from typing import ParamSpec

from .models import AppError

P = ParamSpec("P")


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
