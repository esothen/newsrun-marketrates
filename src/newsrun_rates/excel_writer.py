from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from datetime import date, time as dt_time
from pathlib import Path
from typing import Iterable

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.styles.colors import Color
from openpyxl.utils import get_column_letter

from newsrun_rates.calendar_utils import normalize_to_kst
from newsrun_rates.models import AuditEntry, InstrumentResult, PipelineRunResult


KRX_URL = "https://data.krx.co.kr/contents/MDC/MAIN/main/index.cmd"
KOFIA_URL = "https://www.kofiabond.or.kr/"
FRED_URL = "https://fred.stlouisfed.org/"
SMBS_URL = "http://www.smbs.biz/ExRate/TodayExRate.jsp"


def _safe_sheet_title(title: str) -> str:
    invalid = ["\\", "/", "?", "*", "[", "]", ":"]
    for ch in invalid:
        title = title.replace(ch, "_")
    return title[:31]


def _date_to_mmdd(value: str) -> str:
    return date.fromisoformat(value).strftime("%m%d")


def _autosize_columns(ws, min_width: int = 12, max_width: int = 60) -> None:
    for col_idx in range(1, ws.max_column + 1):
        col_letter = get_column_letter(col_idx)
        max_len = 0

        for cell in ws[col_letter]:
            value = cell.value
            if value is None:
                continue
            max_len = max(max_len, len(str(value)))

        ws.column_dimensions[col_letter].width = min(
            max(max_len + 2, min_width),
            max_width,
        )


def _write_header_row(ws, headers: list[str]) -> None:
    fill = PatternFill("solid", fgColor="D9EAF7")

    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = Font(bold=True)
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center")

def _coerce_workbook_input(
    workbook_input: Iterable[InstrumentResult] | PipelineRunResult,
) -> tuple[list[InstrumentResult], list[AuditEntry], str | None]:
    """
    Support both workbook input styles:

    Existing:
        write_market_rates_workbook(rows, output_path)

    New audited path:
        write_market_rates_workbook(pipeline_result, output_path)

    If PipelineRunResult is provided, the workbook can write true request-level
    audit entries. If only rows are provided, the workbook falls back to
    row-level audit reconstructed from InstrumentResult metadata.
    """
    if isinstance(workbook_input, PipelineRunResult):
        return (
            list(workbook_input.rows),
            list(workbook_input.audit_entries),
            workbook_input.run_id,
        )

    return list(workbook_input), [], None

# ─── Main-sheet template constants ──────────────────────────────────────────

_KR_FONT = "맑은 고딕"  # Malgun Gothic

# Fills (matched to template via styles.xml analysis)
_FILL_SECTION_BAR = PatternFill("solid", fgColor="DBE9F7")  # light blue section header (rows 4/7/18)
_FILL_COL_HDR     = PatternFill("solid", fgColor="153D64")  # dark navy column header (row 3)
_FILL_BOND_LABEL  = PatternFill("solid", fgColor="FFFF00")  # Korean bond B-column
_FILL_SPACER      = PatternFill("solid", fgColor="FFFFFFFF")  # col-F white divider

# Borders
_THIN       = Side(style="thin")
_BORDER_T   = Border(top=_THIN)
_BORDER_B   = Border(bottom=_THIN)
_BORDER_TB  = Border(top=_THIN, bottom=_THIN)

# Alignments
_AL = Alignment(horizontal="left",  vertical="center")
_AR = Alignment(horizontal="right", vertical="center")
_AV = Alignment(vertical="center")

# Number formats
_FMT_INDEX = "#,##0.00"
_FMT_PCT2  = "0.00%"
_FMT_RATE  = "0.000%"
_FMT_BP    = '\\+0.0"bp";\\-0.0"bp";0.0"bp"'
_FMT_TIME  = "h:mm"


def _fw(size: int = 10, bold: bool = False) -> Font:
    """White Malgun Gothic font (theme 0 = lt1)."""
    return Font(name=_KR_FONT, size=size, bold=bold, color=Color(theme=0))


def _fb(size: int = 10, bold: bool = True) -> Font:
    """Black Malgun Gothic font (theme 1 = dk1)."""
    return Font(name=_KR_FONT, size=size, bold=bold, color=Color(theme=1))


