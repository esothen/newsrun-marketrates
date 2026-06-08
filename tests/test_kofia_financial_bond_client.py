from datetime import date
from decimal import Decimal
from pathlib import Path

from newsrun_rates.clients.kofia_financial_bond_client import (
    KofiaValuationClient,
    KofiaValuationResult,
)


FIXTURE_DIR = Path(__file__).parent / "fixtures"

def test_save_raw_writes_expected_file(tmp_path):
    from pathlib import Path

    client = KofiaValuationClient(raw_dir=tmp_path)

    saved_path = Path(
        client.save_raw(
            report_date=date(2026, 6, 1),
            source_date=date(2026, 6, 1),
            name="selectDay",
            xml_text="<message>hello</message>",
        )
    )

    assert saved_path.exists()
    assert saved_path.name == "kofia_valuation_selectDay_20260601.xml"
    assert saved_path.read_text(encoding="utf-8") == "<message>hello</message>"


def test_fetch_for_date_uses_fixture_xml_and_parser(tmp_path, monkeypatch):
    head_xml = (
        FIXTURE_DIR / "kofia_valuation_getHeadList_20260601.xml"
    ).read_text(encoding="utf-8")

    data_xml = (
        FIXTURE_DIR / "kofia_valuation_selectDay_20260601.xml"
    ).read_text(encoding="utf-8")

    client = KofiaValuationClient(raw_dir=tmp_path)

    def fake_post_xml(fn_name: str, yyyymmdd: str) -> str:
        assert yyyymmdd == "20260601"

        if fn_name == "getHeadList":
            return head_xml

        if fn_name == "selectDay":
            return data_xml

        raise AssertionError(f"Unexpected fn_name: {fn_name}")

    monkeypatch.setattr(client, "post_xml", fake_post_xml)

    rates, _ = client.fetch_for_date(date(2026, 6, 1))

    assert rates["1년"] == Decimal("3.477")
    assert rates["3년"] == Decimal("4.080")
    assert rates["5년"] == Decimal("4.288")

    assert (
        tmp_path
        / "20260601"
        / "kofia_valuation_getHeadList_20260601.xml"
    ).exists()

    assert (
        tmp_path
        / "20260601"
        / "kofia_valuation_selectDay_20260601.xml"
    ).exists()


def test_fetch_current_and_previous_computes_bp_changes(monkeypatch, tmp_path):
    client = KofiaValuationClient(raw_dir=tmp_path)

    def fake_establish_session():
        return None

    def fake_fetch_for_date(source_date: date, report_date=None):
        if source_date == date(2026, 6, 1):
            return (
                {"1년": Decimal("3.477"), "3년": Decimal("4.080"), "5년": Decimal("4.288")},
                [],
            )

        if source_date == date(2026, 5, 29):
            return (
                {"1년": Decimal("3.453"), "3년": Decimal("4.012"), "5년": Decimal("4.207")},
                [],
            )

        raise AssertionError(f"Unexpected source_date: {source_date}")

    monkeypatch.setattr(client, "establish_session", fake_establish_session)
    monkeypatch.setattr(client, "fetch_for_date", fake_fetch_for_date)

    results = client.fetch_current_and_previous(date(2026, 6, 1))

    assert len(results) == 3
    assert all(isinstance(row, KofiaValuationResult) for row in results)

    by_maturity = {row.maturity: row for row in results}

    assert by_maturity["1년"].current == Decimal("3.477")
    assert by_maturity["1년"].previous == Decimal("3.453")
    assert by_maturity["1년"].change_bp == Decimal("2.400")

    assert by_maturity["3년"].current == Decimal("4.080")
    assert by_maturity["3년"].previous == Decimal("4.012")
    assert by_maturity["3년"].change_bp == Decimal("6.800")

    assert by_maturity["5년"].current == Decimal("4.288")
    assert by_maturity["5년"].previous == Decimal("4.207")
    assert by_maturity["5년"].change_bp == Decimal("8.100")

    assert by_maturity["1년"].source_date == "2026-06-01"
    assert by_maturity["1년"].previous_source_date == "2026-05-29"