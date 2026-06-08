from decimal import Decimal
from pathlib import Path

from newsrun_rates.parsers.smbs_fx_parser import parse_smbs_flash


FIXTURE_DIR = Path(__file__).parent / "fixtures"


def test_parse_smbs_flash_required_currencies():
    flash_text = (FIXTURE_DIR / "smbs_today_flash_20260604.txt").read_text(
        encoding="utf-8",
        errors="replace",
    )

    results = parse_smbs_flash(flash_text, source_date="2026-06-04")

    assert set(results) == {"USD", "CNH", "JPY", "EUR"}

    for currency in ["USD", "CNH", "JPY", "EUR"]:
        row = results[currency]

        assert row.currency == currency
        assert isinstance(row.current, Decimal)
        assert isinstance(row.previous, Decimal)
        assert isinstance(row.change_value, Decimal)
        assert isinstance(row.change_pct, Decimal)

        assert row.current > 0
        assert row.previous > 0
        assert row.source_date == "2026-06-04"


def test_parse_smbs_flash_known_20260604_values():
    flash_text = (FIXTURE_DIR / "smbs_today_flash_20260604.txt").read_text(
        encoding="utf-8",
        errors="replace",
    )

    results = parse_smbs_flash(flash_text, source_date="2026-06-04")

    assert results["USD"].current == Decimal("1515.60")
    assert results["USD"].change_value == Decimal("4.3")
    assert results["USD"].previous == Decimal("1511.30")

    assert results["JPY"].current == Decimal("947.55")
    assert results["JPY"].change_value == Decimal("0.92")
    assert results["JPY"].previous == Decimal("946.63")

    assert results["EUR"].current == Decimal("1758.70")
    assert results["EUR"].change_value == Decimal("0.23")
    assert results["EUR"].previous == Decimal("1758.47")

    assert results["CNH"].current == Decimal("224.45")
    assert results["CNH"].change_value == Decimal("0.45")
    assert results["CNH"].previous == Decimal("224.00")


def test_parse_smbs_flash_computes_pct():
    flash_text = (FIXTURE_DIR / "smbs_today_flash_20260604.txt").read_text(
        encoding="utf-8",
        errors="replace",
    )

    results = parse_smbs_flash(flash_text, source_date="2026-06-04")

    for row in results.values():
        assert row.previous == row.current - row.change_value
        assert row.change_pct == row.current / row.previous - Decimal("1")