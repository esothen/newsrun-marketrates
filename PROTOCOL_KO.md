# PROTOCOL_KO.md — 설치 및 일일 운영 가이드

> **English version:** [PROTOCOL.md](PROTOCOL.md)

이 문서는 newsrun-market-rates 파이프라인을 처음부터 설치하고 운영하는 데 필요한 모든 내용을 안내합니다. Windows 10/11을 기본 플랫폼으로 합니다. macOS 안내는 문서 마지막에 별도로 제공합니다.

---

## Part 1 — 최초 설치 (Windows)

### 1.1 Python 설치

1. **https://www.python.org/downloads/** 에서 최신 **Python 3.11 이상** 설치 파일을 다운로드합니다 (Windows installer, 64-bit).
2. 설치 파일을 실행합니다. **첫 화면에서 반드시 "Add Python to PATH"를 체크**한 뒤 Install을 클릭합니다.
3. 설치 후 새 PowerShell 창을 열고 아래 명령어로 확인합니다:
   ```powershell
   python --version
   ```
   `Python 3.11.x` 이상이 표시되면 정상입니다.

### 1.2 저장소 복제

Git이 설치된 경우:
```powershell
cd "$env:USERPROFILE\Documents"
git clone https://github.com/esothen/newsrun-marketrates.git
cd newsrun-marketrates
```

Git이 없는 경우 GitHub에서 ZIP으로 다운로드 (Code → Download ZIP)하고 압축을 풀어 해당 폴더로 이동합니다.

### 1.3 가상 환경 생성

가상 환경은 이 프로젝트의 패키지를 PC의 다른 Python 프로젝트와 분리하여 관리합니다.

```powershell
python -m venv "$env:USERPROFILE\.venv"
```

`C:\Users\<사용자명>\.venv` 경로에 가상 환경이 생성됩니다. 원하는 경로로 변경해도 됩니다.

### 1.4 패키지 설치

```powershell
& "$env:USERPROFILE\.venv\Scripts\pip.exe" install -e "C:\Users\$env:USERNAME\Documents\newsrun-marketrates"
```

이 명령어는 `newsrun` 명령어와 모든 의존성 패키지를 설치합니다. `-e` 옵션은 소스 코드 수정 시 재설치 없이 즉시 반영됩니다.

설치 확인:
```powershell
& "$env:USERPROFILE\.venv\Scripts\newsrun.exe" --help
```

### 1.5 API 키 발급

두 가지 무료 API 키가 필요합니다.

#### FRED API 키 (미국 국채 금리)

1. **https://fred.stlouisfed.org/docs/api/api_key.html** 접속
2. **"Request an API Key"** 클릭 후 무료 계정 생성
3. 로그인하면 API 키가 즉시 발급됩니다. 복사해 둡니다.

#### data.go.kr 서비스 키 (KOSPI/KOSDAQ 과거 데이터)

1. **https://www.data.go.kr** 접속 후 회원가입
2. 검색창에 **"금융위원회_지수시세정보"** 검색
3. 검색 결과를 클릭한 뒤 **"활용신청"** 버튼 클릭
4. 활용 목적 등 간단한 양식을 작성하고 신청합니다 (무료, 즉시 승인).
5. **마이페이지 → 데이터 활용 → 개발계정** 에서 **일반 인증키 (Decoding)** 을 복사합니다.

> **참고:** data.go.kr 키는 `--date <과거날짜>` 옵션으로 KOSPI/KOSDAQ 과거 데이터를 조회할 때만 사용됩니다. 당일 실행 시에는 KOFIA FreeSIS를 사용하므로 없어도 됩니다.

### 1.6 환경 변수 설정

프로젝트 루트의 `.env.example` 파일을 `.env`로 복사합니다:

```powershell
copy "$env:USERPROFILE\Documents\newsrun-marketrates\.env.example" "$env:USERPROFILE\Documents\newsrun-marketrates\.env"
```

`.env` 파일을 메모장이나 VS Code 등으로 열어 다음과 같이 값을 입력합니다:

