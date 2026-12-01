"""Grogues pack — business directory ("pàgines grogues") for Andorra.

Legality first. Andorra's official yellow pages (``paginesgrogues.ad``, Andorra
Telecom) reserve **all rights**: their legal notice forbids reproducing, copying,
distributing or transforming their contents, and they offer no open-data licence.
So this pack does two things, both clearly lawful:

* **Data** comes only from OpenStreetMap via Overpass — open data under the ODbL
  (attribution required) — for every *named* business in Andorra, with its phone,
  website, address and location. We query a broad set of business tags (shops,
  offices, crafts, healthcare, plus hospitality, lodging, finance, motoring…).
* **Official source** is offered as a plain **hyperlink** to their directory
  (linking is lawful). We do **not** reproduce their category taxonomy or scrape
  their listings; for the authoritative, fuller directory the user goes to the
  official site and searches there.

Everything here is a pure parser plus an orchestrator that takes an injectable
``client``; nothing touches the network without one.
"""
from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote

from ..core import http
from .places import ANDORRA_BBOX, OVERPASS_ENDPOINTS

#: Overpass is heavier than the default client, so give the directory its own.
_client = http.HttpClient(timeout=25.0, cache_ttl=600)

#: Dedicated client for the on-demand official lookup: honest User-Agent, polite
#: rate-limit and a short in-memory TTL (so an identical repeat in a session does
#: not hit their server again). Nothing is written to disk or redistributed.
_oficial_client = http.HttpClient(timeout=15.0, cache_ttl=300)

#: Official Andorran yellow pages (Andorra Telecom). We only *link* to it and, on
#: explicit user request, perform a single live lookup of one category page — as a
#: browser would. We never crawl, store or redistribute it (all rights reserved).
OFICIAL_BASE = "https://www.paginesgrogues.ad"

#: Andorra's seven parishes (+ Pas de la Casa) for tagging an official address.
PARROQUIES: tuple[str, ...] = (
    "Andorra la Vella", "Escaldes-Engordany", "Encamp", "La Massana",
    "Ordino", "Sant Julià de Lòria", "Canillo", "Pas de la Casa",
)

#: OSM top-level keys whose mere presence (with a name) marks a business, each with
#: a Catalan group label. The value drives the subcategory (see SUBCATEGORIES).
BUSINESS_KEYS: tuple[tuple[str, str], ...] = (
    ("shop", "Comerç"),
    ("office", "Oficines i serveis"),
    ("craft", "Oficis i artesania"),
    ("healthcare", "Salut"),
)

#: Curated ``key=value`` business selectors outside the above keys (hospitality,
#: lodging, finance, motoring, leisure…) as ``(osm_key, osm_value, group, label)``.
#: These are the yellow-pages staples OSM files under ``amenity``/``tourism``/``leisure``.
BUSINESS_VALUES: tuple[tuple[str, str, str, str], ...] = (
    ("amenity", "restaurant", "Hostaleria", "Restaurant"),
    ("amenity", "cafe", "Hostaleria", "Cafeteria"),
    ("amenity", "bar", "Hostaleria", "Bar"),
    ("amenity", "pub", "Hostaleria", "Pub"),
    ("amenity", "fast_food", "Hostaleria", "Menjar ràpid"),
    ("amenity", "bank", "Finances", "Banc"),
    ("amenity", "bureau_de_change", "Finances", "Canvi de divises"),
    ("amenity", "pharmacy", "Salut", "Farmàcia"),
    ("amenity", "fuel", "Automoció", "Benzinera"),
    ("amenity", "car_rental", "Automoció", "Lloguer de cotxes"),
    ("amenity", "car_wash", "Automoció", "Rentat de cotxes"),
    ("amenity", "driving_school", "Formació", "Autoescola"),
    ("amenity", "veterinary", "Salut", "Veterinari"),
    ("amenity", "nightclub", "Oci", "Sala de festes"),
    ("amenity", "cinema", "Oci", "Cinema"),
    ("tourism", "hotel", "Allotjament", "Hotel"),
    ("tourism", "guest_house", "Allotjament", "Casa d'hostes"),
    ("tourism", "hostel", "Allotjament", "Alberg"),
    ("tourism", "apartment", "Allotjament", "Apartament turístic"),
    ("tourism", "museum", "Oci", "Museu"),
    ("leisure", "fitness_centre", "Esport", "Gimnàs"),
    ("leisure", "sports_centre", "Esport", "Centre esportiu"),
)