def _fl(size: int = 11) -> Font:
    """Hyperlink Malgun Gothic font (theme 10 = hlink, underlined, size 11)."""
    return Font(name=_KR_FONT, size=size, color=Color(theme=10), underline="single")


def _set_main_columns(ws) -> None:
    ws.column_dimensions["A"].width = 2.625
    ws.column_dimensions["B"].width = 30.75
    ws.column_dimensions["C"].width = 8.875
    ws.column_dimensions["D"].width = 8.875
    ws.column_dimensions["E"].width = 7.875
    ws.column_dimensions["F"].width = 2.625
    ws.column_dimensions["G"].width = 26.25
    ws.column_dimensions["H"].width = 8.875
    ws.column_dimensions["I"].width = 8.13


def _spacer(ws, coord: str) -> None:
    """Column F black divider cell."""
    ws[coord].fill = _FILL_SPACER


def _section_row(
    ws,
    row: int,
    label: str,
    *,
    g_text: str | None = None,
    g_url: str | None = None,
    l_text: str | None = None,
) -> None:
    """
    Near-white section divider row (rows 4, 7, 18).
    B holds the label; C–E get the same fill; F is the black spacer.
    Optionally writes a hyperlink to G and a text value to L.
    """
    for col in ("B", "C", "D", "E"):
        c = ws[f"{col}{row}"]
        c.fill = _FILL_SECTION_BAR
        c.font = _fb(size=10, bold=True)
        c.border = _BORDER_T
        c.alignment = _AL if col == "B" else _AV
    ws[f"B{row}"].value = label
    _spacer(ws, f"F{row}")

    if g_text and g_url:
        g = ws[f"G{row}"]
        g.value = g_text
        g.hyperlink = g_url
        g.style = "Hyperlink"
        g.font = _fl()
        g.alignment = _AV

    if l_text is not None:
        l = ws[f"L{row}"]
        l.value = l_text
        l.font = _fb(size=11, bold=False)
        l.alignment = _AV


def _equity_row(
    ws,
    row: int,
    label: str,
    data_row: InstrumentResult | None,
    *,
    bottom_border: bool = False,
) -> None:
    """Write one equity data row (KOSPI / KOSDAQ)."""
    b_border = _BORDER_B if bottom_border else Border()
    e_border = _BORDER_B if bottom_border else Border()

    b = ws[f"B{row}"]
    b.value = label
    b.font = _fb(size=10, bold=False)
    b.alignment = _AL
    b.border = b_border

    if data_row is not None:
        ws[f"C{row}"].value = data_row.value
        ws[f"C{row}"].number_format = _FMT_INDEX
        ws[f"C{row}"].font = _fb(size=10, bold=False)
        ws[f"C{row}"].alignment = _AV

        ws[f"D{row}"].value = data_row.previous_value
        ws[f"D{row}"].number_format = _FMT_INDEX
        ws[f"D{row}"].font = _fb(size=10, bold=False)
        ws[f"D{row}"].alignment = _AV

        ws[f"E{row}"].value = f"=+(C{row}-D{row})/D{row}"
        ws[f"E{row}"].number_format = _FMT_PCT2
        ws[f"E{row}"].font = _fb(size=10, bold=False)
        ws[f"E{row}"].alignment = _AV
        ws[f"E{row}"].border = e_border

    _spacer(ws, f"F{row}")