```
FRED_API_KEY=발급받은_FRED_키
DATA_GO_KR_SERVICE_KEY=발급받은_data.go.kr_키
NEWSRUN_OUTPUT_DIR=C:\Users\<사용자명>\Documents\newsrun-marketrates\output
NEWSRUN_RAW_DIR=C:\Users\<사용자명>\Documents\newsrun-marketrates\raw
```

`<사용자명>` 부분을 실제 Windows 사용자명으로 변경합니다.

> `.env` 파일은 `.gitignore`에 포함되어 있어 GitHub에 절대 올라가지 않습니다. API 키는 본인 PC에만 저장됩니다.

### 1.7 설치 확인

과거 날짜로 테스트 실행합니다:

```powershell
& "$env:USERPROFILE\.venv\Scripts\newsrun.exe" --date 2026-06-02 --open
```

정상 출력 예시:
```
NewsRun Market & Rates pipeline complete
Output workbook: ...\output\NewsRun_MarketRates_20260602.xlsx
Rows: 16
Statuses: OK=3, STALE=13
```

STALE 상태는 과거 날짜 조회 시 정상입니다. `Rows: 16`이 표시되고 `MISSING` 항목이 없으면 설치가 완료된 것입니다.

---

## Part 2 — 일일 운영 절차

### 2.1 표준 일일 실행

자동화된 작업 스케줄러는 **16:32 KST**에 실행됩니다. 이 시간에는 KOSPI/KOSDAQ, 채권 시가, 환율이 모두 확정됩니다. 금융채 AAA 행은 18:00 이전이므로 **전 영업일 데이터**를 사용하며 Warnings 시트에 표시됩니다 — 이는 정상입니다. 금융채까지 당일 데이터가 필요한 경우 **18:00 KST 이후** 수동 실행합니다:

```powershell
& "$env:USERPROFILE\.venv\Scripts\newsrun.exe" --date today --open
```

**정상 실행 시 터미널 출력:**
```
NewsRun Market & Rates pipeline complete
Rows: 16
Statuses: OK=16
Warnings: none
```

### 2.2 소스별 데이터 확정 시간

| 소스 | 데이터 확정 시간 | 비고 |
|---|---|---|
| KOSPI / KOSDAQ | 15:30 KST | 장 마감 |
| 국고채 / 회사채 | 16:30 KST | KOFIA 최종 고시 |
| 금융채 AAA | 18:00 KST | KOFIA 평가 수익률 |
| SMBS 환율 | 09:00 KST | 오전 기준 환율 |
| FRED 미국 국채 | 익일 ~06:30 KST | 미 동부시간 오후 4:15 = 한국 다음날 06:15 |

16:32 자동 실행 시 금융채 행은 전 영업일 데이터를 사용하며 Warnings 시트에 표시됩니다. 모든 소스가 확정되는 시간은 18:00입니다.

### 2.3 결과 확인

워크북에서 아래 3개 시트를 확인합니다:

1. **`Newsrun_Market&Rates`** — 뉴스런 문서에 사용할 서식 표
2. **`Warnings`** — 검토가 필요한 항목. 매 실행 후 반드시 확인합니다.
3. **`RunSummary`** — 간단한 요약. 총 행 수는 16이어야 합니다.

### 2.4 상태 코드 설명

| 상태 | 의미 | 조치 |
|---|---|---|
| `OK` | 데이터가 최신이고 정상 범위 내 | 없음 |
| `STALE` | 소스 날짜가 예상보다 이전 | 공휴일 및 과거 날짜 조회 시 정상. 예상치 않은 경우 확인 필요. |
| `MISSING` | 소스 응답에서 값을 찾을 수 없음 | `raw/YYYYMMDD/` 폴더의 원본 파일 확인. 필요시 수동 입력. |
| `MANUAL_CHECK` | 변동 폭이 임계치 초과 (주가 5%, 금리 30bp, 환율 3%) | 소스 사이트에서 직접 확인 후 사용. |
| `SOURCE_ERROR` | 소스 요청 자체가 실패 | 인터넷/VPN 확인. 소스 사이트 일시 장애 가능성. |

