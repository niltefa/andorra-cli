"""Mountain & outdoors pack — Andorra's refuge network.

Built on the Govern's open ArcGIS data (see :mod:`estadistica`). The refuge
registry is a rich dataset: name, type (guarded / unguarded), altitude, capacity,
equipment, the access route and walking time, which GR trails pass by, and a
photo — everything a hiker needs. Coordinates come back in WGS84, so the same
objects drive both chat answers and the Telegram live map.

Other outdoor layers (GR trails, springs, lakes, avalanche zones, car parks) stay
reachable through the generic :func:`estadistica.search` / :func:`estadistica.features`.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import estadistica
from ..core import http

#: The Govern's "Camins i Refugis" hosted service (refuges + the GR trail layers).
CAMINS_SERVICE = "https://sig.govern.ad/server/rest/services/Hosted/Camins_i_Refugis_WFL1/FeatureServer"
#: Refuge point layer (layer 0 of the service above).
REFUGIS_LAYER = f"{CAMINS_SERVICE}/0"
#: (layer id, fallback label) for each long-distance GR trail layer.
GR_LAYERS: tuple[tuple[int, str], ...] = (
    (1, "Coronallacs"),
    (2, "GRP — Gran Recorregut del País"),
    (3, "Alta Ruta Pirinenca (HRP)"),
    (4, "GR-11 (dels Pirineus)"),
    (5, "GR-11.10 (variant del GR-11)"),
    (6, "GR-11.1 (variant del GR-11)"),
    (7, "GR Transfronterer"),
    (8, "GR-7"),
)


@dataclass(frozen=True, slots=True)
class Refugi:
    nom: str
    tipus: str
    altitud: int | None
    places: str
    equipament: str
    acces: str
    calendari: str
    gr: str
    situacio: str
    telefon: str
    foto: str
    lat: float | None
    lon: float | None

    def to_dict(self) -> dict:
        return {
            "nom": self.nom,
            "tipus": self.tipus,
            "altitud": self.altitud,
            "places": self.places,
            "equipament": self.equipament,
            "acces": self.acces,
            "calendari": self.calendari,
            "gr": self.gr,
            "situacio": self.situacio,
            "telefon": self.telefon,
            "foto": self.foto,
            "lat": self.lat,
            "lon": self.lon,
        }


def _lonlat(geom) -> tuple[float | None, float | None]:
    """Return (lat, lon) from an ArcGIS point or multipoint geometry, else (None, None)."""
    if not isinstance(geom, dict):
        return (None, None)
    points = geom.get("points")
    if points:
        lon, lat = points[0][0], points[0][1]
        return (lat, lon)
    if "x" in geom and "y" in geom:
        return (geom["y"], geom["x"])
    return (None, None)


def _str(value) -> str:
    return str(value).strip() if value not in (None, " ") else ""


def parse_refugis(feats: list[dict]) -> list[Refugi]:
    """Turn ArcGIS refuge features into :class:`Refugi` objects, sorted by name."""
    out: list[Refugi] = []
    for feature in feats:
        attrs = feature.get("attributes", {}) if isinstance(feature, dict) else {}
        name = _str(attrs.get("nom"))
        if not name:
            continue
        lat, lon = _lonlat(feature.get("geometry"))
        out.append(
            Refugi(
                nom=name,
                tipus=_str(attrs.get("tipus")),
                altitud=attrs.get("altitud"),
                places=_str(attrs.get("places")),
                equipament=_str(attrs.get("equipament")),
                acces=_str(attrs.get("acces")),
                calendari=_str(attrs.get("calendari")),
                gr=_str(attrs.get("gr")),
                situacio=_str(attrs.get("situacio")),
                telefon=_str(attrs.get("telefon")),
                foto=_str(attrs.get("foto")),
                lat=lat,
                lon=lon,
            )
        )
    return sorted(out, key=lambda r: r.nom.lower())


def refugis(*, client: http.HttpClient | None = None, limit: int = 100) -> list[Refugi]:
    """List Andorra's mountain refuges with their full details and coordinates."""
    feats = estadistica.features(REFUGIS_LAYER, client=client, limit=limit)
    return parse_refugis(feats)


def camins_gr(*, client: http.HttpClient | None = None) -> list[dict]:
    """The long-distance GR trails crossing Andorra, with length, climb, grade and time."""
    out: list[dict] = []
    for layer_id, label in GR_LAYERS:
        try:
            rows = estadistica.records(f"{CAMINS_SERVICE}/{layer_id}", client=client, limit=1)
        except http.HttpError:
            continue
        attrs = rows[0] if rows else {}
        out.append(
            {
                "nom": _str(attrs.get("nom")) or label,
                "llargada_km": attrs.get("llargada_k"),
                "desnivell_m": attrs.get("desnivell_"),
                "dificultat": _str(attrs.get("dificultat")),
                "durada": _str(attrs.get("durada")),
            }
        )
    return out