def _rate_row(
    ws,
    row: int,
    label: str,
    data_row: InstrumentResult | None,
    *,
    yellow: bool = False,
    g_text: str | None = None,
    g_url: str | None = None,
    i_label: str | None = None,
    l_val=None,
    bottom_border: bool = False,
    value_size: int = 10,
) -> None:
    """
    Write one rate row (KTB, financial bond AAA, corporate, or US Treasury).

    yellow=True → FILL_BOND_LABEL on the B label cell (Korean bonds only).
    g_text/g_url → source hyperlink in G (first row of each source group only).
    i_label → duplicate label in I (Korean bonds only).
    l_val → update time in L: datetime.time for a clock time, str for '전날'.
    bottom_border → thin bottom border on B, C, D, E.
    """
    b = ws[f"B{row}"]
    b.value = label
    b.font = _fb(size=10, bold=False)
    b.alignment = _AL
    if yellow:
        b.fill = _FILL_BOND_LABEL
    if bottom_border:
        b.border = _BORDER_B

    if data_row is not None:
        c_border = _BORDER_B if bottom_border else Border()

        ws[f"C{row}"].value = data_row.value
        ws[f"C{row}"].number_format = _FMT_RATE
        ws[f"C{row}"].font = _fb(size=value_size, bold=False)
        ws[f"C{row}"].alignment = _AV
        ws[f"C{row}"].border = c_border

        ws[f"D{row}"].value = data_row.previous_value
        ws[f"D{row}"].number_format = _FMT_RATE
        ws[f"D{row}"].font = _fb(size=value_size, bold=False)
        ws[f"D{row}"].alignment = _AV
        ws[f"D{row}"].border = c_border

        ws[f"E{row}"].value = f"=+(C{row}-D{row})*10^4"
        ws[f"E{row}"].number_format = _FMT_BP
        ws[f"E{row}"].font = _fb(size=10, bold=False)
        ws[f"E{row}"].alignment = _AV
        ws[f"E{row}"].border = c_border

    _spacer(ws, f"F{row}")

    if g_text and g_url:
        g = ws[f"G{row}"]
        g.value = g_text
        g.hyperlink = g_url
        g.style = "Hyperlink"
        g.font = _fl()
        g.alignment = _AV

    if i_label is not None:
        i = ws[f"I{row}"]
        i.value = i_label
        i.font = _fb(size=10, bold=False)
        i.alignment = _AL

    if l_val is not None:
        l = ws[f"L{row}"]
        l.value = l_val
        if isinstance(l_val, dt_time):
            l.number_format = _FMT_TIME
        l.font = _fb(size=11, bold=True)
        l.alignment = _AR


def _fx_row(
    ws,
    row: int,
    label: str,
    data_row: InstrumentResult | None,
    *,
    bottom_border: bool = False,
) -> None:
    """Write one FX rate row (USD / JPY / CNH / EUR)."""
    b_border = _BORDER_B if bottom_border else Border()

    b = ws[f"B{row}"]
    b.value = label
    b.font = _fb(size=10, bold=False)
    b.alignment = _AL
    b.border = b_border

    if data_row is not None:
        c_border = _BORDER_B if bottom_border else Border()

        ws[f"C{row}"].value = data_row.value
        ws[f"C{row}"].number_format = _FMT_INDEX
        ws[f"C{row}"].font = _fb(size=10, bold=False)
        ws[f"C{row}"].alignment = _AV
        ws[f"C{row}"].border = c_border

        ws[f"D{row}"].value = data_row.previous_value
        ws[f"D{row}"].number_format = _FMT_INDEX
        ws[f"D{row}"].font = _fb(size=10, bold=False)
        ws[f"D{row}"].alignment = _AV
        ws[f"D{row}"].border = c_border

        ws[f"E{row}"].value = f"=+(C{row}-D{row})/D{row}"
        ws[f"E{row}"].number_format = _FMT_PCT2
        ws[f"E{row}"].font = _fb(size=10, bold=False)
        ws[f"E{row}"].alignment = _AV
        ws[f"E{row}"].border = c_border

    _spacer(ws, f"F{row}")


def _add_change_cf(ws) -> None:
    """
    Conditional formatting for the 변동% / bp change column (E):
    positive (>0) → red, negative (<0) → blue, matching the template dxf rules.
    """
    for cell_range in ("E5:E6", "E8:E17", "E19:E22"):
        ws.conditional_formatting.add(
            cell_range,
            CellIsRule(operator="greaterThan", formula=["0"], font=Font(color="FF0000")),
        )
        ws.conditional_formatting.add(
            cell_range,
            CellIsRule(operator="lessThan", formula=["0"], font=Font(color="0070C0")),
        )


