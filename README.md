# 나만의 용돈 기입장 프로그램

Python 3.10 이상 및 표준 라이브러리만 사용하는 콘솔 프로그램입니다.
학교/교육 미션의 필수 기능과 선택 과제 4개를 모두 구현했습니다. 별도 pip 설치가 필요 없습니다.

## 1. 실행 방법 (Windows PowerShell / VS Code)

압축을 풀고 `mission-budget-app` 폴더를 VS Code로 연 다음, 터미널에서 아래 명령을 한 줄씩 실행하세요.

```powershell
python --version
python -m budget_app -help
python -m budget_app list
```

Python 3.10 이상이 필요합니다. Windows에서 `python` 대신 `py` 명령으로 정상 실행되는 환경에서는 아래와 같이 바꿔도 됩니다.

```powershell
py -m budget_app -help
```

기본 폴더가 아닌 다른 저장 위치를 쓰려면 명령 앞에 `-data-dir`을 입력합니다.

```powershell
python -m budget_app -data-dir ./test-data list
```

## 2. 선택 사항 및 저장 정책

- 저장 형식: JSONL (한 줄에 JSON 객체 하나)
- 수정 방식: 옵션 기반으로 고정
- 사용하는 카테고리는 삭제 금지
- 카테고리 파일이 없거나 비어 있으면 기본 목록 자동 생성
- 기본 카테고리: salary(급여), food(식비), transport(교통), shopping(쇼핑), leisure(여가), etc(기타)
- 카테고리 이름은 영문 소문자로 저장(입력 대문자는 소문자로 변환)
- 거래 ID: TX- 뒤 UUID 기반 문자열. 목록에서 ID 전체를 복사해 사용
- 최신순 기준: 거래 날짜 내림차순(같은 날짜의 새 거래는 앞에 위치)
- 거래를 한 줄씩 읽으며, 추가/수정 시 정렬된 기존 파일과 새 거래를 병합
- 저장 원자성 강화: 임시 파일에 쓰고 성공한 뒤 os.replace로 교체
- 동시에 같은 저장 폴더를 사용하는 두 번째 명령은 운영체제 파일 잠금으로 충돌을 감지해 거부 (종료 코드 1). 다른 저장 폴더는 독립적으로 실행 가능.

기본 저장 폴더는 실행 위치의 `./data`입니다. 첫 실제 명령에서 필수 저장 파일 3개와 반복 내역 파일 1개를 자동으로 만듭니다.

| 파일 | JSONL 내용 |
|---|---|
| data/transactions.jsonl | id, type, date, amount, category, memo, tags |
| data/categories.jsonl | name |
| data/budgets.jsonl | month, amount |
| data/recurring.jsonl | id, day, type, category, amount, memo, tags |

추가 운영 파일: `data/.budget-app.lock` (배타적 프로세스 잠금)과 `data/commands.log` (UTF-8 JSONL 실행 이력). 두 파일은 거래 데이터가 아니며 백업 ZIP 대상에서 제외됩니다.

모든 저장 파일은 UTF-8입니다. 운영 중 파일을 직접 수정하지 마세요.
카테고리를 모두 삭제하면 다음 실행에서 초기 목록이 다시 생성됩니다.
기존 필수 과제 버전에서 업그레이드할 경우, 기존 data 폴더는 보존하세요. recurring.jsonl은 첫 실행 때 자동으로 추가됩니다.

## 3. 필수 기능 사용 예시

### 거래 추가

```powershell
python -m budget_app add
```

순서대로 날짜(예: 2026-01-15), 타입(expense), 카테고리(food), 금액(15000), 메모(점심), 태그(meal)를 입력하세요.
메모와 태그는 엔터만 눌러 비워 둘 수 있습니다. 타입은 income(수입) 또는 expense(지출)입니다.
입력 오류가 발생하면 원인과 해결 힌트를 출력하고, 명령을 다시 실행할 수 있습니다.

### 목록·검색

```powershell
python -m budget_app list -limit 3
python -m budget_app search -from 2026-01-01 -to 2026-01-31 -category food -type expense -q 점심 -tag meal
```

list의 기본 출력 개수는 20개입니다. 검색 조건은 필요에 따라 생략할 수 있고 모든 조건은 AND로 결합합니다.

### 월별 요약과 예산

