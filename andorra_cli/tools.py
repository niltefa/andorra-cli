"""Agent-facing tools — plain, JSON-serializable wrappers over the packs.

This is the single surface both the CLI and the MCP server call, so an agent
(Claude or any agent) and a human get identical behavior. Every function returns
built-in types (lists/dicts) and accepts an injectable ``client`` for testing.
"""
from __future__ import annotations

import os
import re
from datetime import date, datetime
from urllib.parse import quote

from .core import http
from .packs import (
    adreces,
    aire,
    allaus,
    aparcaments as aparcaments_pack,
    arbres as arbres_pack,
    bopa,
    carburants,
    carrega,
    cass,
    cicland as cicland_pack,
    cita,
    classificats,
    compra,
    comuns,
    duana,
    edificabilitat,
    educacio,
    empresa,
    energia,
    espais,
    esqui,
    estadistica,
    estanys as estanys_pack,
    events,
    farma,
    farma_pdf,
    festius,
    fiscal,
    gestions,
    grogues,
    housing,
    itv,
    meteo,
    moute,
    muntanya,
    neu,
    news,
    patrimoni,
    places,
    poblacio,
    residus,
    riscos,
    roads,
    rtva,
    salut,
    serveis,
    stats,
    subhastes,
    telecom,
    tramits,
    transport,
    turisme as turisme_pack,
    viatjar,
    weather,
    wikiloc,
)


def _now_hms() -> str:
    """Current time in Andorra as ``HH:MM:SS`` (for 'next bus from now')."""
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Europe/Andorra")).strftime("%H:%M:%S")


def news_latest(
    source: str | None = None,
    limit: int = 10,
    query: str | None = None,
    *,
    client: http.HttpClient | None = None,
) -> list[dict]:
    """Latest Andorran news, optionally from one source or matching a query."""
    sources = [source] if source else None
    articles = news.latest(sources=sources, limit=limit, query=query, client=client)
    return [a.to_dict() for a in articles]


def rtva_noticies(
    categoria: str | None = None,
    limit: int = 20,
    query: str | None = None,
    *,
    client: http.HttpClient | None = None,
) -> list[dict]:
    """Latest headlines from RTVA / Andorra Difusió (the public broadcaster).

    Optionally filter by section (societat, politica, cultura, economia, esports)
    or by a search term. Official server-rendered data from rtva.ad.
    """
    articles = rtva.noticies(
        categoria=categoria, limit=limit, query=query, client=client
    )
    return [a.to_dict() for a in articles]


