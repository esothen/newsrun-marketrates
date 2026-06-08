from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import json
import os
from pathlib import Path
from time import perf_counter
from typing import Any

import requests
from dotenv import load_dotenv

from newsrun_rates.audit import make_run_id, serialize_params
from newsrun_rates.calendar_utils import normalize_to_kst
from newsrun_rates.models import AuditEntry, ClientRunResult, InstrumentResult


FRED_OBSERVATIONS_URL = "https://api.stlouisfed.org/fred/series/observations"


FRED_TREASURY_SERIES = {
    "us_treasury_3y": {
        "series_id": "DGS3",
        "display_name": "미국 국채 3년",
    },
    "us_treasury_5y": {
        "series_id": "DGS5",
        "display_name": "미국 국채 5년",
    },
    "us_treasury_10y": {
        "series_id": "DGS10",
        "display_name": "미국 국채 10년",
    },
}


@dataclass(frozen=True)
class FredRateResult:
    series_id: str
    current_date: str
    current: Decimal
    previous_date: str
    previous: Decimal
    change_bp: Decimal
    raw_snapshot_path: str | None = None


def parse_fred_observations(payload: dict[str, Any]) -> tuple[str, Decimal, str, Decimal]:
    """
    Return latest and previous non-missing FRED observations.

    FRED missing values are represented as ".".

    Expected output:
        current_date, current_value, previous_date, previous_value

    Important:
        FRED Treasury values are percent-unit values.
        Example:
            "4.09" means 4.09%.
    """
    observations = payload.get("observations", [])

    valid: list[tuple[str, Decimal]] = []

    for obs in observations:
        obs_date = obs.get("date")
        raw_value = obs.get("value")

        if not obs_date or raw_value in (None, "", "."):
            continue

        valid.append((obs_date, Decimal(str(raw_value))))

    if len(valid) < 2:
        raise ValueError("Expected at least two non-missing FRED observations")

    valid.sort(key=lambda x: x[0], reverse=True)

    current_date, current = valid[0]
    previous_date, previous = valid[1]

    return current_date, current, previous_date, previous