```powershell
python -m budget_app budget set -month 2026-01 -amount 100000
python -m budget_app budget get -month 2026-01
python -m budget_app summary -month 2026-01 -top 3
```

요약에 총수입, 총지출, 잔액, 지출 카테고리 TOP N, 예산 사용률과 초과 경고가 표시됩니다.

### 카테고리

```powershell
python -m budget_app category list
python -m budget_app category add
python -m budget_app category remove
```

추가·삭제는 대화형입니다. 기본 카테고리와 별도로 books 등을 등록할 수 있습니다. 사용 중인 카테고리는 삭제되지 않습니다.

### 거래 수정·삭제

```powershell
python -m budget_app update -id "<실제 거래 ID>" -amount 20000 -memo "저녁 식사"
python -m budget_app delete -id "<실제 거래 ID>"
```

위의 <실제 거래 ID>를 list에서 확인한 ID 전체로 바꿔 실행하세요. 수정 옵션은 -date, -type, -category, -amount, -memo, -tags입니다. 수정할 항목만 지정합니다. 메모/태그를 비우려면 해당 옵션에 빈 문자열을 입력합니다.

### 가져오기·내보내기

```powershell
python -m budget_app import -from examples/import.csv
python -m budget_app export -out export.csv -month 2026-01
python -m budget_app export -out export.csv -from 2026-01-01 -to 2026-01-31
```

CSV 스키마:

| column | 필수 | 설명 |
|---|---|---|
| date | Y | YYYY-MM-DD |
| type | Y | income / expense |
| category | Y | 등록된 영문 카테고리 |
| amount | Y | 양의 정수 |
| memo | N | 문자열 |
| tags | N | 쉼표 구분 문자열 |

가져오기는 UTF-8 및 UTF-8 BOM을 지원하며, 내보내기는 UTF-8 (BOM 없음)으로 저장합니다. 필수 헤더는 `date,type,category,amount`; `memo,tags`는 선택입니다. 헤더는 고유해야 합니다. 쉼표가 든 메모/태그는 큰따옴표로 감쌉니다.
가져오기를 반복하면 새로운 거래가 추가됩니다(중복 방지 기능은 없음). 잘못된 행은 건너뛰고 정상 행은 저장하며, 오류 행 수와 이유를 출력하고 종료 코드 1을 반환합니다.
전부 성공해야 반영하는 정책을 선택하려면 `-strict`를 추가하세요. 한 행이라도 오류가 있으면 전체 배치를 취소합니다.
내보내기는 월 또는 시작일+종료일이 필수입니다. 같은 이름의 CSV가 있으면 성공 시 교체합니다.

## 4. 구조와 평가 설명

| 파일 | 역할 |
|---|---|
| budget_app/models.py | dataclass 거래 모델, 검증, 타입 힌트 |
| budget_app/storage.py | JSONL 파일 I/O, yield 스트리밍, 안전한 원자적 교체 |
| budget_app/service.py | 거래 CRUD, 검색, 예산/요약, CSV 처리 |
| budget_app/cli.py | argparse 명령, 대화형 입력과 출력 |
| budget_app/decorators.py | 독립 오류 처리, 옵션 검증 및 실행 로그 데코레이터 |
| budget_app/recurring.py | 반복 규칙 모델, 검증과 저장 |
| budget_app/backup.py | 타임스탬프 ZIP 백업 |
| budget_app/formatters.py | 한글 폭을 고려한 테이블 출력 |
| budget_app/__main__.py | python -m 실행 진입점 |

- 제너레이터(Generator / 제너레이터): read_jsonl과 iter_all은 yield로 한 줄/거래씩 반환합니다. list는 islice로 필요한 수만 읽고, search는 필요한 거래만 전달합니다. summary는 전체 거래를 목록으로 만들지 않고 합계를 누적합니다.
- 파일 쓰기: 기존 거래의 정렬된 흐름과 새로 넣을 데이터를 heapq.merge로 병합합니다. 가져오기에서는 새 CSV의 정상 거래만 묶어서 정렬하며 기존 저장 파일 전체를 메모리에 올리지 않습니다.
- 데코레이터(Decorator / 데코레이터): @handle_errors는 오류 처리, @validate_inputs는 실행 전 CLI 옵션 검증, @log_command는 개인정보를 제외한 실행 결과 기록을 담당합니다. 도움말 정상 종료는 0입니다.
- 타입 힌트(Type Hint / 타입 힌트): 함수 입력과 결과 타입을 표시하여 코드 이해와 유지보수를 돕습니다.
- 클래스와 계층 분리: Transaction은 데이터, Repository/Store는 파일, BudgetService는 규칙, CLI는 사용자 입력/출력을 담당합니다.