def rtva_programacio(
    nomes_esports: bool = False,
    limit: int = 60,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """RTVA's live TV/radio programming grid (what's on and when, Andorra time).

    Set nomes_esports=True for just the sports broadcasts and shows (e.g. an
    FC Andorra match). Fetched live from rtva.ad — never hardcoded.
    """
    progs = rtva.programacio(nomes_esports=nomes_esports, limit=limit, client=client)
    return {
        "count": len(progs),
        "nomes_esports": nomes_esports,
        "programacio": progs,
        "font": "RTVA (Andorra Difusió) · graella de programació (en viu)",
    }


def cass_novetats(
    limit: int = 15, *, client: http.HttpClient | None = None
) -> dict:
    """Newest CASS (social security) procedures and news, live from cass.ad's RSS."""
    items = cass.novetats(limit=limit, client=client)
    return {"count": len(items), "novetats": items, "font": cass.BASE}


def cass_metges(
    especialitat: str | None = None,
    parroquia: str | None = None,
    query: str | None = None,
    limit: int = 30,
    pages: int = 1,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Convened health providers in Andorra (where CASS reimburses), live & filterable.

    Filter by especialitat (e.g. "fisioterapeutes", "dentistes"), parroquia, and/or
    a free-text query over name/specialty/address. Fetches up to *pages* directory
    pages. Live from cass.ad — never hardcoded.
    """
    providers = cass.metges(
        especialitat=especialitat,
        parroquia=parroquia,
        query=query,
        limit=limit,
        pages=pages,
        client=client,
    )
    return {
        "count": len(providers),
        "metges": providers,
        "font": cass.PROVEIDORS_URL,
        "nota": "Prestadors convencionats a Andorra (CASS). Dades en viu, no es desen.",
    }


def cass_hub() -> dict:
    """The resident's map of CASS: official entry points to do every gestió + contact.

    Includes 'CASS en línia' (the transactional portal), the pension simulator, the
    reimbursement rules and the self-employed section. Official cass.ad links only.
    """
    return cass.hub()


def duana_andorra() -> dict:
    """Customs guide for leaving Andorra: the traveller's franquícies.

    Franquícia categories (tobacco, alcohol, perfume, general value) with orientative
    per-adult amounts, which authority governs each direction (Spain / France), and
    the official sources to check the limits in force. No figure is fabricated as
    'live' — the amounts in force live at the official customs sources.
    """
    return duana.info()


def on_veure_el_partit(query: str | None = None, *, client: http.HttpClient | None = None) -> dict:  # pragma: no cover - multi-source network
    """Where to watch the game: the matches on a "TV BAR" channel + Andorra's bars.

    Combines Andorra Telecom's live sports-TV schedule (keeping the matches that
    air on a bar channel) with the bars and pubs (OSM) and the operator's official
    "partits als bars" page. *query* narrows to a team/competition (e.g. FC Andorra).
    """
    _FAIL = object()

    def _safe(fn, default):
        try:
            return fn()
        except Exception:
            return default

    partits_raw = _safe(
        lambda: telecom.programacio_esportiva(query=query, nomes_bar=True, limit=15, client=client),
        _FAIL,
    )
    # Distinguish "the schedule source was unreachable" from "no matches on bar TV".
    horari_disponible = partits_raw is not _FAIL
    partits = partits_raw if horari_disponible else []
    bars = _safe(lambda: [p.to_dict() for p in places.search(kind="bar", limit=15, client=client)], [])
    pubs = _safe(lambda: [p.to_dict() for p in places.search(kind="pub", limit=15, client=client)], [])
    return {
        "propers_partits": partits,
        "horari_disponible": horari_disponible,
        "bars": bars + pubs,
        "pagina_oficial_bars": telecom.PARTITS_BARS_URL,
        "nota": (
            "Partits en canals 'TV BAR' (Andorra Telecom, en viu) + bars/pubs d'OSM. "
            "La llista oficial de quins bars fan cada partit és a pagina_oficial_bars."
        ),
        "font": "Andorra Telecom (programació esportiva) + OpenStreetMap, en viu",
    }


def events_upcoming(
    parish: str | None = None,
    query: str | None = None,
    limit: int = 20,
    *,
    client: http.HttpClient | None = None,
) -> list[dict]:
    """Upcoming events in Andorra, optionally by parish or free text.

    Merges TWO sources so it's far more complete than agenda.ad alone: the live
    agenda.ad RSS, plus a headless-browser cache of eventlab.ad (which aggregates
    agenda.ad, Andorra Turisme, the cinemas, Caldea, hotels, the comuns and the
    football federation…). Each event carries its origin in ``category``; results
    are de-duplicated by title. Nothing is invented — the extra source is the
    rendered public page, refreshed on a schedule."""
    found = events.upcoming(parish=parish, query=query, limit=limit, client=client)
    return [e.to_dict() for e in found]


def places_search(
    kind: str = "restaurant",
    query: str | None = None,
    parish: str | None = None,
    limit: int = 25,
    *,
    client: http.HttpClient | None = None,
) -> list[dict]:
    """Search restaurants and points of interest in Andorra."""
    found = places.search(
        kind=kind, query=query, parish=parish, limit=limit, client=client
    )
    return [p.to_dict() for p in found]


def tramits_search(
    query: str | None = None,
    category: str | None = None,
) -> list[dict]:
    """Search the curated catalog of administrative procedures."""
    return [t.to_dict() for t in tramits.search(query, category=category)]


def gestions_andorra() -> dict:
    """Resident "how/where to do my paperwork" hub: the key official service portals
    (Seu Electrònica, cita prèvia + phone 150, taxes, immigration, CASS social
    security, BOPA, office hours), plus the official catalogue's themes and applicant
    profiles, each with its official link. The practical entry point for residents."""
    return {
        "portals": gestions.portals(),
        "accessos": gestions.accessos(),
        "tematiques": gestions.tematiques(),
        "perfils": gestions.perfils(),
        "certificat_digital": gestions.CERTIFICAT_BASE,
        "cercador": gestions.SEARCH_URL,
        "font": "Seu Electrònica · Govern d'Andorra (e-tramits.ad)",
    }


def certificat_digital() -> dict:
    """Official guide to the DIGITAL CERTIFICATE — the electronic identity a resident
    needs to do procedures online and sign documents (the prerequisite for the whole Seu
    Electrònica). Returns the official govern.ad pages: how to get it, types, activation,
    e-signature, prices, help and the Oficina d'Identificació Administrativa. Use it
    whenever someone asks how to identify/sign online or 'how do I get the certificate'.
    Official links only, nothing invented."""
    return gestions.certificat_digital()


def gestio_assistida(tramit: str, *, client: http.HttpClient | None = None) -> dict:
    """Guide to actually DOING a procedure end to end: resolves the matching official
    tràmit(s) live on the Seu Electrònica and returns the exact steps to complete and
    SIGN it with the Cartera Digital app. It never submits anything — authenticating
    and signing in the app is a mandatory human step; this takes you right up to it."""
    return gestions.gestio_assistida(tramit, client=client)


def cita_previa(
    oficina: str | None = None,
    servei: str | None = None,
    *,
    max_dies: int = 4,
    data_dir: str | None = None,
    client: http.HttpClient | None = None,
) -> dict:
    """LIVE appointment availability at Govern offices (cita.govern.ad). Read-only — it
    never books and sends no personal data; it shows when the next slots are, and links
    to the official page to reserve.

    Progressive: with no `oficina`, returns the list of offices (Immigració, Gestió i
    Atenció al Contribuent, Funció Pública, Consum…). With `oficina` only, returns that
    office's bookable services. With `oficina` and `servei`, returns the next available
    dates and their times (slots). Names are matched accent/substring-tolerant. Use it
    for "quan hi ha cita / primer hueco per a X". If the live endpoint is momentarily
    unreachable it falls back to the latest warmer snapshot (clearly timestamped), and
    otherwise to the official booking link — never invented."""
    try:
        offices = cita.branches(client=client)
        if not oficina:
            return {"ok": True, "oficines": offices, "book_url": cita.BOOK_URL, "font": cita.FONT}
        office = cita._match(offices, oficina)
        if office is None:
            return {"ok": True, "trobat": False, "oficines": offices, "book_url": cita.BOOK_URL, "font": cita.FONT}
        svcs = cita.services(office["id"], client=client)
        if not servei:
            return {"ok": True, "oficina": office, "serveis": svcs, "book_url": cita.BOOK_URL, "font": cita.FONT}
        service = cita._match(svcs, servei)
        if service is None:
            return {"ok": True, "oficina": office, "serveis": svcs, "servei_trobat": False, "book_url": cita.BOOK_URL, "font": cita.FONT}
        avail = []
        for d in cita.dates(office["id"], service["id"], client=client)[: max(0, max_dies)]:
            try:
                hores = cita.times(office["id"], service["id"], d, client=client)
            except http.HttpError:
                continue  # a momentary glitch on one date must not drop the rest
            avail.append({"data": d, "hores": hores})
        return {
            "ok": True,
            "oficina": office,
            "servei": service,
            "disponibilitat": avail,
            "primera": avail[0]["data"] if avail else None,
            "book_url": cita.BOOK_URL,
            "nota": "Només es mostra la disponibilitat; per reservar, obre l'enllaç oficial amb la teva identitat.",
            "font": cita.FONT,
        }
    except http.HttpError:
        # Live endpoint throttling/down: fall back to the warmer's disk snapshot.
        if oficina and servei:
            snapshot = cita.load_snapshot(data_dir or CITA_DIR)
            hit = cita.cached_lookup(snapshot, oficina, servei)
            if hit is not None:
                return {
                    "ok": True,
                    "cache": True,
                    "generat": snapshot.get("generat"),
                    "oficina": {"nom": hit["oficina"]},
                    "servei": {"nom": hit["servei"]},
                    "disponibilitat": hit["disponibilitat"],
                    "primera": hit["primera"],
                    "book_url": cita.BOOK_URL,
                    "nota": "Disponibilitat de l'última actualització; confirma-la a l'enllaç oficial abans d'anar.",
                    "font": cita.FONT,
                }
        return {
            "ok": False,
            "book_url": cita.BOOK_URL,
            "missatge": "No he pogut consultar la cita prèvia ara mateix; obre l'enllaç oficial.",
            "font": cita.FONT,
        }


def salut_andorra() -> dict:
    """Andorra's public HEALTH system for the resident: the urgent-care numbers (116
    medical permanence, 112 emergencies), the hospital (Nostra Senyora de Meritxell,
    Escaldes-Engordany) and the verified official links (SAAS, assistència sanitària,
    centres sanitaris, metge referent, salut mental, farmàcies de guàrdia, CASS). No
    invented phone numbers or addresses — official links only. For today's on-duty
    pharmacy use farmacia_guardia."""
    return salut.info()


def salut_centres(*, client: http.HttpClient | None = None) -> dict:
    """LIVE map of Andorra's health facilities (hospitals, clinics, doctors) from
    OpenStreetMap — names, parish and coordinates, fetched in real time."""
    return salut.centres(client=client)


def salut_centres_oficials(
    query: str | None = None, *, client: http.HttpClient | None = None
) -> dict:
    """OFFICIAL primary-care centres (CAP) and the hospital in Andorra (SAAS, via the
    government mobility feed): each with its published name, address, phone, e-mail and
    opening hours, plus coordinates. The hospital is listed first, then the CAPs. Optional
    `query` filters by name or address (e.g. 'encamp', 'sant julia'). Authoritative data,
    never invented; for urgent care (112/116) and official links use salut_andorra."""
    return salut.centres_oficials(query=query, client=client)


def turisme(
    categoria: str | None = None,
    parroquia: str | None = None,
    query: str | None = None,
    limit: int = 40,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Official tourist points of interest in Andorra (Govern open data): ~395 sights —
    churches, mountain refuges, viewpoints, campsites, parks, sports spots — each with
    name, category, parish, altitude, website and coordinates. Filter by `categoria`
    ('esglesia', 'refugi', 'camping', 'parc', 'esports'…), `parroquia` and/or a name
    `query` (accent-insensitive). `categories` lists what's available. Never invented."""
    return turisme_pack.pois(
        categoria=categoria, parroquia=parroquia, query=query, limit=limit, client=client
    )


