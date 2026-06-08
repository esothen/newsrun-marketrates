from decimal import Decimal

from newsrun_rates.clients.kofia_equities_client import to_newsrun_rows


def test_to_newsrun_rows_formats_kospi_kosdaq():
    result = {
        "source_name": "KOFIA FreeSIS indexlist script",
        "source_url": "https://www.kofia.or.kr/index/freesis.do",
        "retrieved_at_kst": "2026-06-04T15:55:00+09:00",
        "source_date": "2026-06-04",
        "raw_snapshot_path": "raw/20260604/kofia_freesis_market_panel_20260604.html",
        "warnings": [],
        "items": {
            "kospi": {
                "label": "KOSPI",
                "current": Decimal("8639.41"),
                "previous": Decimal("8801.49"),
                "point_change": Decimal("-162.08"),
                "pct_change": Decimal("-1.84"),
            },
            "kosdaq": {
                "label": "KOSDAQ",
                "current": Decimal("1049.73"),
                "previous": Decimal("1026.03"),
                "point_change": Decimal("23.7"),
                "pct_change": Decimal("2.31"),
            },
        },
    }

    rows = to_newsrun_rows(result)

    assert rows[0]["section"] == "국내증시 - 한국거래소"
    assert rows[0]["item"] == "KOSPI"
    assert rows[0]["current"] == "8,639.41"
    assert rows[0]["previous"] == "8,801.49"
    assert rows[0]["change"] == "-1.84%"

    assert rows[1]["section"] == "국내증시 - 한국거래소"
    assert rows[1]["item"] == "KOSDAQ"
    assert rows[1]["current"] == "1,049.73"
    assert rows[1]["previous"] == "1,026.03"
    assert rows[1]["change"] == "+2.31%"