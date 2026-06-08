from pathlib import Path
from decimal import Decimal

from newsrun_rates.parsers.kofia_bond_parser import (
    parse_kofia_headlist,
    extract_financial_bond_aaa,
)


FIXTURE_DIR = Path(__file__).parent / "fixtures"


def test_parse_kofia_headlist():
    head_xml = (FIXTURE_DIR / "kofia_valuation_getHeadList_20260601.xml").read_text(
        encoding="utf-8"
    )

    mapping = parse_kofia_headlist(head_xml)

    assert mapping["1년"] == "val4"
    assert mapping["3년"] == "val8"
    assert mapping["5년"] == "val10"


def test_extract_financial_bond_aaa():
    head_xml = (FIXTURE_DIR / "kofia_valuation_getHeadList_20260601.xml").read_text(
        encoding="utf-8"
    )
    data_xml = (FIXTURE_DIR / "kofia_valuation_selectDay_20260601.xml").read_text(
        encoding="utf-8"
    )

    rates = extract_financial_bond_aaa(data_xml, head_xml)

    assert rates["1년"] == Decimal("3.477")
    assert rates["3년"] == Decimal("4.080")
    assert rates["5년"] == Decimal("4.288")