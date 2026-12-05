"""Energia pack — FEDA electricity service (live power-outage warnings).

FEDA (Forces Elèctriques d'Andorra) is the national electricity utility. Its
public *oficina virtual* exposes the current outage/incident notices as JSON, so
a resident can check live whether there's a power cut. Only the public
``GetGeneralWarningOutage`` endpoint is read (read-only, on demand); the detailed
outage endpoints require a customer login and are not used. Nothing is invented:
the notices are passed through as FEDA publishes them, and an empty list means
FEDA is not reporting any warning right now.
"""
from __future__ import annotations

from ..core import http

#: FEDA's public outage-warning endpoint (returns a JSON list; [] when none).
API_AVISOS = "https://www.feda.ad/oficina-virtual/api/GetGeneralWarningOutage?format=json"

#: Human page with the scheduled-outage information.
TALLS_PAGE = "https://www.feda.ad/energia-i-meteo/talls-programats"


def parse_avisos(payload) -> list[dict]:
    """Keep the dict notices from a FEDA warning payload (pure, tolerant)."""
    if not isinstance(payload, list):
        return []
    return [item for item in payload if isinstance(item, dict)]


def talls(*, client: http.HttpClient | None = None) -> dict:
    """Current FEDA electricity outage/incident warnings, fetched live.

    ``avisos`` is the list of notices FEDA is publishing right now (empty when
    there are none); ``actius`` is how many. Never raises on a fetch error — it
    returns an empty list and the official page to check.
    """
    client = client or http.default_client
    try:
        avisos = parse_avisos(client.get_json(API_AVISOS))
    except http.HttpError:
        # FEDA unreachable: NOT the same as "no power cut". Flag it honestly so the
        # caller doesn't read an empty list as a reassuring "tot va bé".
        return {
            "avisos": [],
            "actius": 0,
            "disponible": False,
            "pagina": TALLS_PAGE,
            "nota": (
                "No he pogut comprovar els avisos de FEDA ara mateix; "
                "consulta la pàgina oficial dels talls programats."
            ),
            "font": "FEDA · Forces Elèctriques d'Andorra (oficina virtual, en viu)",
        }
    return {
        "avisos": avisos,
        "actius": len(avisos),
        "disponible": True,
        "pagina": TALLS_PAGE,
        "nota": (
            "Avisos de tall/avaria elèctrica que FEDA publica ara mateix."
            if avisos
            else "FEDA no publica cap avís de tall ara mateix; a la pàgina hi ha els talls programats."
        ),
        "font": "FEDA · Forces Elèctriques d'Andorra (oficina virtual, en viu)",
    }
