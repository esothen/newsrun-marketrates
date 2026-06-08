from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from time import perf_counter
from typing import Any, Dict

import requests

from newsrun_rates.audit import make_run_id, serialize_params
from newsrun_rates.calendar_utils import (
    normalize_to_kst,
    resolve_smbs_source_date,
)
from newsrun_rates.models import AuditEntry, ClientRunResult, InstrumentResult
from newsrun_rates.parsers.smbs_fx_parser import SmbsFxResult, parse_smbs_flash


SMBS_TODAY_PAGE_URL = "http://www.smbs.biz/ExRate/TodayExRate.jsp"
SMBS_FLASH_URL = "http://www.smbs.biz/Flash/TodayExRate_flash.jsp"


SMBS_FX_ITEMS = {
    "fx_usd": {
        "currency": "USD",
        "display_name": "USD",
    },
    "fx_jpy": {
        "currency": "JPY",
        "display_name": "JPY",
    },
    "fx_cnh": {
        "currency": "CNH",
        "display_name": "CNH",
    },
    "fx_eur": {
        "currency": "EUR",
        "display_name": "EUR",
    },
}


class SmbsClient:
    def __init__(self, raw_dir: str | Path = "raw", timeout: int = 20):
        self.raw_dir = Path(raw_dir)
        self.timeout = timeout
        self.session = requests.Session()

    def _build_params(self, source_date: date) -> dict[str, Any]:
        return {
            "tr_date": source_date.strftime("%Y-%m-%d"),
        }

    def _build_headers(self) -> dict[str, str]:
        return {
            "User-Agent": "Mozilla/5.0",
            "Referer": SMBS_TODAY_PAGE_URL,
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        }

    def fetch_flash(self, source_date: date) -> str:
        """
        Fetch SMBS flash exchange-rate data for source_date.

        Existing non-audited method, kept for backward compatibility.
        """
        response = self.session.get(
            SMBS_FLASH_URL,
            params=self._build_params(source_date),
            timeout=self.timeout,
            headers=self._build_headers(),
        )
        response.raise_for_status()

        response.encoding = response.apparent_encoding or response.encoding or "utf-8"

        return response.text

    def fetch_flash_with_audit(
        self,
        source_date: date,
        report_date: date,
        run_id: str,
    ) -> tuple[str, AuditEntry]:
        """
        Audited SMBS flash fetch.

        Produces one request-level AuditEntry for the SMBS flash request.
        """
        params = self._build_params(source_date)

        started = perf_counter()
        retrieved_at = normalize_to_kst()
        retrieved_at_kst = retrieved_at.isoformat(timespec="seconds")

        response = self.session.get(
            SMBS_FLASH_URL,
            params=params,
            timeout=self.timeout,
            headers=self._build_headers(),
        )

        elapsed_ms = (perf_counter() - started) * 1000
        response_bytes = len(response.content) if response.content is not None else None
        http_status = response.status_code

        response.raise_for_status()

        response.encoding = response.apparent_encoding or response.encoding or "utf-8"
        flash_text = response.text

        audit_entry = AuditEntry(
            run_id=run_id,
            report_date=report_date.isoformat(),
            source_name="SMBS",
            source_method="flash_parser",
            request_name=f"smbs_flash_{source_date.strftime('%Y%m%d')}",
            request_method="GET",
            request_url=SMBS_FLASH_URL,
            request_params=serialize_params(params),
            request_body_hash=None,
            http_status=http_status,
            response_bytes=response_bytes,
            retrieved_at_kst=retrieved_at_kst,
            elapsed_ms=elapsed_ms,
            raw_snapshot_path=None,
            parser_name="parse_smbs_flash",
            records_found=None,
            status="OK",
            message=None,
        )

        return flash_text, audit_entry

    def save_raw(
        self,
        report_date: date,
        source_date: date,
        flash_text: str,
    ) -> str:
        """
        Save raw SMBS flash response.

        Directory uses report date.
        Filename uses source date because before 09:00 KST the expected source
        date may be the previous Korea business day.
        """
        report_yyyymmdd = report_date.strftime("%Y%m%d")
        source_yyyymmdd = source_date.strftime("%Y%m%d")

        out_dir = self.raw_dir / report_yyyymmdd
        out_dir.mkdir(parents=True, exist_ok=True)

        path = out_dir / f"smbs_today_flash_{source_yyyymmdd}.txt"
        path.write_text(flash_text, encoding="utf-8")

        return str(path)

    def fetch_for_date(
        self,
        source_date: date,
        report_date: date | None = None,
    ) -> tuple[Dict[str, SmbsFxResult], str]:
        """
        Existing-style parser result plus raw snapshot path.

        Returns:
            parsed results by currency, raw_snapshot_path
        """
        report_date = report_date or source_date

        flash_text = self.fetch_flash(source_date)
        raw_snapshot_path = self.save_raw(
            report_date=report_date,
            source_date=source_date,
            flash_text=flash_text,
        )

        parsed = parse_smbs_flash(
            flash_text,
            source_date=source_date.strftime("%Y-%m-%d"),
        )

        return parsed, raw_snapshot_path

    def fetch_for_date_with_audit(
        self,
        source_date: date,
        report_date: date,
        run_id: str,
    ) -> tuple[Dict[str, SmbsFxResult], str, AuditEntry]:
        """
        Audited parser result plus raw snapshot path.

        Returns:
            parsed results by currency, raw_snapshot_path, audit_entry
        """
        flash_text, audit_entry = self.fetch_flash_with_audit(
            source_date=source_date,
            report_date=report_date,
            run_id=run_id,
        )

        raw_snapshot_path = self.save_raw(
            report_date=report_date,
            source_date=source_date,
            flash_text=flash_text,
        )

        parsed = parse_smbs_flash(
            flash_text,
            source_date=source_date.strftime("%Y-%m-%d"),
        )

        audit_entry.raw_snapshot_path = raw_snapshot_path
        audit_entry.records_found = len(parsed)

        return parsed, raw_snapshot_path, audit_entry

    def _parsed_results_to_rows(
        self,
        parsed: Dict[str, SmbsFxResult],
        raw_snapshot_path: str,
        report_date_iso: str,
        retrieved_at_kst: str,
        source_date: date,
    ) -> list[InstrumentResult]:
        rows: list[InstrumentResult] = []

        for item_code, meta in SMBS_FX_ITEMS.items():
            currency = meta["currency"]
            display_name = meta["display_name"]

            item = parsed.get(currency)

            if item is None:
                rows.append(
                    InstrumentResult(
                        report_date=report_date_iso,
                        item_code=item_code,
                        display_name=display_name,
                        section="환율 - 서울외국환중개",
                        source_name="SMBS",
                        source_method="flash_parser",
                        source_url=SMBS_FLASH_URL,
                        source_date=source_date.isoformat(),
                        retrieved_at_kst=retrieved_at_kst,
                        value=None,
                        previous_value=None,
                        change_value=None,
                        change_display=None,
                        unit="krw",
                        status="MISSING",
                        warning_message=f"Missing parsed FX row for {currency}.",
                        raw_snapshot_path=raw_snapshot_path,
                    )
                )
                continue

            rows.append(
                InstrumentResult(
                    report_date=report_date_iso,
                    item_code=item_code,
                    display_name=display_name,
                    section="환율 - 서울외국환중개",
                    source_name="SMBS",
                    source_method="flash_parser",
                    source_url=SMBS_FLASH_URL,
                    source_date=item.source_date,
                    retrieved_at_kst=retrieved_at_kst,
                    value=float(item.current),
                    previous_value=float(item.previous),
                    change_value=float(item.change_pct),
                    change_display=fmt_pct(item.change_pct),
                    unit="krw",
                    status="OK",
                    warning_message=None,
                    raw_snapshot_path=raw_snapshot_path,
                )
            )

        return rows

    def get_fx_run_result(
        self,
        report_date: date | None = None,
        now=None,
        run_id: str | None = None,
    ) -> ClientRunResult:
        """
        New audited normalized output for the Market & Rates pipeline.

        Returns:
            ClientRunResult(rows=[...], audit_entries=[...])
        """
        retrieved_at = normalize_to_kst(now)
        today = retrieved_at.date()
        report_date_obj = report_date or today
        report_date_iso = report_date_obj.isoformat()
        retrieved_at_kst = retrieved_at.isoformat(timespec="seconds")
        run_id = run_id or make_run_id()

        if report_date is not None and report_date_obj < today:
            source_date = report_date_obj
        else:
            source_date = resolve_smbs_source_date(now)

        parsed, raw_snapshot_path, audit_entry = self.fetch_for_date_with_audit(
            source_date=source_date,
            report_date=report_date_obj,
            run_id=run_id,
        )

        rows = self._parsed_results_to_rows(
            parsed=parsed,
            raw_snapshot_path=raw_snapshot_path,
            report_date_iso=report_date_iso,
            retrieved_at_kst=retrieved_at_kst,
            source_date=source_date,
        )

        return ClientRunResult(
            rows=rows,
            audit_entries=[audit_entry],
        )


def fmt_pct(value: Decimal) -> str:
    """
    Format decimal return as percent text.

    Example:
        Decimal("-0.001726") -> "-0.17%"
        Decimal("0.00231") -> "+0.23%"
    """
    pct_value = value * Decimal("100")
    rounded = pct_value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{rounded:+}%"


if __name__ == "__main__":
    client = SmbsClient()
    result = client.get_fx_run_result()

    for row in result.rows:
        print(row)