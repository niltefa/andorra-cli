from __future__ import annotations

from andorra_cli.packs import weather
from tests.conftest import FakeClient

PAYLOAD = {
    "current": {"temperature_2m": 6.5, "weather_code": 3},
    "daily": {
        "time": ["2026-11-24", "2026-11-25"],
        "temperature_2m_max": [10.7],  # shorter than time on purpose
        "temperature_2m_min": [2.0, 1.0],
        "weather_code": [63],
    },
}


def test_build_url_has_params():
    url = weather.build_url(42.5, 1.5)
    assert "latitude=42.5" in url and "timezone=Europe" in url


def test_resolve_coords():
    assert weather.resolve_coords("Encamp") == weather.PLACES["encamp"]
    assert weather.resolve_coords("qualsevol") == weather.DEFAULT_COORDS
    assert weather.resolve_coords(None) == weather.DEFAULT_COORDS


def test_describe():
    assert weather.describe(0) == "Clar"
    assert weather.describe(1234) == "—"
    assert weather.describe(None) == "—"


def test_parse_handles_ragged_and_missing():
    out = weather.parse(PAYLOAD)
    assert out["current"]["temp"] == 6.5 and out["current"]["description"] == "Ennuvolat"
    days = out["days"]
    assert len(days) == 2
    assert days[0]["temp_max"] == 10.7 and days[0]["description"] == "Pluja"
    # second day: code/max missing (ragged) -> None and "—"
    assert days[1]["temp_max"] is None and days[1]["code"] is None and days[1]["description"] == "—"

    empty = weather.parse({})
    assert empty["days"] == [] and empty["current"]["temp"] is None


def test_parse_bad_number_is_none():
    out = weather.parse({"current": {"temperature_2m": "n/a", "weather_code": 0}, "daily": {}})
    assert out["current"]["temp"] is None and out["current"]["description"] == "Clar"


def test_forecast_by_place_and_coords():
    client = FakeClient(payload=PAYLOAD)
    assert weather.forecast(place="encamp", client=client)["current"]["temp"] == 6.5
    assert weather.forecast(lat=42.5, lon=1.5, client=client)["days"]
