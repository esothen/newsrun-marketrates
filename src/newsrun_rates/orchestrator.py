from __future__ import annotations

from datetime import date

from newsrun_rates.audit import make_run_id
from newsrun_rates.calendar_utils import normalize_to_kst
from newsrun_rates.clients.fred_client import FredClient
from newsrun_rates.clients.kofia_bond_quotes_client import KofiaFinalQuoteClient
from newsrun_rates.clients.kofia_equities_client import KofiaFreeSisClient
from newsrun_rates.clients.kofia_financial_bond_client import KofiaValuationClient
from newsrun_rates.clients.smbs_fx_client import SmbsClient
from newsrun_rates.models import (
    AuditEntry,
    ClientRunResult,
    PipelineRunResult,
)
from newsrun_rates.validators import validate_instrument_row


def _source_error_result(
    exc: Exception,
    source_name: str,
    report_date: date | None,
    now,
    run_id: str,
) -> ClientRunResult:
    """
    Build a ClientRunResult that records a source-level failure.

    Returns empty rows so the pipeline continues; the AuditEntry captures
    the exception so it appears in the AuditLog sheet.
    """
    retrieved_at = normalize_to_kst(now)
    report_date_obj = report_date or retrieved_at.date()

    audit = AuditEntry(
        run_id=run_id,
        report_date=report_date_obj.isoformat(),
        source_name=source_name,
        source_method="unknown",
        request_name=f"{source_name}_error_{report_date_obj.strftime('%Y%m%d')}",
        request_method="unknown",
        request_url="unknown",
        request_params=None,
        request_body_hash=None,
        http_status=None,
        response_bytes=None,
        retrieved_at_kst=retrieved_at.isoformat(timespec="seconds"),
        elapsed_ms=None,
        raw_snapshot_path=None,
        parser_name="N/A",
        records_found=0,
        status="SOURCE_ERROR",
        message=str(exc),
    )

    return ClientRunResult(rows=[], audit_entries=[audit])


def run_equities_pipeline_result(
    report_date: date | None = None,
    raw_dir: str = "raw",
    now=None,
    run_id: str | None = None,
) -> ClientRunResult:
    run_id = run_id or make_run_id()
    try:
        client = KofiaFreeSisClient(raw_dir=raw_dir)
        result = client.get_equity_index_run_result(
            report_date=report_date,
            now=now,
            run_id=run_id,
        )
        validated_rows = [
            validate_instrument_row(row, date_rule="today_after_1530_kst", now=now)
            for row in result.rows
        ]
        return ClientRunResult(rows=validated_rows, audit_entries=result.audit_entries)
    except Exception as exc:
        return _source_error_result(exc, "KOFIA FreeSIS", report_date, now, run_id)


def run_kofia_final_quote_pipeline_result(
    report_date: date | None = None,
    raw_dir: str = "raw",
    now=None,
    run_id: str | None = None,
) -> ClientRunResult:
    run_id = run_id or make_run_id()
    try:
        client = KofiaFinalQuoteClient(raw_dir=raw_dir)
        result = client.get_final_quote_run_result(
            report_date=report_date,
            now=now,
            run_id=run_id,
        )
        validated_rows = [
            validate_instrument_row(row, date_rule="today_after_1630_kst", now=now)
            for row in result.rows
        ]
        return ClientRunResult(rows=validated_rows, audit_entries=result.audit_entries)
    except Exception as exc:
        return _source_error_result(exc, "KOFIA Final Quote", report_date, now, run_id)


def run_kofia_valuation_pipeline_result(
    report_date: date | None = None,
    raw_dir: str = "raw",
    now=None,
    run_id: str | None = None,
) -> ClientRunResult:
    run_id = run_id or make_run_id()
    try:
        client = KofiaValuationClient(raw_dir=raw_dir)
        result = client.get_valuation_run_result(
            report_date=report_date,
            now=now,
            run_id=run_id,
        )
        validated_rows = [
            validate_instrument_row(row, date_rule="previous_business_day_if_before_1800_kst", now=now)
            for row in result.rows
        ]
        return ClientRunResult(rows=validated_rows, audit_entries=result.audit_entries)
    except Exception as exc:
        return _source_error_result(exc, "KOFIA Valuation", report_date, now, run_id)