def _write_main_sheet(
    wb: Workbook,
    rows: list[InstrumentResult],
) -> None:
    """
    Write the Newsrun_Market&Rates sheet, matched to the template in
    templates/Daily Newsrun Market  Rates Data_0601.xlsx.

    Layout (cols A-L, rows 2-22):
      A         narrow spacer
      B         instrument label (30.75)
      C         당일 / today value (8.875)
      D         전일 / previous value (8.875)
      E         변동% / change (7.875)
      F         black divider (2.625)
      G         source hyperlink (26.25)
      H         8.875
      I         note / duplicate label for Korean bond rows (8.75)
      L         update time (16:30 or '전날')

    Row map:
      2   date (MMDD)
      3   column headers: 당일 / 전일 / 변동%
      4   equity section header
      5   KOSPI
      6   KOSDAQ                        ← bottom border
      7   rates section header
      8   국고채 3년                      ← yellow, G8=금융투자협회, L=16:30
      9   국고채 5년                      ← yellow, L=16:30
      10  국고채 10년                     ← yellow, L=16:30
      11  금융채 AAA (무보증 1년)          ← yellow, G11=KOFIA, L=전날
      12  금융채 AAA (무보증 3년)          ← yellow, L=전날
      13  금융채 AAA (무보증 5년)          ← yellow, L=전날
      14  회사채 AA-(무보증3년)            ← yellow, L=16:30
      15  미국 국채 3년                   ← G15=FRED
      16  미국 국채 5년
      17  미국 국채 10년                  ← bottom border
      18  FX section header
      19  USD
      20  JPY
      21  CNH
      22  EUR                           ← bottom border
    """
    ws = wb.active
    ws.title = "Newsrun_Market&Rates"
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScaleNormal = 100
    ws.sheet_format.defaultRowHeight = 15
    ws.sheet_format.customHeight = True

    _set_main_columns(ws)

    for r in range(1, 23):
        ws.row_dimensions[r].height = 15

    rows_by_code = {row.item_code: row for row in rows}

    # ── Row 2: date ──────────────────────────────────────────────────────────
    if rows:
        ws["B2"].value = _date_to_mmdd(rows[0].report_date)
    ws["B2"].font = _fb(size=11, bold=True)
    ws["B2"].alignment = _AL

    # ── Row 3: column headers (당일 / 전일 / 변동%) ──────────────────────────
    for col in ("B", "C", "D", "E"):
        c = ws[f"{col}3"]
        c.fill = _FILL_COL_HDR
        c.font = _fw(size=10, bold=True)
        c.border = _BORDER_TB
        c.alignment = _AR if col != "B" else _AV
    ws["C3"].value = "당일"
    ws["D3"].value = "전일"
    ws["E3"].value = "변동%"

    # ── Row 4: equity section header ─────────────────────────────────────────
    _section_row(ws, 4, "국내증시 - 한국거래소",
                 g_text="한국거래소", g_url=KRX_URL)

    # ── Rows 5–6: KOSPI / KOSDAQ ─────────────────────────────────────────────
    _equity_row(ws, 5, "KOSPI",  rows_by_code.get("kospi"))
    _equity_row(ws, 6, "KOSDAQ", rows_by_code.get("kosdaq"), bottom_border=True)

    # ── Row 7: rates section header ──────────────────────────────────────────
    _section_row(ws, 7, "금리 - 금융투자협회",
                 g_text="금융투자협회 채권정보센터", g_url=KOFIA_URL,
                 l_text="업데이트 시간")

    # ── Rows 8–14: Korean bonds (yellow B-column) ─────────────────────────────
    _rate_row(ws, 8,  "국고채 3년",
              rows_by_code.get("ktb_3y"), yellow=True,
              g_text="금융투자협회", g_url=KOFIA_URL,
              i_label="국고채 3년", l_val=dt_time(16, 30), value_size=11)
    _rate_row(ws, 9,  "국고채 5년",
              rows_by_code.get("ktb_5y"), yellow=True,
              i_label="국고채 5년", l_val=dt_time(16, 30), value_size=11)
    _rate_row(ws, 10, "국고채 10년",
              rows_by_code.get("ktb_10y"), yellow=True,
              i_label="국고채 10년", l_val=dt_time(16, 30), value_size=11)
    _rate_row(ws, 11, "금융채 AAA (무보증 1년)",
              rows_by_code.get("financial_bond_aaa_1y"), yellow=True,
              g_text="KOFIA", g_url=KOFIA_URL,
              i_label="금융채 AAA (무보증 1년)", l_val="전날", value_size=11)
    _rate_row(ws, 12, "금융채 AAA (무보증 3년)",
              rows_by_code.get("financial_bond_aaa_3y"), yellow=True,
              i_label="금융채 AAA (무보증 3년)", l_val="전날", value_size=11)
    _rate_row(ws, 13, "금융채 AAA (무보증 5년)",
              rows_by_code.get("financial_bond_aaa_5y"), yellow=True,
              i_label="금융채 AAA (무보증 5년)", l_val="전날", value_size=11)
    _rate_row(ws, 14, "회사채 AA-(무보증3년)",
              rows_by_code.get("corporate_aa_minus_3y"), yellow=True,
              i_label="회사채 AA-(무보증3년)", l_val=dt_time(16, 30), value_size=11)

    # ── Rows 15–17: US Treasuries ────────────────────────────────────────────
    _rate_row(ws, 15, "미국 국채 3년",
              rows_by_code.get("us_treasury_3y"),
              g_text="FRED", g_url=FRED_URL)
    _rate_row(ws, 16, "미국 국채 5년",
              rows_by_code.get("us_treasury_5y"))
    _rate_row(ws, 17, "미국 국채 10년",
              rows_by_code.get("us_treasury_10y"),
              bottom_border=True)

    # ── Row 18: FX section header ────────────────────────────────────────────
    _section_row(ws, 18, "환율 - 서울외국환중개",
                 g_text="서울외국환중개", g_url=SMBS_URL)

    # ── Rows 19–22: FX rates ─────────────────────────────────────────────────
    _fx_row(ws, 19, "USD", rows_by_code.get("fx_usd"))
    _fx_row(ws, 20, "JPY", rows_by_code.get("fx_jpy"))
    _fx_row(ws, 21, "CNH", rows_by_code.get("fx_cnh"))
    _fx_row(ws, 22, "EUR", rows_by_code.get("fx_eur"), bottom_border=True)

    _add_change_cf(ws)


