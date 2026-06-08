import json
from decimal import Decimal
from pathlib import Path

import pytest

from newsrun_rates.parsers.data_go_kr_equities_parser import parse_data_go_kr_equities


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "data_go_kr_equities_20260602.json"


@pytest.fixture
def sample_data():
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_parses_kospi(sample_data):
    result = parse_data_go_kr_equities(sample_data)

    assert "kospi" in result
    kospi = result["kospi"]
    assert kospi["label"] == "코스피"
    assert kospi["current"] == Decimal("2642.36")
    assert kospi["point_change"] == Decimal("-12.34")
    assert kospi["pct_change"] == Decimal("-0.46")
    # previous = clpr - vs = 2642.36 - (-12.34) = 2654.70
    assert kospi["previous"] == Decimal("2654.70")
    assert kospi["base_date"] == "20260602"


def test_parses_kosdaq(sample_data):
    result = parse_data_go_kr_equities(sample_data)

    assert "kosdaq" in result
    kosdaq = result["kosdaq"]
    assert kosdaq["label"] == "코스닥"
    assert kosdaq["current"] == Decimal("742.15")
    assert kosdaq["point_change"] == Decimal("8.23")
    assert kosdaq["pct_change"] == Decimal("1.12")
    assert kosdaq["previous"] == Decimal("733.92")
    assert kosdaq["base_date"] == "20260602"


def test_ignores_non_target_indices(sample_data):
    result = parse_data_go_kr_equities(sample_data)

    assert "코스피 200" not in result
    assert len(result) == 2


def test_api_error_raises():
    error_response = {
        "response": {
            "header": {"resultCode": "99", "resultMsg": "SERVICE ERROR"},
            "body": {"items": {"item": []}},
        }
    }

    with pytest.raises(ValueError, match="data.go.kr API error 99"):
        parse_data_go_kr_equities(error_response)


def test_single_item_returned_as_dict(sample_data):
    # API can return a single dict instead of list when only one match.
    data = {
        "response": {
            "header": {"resultCode": "00", "resultMsg": "NORMAL SERVICE."},
            "body": {
                "items": {
                    "item": {
                        "basDt": "20260602",
                        "idxNm": "코스피",
                        "clpr": "2642.36",
                        "vs": "-12.34",
                        "fltRt": "-0.46",
                    }
                }
            },
        }
    }

    result = parse_data_go_kr_equities(data)

    assert "kospi" in result
    assert "kosdaq" not in result