### 2.5 뉴스런 문서에 붙여넣기

`Newsrun_Market&Rates` 시트는 팀 표준 템플릿과 동일한 서식으로 작성됩니다. 해당 셀을 복사하여 뉴스런 문서에 붙여넣습니다.

---

## Part 3 — 과거 날짜 조회 (백필)

누락된 날짜의 데이터를 조회할 때:

```powershell
& "$env:USERPROFILE\.venv\Scripts\newsrun.exe" --date 2026-06-02 --open
```

16개 지표 모두 과거 날짜 조회를 지원합니다:

| 소스 | 과거 날짜 조회 방식 |
|---|---|
| KOSPI / KOSDAQ | data.go.kr (2020-01-01 이후) |
| 국고채 / 회사채 / 금융채 | KOFIA XML 날짜 파라미터 |
| SMBS 환율 | tr_date 파라미터 |
| FRED 미국 국채 | observation_end 파라미터 |

과거 날짜 조회 시 모든 행은 `STALE` 상태로 표시됩니다. 이는 정상입니다.

---

## Part 4 — 문제 해결

### `newsrun` 명령어를 찾을 수 없는 경우

가상 환경의 전체 경로로 실행합니다:
```powershell
& "$env:USERPROFILE\.venv\Scripts\newsrun.exe" --date today
```

### `SOURCE_ERROR` 가 표시되는 경우

1. 인터넷 연결 및 VPN 상태를 확인합니다.
2. 해당 소스 웹사이트를 브라우저로 직접 접속하여 서비스 상태를 확인합니다.
3. 일시적인 장애인 경우 잠시 후 재시도합니다.
4. `raw/YYYYMMDD/` 폴더에 파일이 있다면 요청은 성공했으나 파싱 실패 — 파일을 열어 확인합니다.

### `MISSING` 항목이 있는 경우

1. `raw/YYYYMMDD/` 폴더에서 해당 소스 파일을 확인합니다.
2. 데이터가 있는데도 MISSING이 표시된다면 파서가 예상치 못한 형식 변경을 만났을 가능성이 있습니다.
3. 뉴스런 마감이 임박한 경우, 소스 사이트에서 직접 확인하여 수동 입력합니다.

### FRED 데이터가 하루 이전인 경우

정상입니다. FRED H.15는 미 동부시간 오후 4:15경 전일 미국 영업일 데이터를 공개합니다. 한국 데이터와 미국 금리 간 1일 차이는 이 뉴스런의 표준 형식입니다.

### data.go.kr 키가 작동하지 않는 경우

- **일반 인증키 (Decoding)** 를 사용했는지 확인합니다 (Encoding 버전이 아닌).
- `.env` 파일에 공백이 포함되지 않았는지 확인합니다.
- 발급 직후에는 키가 활성화되기까지 몇 분이 소요될 수 있습니다.

---

## Part 5 — 자동 실행 설정 (Windows 작업 스케줄러)

`scripts/run_newsrun.ps1` 스크립트를 작업 스케줄러로 매일 자동 실행하도록 설정합니다.

### 5.1 스크립트 경로 설정

`scripts\run_newsrun.ps1` 파일을 메모장으로 열고 venv 경로를 수정합니다:

```powershell
$VenvPath = "$env:USERPROFILE\.venv"
```

`$ProjectPath`는 스크립트 위치에서 자동으로 설정되므로 수정할 필요가 없습니다.

**선택 사항 — 실패 알림:** `.env` 파일에 `NEWSRUN_ALERT_EMAIL`을 추가하면 자동 실행 실패 시 Outlook으로 알림을 받을 수 있습니다. 스크립트가 실행 시 `.env`에서 자동으로 읽어 옵니다.

```
NEWSRUN_ALERT_EMAIL=본인이메일@회사.com
```

기존 Outlook을 사용하므로 별도 SMTP 설정이 필요 없습니다. 작업 스케줄러 실행 시간에 Outlook이 실행 중이어야 합니다.

