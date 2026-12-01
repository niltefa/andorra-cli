"""Departament d'Estadística pack — the Govern's open-data catalogue and data.

The statistics portal (estadistica.ad) is an **ArcGIS Enterprise** site: a
JavaScript single-page app whose data lives in an ArcGIS portal
(``estadistica.ad/portal``) backed by feature services on ``sig.govern.ad``.
The portal's search REST endpoint is open (no key), so this pack exposes two
primitives:

* :func:`search` — query the whole open-data catalogue (≈160 datasets:
  population series, roads, borders, fuel stations, land cover…), returning each
  dataset's title, type and service URL.
* :func:`records` — pull the actual rows of any feature-service layer.

:func:`fuel_stations` is a thin convenience over :func:`records` for the fuel
(benzineres) registry. Everything takes an injectable ``client`` and is pure
apart from that one network call, so the module is fully testable offline.

For clean macro time-series (GDP, population, inflation) the :mod:`stats` pack
(World Bank) is the companion source; this pack is the Govern's own granular data.
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote, urlencode

from ..core import http

#: Open ArcGIS portal search endpoint (anonymous, no key).
PORTAL_SEARCH = "https://www.estadistica.ad/portal/sharing/rest/search"
#: The Govern d'Andorra ArcGIS Enterprise organisation id.
ORG_ID = "0123456789ABCDEF"
#: Fuel-station (benzineres) registry layer on the Govern GIS server.
FUEL_LAYER = "https://sig.govern.ad/server/rest/services/CARBURANTS/CARBURANTS/FeatureServer/0"


@dataclass(frozen=True, slots=True)
class Dataset:
    """One open-data item in the Govern catalogue."""

    title: str
    type: str
    item_id: str
    service_url: str
    snippet: str

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "type": self.type,
            "item_id": self.item_id,
            "service_url": self.service_url,
            "snippet": self.snippet,
        }


def parse_catalog(payload) -> list[Dataset]:
    """Turn an ArcGIS portal search response into :class:`Dataset` objects."""
    results = payload.get("results") if isinstance(payload, dict) else None
    out: list[Dataset] = []
    for item in results or []:
        if not isinstance(item, dict):
            continue
        out.append(
            Dataset(
                title=(item.get("title") or "").strip(),
                type=item.get("type") or "",
                item_id=item.get("id") or "",
                service_url=item.get("url") or "",
                snippet=(item.get("snippet") or "").strip(),
            )
        )
    return out


def search(query: str = "", *, client: http.HttpClient | None = None, size: int = 20) -> list[Dataset]:
    """Search the Govern open-data catalogue (optionally filtered by *query*)."""
    client = client or http.default_client
    q = f"orgid:{ORG_ID}"
    if query and query.strip():
        q += " " + query.strip()
    url = f"{PORTAL_SEARCH}?q={quote(q)}&num={int(size)}&f=json&sortField=title"
    return parse_catalog(client.get_json(url))


def parse_records(payload) -> list[dict]:
    """Extract the attribute rows from an ArcGIS feature-service query response."""
    features = payload.get("features") if isinstance(payload, dict) else None
    return [f.get("attributes", {}) for f in (features or []) if isinstance(f, dict)]


def records(
    layer_url: str,
    *,
    client: http.HttpClient | None = None,
    where: str = "1=1",
    out_fields: str = "*",
    limit: int = 50,
) -> list[dict]:
    """Fetch the attribute rows of one feature-service layer (no geometry)."""
    client = client or http.default_client
    params = urlencode(
        {
            "where": where,
            "outFields": out_fields,
            "resultRecordCount": int(limit),
            "returnGeometry": "false",
            "f": "json",
        }
    )
    url = f"{layer_url.rstrip('/')}/query?{params}"
    return parse_records(client.get_json(url))


def features(
    layer_url: str,
    *,
    client: http.HttpClient | None = None,
    where: str = "1=1",
    out_fields: str = "*",
    limit: int = 100,
) -> list[dict]:
    """Like :func:`records` but keeping geometry, reprojected to WGS84 (lon/lat).

    Returns the raw ArcGIS features (each a ``{"attributes": ..., "geometry": ...}``
    dict), so callers that need to place points on a map get coordinates too.
    """
    client = client or http.default_client
    params = urlencode(
        {
            "where": where,
            "outFields": out_fields,
            "resultRecordCount": int(limit),
            "returnGeometry": "true",
            "outSR": "4326",
            "f": "json",
        }
    )
    payload = client.get_json(f"{layer_url.rstrip('/')}/query?{params}")
    feats = payload.get("features") if isinstance(payload, dict) else None
    return [f for f in (feats or []) if isinstance(f, dict)]


def _centroid(geom) -> tuple[float | None, float | None]:
    """Return (lat, lon) for an ArcGIS point, multipoint or polygon geometry."""
    if not isinstance(geom, dict):
        return (None, None)
    points = geom.get("points")
    if points:
        return (points[0][1], points[0][0])
    rings = geom.get("rings")
    if rings and rings[0]:
        ring = rings[0]
        return (sum(p[1] for p in ring) / len(ring), sum(p[0] for p in ring) / len(ring))
    if "x" in geom and "y" in geom:
        return (geom["y"], geom["x"])
    return (None, None)


def fuel_stations(*, client: http.HttpClient | None = None, limit: int = 100) -> list[dict]:
    """List Andorra's fuel stations (benzineres): products, town, road and coordinates."""
    feats = features(
        FUEL_LAYER,
        client=client,
        out_fields="NOM,NomIPE,DESCRIPCIO,CARRER,Titular",
        limit=limit,
    )
    out: list[dict] = []
    for feature in feats:
        row = feature.get("attributes", {})
        name = (row.get("NomIPE") or row.get("NOM") or "").strip()
        products = [p.strip() for p in (row.get("DESCRIPCIO") or "").split("<br>") if p.strip()]
        lat, lon = _centroid(feature.get("geometry"))
        out.append(
            {
                "nom": name,
                "poblacio": (row.get("NOM") or "").strip(),
                "via": (row.get("CARRER") or "").strip(),
                "titular": (row.get("Titular") or "").strip(),
                "productes": products,
                "lat": lat,
                "lon": lon,
            }
        )
    return out