def patrimoni_cultural(
    tipus: str | None = None,
    parroquia: str | None = None,
    classificacio: str | None = None,
    query: str | None = None,
    limit: int = 40,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Andorra's OFFICIAL protected cultural-heritage assets (Govern open data): ~126 béns
    immobles (BIC/BI) — churches, medieval bridges, manor houses, schools — each with its
    classification, type, architectural style, period (datació), parish, address and
    coordinates. Filter by `tipus` ('esglesia', 'pont', 'casa pairal'…), `parroquia`,
    `classificacio` ('monument', 'zona arqueologica'…) and/or a name `query`
    (accent-insensitive). `tipus_disponibles` lists the types. Never invented."""
    return patrimoni.bens(
        tipus=tipus, parroquia=parroquia, classificacio=classificacio,
        query=query, limit=limit, client=client,
    )


def arbres_singulars(
    parroquia: str | None = None,
    query: str | None = None,
    limit: int = 40,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Andorra's SINGULAR (protected) trees (Govern open data): ~269 notable trees listed as
    natural monuments, each with its location, parish, the reason it's protected, approximate
    age, height (m) and trunk girth (cm), plus coordinates. Filter by `parroquia` and/or a
    name/place `query` (accent-insensitive). Official 2017 data; some may have been felled
    (noted in `rao`). Never invented."""
    return arbres_pack.arbres(parroquia=parroquia, query=query, limit=limit, client=client)


def estanys_andorra(
    query: str | None = None,
    nomes_amb_nom: bool = False,
    limit: int = 40,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Andorra's mountain LAKES (Govern open data): ~182 lakes and tarns (~83 named — the
    iconic alpine ones like Creussans, Més Amunt, els Meners), each with its altitude (m),
    surface area (m²) and coordinates. Named lakes come first, highest first. Optional `query`
    filters by name (accent-insensitive); set `nomes_amb_nom=True` to drop the unnamed tarns.
    Complements refugis and camins_gr. Never invented."""
    return estanys_pack.estanys(
        query=query, nomes_amb_nom=nomes_amb_nom, limit=limit, client=client
    )


def geocodifica_adreca(
    query: str,
    numero: str | None = None,
    parroquia: str | None = None,
    limit: int = 20,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Geocode an Andorran ADDRESS to coordinates, using the Govern's official address
    register (~11,600 INSPIRE addresses). Pass the street in `query` (a trailing house number
    is detected automatically, or give it in `numero`); optionally filter by `parroquia`. The
    street is matched ACCENT-INSENSITIVELY, so 'cami de les marrades 5' finds 'camí de les
    Marrades, 5'. Returns each matching address with its `via`, `numero`, `poble`, `parroquia`,
    `codi_postal` and lat/lon, plus `vies_coincidents` (the streets that matched). Official
    coordinates, never invented."""
    return adreces.geocodifica(
        query, numero=numero, parroquia=parroquia, limit=limit, client=client
    )


def geocodifica_inversa(
    lat: float,
    lon: float,
    radi_m: int = 250,
    limit: int = 5,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """REVERSE geocoder: given a point (`lat`, `lon` in WGS84), return the nearest official
    Andorran addresses, ordered by distance (each with `distancia_m`), from the Govern's
    address register. Search radius `radi_m` metres (default 250); widen it if empty (remote
    or mountain points may have no nearby address). Official addresses, never invented."""
    return adreces.inversa(lat, lon, radi_m=radi_m, limit=limit, client=client)


def parcella_edificabilitat(
    lat: float, lon: float, *, client: http.HttpClient | None = None
) -> dict:
    """Reverse-geocode a point to its BUILDABILITY PARCEL (Edificabilitat, Govern open data):
    given `lat`, `lon` (WGS84), returns the parcel(s) the point falls in, each with its
    buildability `codi` (A, B2, C1…), the governing geological `risc`, the locality (`zona`)
    and the official `estudi` (PDF) and `llegenda` links. Coverage is limited to localities
    with a study, so some points return none. No ownership data — Andorra's property cadastre
    is not public. Official classification, never invented."""
    return edificabilitat.parcella(lat, lon, client=client)


def riscos_geologics(
    lat: float, lon: float, *, client: http.HttpClient | None = None
) -> dict:
    """Reverse-geocode a point to its GEOLOGICAL-HAZARD profile (Perillositat geològica,
    Govern open data): given `lat`, `lon` (WGS84), returns the natural hazards affecting the
    point — rockfall (caiguda de blocs), debris flows (corrents d'arrossegalls), slides
    (esllavissades), large movements (grans moviments) — each with its level (`nivell`: molt
    baixa … molt alta), worst first, plus the overall `nivell_maxim`. Coverage is limited to
    the studied areas, so some points return none. Official hazard zoning, never invented."""
    return riscos.riscos(lat, lon, client=client)


def espais_protegits(
    lat: float | None = None,
    lon: float | None = None,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Andorra's PROTECTED NATURAL SPACES (Govern open data): with no coordinates, LISTS them
    — the Comapedrosa and Sorteny natural parks and the Vall del Madriu-Perafita-Claror (UNESCO
    World Heritage) — each with its surface (`area_km2`) and official declaration reference.
    Given `lat` and `lon` (WGS84), instead says which protected space the point falls in
    (`dins`, `espais`). Official data, never invented."""
    return espais.espais_protegits(lat, lon, client=client)


def comu_info(parroquia: str | None = None) -> dict:
    """Local administration: the resident's COMÚ (parish council). With a parish name
    returns that comú's verified official website, online-procedures (seu electrònica)
    link, switchboard phone and address; with no argument returns all seven comuns.
    Use it for comunal paperwork — cens/padró, foc i lloc, impostos comunals, permisos
    d'obra — which the national Seu Electrònica does NOT cover. Official verified links;
    nothing invented."""
    if parroquia:
        match = comuns.comu(parroquia)
        return {
            "comuns": [match] if match else [],
            "trobat": match is not None,
            "font": comuns.FONT,
            "nota": "Tràmits comunals (cens, foc i lloc, impostos comunals, obres) al comú de la parròquia.",
        }
    return {
        "comuns": comuns.comuns(),
        "trobat": True,
        "font": comuns.FONT,
        "nota": "Tràmits comunals (cens, foc i lloc, impostos comunals, obres) al comú de la parròquia.",
    }


def comu_tramits(parroquia: str, query: str | None = None, *, client: http.HttpClient | None = None) -> dict:
    """Live catalogue of a comú's online procedures (tràmits), from its seu electrònica.

    For comuns on the ecityclic platform (e.g. Encamp, Ordino) it fetches the
    official tràmits catalogue live, each with its official link; optionally filter
    by a search term. For comuns without an accessible online catalogue it sends you
    to the comú's seu. Use for comunal paperwork the national Seu doesn't cover.
    """
    result = comuns.tramits(parroquia, query=query, client=client)
    return result or {"trobat": False, "parroquia": parroquia, "tramits": []}


def tramit_cercar(query: str, limit: int = 15, *, client: http.HttpClient | None = None) -> dict:
    """Live, on-demand search of the OFFICIAL procedure catalogue (Seu Electrònica,
    e-tramits.ad) — as a resident would search the site: returns the matching
    procedures with their official link to carry them out. Use it for any "how do I…"
    / "what do I need for…" paperwork question. Official source; nothing invented or
    stored. Falls back to the official search link if the site can't be reached."""
    try:
        return {"ok": True, **gestions.cercar(query, limit=limit, client=client)}
    except http.HttpError:
        return {
            "ok": False,
            "url": f"{gestions.SEARCH_URL}?q={quote(query or '')}",
            "missatge": "No he pogut consultar la Seu Electrònica ara mateix; cerca-ho al web.",
            "font": "Seu Electrònica · Govern d'Andorra (e-tramits.ad)",
        }


def tramit_detall(tramit: str, *, client: http.HttpClient | None = None) -> dict:
    """Read the OFFICIAL detail sheet of a specific procedure (Seu Electrònica,
    e-tramits.ad) and return what the citizen actually needs: who can request it,
    prior requirements, steps, period of the year, PRICE, maximum resolution time,
    appeals — plus the official link to carry it out. ``tramit`` is a procedure code
    (e.g. GV000303), a catalogue path, or a full e-tramits.ad URL returned by
    tramit_cercar. Official source, on-demand, nothing invented or stored. Use it
    right after tramit_cercar to answer "what do I need / how much does it cost for
    procedure X". Falls back to the official link if the site can't be reached."""
    try:
        return {"ok": True, **gestions.detall(tramit, client=client)}
    except http.HttpError:
        return {
            "ok": False,
            "url": gestions._detall_url(tramit),
            "missatge": "No he pogut consultar la fitxa a la Seu Electrònica ara mateix; obre l'enllaç oficial.",
            "font": "Seu Electrònica · Govern d'Andorra (e-tramits.ad)",
        }


def bopa_search(
    query: str | None = None,
    *,
    year: int | None = None,
    organism: str | None = None,
    topic: str | None = None,
    limit: int = 10,
    client: http.HttpClient | None = None,
) -> dict:
    """Full-text search of the BOPA (Official Gazette): documents, snippets, facets."""
    return bopa.search(
        query, year=year, organism=organism, topic=topic, size=limit, client=client
    )


def bopa_latest(limit: int = 10, *, client: http.HttpClient | None = None) -> dict:
    """Most recent BOPA documents."""
    return bopa.latest(size=limit, client=client)


def bopa_document(doc_id: str, *, client: http.HttpClient | None = None) -> dict:
    """Full text of one BOPA document by its id (the ``id`` from bopa_search).

    Returns the complete official edict text plus the official PDF link, so the
    agent can read or cite the whole document. Empty if the id is unknown.
    """
    doc = bopa.document(doc_id, client=client)
    return doc or {"found": False, "doc_id": doc_id}


#: Where BOPA watch criteria and the seen-document set are persisted.
#: Override with ANDORRA_CLI_DATA; defaults to a ``data`` dir beside the package.
DATA_DIR = os.environ.get(
    "ANDORRA_CLI_DATA",
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"),
)


def _watch_store():  # pragma: no cover - fixed path wiring
    from .alerts import WatchStore

    return WatchStore(os.path.join(DATA_DIR, "bopa_watches.json"))


def bopa_watch_add(
    query: str | None = None,
    year: int | None = None,
    organism: str | None = None,
    topic: str | None = None,
    label: str = "",
    *,
    store=None,
) -> dict:
    """Create a standing BOPA alert; new matching documents are pushed to Telegram."""
    store = store or _watch_store()
    return store.add(query, year=year, organism=organism, topic=topic, label=label)


def bopa_watch_list(*, store=None) -> list[dict]:
    """List the active BOPA alerts."""
    return (store or _watch_store()).list()


def bopa_watch_remove(watch_id: str, *, store=None) -> dict:
    """Remove a BOPA alert by id."""
    return {"removed": (store or _watch_store()).remove(watch_id)}


def _cita_watch_store():  # pragma: no cover - fixed path wiring
    from .cita_alerts import CitaWatchStore

    return CitaWatchStore(os.path.join(DATA_DIR, "cita_watches.json"))


def cita_watch_add(
    office: str,
    service: str,
    before: str | None = None,
    label: str = "",
    *,
    store=None,
    client: http.HttpClient | None = None,
) -> dict:
    """Create a standing cita prèvia alert: pushed to Telegram when a slot opens.

    Give the Govern office and service by name (e.g. 'Immigració', 'renovació');
    optionally ``before`` (``YYYY-MM-DD``) to be told only about slots on or before
    a target date. Lists live offices/services via ``cita_previa`` if unsure."""
    resolved = cita.resolve(office, service, client=client)
    if resolved is None:
        return {
            "ok": False,
            "error": "no s'ha trobat l'oficina o el servei; mira'ls amb cita_previa",
            "office": office,
            "service": service,
        }
    watch = (store or _cita_watch_store()).add(resolved, before=before, label=label)
    return {"ok": True, **watch}


def cita_watch_list(*, store=None) -> list[dict]:
    """List the active cita prèvia alerts."""
    return (store or _cita_watch_store()).list()


def cita_watch_remove(watch_id: str, *, store=None) -> dict:
    """Remove a cita prèvia alert by id."""
    return {"removed": (store or _cita_watch_store()).remove(watch_id)}


# --- Living documents -------------------------------------------------------
#: Where documents (JSON) and their rendered HTML live.
DOC_DIR = os.path.join(DATA_DIR, "docs")
#: Where rendered document HTML is written (override with ANDORRA_CLI_DOC_DIR,
#: e.g. a directory a chat bridge or web server delivers from).
DOC_RENDER_DIR = os.environ.get("ANDORRA_CLI_DOC_DIR", os.path.join(DATA_DIR, "render", "docs"))


def _doc_store():  # pragma: no cover - fixed path wiring
    from .docs import DocStore

    return DocStore(DOC_DIR)


def doc_create(title: str, *, store=None) -> dict:
    """Create a living document (a web report the agent fills in) and return its URL."""
    from . import docs as livedocs

    doc = (store or _doc_store()).create(title)
    return {"id": doc.id, "url": livedocs.url_for(doc.id), "title": doc.title}


def doc_add_section(doc_id: str, heading: str = "", markdown: str = "", *, store=None) -> dict:
    """Append a Markdown section (may contain ```mermaid diagrams, tables, etc.)."""
    from . import docs as livedocs

    doc = (store or _doc_store()).add_section(doc_id, heading, markdown)
    if doc is None:
        return {"ok": False, "error": "document not found"}
    section_id = doc.sections[-1]["id"]
    return {"ok": True, "url": livedocs.url_for(doc.id), "section_id": section_id, "sections": len(doc.sections)}


def doc_update_section(doc_id: str, section_id: str, heading=None, markdown=None, *, store=None) -> dict:
    """Edit an existing section of a document (for corrections)."""
    from . import docs as livedocs

    doc = (store or _doc_store()).update_section(doc_id, section_id, heading=heading, markdown=markdown)
    return {"ok": doc is not None, "url": livedocs.url_for(doc_id)}


def doc_get(doc_id: str, *, store=None) -> dict | None:
    """Return a document's title and sections."""
    doc = (store or _doc_store()).get(doc_id)
    return doc.to_dict() if doc else None


def doc_render(doc_id: str, *, store=None, out_dir: str = DOC_RENDER_DIR) -> dict:
    """Render the document to a self-contained HTML file the bridge sends to chat."""
    from . import docs as livedocs

    doc = (store or _doc_store()).get(doc_id)
    if doc is None:
        return {"ok": False, "error": "document not found"}
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{doc.id}.html")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(livedocs.render_page(doc))
    return {"ok": True, "path": path, "url": livedocs.url_for(doc.id)}


def itv_info() -> dict:
    """Guide to Andorra's vehicle inspection (ITV): station, price, docs, booking."""
    return itv.info().to_dict()


def subhastes_actives(
    query: str = "subhasta",
    limit: int = 15,
    only_saig: bool = False,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Auction edicts (subhastes) from the BOPA: official notices with bopa.ad URLs.

    Each row's ``doc_id`` can be read in full with ``bopa_document``; set
    ``only_saig`` to restrict to the Saig's judicial auctions.
    """
    result = subhastes.actives(query, size=limit, only_saig=only_saig, client=client)
    rows = result["auctions"]
    nota = (
        "Edictes del BOPA que contenen el terme: inclou subhastes judicials "
        "(Saig) i concursos públics. Consulta l'edicte oficial abans d'actuar."
    )
    if not result["disponible"]:
        nota = (
            "El cercador del BOPA (openbopa.org) no està disponible ara mateix; "
            "consulta les subhastes al BOPA oficial a bopa.ad."
        )
    return {
        "query": query,
        "disponible": result["disponible"],
        "count": len(rows),
        "subhastes": [a.to_dict() for a in rows],
        "font": "BOPA (Butlletí Oficial del Principat d'Andorra), via openbopa.org",
        "font_oficial": result["font_oficial"],
        "nota": nota,
    }


def empresa_crear(*, client: http.HttpClient | None = None) -> dict:
    """Guided checklist to set up a company (SL/SA) in Andorra: the official tràmits
    in order, each resolved LIVE to its current Seu Electrònica procedure. No
    invented fees or capital; pair with comu_info for the comerç permit."""
    return empresa.info(client=client)


def feda_talls(*, client: http.HttpClient | None = None) -> dict:
    """Live electricity-outage warnings from FEDA (the national utility): whether
    there's a power cut/incident right now, plus the official scheduled-outages page.
    Fetched live — empty means FEDA isn't reporting any warning at the moment."""
    return energia.talls(client=client)


def viatjar_info() -> dict:
    """Leaving Andorra: international coach (Andbus, to Barcelona/airport/Toulouse)
    and the nearest airports (La Seu d'Urgell with Chalair from 2027, Barcelona,
    Toulouse), with official booking links. Link-out only — no invented prices."""
    return viatjar.info()


def viatjar_requisits(*, client: http.HttpClient | None = None) -> dict:
    """Official requirements to travel abroad (passport, visas, traveller registry,
    recommendations), fetched LIVE from the Ministeri d'Afers Exteriors portal."""
    return viatjar.requisits(client=client)


def habitatge_cercar(
    operation: str | None = None,
    max_price: float | None = None,
    min_rooms: int | None = None,
    parish: str | None = None,
    query: str | None = None,
    limit: int = 20,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Live real-estate listings for Andorra across several portals, filterable.

    operation = "rent"/"sale"; filters by price ceiling, minimum rooms, parish and
    free text. Listings are aggregated live from every registered Andorran portal
    whose robots.txt permits it — never a hardcoded list. A portal that is
    momentarily down or disallowed is skipped without sinking the rest.
    """
    listings, covered, skipped = housing.all_listings(client=client)
    filtered = housing.filter_listings(
        listings,
        operation=operation,
        max_price=max_price,
        min_rooms=min_rooms,
        parish=parish,
        query=query,
    )
    return {
        "count": len(filtered[: max(0, limit)]),
        "total_sense_filtre": len(listings),
        "anuncis": [x.to_dict() for x in filtered[: max(0, limit)]],
        "portals": covered,
        "portals_omesos": skipped,
        "font": "Portals immobiliaris d'Andorra (" + ", ".join(covered) + ")"
        if covered
        else "Portals immobiliaris d'Andorra",
        "nota": (
            "Anuncis recuperats en directe de diversos portals; "
            "preu/superfície/habitacions són els que publica cada anunci. "
            "Confirma sempre amb l'agència. No invento res."
        ),
    }


#: Official employment hub (Servei d'Ocupació del Govern). Static, factual links —
#: Andorra publishes no open feed of private job offers, so this is the official
#: entry point, surfaced next to the live private-portal offers.
_SERVEI_OCUPACIO = {
    "nom": "Servei d'Ocupació del Govern d'Andorra",
    "portal_oficial": "https://www.govern.ad/ca/tematiques/ocupacio-i-treball",
    "com_inscriurse": (
        "Inscriu-te com a demandant d'ocupació al Servei d'Ocupació "
        "(presencialment o via tràmits.ad). Les ofertes del sector privat les "
        "gestiona el Servei; les places del sector públic es publiquen al BOPA."
    ),
    "contacte": "servei.ocupacio@govern.ad",
}


def segona_ma_cercar(
    query: str | None = None,
    max_price: float | None = None,
    parish: str | None = None,
    limit: int = 20,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Live second-hand classifieds for Andorra (busco.ad), filterable.

    Filters by price ceiling, parish and free text. Fetched live from the portal
    (only if its robots.txt allows it) — never a hardcoded list. This is a private
    Andorran portal, not an official source (Andorra has no official second-hand
    feed); the result says so.
    """
    anuncis = classificats.segona_ma(client=client)
    filtered = classificats.filter_anuncis(
        anuncis, max_price=max_price, parish=parish, query=query
    )
    return {
        "count": len(filtered[: max(0, limit)]),
        "total_sense_filtre": len(anuncis),
        "anuncis": [x.to_dict() for x in filtered[: max(0, limit)]],
        "font": "Busco.ad (portal d'anuncis classificats andorrà, privat)",
        "nota": (
            "Anuncis de segona mà recuperats en directe d'un portal privat andorrà "
            "(no oficial). Preu i detalls són els que publica cada anunci. "
            "Confirma sempre amb qui ven. No invento res."
        ),
    }


def feina_ofertes(
    query: str | None = None,
    parish: str | None = None,
    limit: int = 20,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Job offers for Andorra: the official Servei d'Ocupació hub + live private
    listings + public-sector calls from the BOPA.

    Andorra's Govern publishes no open feed of private job offers (the Servei
    d'Ocupació mediates them), so this combines: the official hub (how to register,
    contact), public-sector calls searched live in the BOPA, and live offers from
    buscofeina.ad (a private Andorran portal, clearly flagged as non-official).
    Filters the live offers by parish and free text.
    """
    ofertes = classificats.feina(client=client)
    filtered = classificats.filter_anuncis(ofertes, parish=parish, query=query)
    convocatories = bopa.search("selecció de personal", size=5, client=client)
    return {
        "oficial": _SERVEI_OCUPACIO,
        "convocatories_publiques": convocatories.get("documents", []),
        "convocatories_disponible": convocatories.get("disponible", True),
        "count": len(filtered[: max(0, limit)]),
        "total_sense_filtre": len(ofertes),
        "ofertes": [x.to_dict() for x in filtered[: max(0, limit)]],
        "font": "Servei d'Ocupació (oficial) + BOPA (places públiques) + BuscoFeina.ad (portal privat)",
        "nota": (
            "Les ofertes en viu són d'un portal privat andorrà (BuscoFeina.ad), no "
            "oficials. Les places del sector públic surten al BOPA. L'accés oficial "
            "per inscriure's és el Servei d'Ocupació. No invento res."
        ),
    }


def stats_overview(*, client: http.HttpClient | None = None) -> list[dict]:
    """Andorra's headline statistics: population, GDP, inflation, life expectancy…"""
    return [i.to_dict() for i in stats.overview(client=client)]


def stats_indicator(key: str, *, client: http.HttpClient | None = None) -> dict | None:
    """One Andorra statistic by key (e.g. 'poblacio', 'pib', 'pib_per_capita')."""
    value = stats.indicator(key, client=client)
    return value.to_dict() if value else None


def estadistica_search(query: str = "", *, client: http.HttpClient | None = None, size: int = 20) -> list[dict]:
    """Search the Govern's open-data catalogue (≈160 datasets: població, carreteres,
    fronteres, carburants, usos del sòl…). Returns title, type and service URL per dataset."""
    return [d.to_dict() for d in estadistica.search(query, client=client, size=size)]


def estadistica_data(
    layer_url: str, *, client: http.HttpClient | None = None, where: str = "1=1", limit: int = 50
) -> list[dict]:
    """Fetch the actual rows of a Govern feature-service layer (the service_url from
    estadistica_search, with '/0' for its first layer), e.g. a population series."""
    return estadistica.records(layer_url, client=client, where=where, limit=limit)


def benzineres(*, client: http.HttpClient | None = None) -> list[dict]:
    """List Andorra's fuel stations (benzineres): name, town, road and products sold."""
    return estadistica.fuel_stations(client=client)


def refugis(*, client: http.HttpClient | None = None) -> list[dict]:
    """Andorra's mountain refuges: name, altitude, capacity, equipment, access route,
    GR trails, calendar, phone, photo and coordinates. Great for planning a hike."""
    return [r.to_dict() for r in muntanya.refugis(client=client)]


def serveis_utils() -> dict:
    """Andorra's useful directory: emergency numbers (112, 110 policia, 118 bombers,
    116 urgències, hospital) and links to the official online services."""
    return serveis.directori()


def camins_gr(*, client: http.HttpClient | None = None) -> list[dict]:
    """Andorra's long-distance GR trails (GR-11, GRP, HRP, Coronallacs, GR-7…) with
    length (km), elevation gain, difficulty and estimated time."""
    return muntanya.camins_gr(client=client)


def poblacio_andorra(per_parroquia: bool = False, *, client: http.HttpClient | None = None) -> list[dict]:
    """Andorra's population (2003–2025). By default per populated place with its yearly
    series; with per_parroquia=True, the current total aggregated by parish."""
    if per_parroquia:
        return poblacio.per_parroquia(client=client)
    return poblacio.poblacions(client=client)


def radiografia_andorra(*, store=None) -> dict:  # pragma: no cover - network + doc I/O
    """Generate the living document 'Radiografia d'Andorra': population by parish (with
    charts), its evolution, macro indicators, refuges and upcoming holidays. Returns the
    doc id/url; call doc_render to deliver it to the chat."""
    from datetime import date

    from . import report
    from .core.http import HttpClient

    client = HttpClient(timeout=20)
    data = {
        "parroquies": poblacio.per_parroquia(client=client),
        "poblacions": poblacio.poblacions(client=client),
        "indicators": [i.to_dict() for i in stats.overview(client=client)],
        "refugis": [r.to_dict() for r in muntanya.refugis(client=client)],
        "festius": festius.propers(date.today(), n=5),
    }
    return report.build(data, store=store or _doc_store())


def poblacio_grafic(poble: str, *, client: http.HttpClient | None = None, store=None) -> dict:  # pragma: no cover - network + doc I/O
    """Build a living document with the population line-chart of one town (2003–2025)."""
    from . import docs as livedocs
    from . import report
    from .core.http import HttpClient

    data = poblacio.poblacions(client=client or HttpClient(timeout=20))
    place = report.find_place(data, poble)
    if place is None:
        return {"ok": False, "missatge": f"No he trobat cap poble que coincideixi amb «{poble}»."}
    store = store or _doc_store()
    doc = store.create(f"Població de {place['poblacio']}")
    store.add_section(doc.id, place["poblacio"], report.md_poble(place))
    return {"ok": True, "id": doc.id, "url": livedocs.url_for(doc.id), "poble": place["poblacio"]}


def poblacio_ranking(creix: bool = True, limit: int = 10, *, client: http.HttpClient | None = None) -> list[dict]:
    """Andorran towns ranked by population growth % (creix=False for the most-shrinking)."""
    from . import report

    data = poblacio.poblacions(client=client)
    return report.ranking_creixement(data, n=limit, creix=creix)


def cerca_global(query: str, *, client: http.HttpClient | None = None) -> dict:  # pragma: no cover - multi-source network
    """Unified search across Andorran news, the BOPA and the events agenda for a term."""
    no_disponibles: list[str] = []

    def _safe(name, fn, default):
        try:
            return fn()
        except Exception:
            no_disponibles.append(name)
            return default

    news_errors: list[str] = []
    noticies = _safe(
        "noticies",
        lambda: [a.to_dict() for a in
                 news.latest(query=query, limit=6, client=client, errors=news_errors)],
        [],
    )
    if news_errors and not noticies:
        no_disponibles.append("noticies")
    rtva_items = _safe("rtva", lambda: rtva_noticies(query=query, limit=6, client=client), [])
    bopa_res = _safe(
        "bopa", lambda: bopa.search(query, size=6, client=client),
        {"documents": [], "disponible": True},
    )
    if not bopa_res.get("disponible", True):
        no_disponibles.append("bopa")
    agenda = _safe("agenda", lambda: events_upcoming(query=query, limit=6, client=client), [])

    return {
        "query": query,
        "noticies": noticies,
        "rtva": rtva_items,
        "bopa": bopa_res.get("documents", []),
        # When the BOPA full-text index is down, hand the agent the official search link.
        "bopa_cerca_oficial": bopa_res.get("cerca_oficial"),
        "agenda": agenda,
        # Sources that were unreachable this call (so "down" isn't read as "no hits").
        "fonts_no_disponibles": sorted(set(no_disponibles)),
    }


def poblacio_comparar(pobles, *, client: http.HttpClient | None = None, store=None) -> dict:  # pragma: no cover - network + doc I/O
    """Living document comparing the population of several towns (bar chart + table)."""
    from . import docs as livedocs
    from . import report
    from .core.http import HttpClient

    noms = pobles.split(",") if isinstance(pobles, str) else list(pobles)
    noms = [n.strip() for n in noms if n and n.strip()]
    data = poblacio.poblacions(client=client or HttpClient(timeout=20))
    found, missing = [], []
    for nom in noms:
        place = report.find_place(data, nom)
        (found.append(place) if place else missing.append(nom))
    if not found:
        return {"ok": False, "missatge": f"No he trobat cap d'aquests pobles: {', '.join(noms)}."}
    store = store or _doc_store()
    doc = store.create("Comparació de pobles")
    store.add_section(doc.id, "Comparació de població", report.md_comparar(found))
    return {"ok": True, "id": doc.id, "url": livedocs.url_for(doc.id),
            "pobles": [p["poblacio"] for p in found], "no_trobats": missing}


def esqui_estacions() -> list[dict]:
    """Andorra's ski resorts (Grandvalira, Pal Arinsal, Ordino Arcalís) with official
    live snow-report and webcam links — authoritative, current status."""
    return esqui.estacions()


def esqui_webcams(resort: str | None = None) -> list[dict]:
    """Live slope CAMERAS (webcams) of Andorra's ski resorts — with the current IMAGE.

    Exactly like the road cameras: each entry has a direct live-image URL (``imatge``)
    showing the camera's current frame, plus its official Feratel page (``pagina``) and,
    for almost every camera, an animated timelapse ``video`` (mp4 of the latest hours —
    the GIF-like moving version). Covers Grandvalira, Pal Arinsal and Ordino Arcalís.
    Pass ``resort`` to filter by a fragment of the resort or spot name ('grandvalira',
    'arcalís', 'pal', 'soldeu', 'pas de la casa'…). Real live feed, never invented."""
    return esqui.webcams(resort)


def forfait() -> dict:
    """Everything about the ski pass (FORFAIT) in Andorra: where to BUY it (official
    Grandvalira Resorts platform + each resort's site), the season passes (Andorra
    Pass / Nord Pass), nordic skiing (La Rabassa), the Govern's SUBSIDISED procedure
    (Forfet universitari i extraescolar — use tramit_cercar('forfet') for the exact
    official link), the schoolchildren route (esport escolar) and comunal subsidies.
    Official links only; never states prices (commercial and change daily)."""
    return esqui.forfait()


def telecom_andorra() -> dict:
    """Andorra Telecom & broadcast info: the national operator's services (mobile, fibre/
    Internet, TV, landline, roaming) and the TOURIST eSIM, the public broadcaster RTVA,
    and the RADIO stations with their FM frequencies. Official links only; prices are
    never stated (commercial, they change); FM frequencies are orientative (from station
    directories, not the regulator) with the official source (rtva.ad) noted."""
    return telecom.info()


def telecom_esports(
    categoria: str | None = None,
    query: str | None = None,
    nomes_bar: bool = False,
    limit: int = 80,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Andorra Telecom's LIVE sports-TV schedule: every match with its competition,
    time, category and the channel(s) it airs on. Filter by categoria (futbol,
    bàsquet, motor…), by team/competition (query) or nomes_bar for matches on a
    "TV BAR" channel. Fetched live — never hardcoded."""
    events = telecom.programacio_esportiva(
        categoria=categoria, query=query, nomes_bar=nomes_bar, limit=limit, client=client
    )
    return {
        "count": len(events),
        "esports": events,
        "pagina": telecom.PROGRAMACIO_ESPORTIVA_URL,
        "font": "Andorra Telecom · programació esportiva (API pública, en viu)",
    }


def aparcaments(parish: str | None = None, query: str | None = None, limit: int = 40, *, client: http.HttpClient | None = None) -> dict:
    """Andorra's public car parks (location, capacity, type) live from OpenStreetMap,
    plus the official comú real-time free-space counters (`temps_real`).

    Filter by parish and/or a name query. Real-time free spaces are not open data, so
    they are never invented — the authoritative live counters are returned for the
    resident to open.
    """
    return aparcaments_pack.aparcaments(parroquia=parish, query=query, limit=limit, client=client)


def ocupacio_aparcaments(
    parish: str | None = None, *, client: http.HttpClient | None = None
) -> dict:
    """Live FREE SPACES per public car park in Andorra la Vella, with a trend.

    The comú's official real-time counter: free/total per park, how full each is, and
    whether it is filling up or emptying vs the previous reading. Only Andorra la Vella
    publishes an open live feed; for other parishes use `aparcaments().temps_real`.
    Real occupancy, never invented.
    """
    return aparcaments_pack.ocupacio(parroquia=parish, client=client)


def aparcaments_oficials(
    query: str | None = None, limit: int = 80, *, client: http.HttpClient | None = None
) -> dict:
    """Official public car parks across ALL parishes (Govern mobility data).

    Unlike `aparcaments` (OpenStreetMap), this is the comuns' own list — it covers
    parishes OSM may miss — with name and capacity. Not live free spaces (only Andorra
    la Vella publishes those, via `ocupacio_aparcaments`). Optional `query` filters by name.
    """
    return aparcaments_pack.oficials(query=query, limit=limit, client=client)


def punts_carrega(
    parish: str | None = None, query: str | None = None, limit: int = 40, *,
    client: http.HttpClient | None = None,
) -> dict:
    """Public EV charging points in Andorra (official government mobility data): address,
    how many sockets each has, parish and coordinates. Filter by parish (from the AD postal
    code) and/or a name query. Real-time per-socket availability is not in this source."""
    return carrega.punts_carrega(parroquia=parish, query=query, limit=limit, client=client)


def cicland(
    query: str | None = None, limit: int = 40, *, client: http.HttpClient | None = None
) -> dict:
    """Public Cicland secure bike-parking stations in Andorra (official mobility data):
    each gives the place (`lloc`), how many anchoring points (`punts`) and coordinates.
    Optional `query` filters by place name. Real-time occupancy is not in this source."""
    return cicland_pack.estacions(query=query, limit=limit, client=client)


def gimnasos(
    parish: str | None = None, limit: int = 40, *, client: http.HttpClient | None = None
) -> dict:
    """Gyms & sports centres ("gimnasos") in Andorra from OpenStreetMap (name, phone,
    website, address, parish, coordinates), optionally filtered by parish. OSM is the
    best open source (ODbL); coverage is partial — never invented."""
    return {
        "gimnasos": compra.gimnasos(parish, limit=limit, client=client),
        "font": "OpenStreetMap (ODbL)",
    }


def botigues(
    tipus: str | None = None,
    parish: str | None = None,
    limit: int = 40,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Shops ("botigues"/tiendas) in Andorra from OpenStreetMap, optionally by TYPE
    (a category fragment: 'roba', 'fleca', 'sabat', 'electr', 'joguin'…) and parish.
    Each shop carries name, category, phone, website, address, parish and coordinates.
    Open data (ODbL); partial coverage, never invented. For food shops/supermarkets
    use supermercats()."""
    return {
        "botigues": compra.botigues(tipus, parish, limit=limit, client=client),
        "font": "OpenStreetMap (ODbL)",
    }


def supermercats(
    parish: str | None = None, limit: int = 40, *, client: http.HttpClient | None = None
) -> dict:
    """Supermarkets ("supermercats") in Andorra from OpenStreetMap (name, chain,
    address, parish, coordinates), optionally by parish — plus honest PRICE guidance.

    There is no official, open per-product price feed for Andorran supermarkets, so
    this never states or compares shelf prices (no humo). The ``preus`` block points
    to the real sources: Carrefour · Andorra 2000's official online shop (real shelf
    prices; the only Andorran supermarket with a full online catalogue) and the
    official price evolution (IPC / inflació via the statistics data)."""
    return {
        "supermercats": compra.supermercats(parish, limit=limit, client=client),
        "preus": compra.PREUS_INFO,
        "font": "OpenStreetMap (ODbL)",
    }


def berenadors(limit: int = 60, *, client: http.HttpClient | None = None) -> list[dict]:
    """Andorra's picnic & barbecue areas ("berenadors"/merenderos) from OpenStreetMap:
    name, type (berenador/barbacoa/taula), parish and coordinates. Also a map layer.
    OSM coverage is partial (best source available; no official open registry)."""
    return places.picnic_sites(limit=limit, client=client)


def punts_recarrega(
    parish: str | None = None, *, client: http.HttpClient | None = None, limit: int = 60
) -> list[dict]:
    """Electric-vehicle charging points in Andorra from OpenStreetMap (name/operator,
    parish and coordinates), optionally filtered by parish. Also a live map layer.
    OSM coverage is partial (best open source; no official open registry)."""
    return [
        p.to_dict()
        for p in places.search(
            kind="charging_station", parish=parish, limit=limit, client=client
        )
    ]


def pagines_grogues(
    query: str | None = None,
    categoria: str | None = None,
    parish: str | None = None,
    limit: int = 40,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Andorra business directory ("pàgines grogues"): named businesses from
    OpenStreetMap (name, category, phone, website, address, parish, coordinates),
    optionally filtered by free text, category or parish. Data is OpenStreetMap only
    (open ODbL data), covering shops, offices, crafts, healthcare, hospitality,
    lodging, finance and motoring. For the authoritative fuller listing we link to
    the official directory paginesgrogues.ad (Andorra Telecom) — a plain hyperlink;
    we never scrape or reproduce its data (all rights reserved). No invented data."""
    empreses = grogues.directori(
        query=query, categoria=categoria, parish=parish, limit=limit, client=client
    )
    return {
        "empreses": empreses,
        "total": len(empreses),
        "oficial": {
            "nom": "Pàgines Grogues d'Andorra Telecom",
            "web": grogues.OFICIAL_BASE,
            "nota": "Directori oficial complet; cerca per nom i parròquia al seu web.",
        },
        "font": "OpenStreetMap (ODbL)",
    }


def pagines_grogues_oficial(
    categoria: str,
    parish: str | None = None,
    limit: int = 20,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Live, on-demand lookup of ONE category on the official directory
    paginesgrogues.ad (Andorra Telecom) — exactly as a user searching their site
    would see it. Returns the businesses on that single page (name, phone, address,
    parish, map point), optionally filtered by parish, with the 'N resultats' total
    and a link. The result is attributed to Andorra Telecom and is neither stored nor
    redistributed; one request = one page fetched. Use it when the user asks for the
    official/complete listing of a category (OSM in pagines_grogues is partial)."""
    try:
        result = grogues.consulta(categoria, parish=parish, limit=limit, client=client)
        result["ok"] = True
        return result
    except http.HttpError:
        return {
            "ok": False,
            "url": grogues.oficial_consulta_url(categoria),
            "missatge": (
                "No he pogut consultar el directori oficial ara mateix; "
                "consulta'l directament al web."
            ),
            "font": "paginesgrogues.ad (Andorra Telecom)",
        }


def preus_carburants(
    carburant: str | None = None,
    parish: str | None = None,
    limit: int = 40,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Official fuel prices in Andorra from the Govern's price registry (Oficina de
    l'Energia): per station and fuel type (SP95, SP98, Gasoil, Gasoil+, calefacció,
    GLP, AdBlue) with the price in €/L and coordinates. Returns `resum` (the cheapest
    station per fuel type in the selected area) and `preus` (the matching stations,
    cheapest first), optionally filtered by fuel, parish or brand. Official data —
    never invented."""
    rows = carburants.fetch(client=client)
    in_area = carburants.filtra(rows, parish=parish)
    llista = carburants.filtra(in_area, carburant=carburant)
    return {
        "resum": carburants.resum(in_area),
        "preus": llista[: max(0, limit)],
        "total": len(llista),
        "font": "Govern d'Andorra · Oficina de l'Energia (sig.govern.ad)",
        "nota": (
            "Preus oficials de referència declarats per les estacions; la validesa "
            "depèn de les dates del registre. Poden variar al llarg del dia."
        ),
    }


def calendari_fiscal(year: int | None = None, *, today: date | None = None) -> dict:
    """Andorra's recurring tax calendar for residents and the self-employed: IRPF,
    IGI and corporate tax, each with its standard declaration window, plus the
    upcoming deadlines (open now or ahead). Orientative legal windows — always links
    to the official Departament de Tributs i de Fronteres for the exact dates."""
    today = today or date.today()
    return {
        "any": year or today.year,
        "calendari": fiscal.calendari(year, today=today),
        "propers": fiscal.propers(today),
        "oficial": fiscal.OFICIAL,
        "nota": "Dates orientatives segons el calendari legal; confirma-les a impostos.ad.",
    }


def punts_reciclatge(*, client: http.HttpClient | None = None, limit: int = 300) -> dict:
    """Recycling drop-off points in Andorra from OpenStreetMap (location, materials,
    parish) plus verified official waste resources. Also a live map layer. OSM
    coverage is partial; the comú services hold the authoritative collection calendars."""
    return {
        "punts": residus.punts_reciclatge(client=client, limit=limit),
        "recursos": residus.recursos(),
        "font": "OpenStreetMap (ODbL) + serveis oficials",
    }


def educacio_andorra() -> dict:
    """Andorra's three school systems (Andorran, French, Spanish) with official links,
    the key enrolment procedures (resolvable via tramit_cercar) and the official
    school-calendar reference. Does not invent dates (each system sets its own)."""
    return educacio.info()


def festius_andorra(year: int | None = None, *, today: date | None = None) -> dict:
    """Andorra's national public holidays for a year (default: current), plus the next
    few upcoming. Indicative national set; the official per-year list is in the BOPA."""
    today = today or date.today()
    yr = year or today.year
    return {"any": yr, "festius": festius.festius(yr), "propers": festius.propers(today)}


FARMA_DIR = os.path.join(DATA_DIR, "farma")
CITA_DIR = os.path.join(DATA_DIR, "cita")


def _farma_month(data_dir: str, year: int, month: int, fetch) -> dict | None:
    """The month's parsed roster: the cached JSON, else the official PDF parsed now
    (and cached). ``None`` if neither is available or the PDF can't be read."""
    data = farma.load(data_dir, year, month)
    if data is not None:
        return data
    try:
        pdf = fetch(farma.pdf_url(year, month))
    except http.HttpError:
        return None
    data = farma_pdf.parse(pdf, year, month)
    if not data["dies"]:
        return None
    farma.save(data_dir, data)
    return data


def farmacia_guardia(
    *, today: date | None = None, data_dir: str = FARMA_DIR, fetch=None
) -> dict:
    """On-duty (emergency) pharmacy in Andorra for today — day shift (9:30→22) and
    night shift (22→9:30) — plus the Pas de la Casa one, from the Govern's official
    monthly roster PDF (parsed on first use each month, then cached). Always returns
    the authoritative PDF link; if the roster can't be read it returns just the link
    (never invents a pharmacy)."""
    today = today or date.today()
    data = _farma_month(data_dir, today.year, today.month, fetch or http.get)
    info = {
        "data": today.isoformat(),
        "pagina": farma.PAGE,
        "pdf": farma.pdf_url(today.year, today.month),
    }
    if data is None:
        info["disponible"] = False
        info["missatge"] = (
            "No he pogut llegir el calendari oficial d'aquest mes; consulta el PDF oficial."
        )
        return info
    info["disponible"] = True
    info.update(farma.avui(data, today.day))
    return info


def wikiloc_rutes(activitat: str = "senderisme") -> dict:
    """Wikiloc links to Andorra's GPS routes for an activity (senderisme, trail, btt,
    bici, passejada, cursa, raquetes, esqui_muntanya). Thousands of downloadable tracks."""
    out = wikiloc.rutes(activitat)
    out["activitats_disponibles"] = wikiloc.activitats()
    return out


def transport_routes(*, client: http.HttpClient | None = None) -> list[dict]:
    """List Andorra's bus lines (route id and short name)."""
    feed = transport.load_feed(client=client)
    return [
        {"route_id": rid, "name": name}
        for rid, name in sorted(feed.routes.items(), key=lambda kv: kv[1])
    ]


def transport_stops(
    query: str,
    limit: int = 10,
    *,
    client: http.HttpClient | None = None,
) -> list[dict]:
    """Find bus stops whose name matches *query* (each with coordinates)."""
    feed = transport.load_feed(client=client)
    return [s.to_dict() for s in transport.find_stops(feed, query)[: max(0, limit)]]


def transport_next_bus(
    stop: str,
    after: str | None = None,
    limit: int = 6,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Next departures from the stop best matching *stop*.

    *after* is ``HH:MM:SS``; when omitted it defaults to the current time in
    Andorra, so the result is the buses coming up next.
    """
    feed = transport.load_feed(client=client)
    matches = transport.find_stops(feed, stop)
    if not matches:
        return {"stop": None, "departures": [], "message": f"Cap parada trobada per '{stop}'."}
    chosen = matches[0]
    departures = transport.next_departures(
        feed, chosen.stop_id, after=after or _now_hms(), limit=limit
    )
    return {"stop": chosen.to_dict(), "departures": [d.to_dict() for d in departures]}


def cameras_list(
    query: str | None = None,
    limit: int = 12,
    *,
    client: http.HttpClient | None = None,
) -> list[dict]:
    """Live traffic cameras (each with coordinates and an animated GIF URL)."""
    return [c.to_dict() for c in roads.cameras(query=query, limit=limit, client=client)]


def weather_forecast(
    place: str | None = None,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Current weather and 5-day forecast for a place in Andorra (Open-Meteo)."""
    return weather.forecast(place=place, client=client)


def meteo_estacions(*, client: http.HttpClient | None = None) -> list[dict]:
    """Live readings from Andorra's OFFICIAL weather stations (Servei Meteorològic
    Nacional, meteo.ad — open observations feed): per station the current temperature (ºC),
    humidity (%), wind (direction/speed) and altitude, newest-highest first, with the
    observation time. Real measurements from the national network, never invented; this is
    the live open feed (the detailed forecast API stays IP-restricted)."""
    return [s.to_dict() for s in meteo.estacions(client=client)]


def meteo_muntanya(
    place: str | None = None,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Snow / mountain forecast for a place in Andorra (parish or ski point such as
    Pas de la Casa, Grau Roig, Soldeu, Arcalís, Pal). Returns the freezing level
    (cota de neu, m), current snow depth (cm), whether snow is falling at that
    altitude, and a 5-day snowfall forecast (cm/day) with temperatures. Source is
    Open-Meteo — free, no key. For the avalanche danger level use butlleti_allaus
    (official link-out); this never infers danger."""
    return neu.meteo_muntanya(place=place, client=client)


def qualitat_aire(
    place: str | None = None,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Live air quality for a place in Andorra (default Andorra la Vella): the
    European Air Quality Index (EAQI) with a Catalan level and health advice, the
    main pollutants (PM2.5, PM10, NO2, O3, SO2, CO) and the UV index. Source is
    Open-Meteo (CAMS) — free, no key, no registration."""
    return aire.qualitat_aire(place, client=client)


def pollen(
    place: str | None = None,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Live pollen levels for a place in Andorra (default Andorra la Vella): grass,
    birch, alder, olive, mugwort and ragweed, each with grains/m³ and an indicative
    level, plus the overall level. Seasonal (near zero in winter). Source Open-Meteo
    (CAMS) — free, no key. Useful for allergy sufferers."""
    return aire.pollen(place, client=client)


def butlleti_allaus() -> dict:
    """Andorra's avalanche danger bulletin reference: the official source link
    (meteo.ad/estatneu), the European 1-5 danger scale with Catalan meanings, and the
    three zones (north/centre/south). It does NOT return a live danger level (no open
    official feed; it's seasonal) — it points to the authoritative bulletin and never
    invents a level. The high-risk A3 terrain is a live map layer."""
    return allaus.butlleti()


def traffic_incidents(*, client: http.HttpClient | None = None) -> list[dict]:
    """Current road incidents: roadworks, accidents, queues, closures (with severity)."""
    return [i.to_dict() for i in roads.incidents(client=client)]


def snow_status(*, client: http.HttpClient | None = None) -> dict:
    """Whether a snow alert is active, which road phases, plus any snowplows out."""
    return {
        "alert": roads.snow_alert(client=client),
        "phases": [p.to_dict() for p in roads.snow_phases(client=client)],
        "snowplows": [p.to_dict() for p in roads.snowplows(client=client)],
    }


def travel_times(
    query: str | None = None,
    limit: int = 40,
    *,
    client: http.HttpClient | None = None,
) -> list[dict]:
    """Live road travel times between Andorra's monitored points (origin -> destination,
    minutes with current traffic, distance, delay and a transit label)."""
    return [r.to_dict() for r in roads.travel_times(query=query, limit=limit, client=client)]


def bus_live(*, client: http.HttpClient | None = None) -> list[dict]:
    """Live bus positions across Andorra right now (real-time, Mou-te)."""
    return [b.to_dict() for b in moute.live_buses(client=client)]


def bus_alerts(*, client: http.HttpClient | None = None) -> list[dict]:
    """Current public-transport service disruptions/alerts (empty if none)."""
    return moute.service_alerts(client=client)


def bus_realtime(
    stop: str,
    limit: int = 8,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Real-time departures (with delays) for the stop best matching *stop*."""
    stops = moute.find_stops(stop, client=client)
    if not stops:
        return {"stop": None, "departures": [], "message": f"Cap parada trobada per '{stop}'."}
    chosen = stops[0]
    departures = moute.station_board(chosen.lid, limit=limit, client=client)
    return {"stop": chosen.to_dict(), "departures": [d.to_dict() for d in departures]}


def bus_trip(
    origin: str,
    destination: str,
    limit: int = 3,
    *,
    client: http.HttpClient | None = None,
) -> list[dict]:
    """Plan bus journeys between two places in Andorra, both given by name."""
    return [t.to_dict() for t in moute.plan_trip(origin, destination, limit=limit, client=client)]


#: Directory where route-map PNGs are written (override with ANDORRA_CLI_MAP_DIR,
#: e.g. a directory a chat bridge or web server delivers from).
MAP_DIR = os.environ.get("ANDORRA_CLI_MAP_DIR", os.path.join(DATA_DIR, "render", "maps"))

#: Optional base URL of an interactive web map (override with ANDORRA_CLI_MAP_URL).
#: Empty by default, which yields a relative ``/mapa?line=...`` link.
MAP_WEBAPP_BASE = os.environ.get("ANDORRA_CLI_MAP_URL", "")


def _render_route(polyline, stops, out_path, **kwargs):  # pragma: no cover - image I/O
    from .maps import render_route

    return render_route(polyline, stops, out_path, **kwargs)


def _render_live(buses, out_path, **kwargs):  # pragma: no cover - image I/O
    from .maps import render_live

    return render_live(buses, out_path, **kwargs)


def bus_line_map(
    line: str,
    *,
    client: http.HttpClient | None = None,
    render=None,
    map_dir: str = MAP_DIR,
) -> dict:
    """Render a map of a bus line's current route (road geometry + every stop).

    Returns ``map_path`` (a local PNG the bridge uploads) and the stop list, or a
    message when no bus of that line is circulating right now.
    """
    render = render or _render_route
    jid = moute.line_journey_id(line, client=client)
    if not jid:
        return {
            "line": line,
            "map_path": None,
            "message": f"No hi ha cap bus de la línia {line} en circulació ara mateix.",
        }
    route = moute.journey_details(jid, client=client)
    slug = re.sub(r"[^a-z0-9]+", "-", line.lower()).strip("-") or "linia"
    path = os.path.join(map_dir, f"line_{slug}.png")
    count = len(route.stops)
    subtitle = f"→ {route.direction} · {count} parades" if route.direction else f"{count} parades"
    render(route.polyline, route.stops, path, title=f"Línia {line.upper()}", subtitle=subtitle)
    return {
        "line": line,
        "direction": route.direction,
        "stops": route.stops,
        "map_path": path,
        "interactive_url": MAP_WEBAPP_BASE + "/mapa?line=" + quote(line.strip().upper()),
    }


def bus_live_map(
    *,
    client: http.HttpClient | None = None,
    render=None,
    map_dir: str = MAP_DIR,
) -> dict:
    """Render ONE map with every bus circulating in Andorra right now."""
    render = render or _render_live
    buses = [b.to_dict() for b in moute.live_buses(client=client)]
    if not buses:
        return {"map_path": None, "count": 0, "message": "No hi ha cap bus en circulació ara mateix."}
    path = os.path.join(map_dir, "live_buses.png")
    render(buses, path)
    return {"map_path": path, "count": len(buses)}
