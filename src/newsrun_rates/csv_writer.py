from __future__ import annotations

import csv
from pathlib import Path


def write_output_csv(
    output_rows: list[dict],
    output_path: str | Path,
) -> str:
    """
    Write formatted NewsRun-style rows to CSV.

    This is a simple intermediate output layer before Excel.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not output_rows:
        raise ValueError("No output rows to write.")

    fieldnames = list(output_rows[0].keys())

    with output_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(output_rows)

    return str(output_path)