## 5. 테스트 실행

```powershell
python -m unittest discover -s tests -v
```

테스트는 임시 데이터를 사용하여 실제 저장 파일을 변경하지 않습니다.
검증 환경: Python 3.15.2. 기존 자동 테스트 9개와 보완 테스트 5개 (총 14개)를 실행해 모두 통과했습니다 (94.561초).
주요 검사: 모든 도움말, 초기 파일 생성, CRUD, 최신순, 검색, 입력 오류, 예산 경고, 카테고리 보호, CSV 입출력, 스트리밍, 손상 파일 보호, 반복내역 중복 방지, 백업 검증, 테이블 정렬, 재시작 유지, 프로세스 간 충돌/강제 종료 복구, 독립 검증/로깅, CSV 롤백, 원자적 교체 실패 복구.

## 6. 선택 과제 사용법

### 백업

```powershell
python -m budget_app backup
python -m budget_app backup -out-dir ./data/backups
```

기본 위치는 data/backups입니다. backup-YYYYMMDD-HHMMSS-마이크로초.zip 이름으로 저장 파일 4개를 복사합니다.
백업은 원본을 수정하지 않으며 ZIP 내부를 검증합니다. 직접 복원할 때는 프로그램을 종료하고 현재 데이터 폴더를 별도 보관한 뒤, ZIP 안의 파일을 해당 데이터 폴더에 복사합니다. 자동 복원 명령은 제공하지 않습니다.

### 반복 내역

```powershell
python -m budget_app recurring add
python -m budget_app recurring list
python -m budget_app recurring run -month 2026-02
python -m budget_app recurring run -month 2026-02
python -m budget_app recurring remove -id "<실제 반복 규칙 ID>"
```

등록 입력 순서: 매월 반복일(1~31), 타입(income/expense), 카테고리, 양의 정수 금액, 메모, 태그.
예: 31, income, salary, 300000, 월급, monthly. 규칙은 recurring.jsonl에 저장합니다.
run은 해당 월의 반복 거래를 일반 거래로 생성하며, 31일 규칙은 짧은 달의 마지막 날에 생성됩니다.
같은 규칙과 월에서 생성된 거래 ID가 이미 존재하면 건너뜁니다. 기존 생성 거래를 삭제하고 다시 run 하면 재생성할 수 있습니다.
규칙 삭제는 이후 생성만 중단하고 이미 등록된 거래를 삭제하지 않습니다. 규칙이 사용하는 카테고리 역시 삭제할 수 없습니다.

### 출력 테이블 정렬

list와 search는 고정 최소 열 너비와 한글 표시 폭을 고려한 표로 출력하고, 메모와 태그는 마지막 열에 표시합니다. 한 번에 전체 거래를 불러오지 않으므로 스트리밍이 유지됩니다.

### 저장 원자성 강화

update/delete 등 JSONL 기록은 임시 파일에 기록한 다음 os.replace로 안전하게 교체합니다. 실패 시 원본 데이터를 유지합니다.

동시 수정 충돌 정책과 백업 절차는 8.3절을 참고하세요.

## 7. Git 참고 (선택)

```powershell
git init
git add .
git commit -m "Complete budget app mission"
```

.gitignore는 개인 거래용 data/, 테스트 데이터 및 파이썬 캐시 등을 제외합니다. 별도의 -data-dir이나 백업 폴더를 사용했다면 해당 폴더도 Git 커밋에서 제외하세요.

## 8. 평가 보완: 실행 검증, 설계 및 운영 정책

### 8.1. 명령별 입력/출력 및 재실행 검증 (평가 1~7)

실제 데이터에 영향을 주지 않으려면 아래 예시의 모든 명령에서 동일하게 `-data-dir ./test-data`를 지정하세요. 처음부터 비어 있는 폴더를 기준으로 한 입력/출력 예입니다. 거래 ID 및 백업 파일명은 실행마다 달라집니다.

