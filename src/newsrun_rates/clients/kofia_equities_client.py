from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from time import perf_counter
from typing import Any

import requests

from newsrun_rates.audit import make_run_id
from newsrun_rates.calendar_utils import (
    normalize_to_kst,
    resolve_kofia_freesis_equities_source_date,
)
from newsrun_rates.models import AuditEntry, ClientRunResult, InstrumentResult
from newsrun_rates.parsers.kofia_equities_parser import parse_freesis_market_panel


class KofiaFreeSisClient:
    def __init__(
        self,
        url: str = "https://www.kofia.or.kr/index/freesis.do",
        timeout: int = 15,
        raw_dir: str = "raw",
    ):
        self.url = url
        self.timeout = timeout
        self.raw_dir = Path(raw_dir)

    def _build_headers(self) -> dict[str, str]:
        return {
            "User-Agent": "newsrun-market-rates/0.1 internal-monitoring",
        }

    def fetch_with_audit(
        self,
        report_date: date,
        source_date: date,
        run_id: str,
    ) -> tuple[str, AuditEntry]:
        """
        Audited FreeSIS fetch.

        Produces one request-level audit entry for the public market panel page.
        """
        started = perf_counter()
        retrieved_at = normalize_to_kst()
        retrieved_at_kst = retrieved_at.isoformat(timespec="seconds")

        response = requests.get(
            self.url,
            headers=self._build_headers(),
            timeout=self.timeout,
        )

        elapsed_ms = (perf_counter() - started) * 1000
        response_bytes = len(response.content) if response.content is not None else None
        http_status = response.status_code

        response.raise_for_status()

        audit_entry = AuditEntry(
            run_id=run_id,
            report_date=report_date.isoformat(),
            source_name="KOFIA FreeSIS",
            source_method="public_market_panel_parser",
            request_name=f"kofia_freesis_equities_{source_date.strftime('%Y%m%d')}",
            request_method="GET",
            request_url=self.url,
            request_params=None,
            request_body_hash=None,
            http_status=http_status,
            response_bytes=response_bytes,
            retrieved_at_kst=retrieved_at_kst,
            elapsed_ms=elapsed_ms,
            raw_snapshot_path=None,
            parser_name="parse_freesis_market_panel",
            records_found=None,
            status="OK",
            message=None,
        )

        return response.text, audit_entry

    def save_raw_snapshot(
        self,
        raw: str,
        report_date_yyyymmdd: str,
        source_date_yyyymmdd: str,
    ) -> str:
        """
        Save raw KOFIA FreeSIS market panel response.

        Directory uses report date.
        Filename uses source date, because before 15:30 KST the expected source
        date may be the previous Korea business day.
        """
        target_dir = self.raw_dir / report_date_yyyymmdd
        target_dir.mkdir(parents=True, exist_ok=True)

        path = target_dir / f"kofia_freesis_equities_{source_date_yyyymmdd}.js"
        path.write_text(raw, encoding="utf-8")

        return str(path)

    def validate_items(self, items: dict[str, Any]) -> None:
        """
        Light source/parser sanity checks.

        This is not the full pipeline validation layer. validators.py still
        handles status assignment such as STALE, MISSING, or MANUAL_CHECK.
        """
        for key in ["kospi", "kosdaq"]:
            if key not in items:
                raise ValueError(f"Missing required index: {key}")

            row = items[key]

            if row["current"] <= 0:
                raise ValueError(f"{key} current value invalid: {row['current']}")

            if row["previous"] <= 0:
                raise ValueError(f"{key} previous value invalid: {row['previous']}")

            # Practical hard guardrail only.
            # Normal >5% warning should happen later in validators.py.
            if abs(row["pct_change"]) > Decimal("10"):
                raise ValueError(
                    f"{key} move over 10%; manually verify: {row['pct_change']}%"
                )

    def _build_result_dict(
        self,
        parsed: dict[str, Any],
        retrieved_at,
        expected_source_date: date,
        raw_snapshot_path: str,
    ) -> dict[str, Any]:
        warnings: list[str] = []

        if expected_source_date != retrieved_at.date():
            warnings.append(
                "Using previous Korea business day based on KOFIA FreeSIS date rule."
            )

        return {
            "source_name": "KOFIA FreeSIS",
            "source_method": "public_market_panel_parser",
            "source_url": self.url,
            "retrieved_at_kst": retrieved_at.isoformat(timespec="seconds"),
            "report_date": retrieved_at.strftime("%Y%m%d"),
            "source_date": expected_source_date.isoformat(),
            "raw_snapshot_path": raw_snapshot_path,
            "items": parsed,
            "warnings": warnings,
        }

    def get_equity_indices_with_audit(
        self,
        report_date: date,
        now=None,
        run_id: str | None = None,
    ) -> tuple[dict[str, Any], AuditEntry]:
        """
        Audited dictionary output.

        Returns:
            result dict, request-level AuditEntry
        """
        retrieved_at = normalize_to_kst(now)
        report_date_yyyymmdd = report_date.strftime("%Y%m%d")

        expected_source_date = resolve_kofia_freesis_equities_source_date(retrieved_at)
        source_date_yyyymmdd = expected_source_date.strftime("%Y%m%d")
        run_id = run_id or make_run_id()

        raw, audit_entry = self.fetch_with_audit(
            report_date=report_date,
            source_date=expected_source_date,
            run_id=run_id,
        )

        raw_snapshot_path = self.save_raw_snapshot(
            raw=raw,
            report_date_yyyymmdd=report_date_yyyymmdd,
            source_date_yyyymmdd=source_date_yyyymmdd,
        )

        parsed = parse_freesis_market_panel(raw)
        self.validate_items(parsed)

        audit_entry.raw_snapshot_path = raw_snapshot_path
        audit_entry.records_found = len(parsed)

        result = self._build_result_dict(
            parsed=parsed,
            retrieved_at=retrieved_at,
            expected_source_date=expected_source_date,
            raw_snapshot_path=raw_snapshot_path,
        )

        return result, audit_entry

    def _result_dict_to_rows(
        self,
        result: dict[str, Any],
        report_date_iso: str,
    ) -> list[InstrumentResult]:
        warning_message = "; ".join(result["warnings"]) if result["warnings"] else None

        rows: list[InstrumentResult] = []

        instrument_meta = {
            "kospi": {
                "display_name": "KOSPI",
                "section": "국내증시 - 한국거래소",
            },
            "kosdaq": {
                "display_name": "KOSDAQ",
                "section": "국내증시 - 한국거래소",
            },
        }

        for item_code, meta in instrument_meta.items():
            item = result["items"].get(item_code)

            if item is None:
                rows.append(
                    InstrumentResult(
                        report_date=report_date_iso,
                        item_code=item_code,
                        display_name=meta["display_name"],
                        section=meta["section"],
                        source_name=result["source_name"],
                        source_method=result["source_method"],
                        source_url=result["source_url"],
                        source_date=result["source_date"],
                        retrieved_at_kst=result["retrieved_at_kst"],
                        value=None,
                        previous_value=None,
                        change_value=None,
                        change_display=None,
                        unit="index",
                        status="MISSING",
                        warning_message=f"Missing parsed row for {item_code}.",
                        raw_snapshot_path=result["raw_snapshot_path"],
                    )
                )
                continue

            # Parser pct_change is percent-unit.
            # Example:
            #   Decimal("1.08") means +1.08%.
            #
            # Normalized change_value is decimal return.
            # Example:
            #   +1.08% becomes 0.0108.
            change_value_decimal_return = item["pct_change"] / Decimal("100")

            rows.append(
                InstrumentResult(
                    report_date=report_date_iso,
                    item_code=item_code,
                    display_name=meta["display_name"],
                    section=meta["section"],
                    source_name=result["source_name"],
                    source_method=result["source_method"],
                    source_url=result["source_url"],
                    source_date=result["source_date"],
                    retrieved_at_kst=result["retrieved_at_kst"],
                    value=float(item["current"]),
                    previous_value=float(item["previous"]),
                    change_value=float(change_value_decimal_return),
                    change_display=fmt_pct(item["pct_change"]),
                    unit="index",
                    status="OK",
                    warning_message=warning_message,
                    raw_snapshot_path=result["raw_snapshot_path"],
                )
            )

        return rows

    def get_equity_index_run_result(
        self,
        report_date: date | None = None,
        now=None,
        run_id: str | None = None,
    ) -> ClientRunResult:
        """
        Audited normalized output for the Market & Rates pipeline.

        For historical dates (report_date < today), delegates to
        DataGoKrEquitiesClient which supports date-based backfill via
        the 금융위원회_지수시세정보 API on data.go.kr.

        For today's date, uses KOFIA FreeSIS live scrape as before.

        Returns:
            ClientRunResult(rows=[...], audit_entries=[...])
        """
        retrieved_at = normalize_to_kst(now)
        report_date_obj = report_date or retrieved_at.date()
        report_date_iso = report_date_obj.isoformat()
        run_id = run_id or make_run_id()

        if report_date is not None and report_date_obj < retrieved_at.date():
            from newsrun_rates.clients.data_go_kr_equities_client import DataGoKrEquitiesClient
            hist_client = DataGoKrEquitiesClient(raw_dir=str(self.raw_dir))
            return hist_client.get_equity_index_run_result(
                report_date=report_date_obj,
                now=now,
                run_id=run_id,
            )

        result, audit_entry = self.get_equity_indices_with_audit(
            report_date=report_date_obj,
            now=now,
            run_id=run_id,
        )

        rows = self._result_dict_to_rows(
            result=result,
            report_date_iso=report_date_iso,
        )

        return ClientRunResult(
            rows=rows,
            audit_entries=[audit_entry],
        )


def fmt_index(value: Decimal) -> str:
    return f"{value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,}"


def fmt_pct(value: Decimal) -> str:
    return f"{value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):+}%"


def to_newsrun_rows(result: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Old paste-ready row helper.

    Keep for now, but later this should move to formatter.py or excel_writer.py.
    """
    rows = []

    for key, label in [("kospi", "KOSPI"), ("kosdaq", "KOSDAQ")]:
        item = result["items"][key]

        rows.append({
            "section": "국내증시 - 한국거래소",
            "item": label,
            "current": fmt_index(item["current"]),
            "previous": fmt_index(item["previous"]),
            "change": fmt_pct(item["pct_change"]),
            "point_change": item["point_change"],
            "source": result["source_name"],
            "source_url": result["source_url"],
            "retrieved_at_kst": result["retrieved_at_kst"],
            "source_date": result["source_date"],
            "raw_snapshot_path": result["raw_snapshot_path"],
            "warnings": result["warnings"],
        })

    return rows


if __name__ == "__main__":
    client = KofiaFreeSisClient()
    result = client.get_equity_index_run_result()

    for row in result.rows:
        print(row)