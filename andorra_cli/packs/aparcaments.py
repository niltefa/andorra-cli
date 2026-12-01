"""Aparcaments pack — Andorra's public car parks (locations) + the official live counters.

A resident wants two things: where the public car parks are, and how many spaces
are free right now. The first is open data: OpenStreetMap maps the car parks, with
their capacity, type (surface / underground / multi-storey) and whether they
charge — which :func:`aparcaments` reads live through Overpass (the same
infrastructure the ``places`` pack uses). The second, the real-time free-space
count, is published by each comú on its own panels and map; there is no open,
verifiable feed for it, so this pack does **not** invent a number. Instead it
returns the **official real-time links** (:data:`TEMPS_REAL`) the resident opens to
see live availability, and says plainly that is where the live count lives.

So the data here is honest: live locations and capacity from OSM, and the
authoritative live-availability links from the comuns — never a fabricated count.
"""
from __future__ import annotations

import json
import os
import re
import time
from urllib.parse import quote

from ..core import http
from . import roads
from .places import ANDORRA_BBOX, OVERPASS_ENDPOINTS, _overpass_client

#: Official real-time occupancy of Andorra la Vella's comunal car parks, served as
#: an ArcGIS feature layer by the comú's GIS (``sit.andorralavella.ad`` — on
#: separate infrastructure, so it is reachable). Each park carries ``FREEOCCUPANCY``
#: (free spaces right now) and ``TOTALOCCUPANCY`` (capacity). This is the only
#: public parish with a live free-space feed; the others publish on their own
#: panels (:data:`TEMPS_REAL`).
OCUPACIO_URL = (
    "https://sit.andorralavella.ad/server/rest/services/Aparcaments/"
    "AparcamentsComunals_SQLserver/FeatureServer/0/query"
    "?where=TOTALOCCUPANCY%3E0"
    "&outFields=NOM,PARROQUIA,PREU_HORA,FREEOCCUPANCY,TOTALOCCUPANCY,COORDX,COORDY"
    "&returnGeometry=false&f=json"
)

#: A change of this many free spaces (vs the previous reading) counts as a trend.
_TREND_SPACES = 3

#: Human labels for OSM's ``parking`` type tag.
_TIPUS = {
    "surface": "a l'aire lliure",
    "underground": "subterrani",
    "multi-storey": "de diverses plantes",
    "street_side": "al carrer",
    "rooftop": "a la coberta",
    "lane": "en línia",
}

#: ``access`` values that mean the car park is not for the general public.
_PRIVATE_ACCESS = frozenset({"private", "no", "customers", "permit"})

#: Official parish sources for car parks and live availability. Only Andorra la
#: Vella publishes a machine-readable real-time free-space feed (served by this
#: pack through :func:`ocupacio`); the other comuns show availability on their own
#: panels and pages, linked here. Encamp is installing dynamic free-space signage
#: (contract awarded 2026) but exposes no public feed yet. This tool never invents
#: a live count for a parish that does not publish one.
TEMPS_REAL: tuple[dict, ...] = (
    {"parroquia": "Andorra la Vella",
     "titol": "Comú d'Andorra la Vella · aparcaments en temps real",
     "url": "https://www.andorralavella.ad/comu/?q=comu/aparcaments"},
    {"parroquia": "Escaldes-Engordany",
     "titol": "Comú d'Escaldes-Engordany · aparcaments",
     "url": "https://www.e-e.ad/categoria/17/aparcaments"},
    {"parroquia": "Encamp",
     "titol": "Comú d'Encamp · mobilitat i aparcaments",
     "url": "https://www.comuencamp.ad/serveis/mobilitat-i-aparcaments"},
    {"parroquia": "Ordino",
     "titol": "Comú d'Ordino · mobilitat i circulació",
     "url": "https://www.ordino.ad/comu/atencio-ciutadana-servei-circulacio"},
    {"parroquia": "Canillo",
     "titol": "Comú de Canillo · circulació i aparcaments",
     "url": "https://www.canillo.ad/circulacio"},
    {"parroquia": "La Massana",
     "titol": "Comú de la Massana",
     "url": "https://www.lamassana.ad"},
    {"parroquia": "Sant Julià de Lòria",
     "titol": "Comú de Sant Julià de Lòria",
     "url": "https://www.comusantjulia.ad"},
)


def build_query(*, bbox=ANDORRA_BBOX, limit: int = 120) -> str:
    """Overpass QL for every car park in Andorra (nodes *and* areas)."""
    south, west, north, east = bbox
    return (
        "[out:json][timeout:25];"
        f'nwr["amenity"="parking"]({south},{west},{north},{east});'
        f"out tags center {int(limit)};"
    )


def _capacitat(tags: dict) -> int | None:
    """Parse the ``capacity`` tag to an int, or ``None`` when absent/not numeric."""
    raw = tags.get("capacity")
    if raw is None:
        return None
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return None