### 5.2 작업 만들기

1. 시작 메뉴에서 **작업 스케줄러**를 검색하여 실행합니다.
2. 오른쪽 패널에서 **"기본 작업 만들기..."** 클릭
3. **이름:** `NewsRun Market & Rates`
4. **트리거:** 매일
5. **시작 시간:** `16:32:00` — PC 시계가 KST (UTC+9)로 설정되어 있어야 합니다.
6. **동작:** 프로그램 시작
   - **프로그램:** `powershell.exe`
   - **인수:** `-ExecutionPolicy Bypass -File "C:\Users\<사용자명>\Documents\newsrun-marketrates\scripts\run_newsrun.ps1"`
7. 마침 클릭

### 5.3 평일만 실행되도록 설정

작업 생성 후:

1. 작업 스케줄러 라이브러리에서 `NewsRun Market & Rates`를 우클릭 → **속성**
2. **트리거** 탭 → 트리거 선택 → **편집**
3. **매일** 대신 **매주**로 변경하고 **월~금**만 체크

### 5.4 실행 로그 확인

작업 실행 후 로그는 프로젝트 폴더의 `logs\newsrun_YYYYMMDD.log`에 저장됩니다.

---

## Part 6 — macOS 설치

### 6.1 Python 설치

Homebrew 방법 (권장):
```bash
brew install python3
```

또는 python.org에서 macOS용 패키지를 다운로드합니다.

확인:
```bash
python3 --version
```

### 6.2 복제 및 설정

```bash
cd ~/Documents
git clone https://github.com/esothen/newsrun-marketrates.git
cd newsrun-marketrates

python3 -m venv ~/.venv
source ~/.venv/bin/activate
pip install -e .
```

### 6.3 환경 변수 설정

macOS도 동일하게 `.env` 파일 방식을 사용합니다:

```bash
cp .env.example .env
nano .env
```

경로는 `/` 구분자를 사용합니다:
```
FRED_API_KEY=발급받은_FRED_키
DATA_GO_KR_SERVICE_KEY=발급받은_data.go.kr_키
NEWSRUN_OUTPUT_DIR=/Users/<사용자명>/Documents/newsrun-marketrates/output
NEWSRUN_RAW_DIR=/Users/<사용자명>/Documents/newsrun-marketrates/raw
```

### 6.4 실행

가상 환경을 활성화한 상태 (`source ~/.venv/bin/activate`)에서:
```bash
newsrun --date today
```

`--open` 옵션은 Windows 전용입니다. macOS에서는 아래와 같이 파일을 직접 엽니다:
```bash
open output/NewsRun_MarketRates_$(date +%Y%m%d).xlsx
```

### 6.5 macOS 자동 실행 (launchd)

`~/Library/LaunchAgents/com.newsrun.daily.plist` 파일을 생성합니다:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.newsrun.daily</string>
  <key>ProgramArguments</key>
  <array>
    <string>/Users/<사용자명>/.venv/bin/newsrun</string>
    <string>--date</string>
    <string>today</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>16</integer>
    <key>Minute</key>
    <integer>32</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>/Users/<사용자명>/Documents/newsrun-marketrates/logs/newsrun.log</string>
  <key>StandardErrorPath</key>
  <string>/Users/<사용자명>/Documents/newsrun-marketrates/logs/newsrun_err.log</string>
</dict>
</plist>
```

등록:
```bash
launchctl load ~/Library/LaunchAgents/com.newsrun.daily.plist
```

---

## 변경 이력

| 날짜 | 내용 |
|---|---|
| 2026-06-08 | 전면 재작성 — 완전한 설치 가이드, macOS 섹션, 작업 스케줄러 |
| 2026-06-08 | 작업 스케줄러 설정 완료 — 평일 18:00 KST 자동 실행 |
| 2026-06-08 | 실행 시간 16:32 KST로 변경; Outlook 실패 알림 기능 추가 ($AlertTo) |
