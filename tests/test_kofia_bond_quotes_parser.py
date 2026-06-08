from decimal import Decimal
from pathlib import Path

from newsrun_rates.parsers.kofia_bond_parser import parse_kofia_final_quote_list_day


FIXTURE_DIR = Path(__file__).parent / "fixtures"


def test_parse_kofia_final_quote_list_day_required_items():
    xml_text = (
        FIXTURE_DIR / "kofia_final_quote_listDay_20260602.xml"
    ).read_text(encoding="utf-8")

    results = parse_kofia_final_quote_list_day(
        xml_text,
        source_date="2026-06-02",
    )

    assert set(results) == {"3000", "3007", "3013", "3009"}

    assert results["3000"].display_name == "국고채 3년"
    assert results["3007"].display_name == "국고채 5년"
    assert results["3013"].display_name == "국고채 10년"
    assert results["3009"].display_name == "회사채 AA-(무보증3년)"

    for item_code, row in results.items():
        assert row.item_code == item_code
        assert row.current > 0
        assert row.previous > 0
        assert isinstance(row.current, Decimal)
        assert isinstance(row.previous, Decimal)
        assert isinstance(row.change_value, Decimal)
        assert isinstance(row.change_bp, Decimal)
        assert row.source_date == "2026-06-02"


def test_parse_kofia_final_quote_list_day_exact_20260602_values():
    xml_text = (
        FIXTURE_DIR / "kofia_final_quote_listDay_20260602.xml"
    ).read_text(encoding="utf-8")

    results = parse_kofia_final_quote_list_day(
        xml_text,
        source_date="2026-06-02",
    )

    assert results["3000"].korean_name == "국고채권(3년)"
    assert results["3000"].english_name == "KTB 3y"
    assert results["3000"].current == Decimal("3.773")
    assert results["3000"].previous == Decimal("3.790")
    assert results["3000"].change_value == Decimal("-0.017")
    assert results["3000"].change_bp == Decimal("-1.700")

    assert results["3007"].korean_name == "국고채권(5년)"
    assert results["3007"].english_name == "KTB 5y"
    assert results["3007"].current == Decimal("3.969")
    assert results["3007"].previous == Decimal("3.996")
    assert results["3007"].change_value == Decimal("-0.027")
    assert results["3007"].change_bp == Decimal("-2.700")

    assert results["3013"].korean_name == "국고채권(10년)"
    assert results["3013"].english_name == "KTB10y"
    assert results["3013"].current == Decimal("4.135")
    assert results["3013"].previous == Decimal("4.174")
    assert results["3013"].change_value == Decimal("-0.039")
    assert results["3013"].change_bp == Decimal("-3.900")

    assert results["3009"].korean_name == "회사채(무보증3년)AA-"
    assert results["3009"].english_name == "Corp 3y-non AA-"
    assert results["3009"].current == Decimal("4.397")
    assert results["3009"].previous == Decimal("4.410")
    assert results["3009"].change_value == Decimal("-0.013")
    assert results["3009"].change_bp == Decimal("-1.300")


def test_parse_kofia_final_quote_list_day_change_bp():
    xml_text = (
        FIXTURE_DIR / "kofia_final_quote_listDay_20260602.xml"
    ).read_text(encoding="utf-8")

    results = parse_kofia_final_quote_list_day(
        xml_text,
        source_date="2026-06-02",
    )

    for row in results.values():
        assert row.change_bp == row.change_value * Decimal("100")