"""Edificabilitat pack — reverse-geocode a point to its buildability parcel.

Andorra has no open property cadastre (ownership parcels are not public), but the
Govern publishes the open "Edificabilitat" map service on ``sig.govern.ad``: the
buildability zoning, derived from geological risk, as polygons per locality. Each
parcel carries a buildability code (``A``, ``B2``, ``C1``…), the governing geological
risk, and links to the official legend and study PDF — no personal data. This pack
reverse-geocodes a point to the parcel(s) it falls in, using the map service's
``identify`` operation (one request across every locality layer).
"""
from __future__ import annotations

import json
from urllib.parse import quote

from ..core import http

MAPSERVER = "https://sig.govern.ad/server/rest/services/IDE/Edificabilitat/MapServer"


def _clean(value) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def _zona(layer_name: str | None) -> str | None:
    """The locality from a layer name like ``Edificabilitat - Sant Julià``."""
    if not layer_name:
        return None
    return _clean(layer_name.split(" - ", 1)[-1])


def identify_url(lat: float, lon: float, *, tolerance: int = 3) -> str:
    """Identify URL for every layer at a point (a small extent frames the pixel tolerance)."""
    geom = quote(json.dumps({"x": lon, "y": lat, "spatialReference": {"wkid": 4326}}))
    d = 0.01
    extent = f"{lon - d},{lat - d},{lon + d},{lat + d}"
    return (
        f"{MAPSERVER}/identify?geometry={geom}&geometryType=esriGeometryPoint&sr=4326"
        f"&layers=all&tolerance={int(tolerance)}&mapExtent={extent}"
        f"&imageDisplay=800,800,96&returnGeometry=false&f=json"
    )


def parse_parcelles(payload: dict) -> list[dict]:
    """Buildability parcels from an identify payload (pure function).

    Keeps only the buildability polygons (those with a ``codi``); each item is
    ``{zona, codi, risc, estudi, llegenda}``.
    """
    rows: list[dict] = []
    for result in payload.get("results", []) or []:
        attrs = result.get("attributes") or {}
        codi = _clean(attrs.get("codi"))
        if not codi:
            continue
        rows.append(
            {
                "zona": _zona(result.get("layerName")),
                "codi": codi,
                "risc": _clean(attrs.get("Risc")),
                "estudi": _clean(attrs.get("Estudi")),
                "llegenda": _clean(attrs.get("Llegenda")),
            }
        )
    return rows


def parcella(
    lat: float, lon: float, *, client: http.HttpClient | None = None
) -> dict:
    """Reverse-geocode a point to its buildability parcel(s) (Edificabilitat).

    Returns the buildability code and governing geological risk at the point, plus the
    official study/legend links. Coverage is limited to the localities with a study, so a
    point outside them returns none. No ownership data — the property cadastre is not public.
    """
    client = client or http.default_client
    rows = parse_parcelles(client.get_json(identify_url(lat, lon)))
    return {
        "count": len(rows),
        "lat": lat,
        "lon": lon,
        "parcelles": rows,
        "font": "Govern d'Andorra · dades obertes (Edificabilitat, IDE)",
        "nota": (
            "Parcel·la d'edificabilitat al punt: codi oficial de constructibilitat segons "
            "el risc geològic, amb l'estudi i la llegenda oficials. El significat exacte del "
            "codi és a la llegenda/estudi; mai s'inventa. Sense dades de propietat (el cadastre "
            "de titularitat no és públic)."
            if rows
            else "No hi ha dades d'edificabilitat en aquest punt (fora de les zones amb estudi). "
            "No s'inventa cap classificació."
        ),
    }