def _write_raw_data_sheet(
    wb: Workbook,
    rows: list[InstrumentResult],
) -> None:
    ws = wb.create_sheet(_safe_sheet_title("RawData"))

    records = [asdict(row) for row in rows]

    if not records:
        ws["A1"] = "No rows"
        return

    headers = list(records[0].keys())
    _write_header_row(ws, headers)

    for row_idx, record in enumerate(records, start=2):
        for col_idx, header in enumerate(headers, start=1):
            ws.cell(row=row_idx, column=col_idx, value=record.get(header))

    _autosize_columns(ws)


def _write_warnings_sheet(
    wb: Workbook,
    rows: list[InstrumentResult],
) -> None:
    ws = wb.create_sheet(_safe_sheet_title("Warnings"))

    headers = [
        "item_code",
        "display_name",
        "status",
        "warning_message",
        "source_name",
        "source_date",
        "retrieved_at_kst",
        "raw_snapshot_path",
    ]

    _write_header_row(ws, headers)

    warning_rows = [
        row for row in rows
        if row.status != "OK" or row.warning_message
    ]

    if not warning_rows:
        ws["A2"] = "No warnings"
    else:
        for row_idx, row in enumerate(warning_rows, start=2):
            ws.cell(row=row_idx, column=1, value=row.item_code)
            ws.cell(row=row_idx, column=2, value=row.display_name)
            ws.cell(row=row_idx, column=3, value=row.status)
            ws.cell(row=row_idx, column=4, value=row.warning_message)
            ws.cell(row=row_idx, column=5, value=row.source_name)
            ws.cell(row=row_idx, column=6, value=row.source_date)
            ws.cell(row=row_idx, column=7, value=row.retrieved_at_kst)
            ws.cell(row=row_idx, column=8, value=row.raw_snapshot_path)

    _autosize_columns(ws)


def _split_snapshot_paths(raw_snapshot_path: str | None) -> list[str]:
    if not raw_snapshot_path:
        return []

    return [
        part.strip()
        for part in raw_snapshot_path.split(";")
        if part.strip()
    ]


def _source_lag_days(row: InstrumentResult) -> int | None:
    try:
        report_date = date.fromisoformat(row.report_date)
        source_date = date.fromisoformat(row.source_date)
    except Exception:
        return None

    return (report_date - source_date).days


