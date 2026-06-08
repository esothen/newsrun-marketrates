# CLAUDE.md — newsrun-market-rates

Project-specific conventions, run commands, and debugging guide for the Claude agent working in this repo. Update this file whenever a convention changes or a new pattern is established.

---

## What this project does

Automates "Part 5: Market & Rates" of a daily PE firm financial newsrun. Pulls 16 instruments from 5 sources, validates them, and writes a formatted Excel workbook. The colleague's template is at `templates/Daily Newsrun Market  Rates Data_0601.xlsx`.

**GitHub:** https://github.com/esothen/newsrun-market-rates (private)
**Scheduled:** Windows Task Scheduler runs `scripts/run_newsrun.ps1` at 16:32 KST Mon–Fri. Financial bond rows use the previous business day at that time (18:00 is when they settle); this is expected. Failure alerting via Outlook COM reads `NEWSRUN_ALERT_EMAIL` from `.env` (same file Python reads).

---

## Running the pipeline

```powershell
# Live run (today's date, open result in Excel)
newsrun --date today --open

# Specific date backfill
newsrun --date 2026-06-02 --open

# No auto-open
newsrun --date today
```

`newsrun` is installed as a console script via `pyproject.toml`. The venv is at `$env:USERPROFILE\.venv\`. Output goes to `NEWSRUN_OUTPUT_DIR` env var (default: `output/`). Raw snapshots go to `NEWSRUN_RAW_DIR` (default: `raw/`).

**If `newsrun` isn't found:** ensure `$env:USERPROFILE\.venv\Scripts` is on PATH, and the package is installed editable (`pip install -e .` from project root).

---

## Running tests

```powershell
$env:PYTHONPATH="src"; & "$env:USERPROFILE\.venv\Scripts\pytest.exe" tests/ -v
```

Run tests after every code change. All 44 must pass before committing. Tests use fixture files from `tests/fixtures/` — no network calls.

---

## Project structure

```
src/newsrun_rates/
├── cli.py                    # argparse entry point; reads NEWSRUN_* env vars
├── orchestrator.py           # calls all 5 clients, assembles PipelineRunResult; try/except per source
├── models.py                 # InstrumentResult, PipelineRunResult, AuditEntry, ClientRunResult
├── calendar_utils.py         # KST normalization, business-day resolution, holidays.KR integration
├── validators.py             # date staleness + movement threshold checks → sets status field
├── audit.py                  # make_run_id(), hash_text(), serialize_params()
├── excel_writer.py           # writes the full workbook (main sheet + 6 audit sheets)
├── clients/
│   ├── kofia_equities_client.py      # KOFIA FreeSIS (live) — auto-routes to data_go_kr for backfill
│   ├── data_go_kr_equities_client.py # data.go.kr 금융위원회_지수시세정보 — KOSPI/KOSDAQ backfill
│   ├── kofia_bond_quotes_client.py   # KOFIA XML listDay — supports date backfill
│   ├── kofia_financial_bond_client.py # KOFIA XML getHeadList+selectDay — supports backfill
│   ├── smbs_fx_client.py             # SMBS flash page — supports date backfill (tr_date param)
│   └── fred_client.py                # FRED REST API — supports backfill (observation_end param)
└── parsers/
    ├── kofia_bond_parser.py
    ├── kofia_equities_parser.py
    ├── data_go_kr_equities_parser.py
    └── smbs_fx_parser.py
```

---

## Client pattern — how all clients work

Every client follows this exact pattern. Do not deviate when adding new clients.

```python
class XxxClient:
    def get_xxx_run_result(
        self,
        report_date: date | None = None,
        now=None,               # injectable for tests
        run_id: str | None = None,
    ) -> ClientRunResult:
        retrieved_at = normalize_to_kst(now)
        today = retrieved_at.date()
        report_date_obj = report_date or today
        report_date_iso = report_date_obj.isoformat()
        run_id = run_id or make_run_id()

        # Historical vs live source date resolution
        if report_date is not None and report_date_obj < today:
            source_date = report_date_obj          # backfill: use requested date
        else:
            source_date = resolve_xxx_source_date(now)  # live: use time-based rule

        # ... fetch, parse, audit, return ClientRunResult
