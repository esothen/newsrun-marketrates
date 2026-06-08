from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from time import perf_counter
from typing import Dict

import requests

from newsrun_rates.audit import hash_text, make_run_id
from newsrun_rates.calendar_utils import (
    normalize_to_kst,
    previous_business_day,
    resolve_kofia_valuation_source_date,
)
from newsrun_rates.models import AuditEntry, ClientRunResult, InstrumentResult
from newsrun_rates.parsers.kofia_bond_parser import extract_financial_bond_aaa


KOFIA_VALUATION_PAGE_URL = (
    "https://www.kofiabond.or.kr/websquare/websquare.html"
    "?w2xPath=/xml/startest/BISBndSrtPrcDay.xml"
    "&divisionId=MBIS01070010000000"
    "&divisionNm=%25EC%259D%25BC%25EC%259E%2590%25EB%25B3%2584"
    "&tabIdx=1"
    "&w2xHome=/xml/"
    "&w2xDocumentRoot="
)

KOFIA_XMLSERVICES_URL = "https://www.kofiabond.or.kr/proframeWeb/XMLSERVICES/"


KOFIA_VALUATION_ITEMS = {
    "financial_bond_aaa_1y": {
        "maturity": "1년",
        "display_name": "금융채 AAA (무보증 1년)",
    },
    "financial_bond_aaa_3y": {
        "maturity": "3년",
        "display_name": "금융채 AAA (무보증 3년)",
    },
    "financial_bond_aaa_5y": {
        "maturity": "5년",
        "display_name": "금융채 AAA (무보증 5년)",
    },
}


@dataclass(frozen=True)
class KofiaValuationResult:
    maturity: str
    current: Decimal
    previous: Decimal
    change_bp: Decimal
    source_date: str
    previous_source_date: str
    current_raw_snapshot_paths: list[str]
    previous_raw_snapshot_paths: list[str]