| 기능 | 입력 예시 (python -m budget_app 뒤에 입력) | 기대 출력/검증 |
|---|---|---|
| 초기 실행 | list | 표시할 데이터가 없습니다. 저장 파일 4개 생성 |
| 추가 | add → 2026-01-15 / expense / food / 15000 / 점심 / meal | [저장 완료] id=TX-… |
| 재실행 | list -limit 1 | 2026-01-15 / expense / food / 15,000원 / 점심 |
| 검색 | search -category food -q 점심 | 조건에 일치하는 거래 1건 |
| 수정 | update -id "실제 ID" -amount 20000 | [수정 완료] 및 list에서 20,000원 |
| 삭제 | delete -id "실제 ID" | [삭제 완료], 이후 list에서 해당 ID 없음 |
| 카테고리 목록 | category list | - salary, - food 등 기본 카테고리 |
| 카테고리 추가 | category add → books | [저장 완료] category=books |
| 카테고리 삭제 | category remove → books | [삭제 완료] category=books (미사용 조건) |
| 카테고리 삭제 거부 | category remove → food (거래가 있는 경우) | [오류] 사용 중인 카테고리는 삭제할 수 없습니다 |
| 예산 설정 | budget set -month 2026-01 -amount 10000 | [저장 완료] 2026-01 예산 10,000원 |
| 예산 조회 | budget get -month 2026-01 | 2026-01 예산: 10,000원 |
| 요약 | summary -month 2026-01 -top 3 | 총 수입/지출/잔액, 예산 및 TOP 3 |
| CSV 가져오기 | import -from examples/import.csv | [완료] imported=3, skipped=0 |
| CSV 내보내기 | export -out export.csv -month 2026-01 | [완료] export.csv (N records) |
| 백업 | backup | [백업 완료] data/backups/backup-….zip |
| 반복 내역 | recurring list | 등록된 반복 내역이 없습니다. (초기 상태) |

재시작 검증: 깨끗한 테스트 폴더에서 add로 지출 15,000원을 등록하고 명령이 종료된 다음, 새로운 프로세스에서 list를 실행합니다. 동일한 거래 ID와 금액이 출력되어야 합니다. budget set 후 budget get을 별도 프로세스에서 실행해 같은 설정값을 확인합니다. 테스트 `test_reopen_keeps_transactions_and_budget`는 네 저장 파일의 바이트를 재실행 전후 비교합니다.

예산 화면 예시 (지출 15,000원, 수입 0원, 예산 10,000원인 독립적인 월 데이터):

```text
[2026-01 월별 요약]
총 수입: 0원
총 지출: 15,000원
잔액: -15,000원
예산: 10,000원 (사용률 150.0%)
[경고] 예산을 초과했습니다!
지출 TOP 3
1) food 15,000원
```

| 종료 코드 | 적용 기준 |
|---|---|
| 0 | 도움말, 성공한 CRUD/조회/요약/예산/백업/반복 내역, 오류 없는 CSV 가져오기·내보내기 |
| 1 | 잘못된 옵션·입력, 존재하지 않는 거래, 사용 중 카테고리 삭제, 동시 실행 충돌, 저장/파싱 실패, 사용자가 입력 중단 |
| 1 (부분 성공) | 기본 CSV 가져오기에서 일부 행을 건너뛰고 정상 행을 저장. 출력의 imported/skipped 수로 구분 |
| 1 (전체 취소) | -strict 행 오류 또는 파일 단위 치명적 오류. 기존 거래 바이트 유지 |

PowerShell에서 직전 명령의 종료 코드는 `$LASTEXITCODE`로 확인할 수 있습니다.

### 8.2. 모듈 의존 방향과 클래스 협력 (평가 8~9)

```text
입력 → CLI / 옵션 검증 → BudgetService (업무 규칙)
                            ↓                 ↓
                    Transaction / Filters   DataStore
                                             ↓
                    TransactionRepository / CategoryStore / BudgetStore
                                             ↓
                    JSONL 읽기·쓰기 / 임시파일·잠금
 출력 ← CLI / 포매터 ← 서비스의 모델·요약·제너레이터
```

