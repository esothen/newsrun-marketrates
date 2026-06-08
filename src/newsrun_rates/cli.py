from __future__ import annotations

import argparse
import os
from collections import Counter
from datetime import date
from pathlib import Path

# Environment variable overrides for default paths.
# Set these once with setx to make the command work from any directory:
#   setx NEWSRUN_OUTPUT_DIR "C:\...\newsrun-market-rates\output"
#   setx NEWSRUN_RAW_DIR    "C:\...\newsrun-market-rates\raw"
_DEFAULT_OUTPUT = os.getenv("NEWSRUN_OUTPUT_DIR", "output")
_DEFAULT_RAW_DIR = os.getenv("NEWSRUN_RAW_DIR", "raw")

from newsrun_rates.calendar_utils import normalize_to_kst
from newsrun_rates.excel_writer import write_market_rates_workbook
from newsrun_rates.models import InstrumentResult, PipelineRunResult
from newsrun_rates.orchestrator import run_market_rates_pipeline_result


def parse_report_date(value: str) -> date:
    value = value.strip()

    if value.lower() == "today":
        return normalize_to_kst().date()

    return date.fromisoformat(value)


def resolve_output_path(
    output_arg: str,
    report_date: date,
    filename: str | None = None,
) -> Path:
    output_path = Path(output_arg)

    if output_path.suffix.lower() == ".xlsx":
        return output_path

    final_filename = filename or f"NewsRun_MarketRates_{report_date.strftime('%Y%m%d')}.xlsx"
    return output_path / final_filename


def summarize_rows(rows: list[InstrumentResult]) -> tuple[Counter, list[InstrumentResult]]:
    status_counts = Counter(row.status for row in rows)

    review_rows = [
        row for row in rows
        if row.status != "OK" or row.warning_message
    ]

    return status_counts, review_rows


def print_run_summary(
    result: PipelineRunResult,
    output_path: Path,
) -> None:
    rows = result.rows
    status_counts, review_rows = summarize_rows(rows)

    print()
    print("NewsRun Market & Rates pipeline complete")
    print(f"Output workbook: {output_path}")
    print(f"Run ID: {result.run_id}")
    print(f"Rows: {len(rows)}")
    print(f"Request-level audit entries: {len(result.audit_entries)}")

    if status_counts:
        status_text = ", ".join(
            f"{status}={count}"
            for status, count in sorted(status_counts.items())
        )
        print(f"Statuses: {status_text}")

    if not review_rows:
        print("Warnings: none")
        return

    print()
    print("Rows requiring review:")

    for row in review_rows:
        warning = row.warning_message or ""
        print(
            f"- {row.item_code} | {row.display_name} | "
            f"status={row.status} | source_date={row.source_date} | {warning}"
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run NewsRun Market & Rates pipeline and generate Excel workbook."
    )

    parser.add_argument(
        "--date",
        default="today",
        help="Report date. Use 'today' or YYYY-MM-DD. Default: today.",
    )

    parser.add_argument(
        "--output",
        default=_DEFAULT_OUTPUT,
        help=(
            "Output directory or full .xlsx path. "
            "Default: NEWSRUN_OUTPUT_DIR env var if set, otherwise 'output'."
        ),
    )

    parser.add_argument(
        "--filename",
        default=None,
        help=(
            "Optional workbook filename if --output is a directory. "
            "Default: NewsRun_MarketRates_YYYYMMDD.xlsx."
        ),
    )

    parser.add_argument(
        "--raw-dir",
        default=_DEFAULT_RAW_DIR,
        help=(
            "Directory for raw source snapshots. "
            "Default: NEWSRUN_RAW_DIR env var if set, otherwise 'raw'."
        ),
    )

    parser.add_argument(
        "--open",
        action="store_true",
        help="Open the generated workbook after writing it. Windows only.",
    )

    parser.add_argument(
        "--fail-on-review",
        action="store_true",
        help=(
            "Exit with code 2 if any row has status != OK or has warning_message. "
            "Workbook is still written."
        ),
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    report_date = parse_report_date(args.date)
    output_path = resolve_output_path(
        output_arg=args.output,
        report_date=report_date,
        filename=args.filename,
    )

    result = run_market_rates_pipeline_result(
        report_date=report_date,
        raw_dir=args.raw_dir,
    )

    written_path = Path(
        write_market_rates_workbook(
            rows=result,
            output_path=output_path,
        )
    )

    print_run_summary(
        result=result,
        output_path=written_path,
    )

    if args.open:
        os.startfile(written_path.resolve())

    _, review_rows = summarize_rows(result.rows)

    if args.fail_on_review and review_rows:
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())