def _source_lag_note(row: InstrumentResult) -> str:
    lag_days = _source_lag_days(row)

    if lag_days is None:
        return ""

    if row.source_name == "FRED":
        return "Latest available FRED/H.15 observation; may lag Korean report date."

    if lag_days == 0:
        return "Source date matches report date."

    if lag_days > 0:
        return f"Source date lags report date by {lag_days} calendar day(s)."

    return f"Source date is {abs(lag_days)} calendar day(s) after report date; verify."


def _write_source_snapshots_sheet(
    wb: Workbook,
    rows: list[InstrumentResult],
) -> None:
    ws = wb.create_sheet(_safe_sheet_title("SourceSnapshots"))

    headers = [
        "item_code",
        "display_name",
        "source_name",
        "source_method",
        "source_date",
        "retrieved_at_kst",
        "raw_snapshot_path",
        "path_exists",
    ]

    _write_header_row(ws, headers)

    row_idx = 2

    for row in rows:
        snapshot_paths = _split_snapshot_paths(row.raw_snapshot_path)

        if not snapshot_paths:
            ws.cell(row=row_idx, column=1, value=row.item_code)
            ws.cell(row=row_idx, column=2, value=row.display_name)
            ws.cell(row=row_idx, column=3, value=row.source_name)
            ws.cell(row=row_idx, column=4, value=row.source_method)
            ws.cell(row=row_idx, column=5, value=row.source_date)
            ws.cell(row=row_idx, column=6, value=row.retrieved_at_kst)
            ws.cell(row=row_idx, column=7, value="")
            ws.cell(row=row_idx, column=8, value=False)
            row_idx += 1
            continue

        for snapshot_path in snapshot_paths:
            ws.cell(row=row_idx, column=1, value=row.item_code)
            ws.cell(row=row_idx, column=2, value=row.display_name)
            ws.cell(row=row_idx, column=3, value=row.source_name)
            ws.cell(row=row_idx, column=4, value=row.source_method)
            ws.cell(row=row_idx, column=5, value=row.source_date)
            ws.cell(row=row_idx, column=6, value=row.retrieved_at_kst)
            ws.cell(row=row_idx, column=7, value=snapshot_path)
            ws.cell(row=row_idx, column=8, value=Path(snapshot_path).exists())
            row_idx += 1

    _autosize_columns(ws)


def _write_row_level_audit_log_sheet(
    wb: Workbook,
    rows: list[InstrumentResult],
) -> None:
    """
    Row-level audit log.

    This is the fallback audit path when the workbook receives only
    InstrumentResult rows and no request-level AuditEntry objects.
    """
    ws = wb.create_sheet(_safe_sheet_title("AuditLog"))

    headers = [
        "audit_level",
        "report_date",
        "source_date",
        "source_lag_days",
        "source_lag_note",
        "item_code",
        "display_name",
        "section",
        "source_name",
        "source_method",
        "source_url",
        "retrieved_at_kst",
        "status",
        "warning_message",
        "raw_snapshot_count",
        "raw_snapshot_path",
        "validation_passed",
    ]

    _write_header_row(ws, headers)

    for row_idx, row in enumerate(rows, start=2):
        snapshot_paths = _split_snapshot_paths(row.raw_snapshot_path)
        validation_passed = row.status == "OK" and not row.warning_message

        values = [
            "row",
            row.report_date,
            row.source_date,
            _source_lag_days(row),
            _source_lag_note(row),
            row.item_code,
            row.display_name,
            row.section,
            row.source_name,
            row.source_method,
            row.source_url,
            row.retrieved_at_kst,
            row.status,
            row.warning_message,
            len(snapshot_paths),
            row.raw_snapshot_path,
            validation_passed,
        ]

        for col_idx, value in enumerate(values, start=1):
            ws.cell(row=row_idx, column=col_idx, value=value)

    _autosize_columns(ws)