- 수정: CLI가 ID와 수정 옵션을 전달 → 서비스가 Repository.get으로 기존 거래 조회 → 필드와 카테고리를 검증해 새 Transaction 생성 → Repository.update가 정렬된 스트림을 병합 → atomic_write로 최종 저장.
- 검색: CLI에서 Filters의 날짜/카테고리/유형 검증 → 서비스가 반복적으로 Repository.iter_all이 yield한 Transaction과 조건을 비교 → 포매터에서 일치 행을 즉시 출력.
- Repository는 CLI나 서비스의 화면 출력을 알지 못합니다. 파일 오류는 AppError로 전파되고 최상단 데코레이터가 사용자 메시지로 바꿉니다.

### 8.3. 동시 수정 충돌, 원자적 저장, 백업 (평가 10)

**충돌 방지:** `storage.lock_data_directory`는 실제 경로로 정규화한 저장 폴더의 `.budget-app.lock`을 비차단 배타적 잠금으로 획득합니다. Windows는 msvcrt.locking, POSIX는 fcntl.flock을 사용합니다. 두 번째 프로세스는 기다리지 않고 `[오류] 동시 실행 충돌`과 재시도 힌트, 종료 코드 1을 받습니다. 읽기·초기화·수정·백업·로그까지 모두 동일 잠금으로 감싸므로 읽고 검증한 상태와 실제 저장 사이에 다른 CLI가 끼어들 수 없습니다. 대화형 입력 대기 동안도 잠금을 유지합니다.

- A 터미널에서 `python -m budget_app add`를 실행한 뒤 날짜 입력 대기 상태로 둡니다.
- B 터미널에서 같은 데이터 폴더의 `python -m budget_app list`를 실행하면 충돌 오류가 반환됩니다. 기존 파일은 변경되지 않습니다.
- A에서 입력을 마치거나 Ctrl+C로 취소한 다음 B를 다시 실행하면 정상 작동합니다.
- 잠금 파일은 계속 남지만 잠금 자체는 OS가 관리하므로 강제 종료 시에도 자동 해제되며, 파일을 수동 삭제하면 안 됩니다.
- 같은 폴더에서 보호되는 CLI 실행이 기준입니다. 외부 편집기, 잠금 프로토콜을 따르지 않는 코드, 일부 네트워크 파일시스템의 동시 접근까지 보장하지 않습니다. 멀티유저/멀티호스트 서비스는 SQLite나 서버 DB의 트랜잭션으로 전환해야 합니다.

**원자적 저장:** 기존과 동일한 폴더에서 임시 파일을 만들고 UTF-8 데이터 작성 → flush/fsync → os.replace로 최종 교체합니다. 검증/쓰기/교체 실패 시 원본을 유지하고 임시 파일을 정리합니다. 파일 하나의 교체 원자성을 제공하며 OS/디스크 전원 장애에 대한 완전한 내구성이나 여러 파일의 단일 트랜잭션까지 보장하지는 않습니다.

**백업 정책:** 큰 CSV 가져오기나 대량 수정·삭제 전, `backup`을 수동으로 실행해 검증된 ZIP 스냅샷을 확보합니다. 백업도 동일 잠금으로 네 JSONL 저장 파일의 일관된 상태를 복사하며 타임스탬프 파일을 덮어쓰지 않습니다. ZIP CRC를 확인하고 실패한 새 백업은 제거합니다. 잠금 파일·운영 로그는 복원 대상에서 제외합니다. 자동 삭제·자동 백업·자동 복원은 하지 않습니다. 복원은 모든 명령을 종료한 뒤 현재 네 파일을 별도 보관하고 ZIP에서 네 파일을 복사한 후 list/summary로 검증합니다.

### 8.4. 로그·입력 검증·오류 처리의 독립 데코레이터 (평가 6, 12)

| 데코레이터 | 책임 | 적용 위치 |
|---|---|---|
| @handle_errors | 예상되는 오류 및 중단을 사용자 메시지와 종료 코드로 변환 | main |
| @validate_inputs(validate_cli_options) | 옵션 파싱 후, 실행 전 날짜/금액/개수/검색 조건을 검증·정규화 | execute_command |
| @log_command | 성공·부분성공·실패 및 소요 시간을 저장 폴더의 commands.log에 JSONL로 추가 | execute_command |

입력 검증에 실패하면 본 명령이 실행되지 않습니다. 대화형 입력, CSV 행, 거래의 업무 규칙은 models/service의 독립 검증을 통과해야 합니다. 잠금을 얻은 명령의 성공과 실패가 로그에 남으며, 명령 인자 파싱 실패·도움말·동시 실행 충돌은 거래 폴더 로그에 기록하지 않습니다(충돌 프로세스가 잠금 없이 로그 파일에 쓰지 않기 위함). 로그 저장 실패는 경고만 출력하고 거래의 종료 상태를 왜곡하지 않습니다.

