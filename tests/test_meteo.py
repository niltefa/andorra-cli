from __future__ import annotations

import pytest

from andorra_cli.packs import meteo
from tests.conftest import FakeClient


def test_access_denied_raises():
    with pytest.raises(meteo.MeteoAccessError):
        meteo.parse_forecast({"success": False, "error": "Acces denied"})


def test_access_denied_default_message():
    with pytest.raises(meteo.MeteoAccessError):
        meteo.parse_forecast({"success": False})


def test_parse_list_result():
    payload = {
        "success": True,
        "result": [
            {"date": "2026-11-24", "tempMin": "2", "tempMax": "9", "sky": "núvol"},
        ],
    }
    forecasts = meteo.parse_forecast(payload)
    assert forecasts[0].temp_min == 2.0 and forecasts[0].temp_max == 9.0
    assert forecasts[0].day == "2026-11-24"


def test_parse_dict_result_and_bad_temp():
    payload = {"success": True, "result": {"days": [{"day": "avui", "tempMin": "x", "state": "sol"}]}}
    forecasts = meteo.parse_forecast(payload)
    assert forecasts[0].temp_min is None
    assert forecasts[0].sky == "sol"


def test_parse_dict_without_days_wraps_single():
    payload = {"success": True, "result": {"date": "avui", "tempMax": "7"}}
    forecasts = meteo.parse_forecast(payload)
    assert len(forecasts) == 1 and forecasts[0].temp_max == 7.0


def test_parse_empty_result():
    assert meteo.parse_forecast({"success": True}) == []


def test_forecast_uses_client():
    client = FakeClient(payload={"success": True, "result": [{"date": "d"}]})
    out = meteo.forecast(client=client)
    assert out[0].to_dict()["day"] == "d"


# ----------------------------------------- live station observations ---
from andorra_cli import tools  # noqa: E402

TEMP = [
    ["7993", "<span>(1876m)<br>30/11/2026</span><br>19:12 (UTC) - 20:12", "Pal", "css", "4.0ºC", "/g", "True"],
    ["90000200", "<span>(1200m)<br>30/11/2026</span> no-time", "Ràdio Andorra", "css", "-0.4ºC", "/g", "True"],
    ["bad"],  # malformed short row -> skipped
    "nope",   # not a list -> skipped
]
HUM = [["7993", "t", "Pal", "c", "59%", "g", "True"], ["short"]]
WIND = [
    ["90000200", "t", "Ràdio Andorra", "c", "118º | 0.9m/s", "g", "True"],
    ["7993", "t", "Pal", "c", "", "g", "True"],  # empty wind -> None
]


def test_obs_helpers():
    assert meteo._first_number("4.0ºC") == 4.0
    assert meteo._first_number("-0.4ºC") == -0.4
    assert meteo._first_number("59%") == 59.0
    assert meteo._first_number("") is None and meteo._first_number("abc") is None
    assert meteo._altitud("(1876m)") == 1876 and meteo._altitud("x") is None
    assert meteo._hora("19:12 (UTC)") == "19:12 (UTC)" and meteo._hora("x") is None
    assert meteo.obs_url(0).endswith("pestanya=0")


def test_parse_estacions_merges_and_sorts():
    st = meteo.parse_estacions(TEMP, HUM, WIND)
    assert [s.nom for s in st] == ["Pal", "Ràdio Andorra"]  # highest altitude first
    pal = st[0]
    assert pal.temperatura_c == 4.0 and pal.humitat_pct == 59 and pal.vent is None
    assert pal.altitud_m == 1876 and pal.hora_utc == "19:12 (UTC)"
    radio = st[1]
    assert radio.temperatura_c == -0.4 and radio.humitat_pct is None
    assert radio.vent == "118º | 0.9m/s" and radio.hora_utc is None
    assert radio.to_dict()["altitud_m"] == 1200


def test_estacions_and_tool_via_client():
    client = FakeClient(jsons={"pestanya=0": TEMP, "pestanya=6": HUM, "pestanya=4": WIND})
    st = meteo.estacions(client=client)
    assert st[0].nom == "Pal"
    out = tools.meteo_estacions(client=FakeClient(jsons={"pestanya=0": TEMP, "pestanya=6": HUM, "pestanya=4": WIND}))
    assert out[0]["nom"] == "Pal" and out[0]["temperatura_c"] == 4.0