def parse_parkings(payload: dict) -> list[dict]:
    """Turn a car-park Overpass payload into plain dicts (pure function).

    Private car parks (``access`` private/customers/permit) are dropped; an
    unnamed public car park is kept and labelled generically rather than guessed.
    Each item is ``{nom, tipus, parroquia, capacitat, fee, acces, operador, lat, lon,
    anonim}``.
    """
    out: list[dict] = []
    for element in payload.get("elements", []):
        tags = element.get("tags", {})
        access = (tags.get("access") or "").lower()
        if access in _PRIVATE_ACCESS:
            continue
        center = element.get("center") or {}
        lat = element.get("lat", center.get("lat"))
        lon = element.get("lon", center.get("lon"))
        if lat is None or lon is None:
            continue
        name = tags.get("name")
        out.append(
            {
                "nom": name or "Aparcament públic",
                "anonim": name is None,
                "tipus": _TIPUS.get(tags.get("parking"), tags.get("parking")),
                "parroquia": tags.get("addr:city"),
                "capacitat": _capacitat(tags),
                "fee": tags.get("fee"),
                "acces": access or None,
                "operador": tags.get("operator"),
                "lat": lat,
                "lon": lon,
            }
        )
    # Named first, then by capacity (larger first), then by name.
    out.sort(key=lambda p: (p["anonim"], -(p["capacitat"] or 0), p["nom"].lower()))
    return out


def aparcaments(
    *,
    parroquia: str | None = None,
    query: str | None = None,
    limit: int = 25,
    client: http.HttpClient | None = None,
    endpoints: tuple[str, ...] = OVERPASS_ENDPOINTS,
) -> dict:
    """Andorra's public car parks (location + capacity), live from OpenStreetMap.

    Filter by *parroquia* and/or a free-text *query* over the name. The real-time
    free-space count is not in this data: it is on the official comú counters in
    :data:`TEMPS_REAL`, which is returned alongside so the resident can check it.
    """
    client = client or _overpass_client
    suffix = "?data=" + quote(build_query(limit=max(limit * 2, 60)))
    payload = None
    last_error: http.HttpError | None = None
    for base in endpoints:
        try:
            payload = client.get_json(base + suffix)
            break
        except http.HttpError as exc:
            last_error = exc
    if payload is None:
        raise last_error or http.HttpError("no Overpass endpoint available")
    parkings = parse_parkings(payload)

    if query:
        needle = query.lower()
        parkings = [p for p in parkings if needle in p["nom"].lower()]
    if parroquia:
        where = parroquia.lower()
        parkings = [p for p in parkings if p["parroquia"] and where in p["parroquia"].lower()]
        temps_real = [t for t in TEMPS_REAL if where in t["parroquia"].lower()] or list(TEMPS_REAL)
    else:
        temps_real = list(TEMPS_REAL)

    return {
        "count": len(parkings[: max(0, limit)]),
        "aparcaments": parkings[: max(0, limit)],
        "temps_real": temps_real,
        "font": "OpenStreetMap (ubicacions i capacitat)",
        "nota": (
            "Ubicacions i capacitat d'OpenStreetMap, en viu. Les places LLIURES en "
            "temps real són al comptador oficial (ocupacio_aparcaments per Andorra la "
            "Vella) o als panells dels comuns (camp temps_real); mai s'inventa cap xifra."
        ),
    }


# ---------------------------------------------------- live occupancy + trend ---
def _estat(percent: int, lliures: int) -> str:
    """A human label for how full a car park is, from its free percentage."""
    if lliures == 0:
        return "complet"
    if percent <= 10:
        return "gairebé ple"
    if percent <= 35:
        return "ple a mitges"
    if percent <= 60:
        return "disponible"
    return "molt lliure"


def parse_ocupacio(payload: dict) -> list[dict]:
    """Turn the ArcGIS occupancy payload into per-park live dicts (pure function).

    Only parks with a real counter (numeric total > 0 and numeric free) are kept;
    free spaces are clamped into ``[0, total]``. Each item is ``{nom, parroquia,
    lliures, total, percentatge_lliure, estat, preu_hora, lat, lon}``.
    """
    rows: list[dict] = []
    for feat in payload.get("features", []):
        attrs = feat.get("attributes", {})
        total = attrs.get("TOTALOCCUPANCY")
        free = attrs.get("FREEOCCUPANCY")
        if not isinstance(total, (int, float)) or total <= 0:
            continue
        if not isinstance(free, (int, float)):
            continue
        total = int(total)
        free = max(0, min(int(free), total))
        percent = round(100 * free / total)
        rows.append(
            {
                "nom": (attrs.get("NOM") or "Aparcament").strip(),
                "parroquia": attrs.get("PARROQUIA"),
                "lliures": free,
                "total": total,
                "percentatge_lliure": percent,
                "estat": _estat(percent, free),
                "preu_hora": attrs.get("PREU_HORA"),
                "lat": attrs.get("COORDY"),
                "lon": attrs.get("COORDX"),
            }
        )
    rows.sort(key=lambda r: (-r["lliures"], r["nom"].lower()))
    return rows


