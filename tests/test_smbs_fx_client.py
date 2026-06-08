from datetime import date
from decimal import Decimal

from newsrun_rates.clients.smbs_fx_client import SmbsClient


def test_smbs_client_fetch_for_date_uses_flash_and_saves_raw(monkeypatch, tmp_path):
    flash_text = (
        "?test0=test&amp;updown=0&amp;"
        "USD=1,515.60&amp;updown1=0&amp;&amp;diff1=4.3&amp;"
        "JPY=947.55&amp;updown2=0&amp;&amp;diff2=.92&amp;"
        "EUR=1,758.70&amp;updown3=0&amp;&amp;diff3=.23&amp;"
        "CNH=224.45&amp;updown9=0&amp;&amp;diff9=.45&amp;"
        "loading=ok&amp;"
    )

    client = SmbsClient(raw_dir=tmp_path)

    def fake_fetch_flash(source_date: date) -> str:
        assert source_date == date(2026, 6, 4)
        return flash_text

    monkeypatch.setattr(client, "fetch_flash", fake_fetch_flash)

    results, _ = client.fetch_for_date(date(2026, 6, 4))

    assert set(results) == {"USD", "CNH", "JPY", "EUR"}

    assert results["USD"].current == Decimal("1515.60")
    assert results["USD"].previous == Decimal("1511.30")
    assert results["USD"].change_value == Decimal("4.3")

    assert results["CNH"].current == Decimal("224.45")
    assert results["CNH"].previous == Decimal("224.00")
    assert results["CNH"].change_value == Decimal("0.45")

    saved = tmp_path / "20260604" / "smbs_today_flash_20260604.txt"
    assert saved.exists()
    assert saved.read_text(encoding="utf-8") == flash_text