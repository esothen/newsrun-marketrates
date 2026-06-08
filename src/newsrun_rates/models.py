from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class InstrumentResult:
    report_date: str
    item_code: str
    display_name: str
    section: str

    source_name: str
    source_method: str
    source_url: str
    source_date: str
    retrieved_at_kst: str

    value: Optional[float]
    previous_value: Optional[float]
    change_value: Optional[float]
    change_display: Optional[str]
    unit: str

    status: str = "OK"
    warning_message: Optional[str] = None
    raw_snapshot_path: Optional[str] = None


@dataclass
class AuditEntry:
    """
    Request-level audit entry.

    This is meant to capture one source request or source operation.

    Examples:
    - FRED DGS3 GET request
    - KOFIA final quote session GET
    - KOFIA final quote listDay POST
    - SMBS flash GET
    - KOFIA valuation selectDay POST
    """

    run_id: str
    report_date: str

    source_name: str
    source_method: str
    request_name: str

    request_method: str
    request_url: str
    request_params: Optional[str]
    request_body_hash: Optional[str]

    http_status: Optional[int]
    response_bytes: Optional[int]
    retrieved_at_kst: str
    elapsed_ms: Optional[float]

    raw_snapshot_path: Optional[str]
    parser_name: Optional[str]
    records_found: Optional[int]

    status: str
    message: Optional[str]


@dataclass
class ClientRunResult:
    """
    Return object for one source/client run.

    Example:
    FredClient.get_treasury_run_result()
    should eventually return:
        ClientRunResult(
            rows=[InstrumentResult, ...],
            audit_entries=[AuditEntry, ...],
        )
    """

    rows: list[InstrumentResult]
    audit_entries: list[AuditEntry]


@dataclass
class PipelineRunResult:
    """
    Return object for the full orchestrated pipeline.

    This is the future replacement for returning only:
        list[InstrumentResult]

    It allows the Excel writer to receive both:
    - normalized output rows
    - true request-level audit entries
    """

    run_id: str
    report_date: str
    rows: list[InstrumentResult]
    audit_entries: list[AuditEntry]