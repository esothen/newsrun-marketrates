from datetime import date
from decimal import Decimal
from pathlib import Path

from newsrun_rates.clients.kofia_bond_quotes_client import KofiaFinalQuoteClient


FIXTURE_DIR = Path(__file__).parent / "fixtures"


def test_kofia_final_quote_client_fetch_for_date_uses_fixture_and_saves_raw(
    monkeypatch,
    tmp_path,
):
    xml_text = (
        FIXTURE_DIR / "kofia_final_quote_listDay_20260602.xml"
    ).read_text(encoding="utf-8")

    client = KofiaFinalQuoteClient(raw_dir=tmp_path)

    def fake_establish_session():
        return None

    def fake_fetch_xml(source_date: date) -> str:
        assert source_date == date(2026, 6, 2)
        return xml_text

    monkeypatch.setattr(client, "establish_session", fake_establish_session)
    monkeypatch.setattr(client, "fetch_xml", fake_fetch_xml)

    results, _ = client.fetch_for_date(date(2026, 6, 2))

    assert set(results) == {"3000", "3007", "3013", "3009"}

    assert results["3000"].current == Decimal("3.773")
    assert results["3007"].current == Decimal("3.969")
    assert results["3013"].current == Decimal("4.135")
    assert results["3009"].current == Decimal("4.397")

    saved = tmp_path / "20260602" / "kofia_final_quote_listDay_20260602.xml"
    assert saved.exists()
    assert saved.read_text(encoding="utf-8") == xml_text