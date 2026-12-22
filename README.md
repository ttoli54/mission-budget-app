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
- 동시에 여러 터미널에서 동일 저장 폴더를 변경하는 사용 방식은 지원하지 않음

기본 저장 폴더는 실행 위치의 `./data`입니다. 첫 실제 명령에서 필수 저장 파일 3개와 반복 내역 파일 1개를 자동으로 만듭니다.

| 파일 | JSONL 내용 |
|---|---|
| data/transactions.jsonl | id, type, date, amount, category, memo, tags |
| data/categories.jsonl | name |
| data/budgets.jsonl | month, amount |
| data/recurring.jsonl | id, day, type, category, amount, memo, tags |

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

UTF-8, 헤더 필수. 쉼표가 든 메모/태그는 큰따옴표로 감쌉니다.
가져오기를 반복하면 새로운 거래가 추가됩니다(중복 방지 기능은 없음). 잘못된 행은 건너뛰고 정상 행은 저장하며, 오류 행 수와 이유를 출력하고 종료 코드 1을 반환합니다.
내보내기는 월 또는 시작일+종료일이 필수입니다. 같은 이름의 CSV가 있으면 성공 시 교체합니다.

## 4. 구조와 평가 설명

| 파일 | 역할 |
|---|---|
| budget_app/models.py | dataclass 거래 모델, 검증, 타입 힌트 |
| budget_app/storage.py | JSONL 파일 I/O, yield 스트리밍, 안전한 원자적 교체 |
| budget_app/service.py | 거래 CRUD, 검색, 예산/요약, CSV 처리 |
| budget_app/cli.py | argparse 명령, 대화형 입력과 출력 |
| budget_app/decorators.py | 공통 오류 처리와 종료 코드 |
| budget_app/recurring.py | 반복 규칙 모델, 검증과 저장 |
| budget_app/backup.py | 타임스탬프 ZIP 백업 |
| budget_app/formatters.py | 한글 폭을 고려한 테이블 출력 |
| budget_app/__main__.py | python -m 실행 진입점 |

- 제너레이터(Generator / 제너레이터): read_jsonl과 iter_all은 yield로 한 줄/거래씩 반환합니다. list는 islice로 필요한 수만 읽고, search는 필요한 거래만 전달합니다. summary는 전체 거래를 목록으로 만들지 않고 합계를 누적합니다.
- 파일 쓰기: 기존 거래의 정렬된 흐름과 새로 넣을 데이터를 heapq.merge로 병합합니다. 가져오기에서는 새 CSV의 정상 거래만 묶어서 정렬하며 기존 저장 파일 전체를 메모리에 올리지 않습니다.
- 데코레이터(Decorator / 데코레이터): @handle_errors가 main을 감싸 공통 오류 메시지와 종료 코드(오류 1)를 처리합니다. 도움말 정상 종료는 0입니다.
- 타입 힌트(Type Hint / 타입 힌트): 함수 입력과 결과 타입을 표시하여 코드 이해와 유지보수를 돕습니다.
- 클래스와 계층 분리: Transaction은 데이터, Repository/Store는 파일, BudgetService는 규칙, CLI는 사용자 입력/출력을 담당합니다.

## 5. 테스트 실행

```powershell
python -m unittest discover -s tests -v
```

테스트는 임시 데이터를 사용하여 실제 저장 파일을 변경하지 않습니다.
최종 검증: Python 3.15.2에서 자동 테스트 9개 모두 통과했습니다.
주요 검사: 모든 도움말, 초기 파일 생성, CRUD, 최신순, 검색, 입력 오류, 예산 경고, 카테고리 보호, CSV 입출력, 스트리밍, 손상 파일 보호, 반복내역 중복 방지, 백업 검증, 테이블 정렬.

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

## 7. Git 참고 (선택)

```powershell
git init
git add .
git commit -m "Complete budget app mission"
```

.gitignore는 개인 거래용 data/, 테스트 데이터 및 파이썬 캐시 등을 제외합니다. 별도의 -data-dir이나 백업 폴더를 사용했다면 해당 폴더도 Git 커밋에서 제외하세요.
