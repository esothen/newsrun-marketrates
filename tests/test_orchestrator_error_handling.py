from datetime import date, datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from newsrun_rates.orchestrator import (
    run_equities_pipeline_result,
    run_fred_treasury_pipeline_result,
    run_kofia_final_quote_pipeline_result,
    run_kofia_valuation_pipeline_result,
    run_smbs_fx_pipeline_result,
)


KST = ZoneInfo("Asia/Seoul")
NOW = datetime(2026, 6, 8, 10, 0, 0, tzinfo=KST)
REPORT_DATE = date(2026, 6, 5)
RUN_ID = "test-run-id"


def _assert_source_error(result, expected_source_name: str):
    assert result.rows == []
    assert len(result.audit_entries) == 1
    audit = result.audit_entries[0]
    assert audit.status == "SOURCE_ERROR"
    assert audit.source_name == expected_source_name
    assert audit.message is not None
    assert audit.run_id == RUN_ID


def test_equities_source_error_returns_empty_rows():
    with patch(
        "newsrun_rates.orchestrator.KofiaFreeSisClient.get_equity_index_run_result",
        side_effect=ConnectionError("timeout"),
    ):
        result = run_equities_pipeline_result(
            report_date=REPORT_DATE, now=NOW, run_id=RUN_ID
        )

    _assert_source_error(result, "KOFIA FreeSIS")
    assert "timeout" in result.audit_entries[0].message


def test_kofia_final_quote_source_error_returns_empty_rows():
    with patch(
        "newsrun_rates.orchestrator.KofiaFinalQuoteClient.get_final_quote_run_result",
        side_effect=RuntimeError("503 Service Unavailable"),
    ):
        result = run_kofia_final_quote_pipeline_result(
            report_date=REPORT_DATE, now=NOW, run_id=RUN_ID
        )

    _assert_source_error(result, "KOFIA Final Quote")


def test_kofia_valuation_source_error_returns_empty_rows():
    with patch(
        "newsrun_rates.orchestrator.KofiaValuationClient.get_valuation_run_result",
        side_effect=RuntimeError("parse error"),
    ):
        result = run_kofia_valuation_pipeline_result(
            report_date=REPORT_DATE, now=NOW, run_id=RUN_ID
        )

    _assert_source_error(result, "KOFIA Valuation")


def test_fred_source_error_returns_empty_rows():
    with patch(
        "newsrun_rates.orchestrator.FredClient.get_treasury_run_result",
        side_effect=ConnectionError("DNS failure"),
    ):
        result = run_fred_treasury_pipeline_result(
            report_date=REPORT_DATE, now=NOW, run_id=RUN_ID
        )

    _assert_source_error(result, "FRED")


def test_smbs_source_error_returns_empty_rows():
    with patch(
        "newsrun_rates.orchestrator.SmbsClient.get_fx_run_result",
        side_effect=ValueError("unexpected response format"),
    ):
        result = run_smbs_fx_pipeline_result(
            report_date=REPORT_DATE, now=NOW, run_id=RUN_ID
        )

    _assert_source_error(result, "SMBS")