로그 한 줄의 형태 (예시):

```json
{"timestamp":"2026-01-15T00:00:00+00:00","command":"summary","action":null,"status":"success","exit_code":0,"duration_ms":1.25}
```

로그에는 시간(UTC), 명령명, 하위 명령, 결과, 종료 코드, 소요 시간, 실패 시 예외 클래스명만 기록합니다. 메모, 금액, 거래 ID, 사용자의 인수 및 파일 경로 등 개인 데이터를 기록하지 않습니다. 로그는 덧붙이기 방식이며 자동 순환/삭제는 제공하지 않습니다. 프로그램 종료 후 보존 기간에 맞게 로그를 별도로 관리하세요.

### 8.5. 타입 힌트의 전후 비교와 활용 (평가 13)

```python
# 타입 힌트 없이 작성한 개념 예시: 반환 타입이 무엇인지 호출부가 알기 어렵다.
def balance(income, expense):
    return income - expense

# 타입 힌트 적용 예시: 입력과 반환 계약이 명확하다.
def balance(income: int, expense: int) -> int:
    return income - expense
```

실제 적용 예: `positive_int(value: str | int) -> int`는 문자열/정수 입력을 양의 정수로 정규화합니다. `TransactionRepository.iter_all(self) -> Iterator[Transaction]`는 전체 리스트가 아니라 지연 순회 가능한 Transaction 객체 흐름을 반환하므로 호출부에서 islice나 반복문을 사용할 수 있습니다. `BudgetStore.get(self, month: str) -> int | None`은 미설정 시 None 가능성을 명시합니다. IDE 자동완성, 리뷰, 정적 분석에서 잘못된 타입 전달을 사전에 탐지하는 데 도움이 됩니다. 타입 힌트는 런타임 강제가 아니므로 모델 검증과 테스트를 병행합니다.

### 8.6. JSONL과 CSV 비교 및 선택 이유 (평가 14)

| 비교 항목 | JSONL | CSV |
|---|---|---|
| 구조 | 줄마다 독립 JSON 객체 (키·값) | 헤더와 열 순서 기반 표 |
| 타입 | 숫자, 문자열, 배열 등 JSON 타입 유지 | 기본적으로 문자열, 별도 변환·검증 필요 |
| tags 같은 배열 | 리스트 그대로 표현 | 쉼표 구분 등 별도 규약과 인용 필요 |
| 읽기 | 한 줄씩 독립 파싱·스트리밍 | csv.DictReader로 행별 스트리밍; 인용된 개행 때문에 논리 행과 물리 줄이 다를 수 있음 |
| 스키마 변경 | 필드 추가·누락에 비교적 유연 (앱 검증은 필요) | 헤더/열 스키마 변경 시 재정의 필요 |
| 크기·호환성 | 반복 키 때문에 파일이 커질 수 있음 | 대체로 간결하고 Excel 등 표 도구와 호환 용이 |
| 수정 | 파일 기반 구조에서는 해당 거래 변경 시 전체 재기록 | 파일 기반 구조에서는 전체 재기록 필요 |

내부 저장은 거래의 숫자 타입과 태그 배열을 표현하고 줄별 검증·스트리밍이 쉬운 JSONL을 채택했습니다. CSV는 외부 도구와 교환하기 위한 형식으로 유지합니다.

```json
{"id":"TX-example","type":"expense","date":"2026-01-15","amount":15000,"category":"food","memo":"점심","tags":["meal","food"]}
```

```csv
date,type,category,amount,memo,tags
2026-01-15,expense,food,15000,점심,"meal,food"
```

### 8.7. 100,000건 스트리밍 측정과 확장 계획 (평가 11, 15)

`python -m budget_app.benchmark`를 실행하면 임시 폴더에 합성 거래 100,000건을 만들고 동일한 Repository.iter_all 검증을 사용하는 전체 리스트 로딩과 yield 스트리밍 합산의 경과 시간 및 tracemalloc 피크 메모리를 비교합니다. 실제 용돈 파일을 사용하지 않으며 양쪽 합계가 100,000,000원인지 검사합니다. tracemalloc은 Python 할당 메모리 기준으로 프로세스 전체 RSS가 아닙니다.

