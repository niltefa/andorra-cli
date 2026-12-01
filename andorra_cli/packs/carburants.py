"""Carburants pack — official Andorran fuel prices.

Andorra's cheap fuel is a national draw, and the Govern actually publishes the
prices openly: the Oficina de l'Energia i del Canvi Climàtic runs a price registry
where stations report their pump prices, served from the same open ArcGIS
(``sig.govern.ad``) the :mod:`estadistica` pack already uses for station locations.
The current-prices layer (``…/CARBURANTS/FeatureServer/1``) carries one row per
station and fuel type with its ``PREU``. This pack reads it and answers "what does
each fuel cost and where is it cheapest" — official data, no scraping, no invention.
"""
from __future__ import annotations

from ..core import http
from . import estadistica

#: Current reference-prices layer (Govern · Oficina de l'Energia), on sig.govern.ad.
PRICES_LAYER = (
    "https://sig.govern.ad/server/rest/services/CARBURANTS/CARBURANTS/FeatureServer/1"
)

#: Official fuel-type name → short code used for grouping and filtering.
FUEL_CODES: dict[str, str] = {
    "Gasolina sense plom 95 octans": "SP95",
    "Gasolina sense plom 98 octans": "SP98",
    "Gasoil de locomoció": "Gasoil",
    "Gasoil de locomoció millorat": "Gasoil+",
    "Gasoil de calefacció domicili": "Calefacció domicili",
    "Gasoil calefacció botiga": "Calefacció botiga",
    "GLP": "GLP",
    "AdBlue": "AdBlue",
}

_OUT_FIELDS = "NOM,Marca_importador,Denominacio_distribuidor,Parroquia,Tipus_carburant,PREU"


def _code(tipus: str) -> str:
    """Short code for an official fuel-type name (falls back to the name itself)."""
    return FUEL_CODES.get(tipus, tipus)


def parse(features: list[dict]) -> list[dict]:
    """Turn ArcGIS price features into plain dicts (priced, sorted cheapest first)."""
    out: list[dict] = []
    for feature in features:
        attrs = feature.get("attributes", {})
        preu = attrs.get("PREU")
        if preu is None:
            continue
        tipus = (attrs.get("Tipus_carburant") or "").strip()
        lat, lon = estadistica._centroid(feature.get("geometry"))
        out.append(
            {
                "estacio": (attrs.get("NOM") or "").strip(),
                "marca": (attrs.get("Marca_importador") or "").strip() or None,
                "distribuidor": (attrs.get("Denominacio_distribuidor") or "").strip() or None,
                "parroquia": (attrs.get("Parroquia") or "").strip() or None,
                "carburant": tipus,
                "codi": _code(tipus),
                "preu": round(float(preu), 3),
                "lat": lat,
                "lon": lon,
            }
        )
    out.sort(key=lambda r: (r["codi"], r["preu"]))
    return out


def fetch(*, client: http.HttpClient | None = None, limit: int = 400) -> list[dict]:
    """All current station fuel prices from the Govern's registry."""
    feats = estadistica.features(
        PRICES_LAYER, client=client, out_fields=_OUT_FIELDS, limit=limit
    )
    return parse(feats)


def filtra(
    rows: list[dict],
    *,
    carburant: str | None = None,
    parish: str | None = None,
    marca: str | None = None,
) -> list[dict]:
    """Filter parsed price rows by fuel (code or name), parish and/or brand. Pure."""
    if carburant:
        what = carburant.lower()
        rows = [r for r in rows if what in r["codi"].lower() or what in r["carburant"].lower()]
    if parish:
        where = parish.lower()
        rows = [r for r in rows if r["parroquia"] and where in r["parroquia"].lower()]
    if marca:
        brand = marca.lower()
        rows = [r for r in rows if r["marca"] and brand in r["marca"].lower()]
    return rows


def resum(rows: list[dict]) -> list[dict]:
    """Cheapest station per fuel code, ordered by code (pure)."""
    best: dict[str, dict] = {}
    for row in rows:
        code = row["codi"]
        if code not in best or row["preu"] < best[code]["preu"]:
            best[code] = row
    return sorted(best.values(), key=lambda r: r["codi"])
