from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from time import perf_counter
from typing import Any

import requests

from newsrun_rates.audit import hash_text, make_run_id
from newsrun_rates.calendar_utils import (
    normalize_to_kst,
    resolve_kofia_final_quote_source_date,
)
from newsrun_rates.models import AuditEntry, ClientRunResult, InstrumentResult
from newsrun_rates.parsers.kofia_bond_parser import (
    KofiaFinalQuoteResult,
    parse_kofia_final_quote_list_day,
)


KOFIA_FINAL_QUOTE_PAGE_URL = (
    "https://kofiabond.or.kr/websquare/websquare.html"
    "?w2xPath=/xml/bondint/lastrop/BISLastAskPrcDay.xml"
    "&divisionId=MBIS01010000000"
    "&divisionNm=%25EC%25B5%259C%25EC%25A2%2585%25ED%2598%25B8%25EA%25B0%2580%25EC%2588%2598%25EC%259D%25B5%25EB%25A5%25A0"
    "&tabIdx=1"
    "&w2xHome=/xml/"
)

KOFIA_XMLSERVICES_URL = "https://kofiabond.or.kr/proframeWeb/XMLSERVICES/"


KOFIA_FINAL_QUOTE_ITEMS = {
    "ktb_3y": {
        "kofia_code": "3000",
        "display_name": "국고채 3년",
    },
    "ktb_5y": {
        "kofia_code": "3007",
        "display_name": "국고채 5년",
    },
    "ktb_10y": {
        "kofia_code": "3013",
        "display_name": "국고채 10년",
    },
    "corporate_aa_minus_3y": {
        "kofia_code": "3009",
        "display_name": "회사채 AA-(무보증3년)",
    },
}


