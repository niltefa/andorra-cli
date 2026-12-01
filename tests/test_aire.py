from __future__ import annotations

from andorra_cli.packs import aire
from tests.conftest import FakeClient

PAYLOAD = {
    "current": {
        "time": "2026-11-25T21:00",
        "european_aqi": 18,
        "pm2_5": 1.0,
        "pm10": 1.1,
        "nitrogen_dioxide": 2.1,
        "ozone": 55.0,
        "sulphur_dioxide": 0.0,
        "carbon_monoxide": 139.0,
        "uv_index": 0.0,
    }
}


def test_band_covers_every_level():
    assert aire._band(None)[0] == "Desconeguda"
    assert aire._band(10)[0] == "Bona"
    assert aire._band(30)[0] == "Raonable"
    assert aire._band(50)[0] == "Moderada"
    assert aire._band(70)[0] == "Pobra"
    assert aire._band(90)[0] == "Molt pobra"
    assert aire._band(150) == aire.AQI_EXTREME
    # each band also returns a non-empty advice string
    assert aire._band(10)[1]


def test_resolve_known_unknown_and_none():
    name, coords = aire._resolve("Encamp")
    assert name == "Encamp" and coords == aire.PLACES["encamp"]
    # unknown place → default Andorra la Vella
    assert aire._resolve("Narnia") == ("Andorra la Vella", aire.DEFAULT_COORDS)
    assert aire._resolve(None) == ("Andorra la Vella", aire.DEFAULT_COORDS)


def test_build_url_contains_fields_and_coords():
    url = aire.build_url((42.5, 1.52))
    assert url.startswith(aire.AIR_QUALITY_URL + "?")
    assert "latitude=42.5" in url and "longitude=1.52" in url
    assert "european_aqi" in url and "uv_index" in url
    assert "timezone=Europe%2FAndorra" in url


def test_parse_normalizes():
    data = aire.parse(PAYLOAD)
    assert data["aqi"] == 18 and data["nivell"] == "Bona"
    assert data["pm2_5"] == 1.0 and data["o3"] == 55.0 and data["co"] == 139.0
    assert data["uv"] == 0.0 and data["hora"] == "2026-11-25T21:00"
    assert data["font"] == "Open-Meteo (CAMS)"


def test_parse_missing_current_is_safe():
    data = aire.parse({})
    assert data["aqi"] is None and data["nivell"] == "Desconeguda"
    assert data["pm2_5"] is None and data["uv"] is None


def test_qualitat_aire_default_place():
    data = aire.qualitat_aire(client=FakeClient(payload=PAYLOAD))
    assert data["lloc"] == "Andorra la Vella"
    assert data["coords"] == {"lat": aire.DEFAULT_COORDS[0], "lon": aire.DEFAULT_COORDS[1]}
    assert data["aqi"] == 18


def test_qualitat_aire_named_place():
    data = aire.qualitat_aire("Ordino", client=FakeClient(payload=PAYLOAD))
    assert data["lloc"] == "Ordino"
    assert data["coords"]["lat"] == aire.PLACES["ordino"][0]


def test_qualitat_aire_explicit_coords():
    data = aire.qualitat_aire(coords=(42.6, 1.6), client=FakeClient(payload=PAYLOAD))
    assert data["lloc"] == "Andorra"
    assert data["coords"] == {"lat": 42.6, "lon": 1.6}


# --- pollen ---

POLLEN_PAYLOAD = {
    "current": {
        "time": "2026-05-01T12:00",
        "alder_pollen": 0.0,
        "birch_pollen": 7.5,
        "grass_pollen": 42.0,
        "mugwort_pollen": None,
        "olive_pollen": 150.0,
        "ragweed_pollen": 25.0,
    }
}


def test_pollen_level_bands():
    assert aire._pollen_level(None) == "Desconeguda"
    assert aire._pollen_level(0) == "Nul·la"
    assert aire._pollen_level(5) == "Baixa"
    assert aire._pollen_level(20) == "Moderada"
    assert aire._pollen_level(60) == "Alta"
    assert aire._pollen_level(300) == "Molt alta"


def test_build_pollen_url():
    url = aire.build_pollen_url((42.5, 1.52))
    assert url.startswith(aire.AIR_QUALITY_URL + "?")
    assert "grass_pollen" in url and "ragweed_pollen" in url
    assert "latitude=42.5" in url


def test_parse_pollen_skips_missing_and_overall_level():
    data = aire.parse_pollen(POLLEN_PAYLOAD)
    types = [p["tipus"] for p in data["pollens"]]
    assert "mugwort_pollen" not in types  # None skipped
    assert len(data["pollens"]) == 5
    grass = next(p for p in data["pollens"] if p["tipus"] == "grass_pollen")
    assert grass["label"] == "Gramínies" and grass["nivell"] == "Alta"
    # overall level = highest value (olive 150 → Molt alta)
    assert data["nivell"] == "Molt alta"
    assert data["font"] == "Open-Meteo (CAMS)"


def test_parse_pollen_all_missing():
    data = aire.parse_pollen({"current": {}})
    assert data["pollens"] == [] and data["nivell"] == "Desconeguda"


def test_pollen_tool_place_and_coords():
    d = aire.pollen("Encamp", client=FakeClient(payload=POLLEN_PAYLOAD))
    assert d["lloc"] == "Encamp" and d["coords"]["lat"] == aire.PLACES["encamp"][0]
    d2 = aire.pollen(coords=(42.6, 1.6), client=FakeClient(payload=POLLEN_PAYLOAD))
    assert d2["lloc"] == "Andorra" and d2["coords"] == {"lat": 42.6, "lon": 1.6}