#: Catalan labels for the most common OSM business values (for the BUSINESS_KEYS
#: path). Anything missing falls back to a prettified raw value — graceful, not brittle.
SUBCATEGORIES: dict[str, str] = {
    "bakery": "Fleca", "hairdresser": "Perruqueria", "supermarket": "Supermercat",
    "convenience": "Botiga de conveniència", "clothes": "Roba", "shoes": "Sabateria",
    "jewelry": "Joieria", "optician": "Òptica", "butcher": "Carnisseria",
    "greengrocer": "Fruiteria", "florist": "Floristeria", "hardware": "Ferreteria",
    "sports": "Esports", "books": "Llibreria", "electronics": "Electrònica",
    "mobile_phone": "Telefonia", "car": "Concessionari", "car_repair": "Taller mecànic",
    "furniture": "Mobles", "gift": "Regals", "toys": "Joguines", "beauty": "Estètica",
    "pastry": "Pastisseria", "department_store": "Grans magatzems",
    "lawyer": "Advocat", "accountant": "Gestoria", "estate_agent": "Immobiliària",
    "insurance": "Assegurances", "it": "Informàtica", "company": "Empresa",
    "financial": "Finances", "travel_agent": "Agència de viatges", "architect": "Arquitecte",
    "advertising_agency": "Publicitat", "employment_agency": "Treball",
    "telecommunication": "Telecomunicacions",
    "plumber": "Fontaner", "electrician": "Electricista", "carpenter": "Fuster",
    "painter": "Pintor", "builder": "Constructor", "locksmith": "Serraller",
    "gardener": "Jardiner", "tiler": "Enrajolador", "roofer": "Teulader",
    "photographer": "Fotògraf",
    "doctor": "Metge", "dentist": "Dentista", "pharmacy": "Farmàcia",
    "physiotherapist": "Fisioterapeuta", "optometrist": "Optometrista",
    "psychotherapist": "Psicòleg", "veterinary": "Veterinari", "clinic": "Clínica",
    "laboratory": "Laboratori",
}


def build_query(*, bbox=ANDORRA_BBOX, limit: int = 200) -> str:
    """Overpass query for every *named* business in Andorra (nodes and areas)."""
    south, west, north, east = bbox
    parts = "".join(
        f'nwr["{key}"]["name"]({south},{west},{north},{east});'
        for key, _ in BUSINESS_KEYS
    )
    parts += "".join(
        f'nwr["{key}"="{val}"]["name"]({south},{west},{north},{east});'
        for key, val, _, _ in BUSINESS_VALUES
    )
    return f"[out:json][timeout:25];({parts});out tags center {int(limit)};"


def _prettify(value: str) -> str:
    """Human label for an OSM value we have no explicit translation for."""
    return value.replace("_", " ").capitalize()


def _classify(tags: dict) -> tuple[str, str] | None:
    """``(group, subcategory)`` for the first business signal present, else ``None``."""
    for key, group in BUSINESS_KEYS:
        value = tags.get(key)
        if value and value != "no":
            return group, SUBCATEGORIES.get(value) or _prettify(value)
    for key, val, group, label in BUSINESS_VALUES:
        if tags.get(key) == val:
            return group, label
    return None


def _address(tags: dict) -> str | None:
    street = tags.get("addr:street")
    if not street:
        return None
    number = tags.get("addr:housenumber")
    return f"{street} {number}".strip() if number else street


def parse(payload: dict) -> list[dict]:
    """Turn a business Overpass payload into plain dicts (with contact first). Pure."""
    out: list[dict] = []
    for element in payload.get("elements", []):
        tags = element.get("tags", {})
        name = tags.get("name")
        if not name:
            continue
        classified = _classify(tags)
        if classified is None:
            continue
        group, subcat = classified
        center = element.get("center") or {}
        lat = element.get("lat", center.get("lat"))
        lon = element.get("lon", center.get("lon"))
        phone = tags.get("phone") or tags.get("contact:phone")
        web = tags.get("website") or tags.get("contact:website")
        out.append(
            {
                "nom": name,
                "grup": group,
                "categoria": subcat,
                "telefon": phone,
                "web": web,
                "adreca": _address(tags),
                "parroquia": tags.get("addr:city"),
                "lat": lat,
                "lon": lon,
            }
        )
    # Yellow-pages value is contact info: entries with a phone or website lead.
    out.sort(key=lambda r: (r["telefon"] is None and r["web"] is None, r["nom"].lower()))
    return out


