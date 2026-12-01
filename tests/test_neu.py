from __future__ import annotations

from andorra_cli.packs import neu
from tests.conftest import FakeClient

PAYLOAD = {
    "current": {
        "time": "2026-11-26T08:00",
        "temperature_2m": -6.6,
        "snowfall": 2.0,
        "snow_depth": 0.04,
        "freezing_level_height": 1930.0,
        "weather_code": 71,
    },
    "daily": {
        "time": ["2026-11-26", "2026-11-27"],
        "snowfall_sum": [2.0, 0.0],
        "temperature_2m_max": [-3.0, -1.0],
        "temperature_2m_min": [-8.0, -6.0],
        "weather_code": [71, 0],
    },
}


def test_to_float_valid_and_invalid():
    assert neu._to_float("3.5") == 3.5
    assert neu._to_float(None) is None
    assert neu._to_float("x") is None


def test_resolve_known_place():
    assert neu.resolve("Pas de la Casa") == neu.LLOCS["pas de la casa"]
    assert neu.resolve("grau roig") == neu.LLOCS["grau roig"]


def test_resolve_unknown_and_none_default():
    assert neu.resolve("Narnia") == neu.DEFAULT
    assert neu.resolve(None) == neu.DEFAULT
    assert neu.DEFAULT == neu.LLOCS["andorra la vella"]


def test_build_url_contains_snow_fields():
    url = neu.build_url(42.54, 1.73)
    assert url.startswith(neu.OPEN_METEO_URL + "?")
    assert "latitude=42.54" in url and "longitude=1.73" in url
    assert "freezing_level_height" in url and "snow_depth" in url
    assert "snowfall_sum" in url
    assert "timezone=Europe%2FAndorra" in url


def test_parse_with_altitude_snowing():
    data = neu.parse(PAYLOAD, altitude=2050)
    cur = data["current"]
    assert cur["temp"] == -6.6
    assert cur["snowfall_cm"] == 2.0
    assert cur["snow_depth_cm"] == 4.0  # 0.04 m → 4 cm
    assert cur["cota_neu"] == 1930.0
    assert cur["altitud"] == 2050
    assert cur["neva"] is True  # freezing level below altitude
    assert cur["description"] == "Neu feble"
    assert len(data["days"]) == 2
    assert data["days"][0]["snowfall_cm"] == 2.0
    assert data["days"][1]["description"] == "Clar"


def test_parse_not_snowing_when_freezing_above_altitude():
    payload = {"current": {"freezing_level_height": 2500.0}}
    cur = neu.parse(payload, altitude=1023)["current"]
    assert cur["neva"] is False


def test_parse_without_altitude_omits_neva():
    cur = neu.parse(PAYLOAD)["current"]
    assert cur["altitud"] is None
    assert "neva" not in cur


def test_parse_missing_everything_is_safe():
    data = neu.parse({}, altitude=1500)
    cur = data["current"]
    assert cur["snow_depth_cm"] is None and cur["cota_neu"] is None
    assert "neva" not in cur  # freezing level unknown → no claim
    assert data["days"] == []


def test_parse_ragged_daily_lists():
    payload = {"daily": {"time": ["2026-11-26", "2026-11-27"], "snowfall_sum": [1.0]}}
    days = neu.parse(payload)["days"]
    assert days[0]["snowfall_cm"] == 1.0
    assert days[1]["snowfall_cm"] is None
    assert days[1]["temp_max"] is None and days[1]["code"] is None


def test_meteo_muntanya_named_place_sets_altitude():
    data = neu.meteo_muntanya(place="Pas de la Casa", client=FakeClient(payload=PAYLOAD))
    assert data["current"]["altitud"] == 2050
    assert data["current"]["neva"] is True


def test_meteo_muntanya_explicit_coords_no_altitude():
    data = neu.meteo_muntanya(lat=42.6, lon=1.6, client=FakeClient(payload=PAYLOAD))
    assert data["current"]["altitud"] is None
    assert "neva" not in data["current"]
