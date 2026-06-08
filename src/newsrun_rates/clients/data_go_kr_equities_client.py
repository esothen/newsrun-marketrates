from __future__ import annotations

import json
import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from time import perf_counter
from urllib.parse import unquote

import requests
from dotenv import load_dotenv

from newsrun_rates.audit import make_run_id, serialize_params
from newsrun_rates.calendar_utils import normalize_to_kst
from newsrun_rates.models import AuditEntry, ClientRunResult, InstrumentResult
from newsrun_rates.parsers.data_go_kr_equities_parser import parse_data_go_kr_equities


DATA_GO_KR_INDEX_URL = (
    "https://apis.data.go.kr/1160100/service/GetMarketIndexInfoService/getStockMarketIndex"
)

SOURCE_NAME = "data.go.kr 금융위원회_지수시세정보"
SOURCE_METHOD = "getStockMarketIndex"


class DataGoKrEquitiesClient:
    """
    Client for 금융위원회_지수시세정보 on data.go.kr.

    Provides KOSPI and KOSDAQ closing prices for a specific historical date.
    Always called with an explicit report_date; no live/time-based source
    date resolution is needed because this client is used for backfill only.

    T+1 update timing: data.go.kr updates the previous business day's data
    after 13:00 KST on the next business day. The caller is responsible for
    ensuring report_date is a past date for which data is available.
    """

    def __init__(
        self,
        service_key: str | None = None,
        timeout: int = 20,
        raw_dir: str = "raw",
    ):
        load_dotenv()
        raw_key = service_key or os.getenv("DATA_GO_KR_SERVICE_KEY")

        if not raw_key:
            raise ValueError(
                "DATA_GO_KR_SERVICE_KEY is required. "
                "Register at https://www.data.go.kr and set the env var."
            )

        # data.go.kr issues keys that are already URL-encoded.
        # Decode so requests can re-encode correctly without double-encoding.
        self.service_key = unquote(raw_key)
        self.timeout = timeout
        self.raw_dir = Path(raw_dir)

    def _build_params(self, base_date: date) -> dict:
        return {
            "serviceKey": self.service_key,
            "resultType": "json",
            "basDt": base_date.strftime("%Y%m%d"),
            "numOfRows": "500",
            "pageNo": "1",
        }

    def fetch_with_audit(
        self,
        report_date: date,
        source_date: date,
        run_id: str,
    ) -> tuple[dict, AuditEntry]:
        params = self._build_params(source_date)

        started = perf_counter()
        retrieved_at = normalize_to_kst()
        retrieved_at_kst = retrieved_at.isoformat(timespec="seconds")

        response = requests.get(
            DATA_GO_KR_INDEX_URL,
            params=params,
            timeout=self.timeout,
        )

        elapsed_ms = (perf_counter() - started) * 1000
        response_bytes = len(response.content) if response.content else None
        http_status = response.status_code

        response.raise_for_status()
        data = response.json()

        loggable_params = {k: v for k, v in params.items() if k != "serviceKey"}

        audit_entry = AuditEntry(
            run_id=run_id,
            report_date=report_date.isoformat(),
            source_name=SOURCE_NAME,
            source_method=SOURCE_METHOD,
            request_name=f"data_go_kr_equities_{source_date.strftime('%Y%m%d')}",
            request_method="GET",
            request_url=DATA_GO_KR_INDEX_URL,
            request_params=serialize_params(loggable_params),
            request_body_hash=None,
            http_status=http_status,
            response_bytes=response_bytes,
            retrieved_at_kst=retrieved_at_kst,
            elapsed_ms=elapsed_ms,
            raw_snapshot_path=None,
            parser_name="parse_data_go_kr_equities",
            records_found=None,
            status="OK",
            message=None,
        )

        return data, audit_entry

    def save_raw_snapshot(
        self,
        data: dict,
        report_date_yyyymmdd: str,
        source_date_yyyymmdd: str,
    ) -> str:
        target_dir = self.raw_dir / report_date_yyyymmdd
        target_dir.mkdir(parents=True, exist_ok=True)

        path = target_dir / f"data_go_kr_equities_{source_date_yyyymmdd}.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

        return str(path)

    def _result_dict_to_rows(
        self,
        parsed: dict,
        report_date_iso: str,
        source_date: date,
        retrieved_at_kst: str,
        raw_snapshot_path: str,
    ) -> list[InstrumentResult]:
        instrument_meta = {
            "kospi": {"display_name": "KOSPI", "section": "국내증시 - 한국거래소"},
            "kosdaq": {"display_name": "KOSDAQ", "section": "국내증시 - 한국거래소"},
        }

        rows: list[InstrumentResult] = []

        for item_code, meta in instrument_meta.items():
            item = parsed.get(item_code)

            if item is None:
                rows.append(
                    InstrumentResult(
                        report_date=report_date_iso,
                        item_code=item_code,
                        display_name=meta["display_name"],
                        section=meta["section"],
                        source_name=SOURCE_NAME,
                        source_method=SOURCE_METHOD,
                        source_url=DATA_GO_KR_INDEX_URL,
                        source_date=source_date.isoformat(),
                        retrieved_at_kst=retrieved_at_kst,
                        value=None,
                        previous_value=None,
                        change_value=None,
                        change_display=None,
                        unit="index",
                        status="MISSING",
                        warning_message=f"Missing parsed row for {item_code} from data.go.kr.",
                        raw_snapshot_path=raw_snapshot_path,
                    )
                )
                continue

            change_value_decimal_return = float(item["pct_change"] / Decimal("100"))
            pct = item["pct_change"]
            sign = "+" if pct >= 0 else ""
            change_display = f"{sign}{pct}%"

            rows.append(
                InstrumentResult(
                    report_date=report_date_iso,
                    item_code=item_code,
                    display_name=meta["display_name"],
                    section=meta["section"],
                    source_name=SOURCE_NAME,
                    source_method=SOURCE_METHOD,
                    source_url=DATA_GO_KR_INDEX_URL,
                    source_date=source_date.isoformat(),
                    retrieved_at_kst=retrieved_at_kst,
                    value=float(item["current"]),
                    previous_value=float(item["previous"]),
                    change_value=change_value_decimal_return,
                    change_display=change_display,
                    unit="index",
                    status="OK",
                    warning_message=None,
                    raw_snapshot_path=raw_snapshot_path,
                )
            )

        return rows

    def get_equity_index_run_result(
        self,
        report_date: date,
        now=None,
        run_id: str | None = None,
    ) -> ClientRunResult:
        """
        Fetch KOSPI/KOSDAQ close for a specific historical date from data.go.kr.

        report_date must be explicitly provided; this client has no live/same-day mode.
        """
        retrieved_at = normalize_to_kst(now)
        run_id = run_id or make_run_id()
        report_date_iso = report_date.isoformat()
        report_date_yyyymmdd = report_date.strftime("%Y%m%d")

        # source_date == report_date for backfill: we request exactly that date.
        source_date = report_date

        data, audit_entry = self.fetch_with_audit(
            report_date=report_date,
            source_date=source_date,
            run_id=run_id,
        )

        raw_snapshot_path = self.save_raw_snapshot(
            data=data,
            report_date_yyyymmdd=report_date_yyyymmdd,
            source_date_yyyymmdd=report_date_yyyymmdd,
        )

        parsed = parse_data_go_kr_equities(data)
        audit_entry.raw_snapshot_path = raw_snapshot_path
        audit_entry.records_found = len(parsed)

        rows = self._result_dict_to_rows(
            parsed=parsed,
            report_date_iso=report_date_iso,
            source_date=source_date,
            retrieved_at_kst=retrieved_at.isoformat(timespec="seconds"),
            raw_snapshot_path=raw_snapshot_path,
        )

        return ClientRunResult(
            rows=rows,
            audit_entries=[audit_entry],
        )