def _history_path(explicit: str | None) -> str | None:
    """Where to keep the previous reading, for the trend. Explicit wins, then
    ``ANDORRA_PARKING_HISTORY``, then ``<ANDORRA_CLI_DATA>/parking_history.json``;
    ``None`` disables the trend (snapshot only)."""
    if explicit:
        return explicit
    direct = os.environ.get("ANDORRA_PARKING_HISTORY")
    if direct:
        return direct
    data = os.environ.get("ANDORRA_CLI_DATA")
    return os.path.join(data, "parking_history.json") if data else None


def _read_history(path: str) -> dict:
    """The previous ``{ts, lliures:{nom: free}}`` reading, or ``{}`` if unavailable."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_history(path: str, lliures: dict, now: float) -> None:
    """Best-effort persist of the current reading (never raises)."""
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"ts": now, "lliures": lliures}, handle)
    except OSError:
        pass


def _trend_label(delta: int) -> str:
    """Direction from the change in free spaces (more free = emptying)."""
    if delta >= _TREND_SPACES:
        return "s'està buidant"
    if delta <= -_TREND_SPACES:
        return "s'està omplint"
    return "estable"


# ----------------------------------------------- official national car parks ---
#: The mobility-API category id for public car parks.
_OFICIALS_CATEGORY = 7
_PLACES_RE = re.compile(r"(\d+)\s*places", re.IGNORECASE)


def _places(text: str) -> int | None:
    """Capacity from a car-park point's text (``180 places``), or ``None``."""
    match = _PLACES_RE.search(text or "")
    return int(match.group(1)) if match else None


def parse_oficials(points: list[roads.Point]) -> list[dict]:
    """Official car-park :class:`roads.Point` objects into dicts (pure function).

    Each item is ``{nom, places, lat, lon}``, sorted by capacity (largest first).
    """
    rows = [
        {"nom": p.title, "places": _places(p.text), "lat": p.lat, "lon": p.lon}
        for p in points
    ]
    rows.sort(key=lambda r: (-(r["places"] or 0), r["nom"].lower()))
    return rows


def oficials(
    *,
    query: str | None = None,
    limit: int = 80,
    client: http.HttpClient | None = None,
) -> dict:
    """Official public car parks across ALL parishes (government mobility data).

    Unlike :func:`aparcaments` (OpenStreetMap), this is the comuns' own list, so it
    covers parishes OSM may miss. It gives location + capacity, not live free spaces
    (only Andorra la Vella publishes that, via :func:`ocupacio`). Optional *query*
    filters by name.
    """
    rows = parse_oficials(roads.points(category=_OFICIALS_CATEGORY, client=client))
    if query:
        needle = query.lower()
        rows = [r for r in rows if needle in r["nom"].lower()]
    shown = rows[: max(0, limit)]
    return {
        "count": len(shown),
        "aparcaments": shown,
        "total_places": sum(r["places"] or 0 for r in shown),
        "font": "Govern d'Andorra · mobilitat (aparcaments oficials de totes les parròquies)",
        "nota": (
            "Llista oficial dels aparcaments públics de totes les parròquies, amb "
            "capacitat. Les places lliures en temps real només són a Andorra la Vella "
            "(ocupacio_aparcaments); aquí no s'inventa cap recompte en viu."
        ),
    }


def ocupacio(
    *,
    parroquia: str | None = None,
    history_path: str | None = None,
    client: http.HttpClient | None = None,
    now: float | None = None,
) -> dict:
    """Live free spaces per comunal car park in Andorra la Vella, with a trend.

    Reads the comú's official real-time ArcGIS counter. When a history file is
    configured (argument, ``ANDORRA_PARKING_HISTORY`` or ``ANDORRA_CLI_DATA``) each
    park also gets a ``tendencia`` ("s'està omplint" / "s'està buidant" / "estable")
    and ``variacio_llocs`` compared with the previous reading, and the current
    reading is stored. Without history it is an honest snapshot.
    """
    client = client or http.default_client
    payload = client.get_json(OCUPACIO_URL)
    rows = parse_ocupacio(payload)

    path = _history_path(history_path)
    if path is not None:
        now = time.time() if now is None else now
        previous = _read_history(path).get("lliures", {})
        for row in rows:
            if row["nom"] in previous:
                delta = row["lliures"] - previous[row["nom"]]
                row["variacio_llocs"] = delta
                row["tendencia"] = _trend_label(delta)
        _write_history(path, {r["nom"]: r["lliures"] for r in rows}, now)

    out = rows
    if parroquia:
        where = parroquia.lower()
        out = [r for r in rows if r["parroquia"] and where in r["parroquia"].lower()]

    total = sum(r["total"] for r in out)
    lliures = sum(r["lliures"] for r in out)
    return {
        "count": len(out),
        "aparcaments": out,
        "total_places": total,
        "total_lliures": lliures,
        "percentatge_lliure": round(100 * lliures / total) if total else None,
        "tendencia_disponible": any("tendencia" in r for r in out),
        "font": "Comú d'Andorra la Vella · SIT (comptador oficial en temps real)",
        "nota": (
            "Places lliures oficials en temps real dels aparcaments comunals "
            "d'Andorra la Vella. La tendència compara amb la lectura anterior: com "
            "més sovint es consulti, més fina. Altres parròquies: camp temps_real "
            "d'aparcaments()."
        ),
    }