def run_fred_treasury_pipeline_result(
    report_date: date | None = None,
    raw_dir: str = "raw",
    now=None,
    run_id: str | None = None,
) -> ClientRunResult:
    run_id = run_id or make_run_id()
    try:
        client = FredClient(raw_dir=raw_dir)
        result = client.get_treasury_run_result(
            report_date=report_date,
            now=now,
            run_id=run_id,
        )
        validated_rows = [
            validate_instrument_row(row, date_rule="latest_available_us_business_day", now=now)
            for row in result.rows
        ]
        return ClientRunResult(rows=validated_rows, audit_entries=result.audit_entries)
    except Exception as exc:
        return _source_error_result(exc, "FRED", report_date, now, run_id)


def run_smbs_fx_pipeline_result(
    report_date: date | None = None,
    raw_dir: str = "raw",
    now=None,
    run_id: str | None = None,
) -> ClientRunResult:
    run_id = run_id or make_run_id()
    try:
        client = SmbsClient(raw_dir=raw_dir)
        result = client.get_fx_run_result(
            report_date=report_date,
            now=now,
            run_id=run_id,
        )
        validated_rows = [
            validate_instrument_row(row, date_rule="today_after_0900_kst", now=now)
            for row in result.rows
        ]
        return ClientRunResult(rows=validated_rows, audit_entries=result.audit_entries)
    except Exception as exc:
        return _source_error_result(exc, "SMBS", report_date, now, run_id)


def run_market_rates_pipeline_result(
    report_date: date | None = None,
    raw_dir: str = "raw",
    now=None,
    run_id: str | None = None,
) -> PipelineRunResult:
    """
    Audited full Market & Rates pipeline.

    Current request-level audit coverage:
    - KOFIA FreeSIS equities
    - KOFIA final quote
    - KOFIA valuation
    - FRED
    - SMBS
    """
    resolved_now = normalize_to_kst(now)
    report_date_obj = report_date or resolved_now.date()
    report_date_iso = report_date_obj.isoformat()
    run_id = run_id or make_run_id()

    rows: list[InstrumentResult] = []
    audit_entries: list[AuditEntry] = []

    equities_result = run_equities_pipeline_result(
        report_date=report_date_obj,
        raw_dir=raw_dir,
        now=now,
        run_id=run_id,
    )
    rows.extend(equities_result.rows)
    audit_entries.extend(equities_result.audit_entries)

    final_quote_result = run_kofia_final_quote_pipeline_result(
        report_date=report_date_obj,
        raw_dir=raw_dir,
        now=now,
        run_id=run_id,
    )
    rows.extend(final_quote_result.rows)
    audit_entries.extend(final_quote_result.audit_entries)

    valuation_result = run_kofia_valuation_pipeline_result(
        report_date=report_date_obj,
        raw_dir=raw_dir,
        now=now,
        run_id=run_id,
    )
    rows.extend(valuation_result.rows)
    audit_entries.extend(valuation_result.audit_entries)

    fred_result = run_fred_treasury_pipeline_result(
        report_date=report_date_obj,
        raw_dir=raw_dir,
        now=now,
        run_id=run_id,
    )
    rows.extend(fred_result.rows)
    audit_entries.extend(fred_result.audit_entries)

    smbs_result = run_smbs_fx_pipeline_result(
        report_date=report_date_obj,
        raw_dir=raw_dir,
        now=now,
        run_id=run_id,
    )
    rows.extend(smbs_result.rows)
    audit_entries.extend(smbs_result.audit_entries)

    return PipelineRunResult(
        run_id=run_id,
        report_date=report_date_iso,
        rows=rows,
        audit_entries=audit_entries,
    )