def directori(
    *,
    query: str | None = None,
    categoria: str | None = None,
    parish: str | None = None,
    limit: int = 40,
    client: http.HttpClient | None = None,
    endpoints: tuple[str, ...] = OVERPASS_ENDPOINTS,
) -> list[dict]:
    """Andorra's business directory from OpenStreetMap, optionally filtered.

    Tries each Overpass endpoint in turn and uses the first that answers.
    """
    client = client or _client
    # Ask Overpass for more than the final cap: filtering below may trim the list.
    suffix = "?data=" + quote(build_query(limit=max(limit * 2, 200)))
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
    rows = parse(payload)

    if query:
        needle = query.lower()
        rows = [
            r
            for r in rows
            if needle in r["nom"].lower() or needle in r["categoria"].lower()
        ]
    if categoria:
        what = categoria.lower()
        rows = [
            r
            for r in rows
            if what in r["grup"].lower() or what in r["categoria"].lower()
        ]
    if parish:
        where = parish.lower()
        rows = [r for r in rows if r["parroquia"] and where in r["parroquia"].lower()]

    return rows[: max(0, limit)]


def _slugify(text: str) -> str:
    """ASCII, lower-case, hyphen-joined form of *text* (to address a category URL)."""
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")


def _clean(html_fragment: str) -> str:
    """Collapse whitespace and unescape the few HTML entities we expect."""
    text = re.sub(r"\s+", " ", html_fragment).strip()
    for entity, char in (("&amp;", "&"), ("&quot;", '"'), ("&#39;", "'"), ("&agrave;", "à")):
        text = text.replace(entity, char)
    return text


def _parish(address: str | None) -> str | None:
    """The Andorran parish named in *address*, if any."""
    if not address:
        return None
    low = address.lower()
    for parish in PARROQUIES:
        if parish.lower() in low:
            return parish
    return None


def oficial_consulta_url(categoria: str) -> str:
    """The official category URL a lookup of *categoria* would hit."""
    return f"{OFICIAL_BASE}/categoria/{_slugify(categoria)}"


def total_resultats(html: str) -> int | None:
    """The 'N resultats' count the official category page reports, if present."""
    match = re.search(r"(\d[\d.]*)\s*resultats", html)
    return int(match.group(1).replace(".", "")) if match else None


def parse_listings(html: str) -> list[dict]:
    """Parse the businesses shown on one official category page (pure).

    Reads the same visible fields a person would see — name, phone, address and
    map point — from the page markup. One page only; no crawling.
    """
    results: list[dict] = []
    # Each business starts at this marker; the first split chunk is page chrome.
    for seg in re.split(r"resultat-nom-web commercial-name", html)[1:]:
        name_match = re.search(r"<h3>([^<]+)</h3>", seg)
        if not name_match:
            continue
        phone_match = re.search(r'class="phone-number"[^>]*>\s*([0-9][0-9\s]*)', seg)
        addr_match = re.search(r'class="main-address">\s*(.*?)\s*</div>', seg, re.S)
        loc_match = re.search(r'class="location">\s*(-?\d+\.?\d*)\s*,\s*(-?\d+\.?\d*)', seg)
        slug_match = re.search(r'class="url">\s*([a-z0-9\-]+)', seg)
        address = _clean(addr_match.group(1)) if addr_match else None
        results.append(
            {
                "nom": _clean(name_match.group(1)),
                "telefon": phone_match.group(1).strip() if phone_match else None,
                "adreca": address,
                "parroquia": _parish(address),
                "lat": float(loc_match.group(1)) if loc_match else None,
                "lon": float(loc_match.group(2)) if loc_match else None,
                "fitxa": f"{OFICIAL_BASE}/{slug_match.group(1)}" if slug_match else None,
            }
        )
    return results


def consulta(
    categoria: str,
    *,
    parish: str | None = None,
    limit: int = 20,
    client: http.HttpClient | None = None,
) -> dict:
    """Live, on-demand lookup of ONE official category page (like a user searching).

    Fetches a single ``paginesgrogues.ad`` category page on request, parses the
    businesses it shows (name, phone, address, map point) and returns them with
    attribution. The result is not stored or redistributed. Raises
    :class:`http.HttpError` if the page can't be fetched.
    """
    client = client or _oficial_client
    slug = _slugify(categoria)
    url = f"{OFICIAL_BASE}/categoria/{slug}"
    html = client.get_text(url)
    rows = parse_listings(html)
    if parish:
        where = parish.lower()
        rows = [
            r
            for r in rows
            if where in (r["parroquia"] or "").lower()
            or where in (r["adreca"] or "").lower()
        ]
    return {
        "categoria": slug,
        "url": url,
        "total_oficial": total_resultats(html),
        "resultats": rows[: max(0, limit)],
        "font": "paginesgrogues.ad (Andorra Telecom)",
        "drets": (
            "© Andorra Telecom. Consulta puntual a petició de l'usuari; "
            "dades no emmagatzemades ni redistribuïdes."
        ),
    }