```

**Key rule:** `source_date` is what you send to the API/endpoint. `report_date` is the label on the output. They can differ (e.g. FRED always lags by 1 US business day).

---

## Backfill behavior per source

| Source | Backfill support | How |
|---|---|---|
| KOFIA bond quotes | ✓ | `yyyymmdd` in XML payload |
| KOFIA financial bonds | ✓ | `standardDt` in XML payload |
| SMBS FX | ✓ | `tr_date` query param |
| FRED | ✓ | `observation_end` param added to request |
| KOFIA FreeSIS equities (live) | today only | Live scrape used for same-day runs |
| data.go.kr 금융위원회_지수시세정보 (backfill) | ✓ | `basDt` param; requires `DATA_GO_KR_SERVICE_KEY`; covers 2020-01-01+ |

---

## FRED lag — expected behavior

FRED H.15 (DGS3/5/10) publishes ~4:15 PM ET each US business day covering the *prior* business day. On any given day your Korean data is Day N, FRED is Day N-1. This is correct and expected — it's the standard for a Korean newsrun. The `source_date` field records which date's data was actually fetched. No fix needed.

For backfill (`--date 2026-06-02`): FRED gets `observation_end=2026-06-02` so it returns the most recent observation on or before that date.

---

## Excel writer conventions

The main sheet (`Newsrun_Market&Rates`) is written by `_write_main_sheet()` in `excel_writer.py`. Key conventions:

- **Colors** are hardcoded hex (NOT theme colors) because the generated workbook's default theme differs from the colleague's template workbook:
  - Row 3 fill: `#153D64` (dark navy)
  - Rows 4/7/18 section headers: `#DBE9F7` (light blue)
- **Font black**: `Color(theme=1)`, **white**: `Color(theme=0)`, **hyperlink**: `Color(theme=10)` + `underline="single"`
- **변동 (E column)** coloring uses Excel conditional formatting (dxf rules), NOT colored number format strings
- **C8:D14** (Korean bond value cells) use font size 11; all other rate cells use 10
- When adding new row helpers, follow `_equity_row` / `_rate_row` / `_fx_row` patterns exactly

Reference template: `templates/Daily Newsrun Market  Rates Data_0601.xlsx` — extract styles with `zipfile` + regex on `xl/styles.xml` when debugging color mismatches.

---

## Debugging a date/value mismatch

1. Check `source_date` in the output workbook's RawData sheet — this tells you which date's data was actually fetched.
2. Check `raw/YYYYMMDD/` for the saved raw response — compare against what the source website shows.
3. If `source_date` is today when you expected a past date, the `resolve_*_source_date` path was taken instead of the historical path — check the `report_date is not None and report_date_obj < today` guard.
4. For KOFIA FreeSIS equities: same-day live data only. Historical backfill routes to `DataGoKrEquitiesClient` (data.go.kr) automatically when `report_date < today`. Requires `DATA_GO_KR_SERVICE_KEY`.

---

## Debugging an Excel formatting issue

1. Run `newsrun --date today --open` and compare visually against `templates/Daily Newsrun Market  Rates Data_0601.xlsx`.
2. To inspect exact styles in the template: unzip the xlsx and read `xl/styles.xml` and `xl/worksheets/sheet1.xml`.
3. Theme colors in the template resolve based on the template's theme, NOT openpyxl's default theme. Always use hardcoded hex for fills. Always use `Color(theme=N)` for fonts (theme 0=white, 1=black, 10=hyperlink).
4. Conditional formatting (변동 colors) is in the `<conditionalFormatting>` element of `sheet1.xml`, not in number format strings.

---

## Env vars (set once with `setx`)

```
NEWSRUN_OUTPUT_DIR      <project-root>\output
NEWSRUN_RAW_DIR         <project-root>\raw
FRED_API_KEY            <your FRED API key>
DATA_GO_KR_SERVICE_KEY  <your data.go.kr service key>
NEWSRUN_ALERT_EMAIL     <your email for failure alerts>
```

`DATA_GO_KR_SERVICE_KEY` is required only for `--date <past-date>` backfill of KOSPI/KOSDAQ.
Register at https://www.data.go.kr (search "금융위원회_지수시세정보", click "활용신청"). Key is
issued immediately. Paste the key exactly as shown on the site (URL-encoded form is fine).

---

## Adding a new source/client

1. Create `src/newsrun_rates/clients/xxx_client.py` following the client pattern above.
2. Add parser to `src/newsrun_rates/parsers/` if needed.
3. Add `run_xxx_pipeline_result()` to `orchestrator.py`.
4. Wire it into `run_market_rates_pipeline_result()`.
5. Add `_xxx_row()` helper to `excel_writer.py` and call it from `_write_main_sheet()`.
6. Add fixtures to `tests/fixtures/` and tests to `tests/`.
7. Run all 44 + new tests.

---

## Committing

```powershell
git add <specific files>
git commit -m "descriptive message"
```

Note: a post-tool-use hook may auto-commit changes with a generic "Polish by Claude" message. Check `git log --oneline -3` before committing to avoid double-commits.
