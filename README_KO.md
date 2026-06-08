# newsrun-market-rates

> **English README:** [README.md](README.md)

일일 PE 펌 금융 뉴스런의 **Part 5: Market & Rates** 섹션을 자동화합니다. 5개 소스에서 16개 지표를 수집, 검증하여 팀 표준 템플릿에 맞춘 Excel 워크북을 생성합니다.

---

## 수집 지표

| 섹션 | 지표 |
|---|---|
| 국내증시 | KOSPI, KOSDAQ |
| 금리 — 국고채 | 3년, 5년, 10년 |
| 금리 — 금융채 | AAA 무보증 1년, 3년, 5년 |
| 금리 — 회사채 | AA- (무보증 3년) |
| 금리 — 미국 국채 | 3년, 5년, 10년 |
| 환율 | USD, JPY, CNH, EUR |

---

## 빠른 시작

```powershell
# 오늘 날짜로 실행, Excel에서 결과 열기
newsrun --date today --open

# 과거 날짜 데이터 조회
newsrun --date 2026-06-02 --open
```

**전체 설치 및 운영 방법 → [PROTOCOL_KO.md](PROTOCOL_KO.md)**

---

## 출력 결과

실행 시마다 `output/NewsRun_MarketRates_YYYYMMDD.xlsx` 파일이 생성됩니다:

| 시트 | 내용 |
|---|---|
| `Newsrun_Market&Rates` | 뉴스런 문서에 붙여넣기용 서식 표 |
| `RawData` | 소스 메타데이터 포함 16개 정규화 데이터 |
| `Warnings` | 상태 ≠ OK 또는 경고 메시지가 있는 항목 |
| `SourceSnapshots` | 저장된 원본 응답 파일 경로 |
| `AuditLog` | 요청별 감사 기록: URL, 파라미터, HTTP 상태, 응답 시간 |
| `Analytics` | 변동 계산 및 카테고리 분류 |
| `RunSummary` | 실행 ID, 총 행 수, 상태별 집계 |

실행 시마다 원본 소스 파일 (HTML/XML/JSON)이 `raw/YYYYMMDD/`에 저장됩니다.

---

## 데이터 소스

| 소스 | 수집 지표 | 날짜 지원 |
|---|---|---|
| KOFIA FreeSIS | KOSPI, KOSDAQ (당일) | 당일만 |
| data.go.kr 금융위원회_지수시세정보 | KOSPI, KOSDAQ (과거) | 2020-01-01 이후 |
| KOFIA 채권 시가 XML | 국고채 3/5/10년, 회사채 AA- 3년 | 과거 조회 가능 |
| KOFIA 금융채 XML | 금융채 AAA 1/3/5년 | 과거 조회 가능 |
| SMBS 외환 | USD, JPY, CNH, EUR | 과거 조회 가능 |
| FRED H.15 | 미국 국채 DGS3/5/10 | 과거 조회 가능 (1일 지연 정상) |

**FRED 지연:** H.15는 미국 동부시간 오후 4:15경 전일 영업일 데이터를 공개합니다. 한국 지표와 미국 금리 간 1일 차이는 정상입니다.

---

## CLI 주요 옵션

```
newsrun [--date DATE] [--output DIR] [--open] [--fail-on-review]

  --date          'today' 또는 YYYY-MM-DD  (기본값: today)
  --output        출력 디렉토리 또는 전체 .xlsx 경로
  --open          생성 후 Excel에서 자동으로 열기 (Windows 전용)
  --fail-on-review  검토 필요 항목이 있을 시 종료 코드 2 반환
```

---

## 테스트

```powershell
$env:PYTHONPATH="src"; pytest tests/ -v
```

총 44개 테스트, 모두 오프라인 실행 (네트워크 불필요).