class KofiaValuationClient:
    def __init__(self, raw_dir: str | Path = "raw", timeout: int = 20):
        self.raw_dir = Path(raw_dir)
        self.timeout = timeout
        self.session = requests.Session()

    def establish_session(self) -> None:
        response = self.session.get(
            KOFIA_VALUATION_PAGE_URL,
            timeout=self.timeout,
            headers={
                "User-Agent": "Mozilla/5.0",
            },
        )
        response.raise_for_status()

    def establish_session_with_audit(
        self,
        report_date: date,
        run_id: str,
    ) -> AuditEntry:
        started = perf_counter()
        retrieved_at = normalize_to_kst()
        retrieved_at_kst = retrieved_at.isoformat(timespec="seconds")

        response = self.session.get(
            KOFIA_VALUATION_PAGE_URL,
            timeout=self.timeout,
            headers={
                "User-Agent": "Mozilla/5.0",
            },
        )

        elapsed_ms = (perf_counter() - started) * 1000
        response_bytes = len(response.content) if response.content is not None else None
        http_status = response.status_code

        response.raise_for_status()

        return AuditEntry(
            run_id=run_id,
            report_date=report_date.isoformat(),
            source_name="KOFIA",
            source_method="valuation_backend_xml",
            request_name="kofia_valuation_session_page",
            request_method="GET",
            request_url=KOFIA_VALUATION_PAGE_URL,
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

    def build_payload(self, fn_name: str, yyyymmdd: str) -> str:
        return f'''<?xml version="1.0" encoding="utf-8"?>
<message>
  <proframeHeader>
    <pfmAppName>BIS-KOFIABOND</pfmAppName>
    <pfmSvcName>BISBndSrtPrcSrchSO</pfmSvcName>
    <pfmFnName>{fn_name}</pfmFnName>
  </proframeHeader>
  <systemHeader></systemHeader>
  <BISBndSrtPrcDayDTO>
    <standardDt>{yyyymmdd}</standardDt>
    <reportCompCd>A20000</reportCompCd>
    <applyGbCd>C00</applyGbCd>
    <val1>A10002</val1>
    <val2>A10003</val2>
    <val3>A10004</val3>
    <val4>A10005</val4>
    <val5>A10006</val5>
  </BISBndSrtPrcDayDTO>
</message>
'''

    def post_xml(self, fn_name: str, yyyymmdd: str) -> str:
        payload = self.build_payload(fn_name, yyyymmdd)

        response = self.session.post(
            KOFIA_XMLSERVICES_URL,
            data=payload.encode("utf-8"),
            timeout=self.timeout,
            headers={
                "Content-Type": "application/xml; charset=UTF-8",
                "User-Agent": "Mozilla/5.0",
                "Referer": KOFIA_VALUATION_PAGE_URL,
            },
        )
        response.raise_for_status()

        return response.text

    def post_xml_with_audit(
        self,
        fn_name: str,
        source_date: date,
        report_date: date,
        run_id: str,
    ) -> tuple[str, AuditEntry]:
        yyyymmdd = source_date.strftime("%Y%m%d")
        payload = self.build_payload(fn_name, yyyymmdd)

        started = perf_counter()
        retrieved_at = normalize_to_kst()
        retrieved_at_kst = retrieved_at.isoformat(timespec="seconds")

        response = self.session.post(
            KOFIA_XMLSERVICES_URL,
            data=payload.encode("utf-8"),
            timeout=self.timeout,
            headers={
                "Content-Type": "application/xml; charset=UTF-8",
                "User-Agent": "Mozilla/5.0",
                "Referer": KOFIA_VALUATION_PAGE_URL,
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
            source_method="valuation_backend_xml",
            request_name=f"kofia_valuation_{fn_name}_{yyyymmdd}",
            request_method="POST",
            request_url=KOFIA_XMLSERVICES_URL,
            request_params=None,
            request_body_hash=hash_text(payload),
            http_status=http_status,
            response_bytes=response_bytes,
            retrieved_at_kst=retrieved_at_kst,
            elapsed_ms=elapsed_ms,
            raw_snapshot_path=None,
            parser_name="extract_financial_bond_aaa",
            records_found=None,
            status="OK",
            message=None,
        )

        return response.text, audit_entry

    def save_raw(
        self,
        report_date: date,
        source_date: date,
        name: str,
        xml_text: str,
    ) -> str:
        """
        Save raw KOFIA valuation XML.

        Directory uses report date.
        Filename uses source date because valuation may use previous business day
        before the 18:00 KST update window.
        """
        report_yyyymmdd = report_date.strftime("%Y%m%d")
        source_yyyymmdd = source_date.strftime("%Y%m%d")

        out_dir = self.raw_dir / report_yyyymmdd
        out_dir.mkdir(parents=True, exist_ok=True)

        path = out_dir / f"kofia_valuation_{name}_{source_yyyymmdd}.xml"
        path.write_text(xml_text, encoding="utf-8")

        return str(path)

    def fetch_for_date(
        self,
        source_date: date,
        report_date: date | None = None,
    ) -> tuple[Dict[str, Decimal], list[str]]:
        """
        Fetch KOFIA valuation data for one source date.

        Returns:
            rates_by_maturity, raw_snapshot_paths
        """
        report_date = report_date or source_date
        yyyymmdd = source_date.strftime("%Y%m%d")

        head_xml = self.post_xml("getHeadList", yyyymmdd)
        data_xml = self.post_xml("selectDay", yyyymmdd)

        head_path = self.save_raw(
            report_date=report_date,
            source_date=source_date,
            name="getHeadList",
            xml_text=head_xml,
        )
        data_path = self.save_raw(
            report_date=report_date,
            source_date=source_date,
            name="selectDay",
            xml_text=data_xml,
        )

        rates = extract_financial_bond_aaa(data_xml, head_xml)

        return rates, [head_path, data_path]

    def fetch_for_date_with_audit(
        self,
        source_date: date,
        report_date: date,
        run_id: str,
    ) -> tuple[Dict[str, Decimal], list[str], list[AuditEntry]]:
        """
        Audited fetch for one source date.

        Produces two request-level audit entries:
        - getHeadList
        - selectDay
        """
        audit_entries: list[AuditEntry] = []

        head_xml, head_audit = self.post_xml_with_audit(
            fn_name="getHeadList",
            source_date=source_date,
            report_date=report_date,
            run_id=run_id,
        )
        data_xml, data_audit = self.post_xml_with_audit(
            fn_name="selectDay",
            source_date=source_date,
            report_date=report_date,
            run_id=run_id,
        )

        head_path = self.save_raw(
            report_date=report_date,
            source_date=source_date,
            name="getHeadList",
            xml_text=head_xml,
        )
        data_path = self.save_raw(
            report_date=report_date,
            source_date=source_date,
            name="selectDay",
            xml_text=data_xml,
        )

        rates = extract_financial_bond_aaa(data_xml, head_xml)

        head_audit.raw_snapshot_path = head_path
        data_audit.raw_snapshot_path = data_path

        # This parser returns only the target AAA maturity mapping.
        head_audit.records_found = len(rates)
        data_audit.records_found = len(rates)

        audit_entries.extend([head_audit, data_audit])

        return rates, [head_path, data_path], audit_entries

    def fetch_current_and_previous(
        self,
        source_date: date,
        report_date: date | None = None,
    ) -> list[KofiaValuationResult]:
        """
        Existing-style valuation result.

        KOFIA valuation returns single-date data, so we explicitly fetch:
        - source_date
        - previous Korea business day
        """
        self.establish_session()

        report_date = report_date or source_date
        previous_date = previous_business_day(source_date)

        current_rates, current_paths = self.fetch_for_date(
            source_date=source_date,
            report_date=report_date,
        )
        previous_rates, previous_paths = self.fetch_for_date(
            source_date=previous_date,
            report_date=report_date,
        )

        return self._build_valuation_results(
            source_date=source_date,
            previous_date=previous_date,
            current_rates=current_rates,
            previous_rates=previous_rates,
            current_paths=current_paths,
            previous_paths=previous_paths,
        )

    def fetch_current_and_previous_with_audit(
        self,
        source_date: date,
        report_date: date,
        run_id: str,
    ) -> tuple[list[KofiaValuationResult], list[AuditEntry]]:
        """
        Audited valuation result.

        Produces five audit entries:
        - session page GET
        - current getHeadList
        - current selectDay
        - previous getHeadList
        - previous selectDay
        """
        audit_entries: list[AuditEntry] = []

        session_audit = self.establish_session_with_audit(
            report_date=report_date,
            run_id=run_id,
        )
        audit_entries.append(session_audit)

        previous_date = previous_business_day(source_date)

        current_rates, current_paths, current_audits = self.fetch_for_date_with_audit(
            source_date=source_date,
            report_date=report_date,
            run_id=run_id,
        )
        previous_rates, previous_paths, previous_audits = self.fetch_for_date_with_audit(
            source_date=previous_date,
            report_date=report_date,
            run_id=run_id,
        )

        audit_entries.extend(current_audits)
        audit_entries.extend(previous_audits)

        results = self._build_valuation_results(
            source_date=source_date,
            previous_date=previous_date,
            current_rates=current_rates,
            previous_rates=previous_rates,
            current_paths=current_paths,
            previous_paths=previous_paths,
        )

        return results, audit_entries

    def _build_valuation_results(
        self,
        source_date: date,
        previous_date: date,
        current_rates: Dict[str, Decimal],
        previous_rates: Dict[str, Decimal],
        current_paths: list[str],
        previous_paths: list[str],
    ) -> list[KofiaValuationResult]:
        results: list[KofiaValuationResult] = []

        for maturity in ["1년", "3년", "5년"]:
            current = current_rates[maturity]
            previous = previous_rates[maturity]

            # Parser values are percent-unit values.
            # Example:
            #   3.477 - 3.453 = 0.024 percentage points
            #   0.024 * 100 = 2.4bp
            change_bp = (current - previous) * Decimal("100")

            results.append(
                KofiaValuationResult(
                    maturity=maturity,
                    current=current,
                    previous=previous,
                    change_bp=change_bp,
                    source_date=source_date.strftime("%Y-%m-%d"),
                    previous_source_date=previous_date.strftime("%Y-%m-%d"),
                    current_raw_snapshot_paths=current_paths,
                    previous_raw_snapshot_paths=previous_paths,
                )
            )

        return results

    def _valuation_results_to_rows(
        self,
        valuation_results: list[KofiaValuationResult],
        report_date_iso: str,
        retrieved_at_kst: str,
        source_date: date,
    ) -> list[InstrumentResult]:
        results_by_maturity = {
            result.maturity: result for result in valuation_results
        }

        rows: list[InstrumentResult] = []

        for item_code, meta in KOFIA_VALUATION_ITEMS.items():
            maturity = meta["maturity"]
            display_name = meta["display_name"]

            item = results_by_maturity.get(maturity)

            if item is None:
                rows.append(
                    InstrumentResult(
                        report_date=report_date_iso,
                        item_code=item_code,
                        display_name=display_name,
                        section="금리 - 금융투자협회",
                        source_name="KOFIA",
                        source_method="valuation_backend_xml",
                        source_url=KOFIA_VALUATION_PAGE_URL,
                        source_date=source_date.isoformat(),
                        retrieved_at_kst=retrieved_at_kst,
                        value=None,
                        previous_value=None,
                        change_value=None,
                        change_display=None,
                        unit="percent",
                        status="MISSING",
                        warning_message=f"Missing KOFIA valuation row for maturity {maturity}.",
                        raw_snapshot_path=None,
                    )
                )
                continue

            current_decimal_rate = item.current / Decimal("100")
            previous_decimal_rate = item.previous / Decimal("100")

            raw_snapshot_path = "; ".join(
                item.current_raw_snapshot_paths + item.previous_raw_snapshot_paths
            )

            rows.append(
                InstrumentResult(
                    report_date=report_date_iso,
                    item_code=item_code,
                    display_name=display_name,
                    section="금리 - 금융투자협회",
                    source_name="KOFIA",
                    source_method="valuation_backend_xml",
                    source_url=KOFIA_VALUATION_PAGE_URL,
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

    def get_valuation_run_result(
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
            source_date = resolve_kofia_valuation_source_date(now)

        valuation_results, audit_entries = self.fetch_current_and_previous_with_audit(
            source_date=source_date,
            report_date=report_date_obj,
            run_id=run_id,
        )

        rows = self._valuation_results_to_rows(
            valuation_results=valuation_results,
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
    client = KofiaValuationClient()
    result = client.get_valuation_run_result()

    for row in result.rows:
        print(row)