def _write_request_level_audit_log_sheet(
    wb: Workbook,
    audit_entries: list[AuditEntry],
) -> None:
    """
    True request-level audit log.

    This is used when the workbook receives PipelineRunResult with
    AuditEntry objects produced by audited clients.

    Current coverage:
    - FRED request-level audit entries
    - Other sources will appear here after their clients are migrated
    """
    ws = wb.create_sheet(_safe_sheet_title("AuditLog"))

    headers = [
        "audit_level",
        "run_id",
        "report_date",
        "source_name",
        "source_method",
        "request_name",
        "request_method",
        "request_url",
        "request_params",
        "request_body_hash",
        "http_status",
        "response_bytes",
        "retrieved_at_kst",
        "elapsed_ms",
        "raw_snapshot_path",
        "parser_name",
        "records_found",
        "status",
        "message",
    ]

    _write_header_row(ws, headers)

    for row_idx, entry in enumerate(audit_entries, start=2):
        values = [
            "request",
            entry.run_id,
            entry.report_date,
            entry.source_name,
            entry.source_method,
            entry.request_name,
            entry.request_method,
            entry.request_url,
            entry.request_params,
            entry.request_body_hash,
            entry.http_status,
            entry.response_bytes,
            entry.retrieved_at_kst,
            entry.elapsed_ms,
            entry.raw_snapshot_path,
            entry.parser_name,
            entry.records_found,
            entry.status,
            entry.message,
        ]

        for col_idx, value in enumerate(values, start=1):
            ws.cell(row=row_idx, column=col_idx, value=value)

    _autosize_columns(ws)


def _write_audit_log_sheet(
    wb: Workbook,
    rows: list[InstrumentResult],
    audit_entries: list[AuditEntry],
) -> None:
    """
    Write AuditLog sheet.

    If request-level audit entries exist, write true request-level audit.
    Otherwise, fall back to row-level audit reconstructed from InstrumentResult.
    """
    if audit_entries:
        _write_request_level_audit_log_sheet(
            wb=wb,
            audit_entries=audit_entries,
        )
        return

    _write_row_level_audit_log_sheet(
        wb=wb,
        rows=rows,
    )

def _classify_row(row: InstrumentResult) -> str:
    if row.item_code in {"kospi", "kosdaq"}:
        return "equity"

    if row.item_code in {"fx_usd", "fx_jpy", "fx_cnh", "fx_eur"}:
        return "fx"

    if row.unit == "percent":
        return "rate"

    return "other"


def _format_percent_display(value: float | None) -> str | None:
    if value is None:
        return None

    return f"{value * 100:+.2f}%"


def _write_analytics_sheet(
    wb: Workbook,
    rows: list[InstrumentResult],
) -> None:
    ws = wb.create_sheet(_safe_sheet_title("Analytics"))

    headers = [
        "item_code",
        "display_name",
        "category",
        "report_date",
        "source_date",
        "source_lag_days",
        "source_lag_note",
        "source_name",
        "value",
        "previous_value",
        "raw_change",
        "relative_percent_change_decimal",
        "relative_percent_change_display",
        "bp_change",
        "bp_change_display",
        "status",
        "warning_message",
    ]

    _write_header_row(ws, headers)

    for row_idx, row in enumerate(rows, start=2):
        category = _classify_row(row)

        raw_change = None
        relative_percent_change_decimal = None
        relative_percent_change_display = None
        bp_change = None
        bp_change_display = None

        if row.value is not None and row.previous_value is not None:
            raw_change = row.value - row.previous_value

            if row.previous_value != 0:
                relative_percent_change_decimal = (row.value / row.previous_value) - 1
                relative_percent_change_display = _format_percent_display(
                    relative_percent_change_decimal
                )

        if category == "rate":
            bp_change = row.change_value
            bp_change_display = row.change_display

        values = [
            row.item_code,
            row.display_name,
            category,
            row.report_date,
            row.source_date,
            _source_lag_days(row),
            _source_lag_note(row),
            row.source_name,
            row.value,
            row.previous_value,
            raw_change,
            relative_percent_change_decimal,
            relative_percent_change_display,
            bp_change,
            bp_change_display,
            row.status,
            row.warning_message,
        ]

        for col_idx, value in enumerate(values, start=1):
            ws.cell(row=row_idx, column=col_idx, value=value)

        if category == "rate":
            ws.cell(row=row_idx, column=9).number_format = "0.000%"
            ws.cell(row=row_idx, column=10).number_format = "0.000%"
            ws.cell(row=row_idx, column=11).number_format = "0.000%"
            ws.cell(row=row_idx, column=12).number_format = "0.00%"
            ws.cell(row=row_idx, column=14).number_format = "0.0"
        elif category == "equity":
            ws.cell(row=row_idx, column=9).number_format = "#,##0.00"
            ws.cell(row=row_idx, column=10).number_format = "#,##0.00"
            ws.cell(row=row_idx, column=11).number_format = "#,##0.00"
            ws.cell(row=row_idx, column=12).number_format = "0.00%"
        elif category == "fx":
            ws.cell(row=row_idx, column=9).number_format = "#,##0.00"
            ws.cell(row=row_idx, column=10).number_format = "#,##0.00"
            ws.cell(row=row_idx, column=11).number_format = "#,##0.00"
            ws.cell(row=row_idx, column=12).number_format = "0.00%"

    _autosize_columns(ws)


