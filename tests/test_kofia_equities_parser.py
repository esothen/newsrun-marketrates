from decimal import Decimal

from newsrun_rates.parsers.kofia_equities_parser import parse_freesis_market_panel


def test_parse_freesis_market_panel_js_indexlist():
    raw = """
    var indexlist={
      idx11:'8639.41',
      idx11_f:'-162.08',
      idx12:'1049.73',
      idx12_f:'23.7',
      idx13:'1379.56',
      idx13_f:'-27.67',
      idx15:'1328.27',
      idx15_f:'0.0'
    };
    """

    result = parse_freesis_market_panel(raw)

    assert result["kospi"]["label"] == "KOSPI"
    assert result["kospi"]["current"] == Decimal("8639.41")
    assert result["kospi"]["point_change"] == Decimal("-162.08")
    assert result["kospi"]["previous"] == Decimal("8801.49")
    assert result["kospi"]["pct_change"] == Decimal("-1.84")

    assert result["kosdaq"]["label"] == "KOSDAQ"
    assert result["kosdaq"]["current"] == Decimal("1049.73")
    assert result["kosdaq"]["point_change"] == Decimal("23.7")
    assert result["kosdaq"]["previous"] == Decimal("1026.03")
    assert result["kosdaq"]["pct_change"] == Decimal("2.31")