import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from newsrun_rates.clients.data_go_kr_equities_client import DataGoKrEquitiesClient


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "data_go_kr_equities_20260602.json"
REPORT_DATE = date(2026, 6, 2)
NOW = datetime(2026, 6, 8, 10, 0, 0)


@pytest.fixture
def sample_json():
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


@pytest.fixture
def client(tmp_path):
    return DataGoKrEquitiesClient(service_key="test-service-key", raw_dir=str(tmp_path))


def _make_mock_response(data: dict, status_code: int = 200) -> MagicMock:
    mock = MagicMock()
    mock.status_code = status_code
    mock.content = json.dumps(data).encode()
    mock.json.return_value = data
    mock.raise_for_status = MagicMock()
    return mock


def test_get_equity_index_run_result_returns_two_rows(client, sample_json, tmp_path):
    with patch("requests.get", return_value=_make_mock_response(sample_json)):
        result = client.get_equity_index_run_result(report_date=REPORT_DATE, now=NOW)

    assert len(result.rows) == 2
    assert len(result.audit_entries) == 1


def test_kospi_row_values(client, sample_json):
    with patch("requests.get", return_value=_make_mock_response(sample_json)):
        result = client.get_equity_index_run_result(report_date=REPORT_DATE, now=NOW)

    kospi = next(r for r in result.rows if r.item_code == "kospi")
    assert kospi.display_name == "KOSPI"
    assert kospi.value == pytest.approx(2642.36)
    assert kospi.previous_value == pytest.approx(2654.70)
    assert kospi.change_value == pytest.approx(-0.0046)
    assert kospi.change_display == "-0.46%"
    assert kospi.source_date == "2026-06-02"
    assert kospi.report_date == "2026-06-02"
    assert kospi.unit == "index"
    assert kospi.status == "OK"
    assert kospi.source_name == "data.go.kr 금융위원회_지수시세정보"


def test_kosdaq_row_values(client, sample_json):
    with patch("requests.get", return_value=_make_mock_response(sample_json)):
        result = client.get_equity_index_run_result(report_date=REPORT_DATE, now=NOW)

    kosdaq = next(r for r in result.rows if r.item_code == "kosdaq")
    assert kosdaq.value == pytest.approx(742.15)
    assert kosdaq.previous_value == pytest.approx(733.92)
    assert kosdaq.change_value == pytest.approx(0.0112)
    assert kosdaq.change_display == "+1.12%"
    assert kosdaq.status == "OK"


def test_audit_entry_omits_service_key(client, sample_json):
    with patch("requests.get", return_value=_make_mock_response(sample_json)):
        result = client.get_equity_index_run_result(report_date=REPORT_DATE, now=NOW)

    audit = result.audit_entries[0]
    assert audit.source_name == "data.go.kr 금융위원회_지수시세정보"
    assert "test-service-key" not in (audit.request_params or "")
    assert audit.records_found == 2
    assert audit.status == "OK"


def test_raw_snapshot_saved(client, sample_json, tmp_path):
    with patch("requests.get", return_value=_make_mock_response(sample_json)):
        result = client.get_equity_index_run_result(report_date=REPORT_DATE, now=NOW)

    snapshot_path = Path(result.rows[0].raw_snapshot_path)
    assert snapshot_path.exists()
    assert snapshot_path.suffix == ".json"


def test_missing_key_raises():
    with patch.dict("os.environ", {}, clear=True):
        with patch("os.getenv", return_value=None):
            with pytest.raises(ValueError, match="DATA_GO_KR_SERVICE_KEY"):
                DataGoKrEquitiesClient(service_key=None)