**실측 결과 (Windows, Python 3.15.2, 합성 데이터 파일 16.02 MiB, 동일 합계):**

| 측정 방식 | 피크 메모리 (MiB) | 경과 시간 (초) |
|---|---:|---:|
| 전체 리스트 로딩 | 52.019 | 19.80 |
| 스트리밍 합산 | 0.152 | 15.68 |

이 실행에서는 스트리밍 피크 메모리가 약 99.7% 감소했습니다. 시간은 하드웨어, 캐시, tracemalloc 오버헤드에 따라 달라지며 일반 성능을 보장하는 수치가 아닙니다.

| 동작 | 현재 방식 / 비용 | 100,000건 병목과 개선안 |
|---|---|---|
| 최신 N건 조회 | 날짜 내림차순, islice로 N건만 읽음. 시간 O(N), 추가 메모리 O(1) | 적은 N에는 충분. 날짜 순서 유지 비용은 쓰기에 발생 |
| ID 조회 | 순차 스캔 O(n) | ID→파일 오프셋 색인 또는 SQLite PRIMARY KEY |
| 날짜/카테고리/메모 검색 | 순차 스캔 O(n), 결과 스트리밍 | 월별 파일 분할 또는 SQLite(date, category) 복합 색인, FTS 메모 검색 |
| 월별 요약 | 스캔 O(n), 카테고리별 합계 O(k) | 월별 집계 캐시/집계 테이블, 변경 시 트랜잭션 내 갱신 |
| 추가/수정/삭제 | 기존 파일 스트리밍 병합/재기록 O(n), 신규 묶음 m의 정렬 O(m log m) | 디스크 읽기·쓰기 및 잠금 시간이 길어짐. SQLite WAL·트랜잭션·인덱스, 또는 배치 쓰기 |
| CSV 대량 가져오기 | 정상 신규 거래 목록 및 오류 목록 O(m), 정렬 후 한 번 교체 | 청크별 외부 정렬/병합, 임시 스테이징 또는 DB 트랜잭션으로 메모리 제한 |
| 백업 | 파일 네 개 압축 O(총 파일 크기) | 비혼잡 시간 스냅샷, DB 백업 API·정책 기반 보존 |

n은 저장 거래 수, N은 출력 제한, k는 카테고리 수, m은 신규 거래/오류 행 수입니다. 스트리밍이 전체 데이터 보관 비용을 줄이더라도 매 검색·수정이 O(n)이라는 점은 동일합니다. 10만 건 이상에서 실제 지연 시간, 잠금 대기, 파일 크기를 측정한 뒤 색인/DB로 전환해야 하며, 위 개선안은 현재 구현된 기능이 아닙니다.

### 8.8. CSV 부분 성공 및 롤백 정책 (평가 16)

| 상황 | 기본 모드 | -strict 모드 |
|---|---|---|
| 모든 행 정상 | 정상 행을 한 번에 저장, 0 | 동일 |
| 필드 검증 실패(음수 금액·날짜·카테고리 등) | 오류 행 건너뛰고 정상 행 저장, 오류 줄/힌트 표시, 1 | 정상 행 포함 전체 취소, imported=0, [롤백], 1 |
| 필수/중복 헤더 오류 | 저장 없이 전체 취소, 1 | 동일 |
| 인코딩·깨진 인용부호 등 파일 단위 파싱/읽기 오류 | 저장 없이 전체 취소, 1 | 동일 |
| 저장 중 I/O 또는 교체 실패 | 임시 파일 제거, 기존 파일 유지, 1 | 동일 |

기본 모드를 선택한 사용자는 부분성공으로 이미 저장된 정상 행이 있을 수 있으므로 같은 CSV를 그대로 재실행하면 중복 거래가 생깁니다. 오류 행만 수정해 별도 CSV로 가져오거나, 일관된 전체 배치가 중요하면 처음부터 -strict를 사용하세요. 파싱을 끝내기 전에는 transactions.jsonl에 어떤 변경도 하지 않습니다.

```powershell
python -m budget_app import -from examples/import.csv -strict
```

이 정책은 하나의 거래 파일에 대한 배치 단위 롤백이며, 서로 다른 파일 전체를 동시에 수정하는 DB 수준 ACID 트랜잭션을 의미하지 않습니다.
