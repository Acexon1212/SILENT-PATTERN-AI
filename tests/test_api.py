import sys
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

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

def test_scan_rejects_cross_provider_timeframe_confluence():
    expected = "BiQuote"
    assert api_main.archive_provider_matches(
        [SimpleNamespace(provider="BiQuote", feed="EURUSD")],
        expected,
    )
    assert not api_main.archive_provider_matches(
        [SimpleNamespace(provider="Kraken", feed="BTCUSDT")],
        expected,
    )
    assert not api_main.archive_provider_matches(
        [
            SimpleNamespace(provider="BiQuote", feed="EURUSD"),
            SimpleNamespace(provider="Kraken", feed="EURUSD"),
        ],
        expected,
    )
    assert not api_main.archive_provider_matches([], expected)
