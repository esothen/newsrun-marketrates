import json
from decimal import Decimal
from pathlib import Path

import pytest

from newsrun_rates.clients.fred_client import (
    FredClient,
    FredRateResult,
    parse_fred_observations,
)


FIXTURE_DIR = Path(__file__).parent / "fixtures"


def test_parse_fred_observations_skips_missing_values():
    payload = json.loads(
        (FIXTURE_DIR / "fred_dgs_sample.json").read_text(encoding="utf-8")
    )

    current_date, current, previous_date, previous = parse_fred_observations(payload)

    assert current_date == "2026-06-02"
    assert current == Decimal("3.91")
    assert previous_date == "2026-06-01"
    assert previous == Decimal("3.88")


def test_parse_fred_observations_requires_two_valid_values():
    payload = {
        "observations": [
            {"date": "2026-06-03", "value": "."},
            {"date": "2026-06-02", "value": "3.91"},
        ]
    }

    with pytest.raises(ValueError, match="at least two non-missing"):
        parse_fred_observations(payload)


def test_fetch_series_uses_api_and_computes_bp(monkeypatch):
    payload = {
        "observations": [
            {"date": "2026-06-02", "value": "3.91"},
            {"date": "2026-06-01", "value": "3.88"},
        ]
    }

    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return payload

    def fake_get(url, params, timeout):
        captured["url"] = url
        captured["params"] = params
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr("newsrun_rates.clients.fred_client.requests.get", fake_get)

    client = FredClient(api_key="fake-key")
    result = client.fetch_series("DGS3")

    assert isinstance(result, FredRateResult)
    assert result.series_id == "DGS3"
    assert result.current_date == "2026-06-02"
    assert result.current == Decimal("3.91")
    assert result.previous_date == "2026-06-01"
    assert result.previous == Decimal("3.88")
    assert result.change_bp == Decimal("3.00")

    assert captured["params"]["series_id"] == "DGS3"
    assert captured["params"]["api_key"] == "fake-key"
    assert captured["params"]["file_type"] == "json"
    assert captured["params"]["sort_order"] == "desc"


def test_fetch_treasuries_fetches_three_series(monkeypatch):
    client = FredClient(api_key="fake-key")

    called = []

    def fake_fetch_series(series_id, report_date=None, limit=20):
        called.append(series_id)
        return FredRateResult(
            series_id=series_id,
            current_date="2026-06-02",
            current=Decimal("3.91"),
            previous_date="2026-06-01",
            previous=Decimal("3.88"),
            change_bp=Decimal("3.00"),
        )

    monkeypatch.setattr(client, "fetch_series", fake_fetch_series)

    results = client.fetch_treasuries()

    assert called == ["DGS3", "DGS5", "DGS10"]
    assert len(results) == 3