class KofiaFinalQuoteClient:
    def __init__(self, raw_dir: str | Path = "raw", timeout: int = 20):
        self.raw_dir = Path(raw_dir)
        self.timeout = timeout
        self.session = requests.Session()

    def establish_session(self) -> None:
        """
        Existing non-audited session setup.
        """
        response = self.session.get(
            KOFIA_FINAL_QUOTE_PAGE_URL,
            timeout=self.timeout,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        response.raise_for_status()

    def establish_session_with_audit(
        self,
        report_date: date,
        run_id: str,
    ) -> AuditEntry:
        """
        Audited session setup.

        Produces one request-level AuditEntry for the initial page GET.
        """
        started = perf_counter()
        retrieved_at = normalize_to_kst()
        retrieved_at_kst = retrieved_at.isoformat(timespec="seconds")

        response = self.session.get(
            KOFIA_FINAL_QUOTE_PAGE_URL,
            timeout=self.timeout,
            headers={"User-Agent": "Mozilla/5.0"},
        )

        elapsed_ms = (perf_counter() - started) * 1000
        response_bytes = len(response.content) if response.content is not None else None
        http_status = response.status_code

        response.raise_for_status()

        return AuditEntry(
            run_id=run_id,
            report_date=report_date.isoformat(),
            source_name="KOFIA",
            source_method="final_quote_backend_xml",
            request_name="kofia_final_quote_session_page",
            request_method="GET",
            request_url=KOFIA_FINAL_QUOTE_PAGE_URL,
            request_params=None,
            request_body_hash=None,
            http_status=http_status,
            response_bytes=response_bytes,
            retrieved_at_kst=retrieved_at_kst,
            elapsed_ms=elapsed_ms,
            raw_snapshot_path=None,
            parser_name=None,
            records_found=None,
            status="OK",
            message=None,
        )

    def build_payload(self, yyyymmdd: str) -> str:
        return f'''<?xml version="1.0" encoding="utf-8"?>
<message>
  <proframeHeader>
    <pfmAppName>BIS-KOFIABOND</pfmAppName>
    <pfmSvcName>BISLastAskPrcROPSrchSO</pfmSvcName>
    <pfmFnName>listDay</pfmFnName>
  </proframeHeader>
  <systemHeader></systemHeader>
  <BISComDspDatDTO>
    <val1>{yyyymmdd}</val1>
  </BISComDspDatDTO>
</message>
'''

    def fetch_xml(self, source_date: date) -> str:
        """
        Existing non-audited XML fetch.
        """
        yyyymmdd = source_date.strftime("%Y%m%d")
        payload = self.build_payload(yyyymmdd)

        response = self.session.post(
            KOFIA_XMLSERVICES_URL,
            data=payload.encode("utf-8"),
            timeout=self.timeout,
            headers={
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                "User-Agent": "Mozilla/5.0",
                "Referer": KOFIA_FINAL_QUOTE_PAGE_URL,
                "Origin": "https://kofiabond.or.kr",
            },
        )
        response.raise_for_status()

        return response.text

    def fetch_xml_with_audit(
        self,
        source_date: date,
        report_date: date,
        run_id: str,
    ) -> tuple[str, AuditEntry]:
        """
        Audited XML fetch.

        Produces one request-level AuditEntry for the listDay POST.
        """
        yyyymmdd = source_date.strftime("%Y%m%d")
        payload = self.build_payload(yyyymmdd)

        started = perf_counter()
        retrieved_at = normalize_to_kst()
        retrieved_at_kst = retrieved_at.isoformat(timespec="seconds")

        response = self.session.post(
            KOFIA_XMLSERVICES_URL,
            data=payload.encode("utf-8"),
            timeout=self.timeout,
            headers={
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                "User-Agent": "Mozilla/5.0",
                "Referer": KOFIA_FINAL_QUOTE_PAGE_URL,
                "Origin": "https://kofiabond.or.kr",
            },
        )

        elapsed_ms = (perf_counter() - started) * 1000
        response_bytes = len(response.content) if response.content is not None else None
        http_status = response.status_code

        response.raise_for_status()

        audit_entry = AuditEntry(
            run_id=run_id,
            report_date=report_date.isoformat(),
            source_name="KOFIA",
            source_method="final_quote_backend_xml",
            request_name=f"kofia_final_quote_listDay_{yyyymmdd}",
            request_method="POST",
            request_url=KOFIA_XMLSERVICES_URL,
            request_params=None,
            request_body_hash=hash_text(payload),
            http_status=http_status,
            response_bytes=response_bytes,
            retrieved_at_kst=retrieved_at_kst,
            elapsed_ms=elapsed_ms,
            raw_snapshot_path=None,
            parser_name="parse_kofia_final_quote_list_day",
            records_found=None,
            status="OK",
            message=None,
        )

        return response.text, audit_entry

    def save_raw(
        self,
        report_date: date,
        source_date: date,
        xml_text: str,
    ) -> str:
        report_yyyymmdd = report_date.strftime("%Y%m%d")
        source_yyyymmdd = source_date.strftime("%Y%m%d")

        out_dir = self.raw_dir / report_yyyymmdd
        out_dir.mkdir(parents=True, exist_ok=True)

        path = out_dir / f"kofia_final_quote_listDay_{source_yyyymmdd}.xml"
        path.write_text(xml_text, encoding="utf-8")

        return str(path)

    def fetch_for_date(
        self,
        source_date: date,
        report_date: date | None = None,
    ) -> tuple[dict[str, KofiaFinalQuoteResult], str]:
        """
        Existing parser result plus raw snapshot path.

        Returns:
            parsed results by KOFIA code, raw_snapshot_path
        """
        report_date = report_date or source_date

        self.establish_session()

        xml_text = self.fetch_xml(source_date)

        raw_snapshot_path = self.save_raw(
            report_date=report_date,
            source_date=source_date,
            xml_text=xml_text,
        )

        parsed = parse_kofia_final_quote_list_day(
            xml_text,
            source_date=source_date.strftime("%Y-%m-%d"),
        )

        return parsed, raw_snapshot_path

    def fetch_for_date_with_audit(
        self,
        source_date: date,
        report_date: date,
        run_id: str,
    ) -> tuple[dict[str, KofiaFinalQuoteResult], str, list[AuditEntry]]:
        """
        Audited parser result plus raw snapshot path.

        Returns:
            parsed results by KOFIA code, raw_snapshot_path, audit_entries
        """
        audit_entries: list[AuditEntry] = []

        session_audit_entry = self.establish_session_with_audit(
            report_date=report_date,
            run_id=run_id,
        )
        audit_entries.append(session_audit_entry)

        xml_text, list_day_audit_entry = self.fetch_xml_with_audit(
            source_date=source_date,
            report_date=report_date,
            run_id=run_id,
        )

        raw_snapshot_path = self.save_raw(
            report_date=report_date,
            source_date=source_date,
            xml_text=xml_text,
        )

        parsed = parse_kofia_final_quote_list_day(
            xml_text,
            source_date=source_date.strftime("%Y-%m-%d"),
        )

        list_day_audit_entry.raw_snapshot_path = raw_snapshot_path
        list_day_audit_entry.records_found = len(parsed)

        audit_entries.append(list_day_audit_entry)

        return parsed, raw_snapshot_path, audit_entries

    def _parsed_results_to_rows(
        self,
        parsed: dict[str, KofiaFinalQuoteResult],
        raw_snapshot_path: str,
        report_date_iso: str,
        retrieved_at_kst: str,
        source_date: date,
    ) -> list[InstrumentResult]:
        rows: list[InstrumentResult] = []

        for item_code, meta in KOFIA_FINAL_QUOTE_ITEMS.items():
            kofia_code = meta["kofia_code"]
            display_name = meta["display_name"]

            item = parsed.get(kofia_code)

            if item is None:
                rows.append(
                    InstrumentResult(
                        report_date=report_date_iso,
                        item_code=item_code,
                        display_name=display_name,
                        section="금리 - 금융투자협회",
                        source_name="KOFIA",
                        source_method="final_quote_backend_xml",
                        source_url=KOFIA_FINAL_QUOTE_PAGE_URL,
                        source_date=source_date.isoformat(),
                        retrieved_at_kst=retrieved_at_kst,
                        value=None,
                        previous_value=None,
                        change_value=None,
                        change_display=None,
                        unit="percent",
                        status="MISSING",
                        warning_message=f"Missing KOFIA final quote row for code {kofia_code}.",
                        raw_snapshot_path=raw_snapshot_path,
                    )
                )
                continue

            current_decimal_rate = item.current / Decimal("100")
            previous_decimal_rate = item.previous / Decimal("100")

            rows.append(
                InstrumentResult(
                    report_date=report_date_iso,
                    item_code=item_code,
                    display_name=display_name,
                    section="금리 - 금융투자협회",
                    source_name="KOFIA",
                    source_method="final_quote_backend_xml",
                    source_url=KOFIA_FINAL_QUOTE_PAGE_URL,
                    source_date=item.source_date,
                    retrieved_at_kst=retrieved_at_kst,
                    value=float(current_decimal_rate),
                    previous_value=float(previous_decimal_rate),
                    change_value=float(item.change_bp),
                    change_display=fmt_bp(item.change_bp),
                    unit="percent",
                    status="OK",
                    warning_message=None,
                    raw_snapshot_path=raw_snapshot_path,
                )
            )

        return rows

    def get_final_quote_run_result(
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
            source_date = resolve_kofia_final_quote_source_date(now)

        parsed, raw_snapshot_path, audit_entries = self.fetch_for_date_with_audit(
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
            audit_entries=audit_entries,
        )


def fmt_bp(value: Decimal) -> str:
    rounded = value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return f"{rounded:+}bp"


if __name__ == "__main__":
    client = KofiaFinalQuoteClient()
    result = client.get_final_quote_run_result()

    for row in result.rows:
        print(row)