class FredClient:
    def __init__(
        self,
        api_key: str | None = None,
        timeout: int = 20,
        raw_dir: str = "raw",
    ):
        load_dotenv()

        self.api_key = api_key or os.getenv("FRED_API_KEY")
        self.timeout = timeout
        self.raw_dir = Path(raw_dir)

        if not self.api_key:
            raise ValueError("FRED_API_KEY is required")

    def _build_params(
        self,
        series_id: str,
        limit: int = 20,
        observation_end: date | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "series_id": series_id,
            "api_key": self.api_key,
            "file_type": "json",
            "sort_order": "desc",
            "limit": limit,
        }
        if observation_end is not None:
            params["observation_end"] = observation_end.isoformat()
        return params

    def fetch_series_payload(
        self,
        series_id: str,
        limit: int = 20,
    ) -> dict[str, Any]:
        """
        Existing non-audited raw FRED fetch method.

        Kept for backward compatibility and simple direct usage.
        """
        response = requests.get(
            FRED_OBSERVATIONS_URL,
            params=self._build_params(series_id=series_id, limit=limit),
            timeout=self.timeout,
        )
        response.raise_for_status()

        return response.json()

    def fetch_series_payload_with_audit(
        self,
        series_id: str,
        report_date: date,
        run_id: str,
        limit: int = 20,
        observation_end: date | None = None,
    ) -> tuple[dict[str, Any], AuditEntry]:
        """
        Audited FRED fetch.

        Produces one AuditEntry per FRED series request.
        observation_end caps the series to observations on or before that date,
        used for historical runs so we don't pull future data.
        """
        params = self._build_params(series_id=series_id, limit=limit, observation_end=observation_end)

        started = perf_counter()
        retrieved_at = normalize_to_kst()
        retrieved_at_kst = retrieved_at.isoformat(timespec="seconds")

        response = requests.get(
            FRED_OBSERVATIONS_URL,
            params=params,
            timeout=self.timeout,
        )

        elapsed_ms = (perf_counter() - started) * 1000
        response_bytes = len(response.content) if response.content is not None else None
        http_status = response.status_code

        response.raise_for_status()

        payload = response.json()
        records_found = len(payload.get("observations", []))

        audit_entry = AuditEntry(
            run_id=run_id,
            report_date=report_date.isoformat(),
            source_name="FRED",
            source_method="api",
            request_name=f"fred_observations_{series_id}",
            request_method="GET",
            request_url=FRED_OBSERVATIONS_URL,
            request_params=serialize_params(params),
            request_body_hash=None,
            http_status=http_status,
            response_bytes=response_bytes,
            retrieved_at_kst=retrieved_at_kst,
            elapsed_ms=elapsed_ms,
            raw_snapshot_path=None,
            parser_name="parse_fred_observations",
            records_found=records_found,
            status="OK",
            message=None,
        )

        return payload, audit_entry

    def save_raw_snapshot(
        self,
        payload: dict[str, Any],
        report_date_yyyymmdd: str,
        series_id: str,
    ) -> str:
        """
        Save raw FRED JSON response for audit/debug.
        """
        target_dir = self.raw_dir / report_date_yyyymmdd
        target_dir.mkdir(parents=True, exist_ok=True)

        path = target_dir / f"fred_{series_id}_{report_date_yyyymmdd}.json"

        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        return str(path)

    def fetch_series(
        self,
        series_id: str,
        report_date: date | None = None,
        limit: int = 20,
    ) -> FredRateResult:
        """
        Existing-style fetch, parse, and snapshot one FRED series.

        Returns FredRateResult using FRED percent-unit values:
            current=Decimal("4.09") means 4.09%.
        """
        retrieved_at = normalize_to_kst()
        report_date_obj = report_date or retrieved_at.date()
        report_date_yyyymmdd = report_date_obj.strftime("%Y%m%d")

        payload = self.fetch_series_payload(
            series_id=series_id,
            limit=limit,
        )

        raw_snapshot_path = self.save_raw_snapshot(
            payload=payload,
            report_date_yyyymmdd=report_date_yyyymmdd,
            series_id=series_id,
        )

        current_date, current, previous_date, previous = parse_fred_observations(payload)

        change_bp = (current - previous) * Decimal("100")

        return FredRateResult(
            series_id=series_id,
            current_date=current_date,
            current=current,
            previous_date=previous_date,
            previous=previous,
            change_bp=change_bp,
            raw_snapshot_path=raw_snapshot_path,
        )

    def fetch_series_with_audit(
        self,
        series_id: str,
        report_date: date,
        run_id: str,
        limit: int = 20,
        observation_end: date | None = None,
    ) -> tuple[FredRateResult, AuditEntry]:
        """
        Audited fetch, parse, and snapshot one FRED series.

        Produces:
        - FredRateResult
        - request-level AuditEntry
        """
        report_date_yyyymmdd = report_date.strftime("%Y%m%d")

        payload, audit_entry = self.fetch_series_payload_with_audit(
            series_id=series_id,
            report_date=report_date,
            run_id=run_id,
            limit=limit,
            observation_end=observation_end,
        )

        raw_snapshot_path = self.save_raw_snapshot(
            payload=payload,
            report_date_yyyymmdd=report_date_yyyymmdd,
            series_id=series_id,
        )

        current_date, current, previous_date, previous = parse_fred_observations(payload)

        change_bp = (current - previous) * Decimal("100")

        result = FredRateResult(
            series_id=series_id,
            current_date=current_date,
            current=current,
            previous_date=previous_date,
            previous=previous,
            change_bp=change_bp,
            raw_snapshot_path=raw_snapshot_path,
        )

        audit_entry.raw_snapshot_path = raw_snapshot_path

        return result, audit_entry

    def fetch_treasuries(
        self,
        report_date: date | None = None,
    ) -> list[FredRateResult]:
        """
        Existing-style FRED results.

        Returns:
        - DGS3
        - DGS5
        - DGS10
        """
        return [
            self.fetch_series("DGS3", report_date=report_date),
            self.fetch_series("DGS5", report_date=report_date),
            self.fetch_series("DGS10", report_date=report_date),
        ]

    def _rate_result_to_instrument_result(
        self,
        result: FredRateResult,
        item_code: str,
        display_name: str,
        report_date_iso: str,
        retrieved_at_kst: str,
    ) -> InstrumentResult:
        """
        Convert FredRateResult into normalized InstrumentResult.
        """
        current_decimal_rate = result.current / Decimal("100")
        previous_decimal_rate = result.previous / Decimal("100")

        return InstrumentResult(
            report_date=report_date_iso,
            item_code=item_code,
            display_name=display_name,
            section="금리 - FRED",
            source_name="FRED",
            source_method="api",
            source_url=f"{FRED_OBSERVATIONS_URL}?series_id={result.series_id}",
            source_date=result.current_date,
            retrieved_at_kst=retrieved_at_kst,
            value=float(current_decimal_rate),
            previous_value=float(previous_decimal_rate),
            change_value=float(result.change_bp),
            change_display=fmt_bp(result.change_bp),
            unit="percent",
            status="OK",
            warning_message=None,
            raw_snapshot_path=result.raw_snapshot_path,
        )

    def get_treasury_run_result(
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

        # For historical runs, cap FRED observations at report_date so we don't
        # pull data published after that date (FRED's default is always latest).
        observation_end = report_date_obj if (report_date is not None and report_date_obj < today) else None

        rows: list[InstrumentResult] = []
        audit_entries: list[AuditEntry] = []

        for item_code, meta in FRED_TREASURY_SERIES.items():
            series_id = meta["series_id"]
            display_name = meta["display_name"]

            result, audit_entry = self.fetch_series_with_audit(
                series_id=series_id,
                report_date=report_date_obj,
                run_id=run_id,
                observation_end=observation_end,
            )

            rows.append(
                self._rate_result_to_instrument_result(
                    result=result,
                    item_code=item_code,
                    display_name=display_name,
                    report_date_iso=report_date_iso,
                    retrieved_at_kst=retrieved_at_kst,
                )
            )

            audit_entries.append(audit_entry)

        return ClientRunResult(
            rows=rows,
            audit_entries=audit_entries,
        )


def fmt_bp(value: Decimal) -> str:
    rounded = value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return f"{rounded:+}bp"


if __name__ == "__main__":
    client = FredClient()
    result = client.get_treasury_run_result()

    for row in result.rows:
        print(row)