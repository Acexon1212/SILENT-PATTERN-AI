import sys
from importlib import import_module
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
api_main = import_module("main")
client = TestClient(api_main.app)


def test_health_endpoint_reports_service_identity():
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["service"] == "silent-pattern-ai-api"


def test_scan_requires_authenticated_supabase_session():
    response = client.post(
        "/v1/scan",
        json={"symbol": "EURUSD", "timeframe": "1h"},
    )
    assert response.status_code == 401


def test_timeframe_staleness_windows_are_explicit():
    assert api_main.timeframe_seconds("15m") == 900
    assert api_main.timeframe_seconds("4h") == 14400
    assert api_main.timeframe_seconds("1d") == 86400



def test_scan_request_accepts_historical_as_of_timestamp():
    request = api_main.ScanRequest(
        symbol="BTCUSDT",
        timeframe="1m",
        as_of="2026-12-15T12:30:00Z",
    )
    assert request.as_of is not None
    assert request.as_of.isoformat().startswith("2026-12-15T12:30:00")
