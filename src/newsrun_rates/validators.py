from __future__ import annotations

from newsrun_rates.calendar_utils import parse_iso_date, resolve_source_date_by_rule
from newsrun_rates.models import InstrumentResult


VALID_STATUSES = {
    "OK",
    "WARNING",
    "STALE",
    "MISSING",
    "SOURCE_ERROR",
    "FALLBACK_USED",
    "MANUAL_CHECK",
}


EQUITY_ITEM_CODES = {
    "kospi",
    "kosdaq",
}


BP_RATE_ITEM_CODES = {
    "ktb_3y",
    "ktb_5y",
    "ktb_10y",
    "financial_bond_aaa_1y",
    "financial_bond_aaa_3y",
    "financial_bond_aaa_5y",
    "corporate_aa_minus_3y",
    "us_treasury_3y",
    "us_treasury_5y",
    "us_treasury_10y",
}


FX_ITEM_CODES = {
    "fx_usd",
    "fx_jpy",
    "fx_cnh",
    "fx_eur",
}


def append_warning(row: InstrumentResult, message: str, status: str = "WARNING") -> None:
    """
    Append warning text to a row and update status if appropriate.
    """
    if row.warning_message:
        row.warning_message = f"{row.warning_message}; {message}"
    else:
        row.warning_message = message

    if row.status == "OK":
        row.status = status


def validate_required_fields(row: InstrumentResult) -> None:
    """
    Validate generic fields required for every normalized row.
    """
    required_text_fields = {
        "report_date": row.report_date,
        "item_code": row.item_code,
        "display_name": row.display_name,
        "section": row.section,
        "source_name": row.source_name,
        "source_date": row.source_date,
        "retrieved_at_kst": row.retrieved_at_kst,
        "unit": row.unit,
    }

    missing = [name for name, value in required_text_fields.items() if not value]

    if missing:
        append_warning(
            row,
            f"Missing required fields: {', '.join(missing)}",
            status="MISSING",
        )

    if row.status not in VALID_STATUSES:
        append_warning(
            row,
            f"Unsupported status: {row.status}",
            status="MANUAL_CHECK",
        )


def validate_numeric_values(row: InstrumentResult) -> None:
    """
    Validate basic numeric fields.

    Applies to all current Market & Rates rows:
    - equities
    - rates
    - FX
    """
    if row.value is None:
        append_warning(row, "Missing current value.", status="MISSING")
    elif row.value <= 0:
        append_warning(row, "Current value is non-positive.", status="MANUAL_CHECK")

    if row.previous_value is None:
        append_warning(row, "Missing previous value.", status="MISSING")
    elif row.previous_value <= 0:
        append_warning(row, "Previous value is non-positive.", status="MANUAL_CHECK")


def validate_source_date(
    row: InstrumentResult,
    date_rule: str,
    now=None,
) -> None:
    """
    Validate row.source_date against expected source date from date_rule.

    For latest-available sources like FRED, resolve_source_date_by_rule(...)
    returns None. In that case, the client is responsible for selecting the
    latest and previous non-missing observations, and this validator skips
    strict date matching.
    """
    expected_date = resolve_source_date_by_rule(date_rule, now)

    if expected_date is None:
        return

    actual_date = parse_iso_date(row.source_date)

    if actual_date != expected_date:
        append_warning(
            row,
            (
                f"Source date {actual_date.isoformat()} does not match "
                f"expected date {expected_date.isoformat()}."
            ),
            status="STALE",
        )


def validate_equity_movement(row: InstrumentResult) -> None:
    """
    Warn if KOSPI/KOSDAQ percent movement is unusually large.

    Assumes percent changes are stored as decimal returns.
    Example:
        0.0123 = +1.23%
    """
    if row.change_value is None:
        append_warning(row, "Missing change value.", status="MISSING")
        return

    if abs(row.change_value) > 0.05:
        append_warning(
            row,
            "Equity index movement exceeds 5% threshold.",
            status="MANUAL_CHECK",
        )


def validate_bp_movement(
    row: InstrumentResult,
    threshold_bp: float = 30.0,
) -> None:
    """
    Warn if a rate movement is unusually large in bp terms.

    For rate rows, change_value should be stored in basis points.
    Example:
        +1.4bp -> change_value = 1.4
        -0.9bp -> change_value = -0.9
    """
    if row.change_value is None:
        append_warning(row, "Missing bp change value.", status="MISSING")
        return

    if abs(row.change_value) > threshold_bp:
        append_warning(
            row,
            f"Rate movement exceeds {threshold_bp:g}bp threshold.",
            status="MANUAL_CHECK",
        )


def validate_fx_movement(
    row: InstrumentResult,
    threshold_pct_decimal: float = 0.03,
) -> None:
    """
    Warn if FX movement is unusually large.

    For FX rows, change_value should be decimal return.
    Example:
        0.0012 = +0.12%
        -0.0025 = -0.25%
    """
    if row.change_value is None:
        append_warning(row, "Missing FX change value.", status="MISSING")
        return

    if abs(row.change_value) > threshold_pct_decimal:
        append_warning(
            row,
            f"FX movement exceeds {threshold_pct_decimal:.0%} threshold.",
            status="MANUAL_CHECK",
        )


def validate_instrument_row(
    row: InstrumentResult,
    date_rule: str,
    now=None,
) -> InstrumentResult:
    """
    Validate one normalized row.

    Current source-specific checks:
    - KOSPI/KOSDAQ: equity percent-move threshold
    - rate rows: bp-move threshold
    - SMBS FX: percent-move threshold
    """
    validate_required_fields(row)
    validate_numeric_values(row)
    validate_source_date(row, date_rule=date_rule, now=now)

    if row.item_code in EQUITY_ITEM_CODES:
        validate_equity_movement(row)

    if row.item_code in BP_RATE_ITEM_CODES:
        validate_bp_movement(row)

    if row.item_code in FX_ITEM_CODES:
        validate_fx_movement(row)

    return row