def _write_run_summary_sheet(
    wb: Workbook,
    rows: list[InstrumentResult],
    audit_entries: list[AuditEntry],
    run_id: str | None,
) -> None:
    ws = wb.create_sheet(_safe_sheet_title("RunSummary"))

    created_at_kst = normalize_to_kst().isoformat(timespec="seconds")
    report_date = rows[0].report_date if rows else ""

    status_counts = Counter(row.status for row in rows)
    source_counts = Counter(row.source_name for row in rows)
    audit_source_counts = Counter(entry.source_name for entry in audit_entries)

    review_rows = [
        row for row in rows
        if row.status != "OK" or row.warning_message
    ]

    summary_rows = [
        ("created_at_kst", created_at_kst),
        ("run_id", run_id or ""),
        ("report_date", report_date),
        ("total_rows", len(rows)),
        ("review_rows", len(review_rows)),
        ("request_level_audit_entries", len(audit_entries)),
        (
            "audit_mode",
            "request_level" if audit_entries else "row_level_fallback",
        ),
    ]

    row_idx = 1
    ws.cell(row=row_idx, column=1, value="metric").font = Font(bold=True)
    ws.cell(row=row_idx, column=2, value="value").font = Font(bold=True)
    row_idx += 1

    for key, value in summary_rows:
        ws.cell(row=row_idx, column=1, value=key)
        ws.cell(row=row_idx, column=2, value=value)
        row_idx += 1

    row_idx += 1
    ws.cell(row=row_idx, column=1, value="status").font = Font(bold=True)
    ws.cell(row=row_idx, column=2, value="count").font = Font(bold=True)
    row_idx += 1

    for status, count in sorted(status_counts.items()):
        ws.cell(row=row_idx, column=1, value=status)
        ws.cell(row=row_idx, column=2, value=count)
        row_idx += 1

    row_idx += 1
    ws.cell(row=row_idx, column=1, value="source_name").font = Font(bold=True)
    ws.cell(row=row_idx, column=2, value="row_count").font = Font(bold=True)
    row_idx += 1

    for source_name, count in sorted(source_counts.items()):
        ws.cell(row=row_idx, column=1, value=source_name)
        ws.cell(row=row_idx, column=2, value=count)
        row_idx += 1

    if audit_entries:
        row_idx += 1
        ws.cell(row=row_idx, column=1, value="audit_source_name").font = Font(bold=True)
        ws.cell(row=row_idx, column=2, value="audit_entry_count").font = Font(bold=True)
        row_idx += 1

        for source_name, count in sorted(audit_source_counts.items()):
            ws.cell(row=row_idx, column=1, value=source_name)
            ws.cell(row=row_idx, column=2, value=count)
            row_idx += 1

    _autosize_columns(ws)

def write_market_rates_workbook(
    rows: Iterable[InstrumentResult] | PipelineRunResult,
    output_path: str | Path,
) -> str:
    workbook_rows, audit_entries, run_id = _coerce_workbook_input(rows)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()

    _write_main_sheet(wb, workbook_rows)
    _write_raw_data_sheet(wb, workbook_rows)
    _write_warnings_sheet(wb, workbook_rows)
    _write_source_snapshots_sheet(wb, workbook_rows)
    _write_audit_log_sheet(
        wb=wb,
        rows=workbook_rows,
        audit_entries=audit_entries,
    )
    _write_analytics_sheet(wb, workbook_rows)
    _write_run_summary_sheet(
        wb=wb,
        rows=workbook_rows,
        audit_entries=audit_entries,
        run_id=run_id,
    )

    wb.save(output_path)

    return str(output_path)