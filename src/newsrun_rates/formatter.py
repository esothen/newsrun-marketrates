from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from newsrun_rates.models import InstrumentResult


def format_number(value: float | None, digits: int = 2) -> str:
    if value is None:
        return ""

    quant = Decimal("1." + ("0" * digits))
    return f"{Decimal(str(value)).quantize(quant, rounding=ROUND_HALF_UP):,}"


def format_output_rows(rows: list[InstrumentResult]) -> list[dict]:
    """
    Convert normalized InstrumentResult rows into NewsRun-style output rows.

    This is display formatting only.
    Fetching, parsing, validation, and writing files should happen elsewhere.
    """
    output_rows: list[dict] = []

    for row in rows:
        output_rows.append(
            {
                "구분": row.section,
                "항목": row.display_name,
                "당일": format_number(row.value),
                "전일": format_number(row.previous_value),
                "전일대비": row.change_display or "",
                "출처": row.source_name,
                "기준일": row.source_date,
                "상태": row.status,
                "비고": row.warning_message or "",
            }
        )

    return output_rows