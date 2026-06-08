# newsrun-market-rates

> **한국어 안내:** [README_KO.md](README_KO.md)

Automates the **Part 5: Market & Rates** section of a daily PE firm financial newsrun. Pulls 16 instruments from 5 sources, validates them, and writes a formatted Excel workbook matching the team's standard template.

---

## Instruments covered

| Section | Instruments |
|---|---|
| 국내증시 | KOSPI, KOSDAQ |
| 금리 — 국고채 | 3년, 5년, 10년 |
| 금리 — 금융채 | AAA 무보증 1년, 3년, 5년 |
| 금리 — 회사채 | AA- (무보증 3년) |
| 금리 — 미국 국채 | 3년, 5년, 10년 |
| 환율 | USD, JPY, CNH, EUR |

---

## Quick start

```powershell
# Run for today, open result in Excel
newsrun --date today --open

# Backfill a specific past date
newsrun --date 2026-06-02 --open
```

**For full setup and operating instructions → [PROTOCOL.md](PROTOCOL.md)**

---

## Output

Each run produces `output/NewsRun_MarketRates_YYYYMMDD.xlsx`:

| Sheet | Contents |
|---|---|
| `Newsrun_Market&Rates` | Formatted table — copy this into the newsrun document |
| `RawData` | All 16 normalized rows with source metadata |
| `Warnings` | Rows with status ≠ OK or a warning message |
| `SourceSnapshots` | Path to every saved raw response file |
| `AuditLog` | Per-request audit: URL, params, HTTP status, elapsed ms |
| `Analytics` | Pre-computed changes and category breakdown |
| `RunSummary` | Run ID, total rows, status counts |

Raw source files (HTML / XML / JSON) are saved to `raw/YYYYMMDD/` for every run.

---

## Sources

| Source | Instruments | Date support |
|---|---|---|
| KOFIA FreeSIS | KOSPI, KOSDAQ (same-day) | Live only |
| data.go.kr 금융위원회_지수시세정보 | KOSPI, KOSDAQ (historical) | 2020-01-01 + |
| KOFIA bond quotes XML | KTB 3Y/5Y/10Y, Corp AA- 3Y | Full historical |
| KOFIA financial bond XML | Financial Bond AAA 1Y/3Y/5Y | Full historical |
| SMBS flash page | USD, JPY, CNH, EUR | Full historical |
| FRED H.15 | US Treasury DGS3/5/10 | Full historical (1-day lag expected) |

**FRED lag:** H.15 releases ~4:15 PM ET covering the prior US business day. A one-day offset between Korean and US rates is normal and expected for this newsrun.

---

## CLI reference

```
newsrun [--date DATE] [--output DIR] [--filename NAME] [--raw-dir DIR]
        [--open] [--fail-on-review]

  --date          'today' or YYYY-MM-DD  (default: today)
  --output        Output directory or full .xlsx path
  --filename      Override default filename
  --raw-dir       Directory for raw snapshots
  --open          Open workbook in Excel after writing (Windows only)
  --fail-on-review  Exit code 2 if any row needs review (workbook still written)
```

---

## Tests

```powershell
$env:PYTHONPATH="src"; pytest tests/ -v
```

44 tests, all offline (fixture-based, no network calls).

---

## Project layout

```
newsrun-market-rates/
├── PROTOCOL.md             ← Setup guide and daily operating procedure
├── PROTOCOL_KO.md          ← 설치 및 운영 가이드 (한국어)
├── README.md               ← This file
├── README_KO.md            ← 한국어 README
├── pyproject.toml
├── .env.example            ← Copy to .env and fill in your keys
├── scripts/
│   └── run_newsrun.ps1     ← Task Scheduler automation script
├── src/newsrun_rates/
│   ├── cli.py
│   ├── orchestrator.py
│   ├── models.py
│   ├── calendar_utils.py
│   ├── validators.py
│   ├── audit.py
│   ├── excel_writer.py
│   ├── clients/            ← one file per data source
│   └── parsers/            ← one file per parser
├── tests/
│   └── fixtures/           ← saved raw responses for offline tests
├── templates/              ← reference Excel template
├── output/                 ← generated workbooks (gitignored)
├── raw/                    ← raw source snapshots (gitignored)
└── logs/                   ← Task Scheduler run logs (gitignored)
```
