"""MCP server — exposes Andorra CLI to any agent over the Model Context Protocol.

Run it over stdio for Claude Desktop (or any MCP client), or over streamable HTTP for a
remote deployment. The tool bodies live in :mod:`andorra_cli.tools`; this module
only adapts them to MCP, so it needs the optional ``mcp`` dependency.
"""
from __future__ import annotations

from . import tools


def build_server():  # pragma: no cover - requires optional `mcp` dependency
    try:
        from mcp.server import MCPServer as _Server  # mcp >= 2.x
    except ImportError:
        try:
            from mcp.server.fastmcp import FastMCP as _Server  # mcp 1.x
        except ImportError as exc:
            raise SystemExit(
                "The MCP SDK is not installed. Install it with: pip install 'mcp[cli]'"
            ) from exc

    server = _Server("andorra-cli")

    @server.tool()
    def news_latest(source: str | None = None, limit: int = 10, query: str | None = None) -> list[dict]:
        """Latest Andorran news headlines."""
        return tools.news_latest(source, limit, query)

    @server.tool()
    def rtva_noticies(categoria: str | None = None, limit: int = 20, query: str | None = None) -> list[dict]:
        """Latest headlines from RTVA / Andorra Difusió, the public broadcaster (rtva.ad). Optional section: societat, politica, cultura, economia, esports. Official server-rendered data, nothing invented."""
        return tools.rtva_noticies(categoria, limit, query)

    @server.tool()
    def rtva_programacio(nomes_esports: bool = False, limit: int = 60) -> dict:
        """RTVA's LIVE TV/radio programming grid — what's on and when (Andorra time), fetched live from rtva.ad. Set nomes_esports=true for just the sports broadcasts and shows (e.g. an FC Andorra football match on TV). Nothing hardcoded."""
        return tools.rtva_programacio(nomes_esports, limit)

    @server.tool()
    def on_veure_el_partit(query: str | None = None) -> dict:
        """Where to watch the game: the matches on a "TV BAR" channel (Andorra Telecom's live sports schedule) + Andorra's bars and pubs (OpenStreetMap) + the operator's official "partits als bars" page. query narrows to a team/competition (e.g. FC Andorra). All live."""
        return tools.on_veure_el_partit(query)

    @server.tool()
    def cass_novetats(limit: int = 15) -> dict:
        """Newest CASS (Caixa Andorrana de Seguretat Social — the resident's social security) procedures and news, live from cass.ad's RSS feed. Nothing hardcoded."""
        return tools.cass_novetats(limit)

    @server.tool()
    def cass_metges(especialitat: str | None = None, parroquia: str | None = None, query: str | None = None, limit: int = 30, pages: int = 1) -> dict:
        """CASS convened health providers in Andorra — the doctors and clinics where a CASS-covered resident gets the official reimbursement. Filter by especialitat (e.g. fisioterapeutes, dentistes, psicologia), parroquia and/or free-text query over name/specialty/address. pages fetches more of the directory (up to 24). Live from cass.ad, never hardcoded."""
        return tools.cass_metges(especialitat, parroquia, query, limit, pages)

    @server.tool()
    def cass_hub() -> dict:
        """The resident's map of CASS: official entry points to do every social-security gestió — 'CASS en línia' (the transactional portal, with certificate/credentials), certificats, reimbursement rules, pension simulator, maternity/paternity and the self-employed section — plus contact. Official cass.ad links only; the tool never stores or impersonates credentials."""
        return tools.cass_hub()

    @server.tool()
    def duana_andorra() -> dict:
        """Customs guide for leaving Andorra (the traveller's franquícies): tobacco, alcohol, perfume and general-value allowances with ORIENTATIVE per-adult amounts, which authority governs each direction (Spain/France), and the official sources to check the limits in force. Never fabricates a 'live' amount — the amounts in force are at the official customs sources (govern.ad duana, French douane, Spanish AEAT)."""
        return tools.duana_andorra()

    @server.tool()
    def events_upcoming(parish: str | None = None, query: str | None = None, limit: int = 20) -> list[dict]:
        """Upcoming events in Andorra (far more complete than agenda.ad alone): merges the live agenda.ad RSS with a headless-browser cache of eventlab.ad, which aggregates agenda.ad, Andorra Turisme, cinemes, Caldea, hotels, comuns and the football federation. Filter by parish or free text; each event's origin is in `category`. Nothing invented."""
        return tools.events_upcoming(parish, query, limit)

    @server.tool()
    def places_search(kind: str = "restaurant", query: str | None = None, parish: str | None = None, limit: int = 25) -> list[dict]:
        """Search restaurants and points of interest in Andorra."""
        return tools.places_search(kind, query, parish, limit)

    @server.tool()
    def tramits_search(query: str | None = None, category: str | None = None) -> list[dict]:
        """Search Andorran administrative procedures (curated quick set)."""
        return tools.tramits_search(query, category)

    @server.tool()
    def gestions_andorra() -> dict:
        """Resident gestiones hub: official service portals (Seu Electrònica, cita prèvia/tel 150, impostos, immigració, CASS, BOPA, horaris) + the official catalogue themes and profiles, with links."""
        return tools.gestions_andorra()

    @server.tool()
    def tramit_cercar(query: str, limit: int = 15) -> dict:
        """Live on-demand search of the OFFICIAL procedure catalogue (Seu Electrònica, e-tramits.ad): matching procedures with their official link to do them. For any 'how do I…/what do I need for…' paperwork question."""
        return tools.tramit_cercar(query, limit)

    @server.tool()
    def certificat_digital() -> dict:
        """Official guide to the DIGITAL CERTIFICATE — the electronic identity needed to do procedures online and sign documents (prerequisite for the Seu Electrònica). Official govern.ad pages: how to get it, types, activation, e-signature, prices, help, Oficina d'Identificació Administrativa. Official links only."""
        return tools.certificat_digital()

    @server.tool()
    def gestio_assistida(tramit: str) -> dict:
        """Help a resident actually DO a procedure: resolves the matching official tràmit(s) live on the Seu Electrònica and returns the step-by-step to complete and SIGN it with the Cartera Digital app (same flow on e-tramits.ad and the comuns' seus). Never submits anything — the app signature is a mandatory human step; this takes the resident right up to it."""
        return tools.gestio_assistida(tramit)

    @server.tool()
    def cita_previa(oficina: str | None = None, servei: str | None = None) -> dict:
        """LIVE Govern appointment availability (cita.govern.ad). Read-only: shows when the next slots are, never books. No args → offices; office only → its services; office+service → next available dates and times (slots). Links to the official page to reserve. For 'quan hi ha cita / primer hueco per a X'."""
        return tools.cita_previa(oficina, servei)

    @server.tool()
    def salut_andorra() -> dict:
        """Andorra's public HEALTH system: urgent-care numbers (116 medical permanence, 112 emergencies), the hospital (Nostra Senyora de Meritxell), and verified official links (SAAS, centres sanitaris, metge referent, salut mental, CASS). Official links only, nothing invented. Today's on-duty pharmacy: farmacia_guardia."""
        return tools.salut_andorra()

    @server.tool()
    def salut_centres() -> dict:
        """LIVE map of Andorra's health facilities (hospitals, clinics, doctors' offices) from OpenStreetMap — names, parish and coordinates, fetched in real time. Complements salut_andorra (official links + urgent-care numbers)."""
        return tools.salut_centres()

    @server.tool()
    def salut_centres_oficials(query: str | None = None) -> dict:
        """OFFICIAL primary-care centres (CAP) and the hospital in Andorra, from the SAAS/government mobility feed: each with name, address, phone, e-mail and opening hours, plus coordinates (hospital first, then the 11 CAPs). Optional `query` filters by name or address (e.g. 'encamp', 'sant julia', 'pas de la casa'). Authoritative data, never invented — unlike salut_centres (OpenStreetMap). For urgent-care numbers and official links use salut_andorra."""
        return tools.salut_centres_oficials(query)

    @server.tool()
    def turisme(categoria: str | None = None, parroquia: str | None = None, query: str | None = None, limit: int = 40) -> dict:
        """Official TOURIST points of interest in Andorra (Govern open data, ~395 sights): churches, mountain refuges, viewpoints, campsites, parks and sports spots, each with name, category, parish, altitude, website and coordinates. Filter by `categoria` ('esglesia', 'refugi', 'camping', 'parc', 'esports', 'transport', 'punts interes'…), `parroquia`, and/or a name `query` (all accent-insensitive). The `categories` field lists what's available. Real official data, never invented."""
        return tools.turisme(categoria, parroquia, query, limit)

    @server.tool()
    def patrimoni_cultural(tipus: str | None = None, parroquia: str | None = None, classificacio: str | None = None, query: str | None = None, limit: int = 40) -> dict:
        """Andorra's OFFICIAL protected CULTURAL-HERITAGE assets (Govern open data, ~126 béns immobles BIC/BI): churches, medieval bridges, manor houses, schools, fountains, each with classification, type, architectural style, period (datació, e.g. 'Segles IX-XII'), parish, address and coordinates. Filter by `tipus` ('esglesia', 'pont', 'casa pairal', 'escola'…), `parroquia`, `classificacio` ('monument', 'zona arqueologica', 'conjunt arquitectonic'…) and/or a name `query` (all accent-insensitive). `tipus_disponibles` lists the asset types. Real official data, never invented."""
        return tools.patrimoni_cultural(tipus, parroquia, classificacio, query, limit)

    @server.tool()
    def arbres_singulars(parroquia: str | None = None, query: str | None = None, limit: int = 40) -> dict:
        """Andorra's SINGULAR (protected) TREES (Govern open data, ~269 trees listed as natural monuments): each with its place/toponym, parish, the reason it's protected (`rao`, which notes the species and traits), approximate age (`edat`), height in metres (`alcada_m`), trunk girth in cm (`perimetre_cm`) and coordinates. Filter by `parroquia` and/or a name/place `query` (accent-insensitive). Official 2017 data; some specimens may have been felled (stated in `rao`). Never invented."""
        return tools.arbres_singulars(parroquia, query, limit)

    @server.tool()
    def estanys_andorra(query: str | None = None, nomes_amb_nom: bool = False, limit: int = 40) -> dict:
        """Andorra's mountain LAKES (Govern open data, ~182 lakes and tarns, ~83 named): the iconic alpine lakes (Estany de Creussans, de Més Amunt, dels Meners de la Coma, Estany Mort…), each with its altitude (m), surface area (m²) and coordinates. Named lakes first, highest altitude first. Optional `query` filters by name (accent-insensitive); set `nomes_amb_nom=true` to drop the unnamed tarns. Complements refugis (mountain refuges) and camins_gr (GR trails). Real official data, never invented."""
        return tools.estanys_andorra(query, nomes_amb_nom, limit)

    @server.tool()
    def geocodifica_adreca(query: str, numero: str | None = None, parroquia: str | None = None, limit: int = 20) -> dict:
        """GEOCODER: turn an Andorran street ADDRESS into coordinates, from the Govern's official address register (~11,600 INSPIRE addresses). Put the street in `query` (a trailing house number is auto-detected, or pass `numero`); optionally filter by `parroquia`. The street is matched ACCENT-INSENSITIVELY — 'cami de les marrades 5' finds 'camí de les Marrades, 5', 'avinguda meritxell 23' pins that doorway. Returns each matching address with `via`, `numero`, `poble`, `parroquia`, `codi_postal` and lat/lon (put them as venues on the map), plus `vies_coincidents`. Official coordinates, never invented."""
        return tools.geocodifica_adreca(query, numero, parroquia, limit)

    @server.tool()
    def geocodifica_inversa(lat: float, lon: float, radi_m: int = 250, limit: int = 5) -> dict:
        """REVERSE GEOCODER: given a point (`lat`, `lon` in WGS84), return the nearest official Andorran addresses ordered by distance (each with `distancia_m`), from the Govern's address register (~11,600 INSPIRE addresses). Search radius `radi_m` metres (default 250); widen it if the result is empty (remote/mountain points may have no address nearby). Use it to answer 'what address is this point / this pin?'. Official addresses and distances, never invented."""
        return tools.geocodifica_inversa(lat, lon, radi_m, limit)

    @server.tool()
    def parcella_edificabilitat(lat: float, lon: float) -> dict:
        """REVERSE-GEOCODE a point to its BUILDABILITY PARCEL (Edificabilitat, Govern open data). Given `lat`, `lon` (WGS84), returns the parcel(s) the point falls in, each with its buildability `codi` (A, B2, C1…), the governing geological `risc` (e.g. 'Corrents d'Arrossegalls'), the locality (`zona`), and the official `estudi` (study PDF) and `llegenda` links. Coverage is limited to the localities with a buildability study, so points outside them return none. No ownership data — Andorra's property cadastre is not public. Official classification, never invented; the exact meaning of each code is in the study/legend."""
        return tools.parcella_edificabilitat(lat, lon)

    @server.tool()
    def riscos_geologics(lat: float, lon: float) -> dict:
        """REVERSE-GEOCODE a point to its GEOLOGICAL-HAZARD profile (Perillositat geològica, Govern open data). Given `lat`, `lon` (WGS84), returns the natural hazards affecting the point — rockfall (caiguda de blocs), debris flows (corrents d'arrossegalls), shallow slides (esllavissades), large movements (grans moviments) — each with its level (`nivell`: molt baixa / baixa / mitjana / alta / molt alta), ordered worst-first, plus the overall `nivell_maxim`. Coverage is limited to the studied areas, so some points return none. Official hazard zoning, never invented. Useful for 'is this spot exposed to rockfall/landslides?'."""
        return tools.riscos_geologics(lat, lon)

    @server.tool()
    def espais_protegits(lat: float | None = None, lon: float | None = None) -> dict:
        """Andorra's PROTECTED NATURAL SPACES (Govern open data). With NO coordinates, LISTS them — the Parc Natural del Comapedrosa and Parc Natural de la Vall de Sorteny, and the Vall del Madriu-Perafita-Claror (a UNESCO World Heritage cultural landscape) — each with its surface (`area_km2`) and official declaration reference (BOPA). Given `lat` and `lon` (WGS84), instead REVERSE-GEOCODES the point: which protected space it falls in (`dins` true/false, `espais`). Official data, never invented."""
        return tools.espais_protegits(lat, lon)

    @server.tool()
    def comu_info(parroquia: str | None = None) -> dict:
        """Local administration (COMÚ / parish council): with a parish name, that comú's verified website, online-procedures (seu electrònica) link, phone and address; with none, all seven. For comunal paperwork (cens/padró, foc i lloc, impostos comunals, obres) the national Seu Electrònica doesn't cover."""
        return tools.comu_info(parroquia)

    @server.tool()
    def comu_tramits(parroquia: str, query: str | None = None) -> dict:
        """LIVE catalogue of a comú's online procedures (tràmits) from its seu electrònica — for comuns on the ecityclic platform (e.g. Encamp, Ordino), each tràmit with its official link; optionally filter by a search term. For comunal paperwork the national Seu Electrònica doesn't cover (cens/padró, foc i lloc, impostos comunals, obres)."""
        return tools.comu_tramits(parroquia, query)

    @server.tool()
    def tramit_detall(tramit: str) -> dict:
        """Read a specific procedure's OFFICIAL detail sheet (Seu Electrònica): who can request it, prior requirements, steps, period, PRICE, max resolution time and appeals, plus the official link to do it. `tramit` = a code (e.g. GV000303) or the full e-tramits.ad URL from tramit_cercar. Use it to answer 'what do I need / how much for procedure X'."""
        return tools.tramit_detall(tramit)

    @server.tool()
    def bopa_search(
        query: str | None = None,
        year: int | None = None,
        organism: str | None = None,
        topic: str | None = None,
        limit: int = 10,
    ) -> dict:
        """Full-text search of the BOPA (Official Gazette) with optional filters. If the search index is down, `disponible` is false and `cerca_oficial` links to the same search on the official bopa.ad: give the user that link."""
        return tools.bopa_search(query, year=year, organism=organism, topic=topic, limit=limit)

    @server.tool()
    def bopa_latest(limit: int = 10) -> dict:
        """Most recent BOPA documents."""
        return tools.bopa_latest(limit)

    @server.tool()
    def bopa_document(doc_id: str) -> dict:
        """Full TEXT of one BOPA document by its `id` (from bopa_search results) — the whole official edict plus the official PDF link, fetched live. Use after bopa_search to read or cite a specific document in full."""
        return tools.bopa_document(doc_id)

    @server.tool()
    def bopa_watch_add(
        query: str | None = None,
        year: int | None = None,
        organism: str | None = None,
        topic: str | None = None,
        label: str = "",
    ) -> dict:
        """Create a BOPA alert: new matching documents are pushed to Telegram."""
        return tools.bopa_watch_add(query, year, organism, topic, label)

    @server.tool()
    def bopa_watch_list() -> list[dict]:
        """List active BOPA alerts."""
        return tools.bopa_watch_list()

    @server.tool()
    def bopa_watch_remove(watch_id: str) -> dict:
        """Remove a BOPA alert by id."""
        return tools.bopa_watch_remove(watch_id)

    @server.tool()
    def cita_watch_add(office: str, service: str, before: str = "", label: str = "") -> dict:
        """Create a cita prèvia alert for a Govern office+service (by name): when a slot opens it's pushed to Telegram. Optional 'before' (YYYY-MM-DD) fires only for slots on or before a target date. The honest 'notify me when an appointment is free' — only real availability, never invented."""
        return tools.cita_watch_add(office, service, before=before or None, label=label)

    @server.tool()
    def cita_watch_list() -> list[dict]:
        """List the active cita prèvia alerts."""
        return tools.cita_watch_list()

    @server.tool()
    def cita_watch_remove(watch_id: str) -> dict:
        """Remove a cita prèvia alert by id."""
        return tools.cita_watch_remove(watch_id)

    @server.tool()
    def itv_info() -> dict:
        """Andorra ITV guide: station, price, documents, hours and booking links."""
        return tools.itv_info()

    @server.tool()
    def empresa_crear() -> dict:
        """Guided checklist to set up a company (SL/SA) in Andorra: the official tràmits in order (denominació, inversió estrangera, notari, registre, NRT, comerç al comú, CASS), each with its Seu Electrònica link. No invented fees/capital; pair with tramit_cercar for the exact form."""
        return tools.empresa_crear()

    @server.tool()
    def feda_talls() -> dict:
        """LIVE electricity-outage warnings from FEDA (Andorra's national electricity utility): whether there's a power cut or incident right now, plus the official scheduled-outages page. Fetched live from FEDA's public API — an empty list means no warning at the moment."""
        return tools.feda_talls()

    @server.tool()
    def viatjar() -> dict:
        """Leaving Andorra: international coach (Andbus → Barcelona centre/airport, Lleida, Toulouse) and nearest airports (Andorra–La Seu d'Urgell with Chalair flights from 2027, Barcelona El Prat, Toulouse), with official booking links. Link-out only, no invented prices. For the free urban bus inside Andorra use the real-time bus tools."""
        return tools.viatjar_info()

    @server.tool()
    def viatjar_requisits() -> dict:
        """Requirements to travel ABROAD from Andorra (passport, tourist visas, traveller registry, official recommendations), fetched LIVE from the Ministeri d'Afers Exteriors portal — official current links, nothing hardcoded or invented."""
        return tools.viatjar_requisits()

    @server.tool()
    def habitatge_cercar(operation: str | None = None, max_price: float | None = None, min_rooms: int | None = None, parish: str | None = None, query: str | None = None, limit: int = 20) -> dict:
        """Live real-estate listings for Andorra aggregated across several Andorran portals (BuscoCasa, Nou Aire, ...) — fetched in real time, never hardcoded, and each portal is fetched only if its robots.txt allows it. Filter by operation ("rent"/"sale"), max price (€), minimum rooms, parish or free text. The result lists which `portals` were covered."""
        return tools.habitatge_cercar(operation, max_price, min_rooms, parish, query, limit)

    @server.tool()
    def segona_ma_cercar(query: str | None = None, max_price: float | None = None, parish: str | None = None, limit: int = 20) -> dict:
        """Live second-hand classifieds for Andorra from busco.ad (fetched in real time, only if robots.txt allows it; never hardcoded). Filter by max price (€), parish or free text. A private Andorran portal, not an official source — flagged as such in the result."""
        return tools.segona_ma_cercar(query, max_price, parish, limit)

    @server.tool()
    def feina_ofertes(query: str | None = None, parish: str | None = None, limit: int = 20) -> dict:
        """Job offers for Andorra: the official Servei d'Ocupació hub (how to register, contact), public-sector calls searched live in the BOPA, and live private-portal offers (buscofeina.ad, flagged as non-official). Andorra's Govern publishes no open feed of private offers, so this combines the official entry point with the live private listings. Filter live offers by parish or free text."""
        return tools.feina_ofertes(query, parish, limit)

    @server.tool()
    def subhastes_actives(query: str = "subhasta", limit: int = 15, only_saig: bool = False) -> dict:
        """Auction edicts (subhastes) from the BOPA Official Gazette: judicial auctions (Saig) and public tenders, each with its official bopa.ad URL, a `kind` (judicial/tender) and a `doc_id` to read the full edict with bopa_document. Set only_saig=true for just the Saig's judicial auctions."""
        return tools.subhastes_actives(query, limit=limit, only_saig=only_saig)

    @server.tool()
    def stats_overview() -> list[dict]:
        """Andorra's headline statistics (population, GDP, inflation, life expectancy)."""
        return tools.stats_overview()

    @server.tool()
    def stats_indicator(key: str) -> dict | None:
        """One Andorra statistic by key (poblacio, pib, pib_per_capita, inflacio…)."""
        return tools.stats_indicator(key)

    @server.tool()
    def estadistica_search(query: str = "", size: int = 20) -> list[dict]:
        """Search the Govern open-data catalogue (població, carreteres, carburants, usos del sòl…)."""
        return tools.estadistica_search(query, size=size)

    @server.tool()
    def estadistica_data(layer_url: str, where: str = "1=1", limit: int = 50) -> list[dict]:
        """Fetch rows of a Govern feature-service layer (service_url + '/0') — e.g. a població series."""
        return tools.estadistica_data(layer_url, where=where, limit=limit)

    @server.tool()
    def benzineres() -> list[dict]:
        """List Andorra's fuel stations (benzineres): name, town, road and products sold."""
        return tools.benzineres()

    @server.tool()
    def refugis() -> list[dict]:
        """Andorra's mountain refuges: altitude, capacity, equipment, access, GR trails, photo, coords."""
        return tools.refugis()

    @server.tool()
    def serveis_utils() -> dict:
        """Andorra's useful directory: emergency numbers (112/110/118/116/hospital) and official links."""
        return tools.serveis_utils()

    @server.tool()
    def wikiloc_rutes(activitat: str = "senderisme") -> dict:
        """Wikiloc links to Andorra GPS routes (senderisme, trail, btt, bici, raquetes, esqui_muntanya…)."""
        return tools.wikiloc_rutes(activitat)

    @server.tool()
    def preus_carburants(carburant: str | None = None, parish: str | None = None, limit: int = 40) -> dict:
        """Official Andorran fuel prices (Govern · Oficina de l'Energia): per station and fuel type (SP95/SP98/Gasoil/GLP…) in €/L. Returns the cheapest station per fuel + the full list, filterable by fuel, parish or brand."""
        return tools.preus_carburants(carburant, parish, limit)

    @server.tool()
    def calendari_fiscal(year: int | None = None) -> dict:
        """Andorra's recurring tax calendar (IRPF, IGI, corporate tax) with declaration windows + upcoming deadlines; links to the official impostos.ad."""
        return tools.calendari_fiscal(year)

    @server.tool()
    def punts_reciclatge(limit: int = 300) -> dict:
        """Recycling drop-off points in Andorra (OpenStreetMap: location, materials, parish) + official waste resources. Also a live map layer."""
        return tools.punts_reciclatge(limit=limit)

    @server.tool()
    def educacio_andorra() -> dict:
        """Andorra's three school systems (Andorran/French/Spanish) with official links, enrolment procedures (via tramit_cercar) and the official school-calendar reference."""
        return tools.educacio_andorra()

    @server.tool()
    def festius_andorra(year: int | None = None) -> dict:
        """Andorra's national public holidays for a year (default current) + the next upcoming ones."""
        return tools.festius_andorra(year)

    @server.tool()
    def berenadors(limit: int = 60) -> list[dict]:
        """Andorra's picnic & barbecue areas ("berenadors") from OpenStreetMap: name, type, parish, coordinates."""
        return tools.berenadors(limit)

    @server.tool()
    def farmacia_guardia() -> dict:
        """On-duty (emergency) pharmacy in Andorra today — day & night shift, plus Pas de la Casa — from the Govern's official roster, with the PDF link."""
        return tools.farmacia_guardia()

    @server.tool()
    def pagines_grogues(
        query: str | None = None,
        categoria: str | None = None,
        parish: str | None = None,
        limit: int = 40,
    ) -> dict:
        """Andorra business directory ("pàgines grogues"): named businesses from OpenStreetMap (name, category, phone, website, address, parish) + a link to the official paginesgrogues.ad."""
        return tools.pagines_grogues(query, categoria, parish, limit)

    @server.tool()
    def punts_recarrega(parish: str | None = None, limit: int = 60) -> list[dict]:
        """Electric-vehicle charging points in Andorra from OpenStreetMap (name/operator, parish, coordinates), optional parish filter. Also a live map layer."""
        return tools.punts_recarrega(parish, limit=limit)

    @server.tool()
    def pagines_grogues_oficial(categoria: str, parish: str | None = None, limit: int = 20) -> dict:
        """Live on-demand lookup of ONE category on the official directory paginesgrogues.ad (Andorra Telecom), as a user would: businesses with name, phone, address, parish + total count. Attributed; not stored."""
        return tools.pagines_grogues_oficial(categoria, parish, limit)

    @server.tool()
    def camins_gr() -> list[dict]:
        """Andorra's long-distance GR trails (GR-11, GRP, HRP, Coronallacs, GR-7…) with length, climb, grade, time."""
        return tools.camins_gr()

    @server.tool()
    def poblacio_andorra(per_parroquia: bool = False) -> list[dict]:
        """Andorra's population 2003–2025: per populated place with yearly series, or totals by parish."""
        return tools.poblacio_andorra(per_parroquia)

    @server.tool()
    def radiografia_andorra() -> dict:
        """Generate the 'Radiografia d'Andorra' living document (població, charts, macro, refugis, festius)."""
        return tools.radiografia_andorra()

    @server.tool()
    def poblacio_grafic(poble: str) -> dict:
        """Living document with the population line-chart of one Andorran town (2003–2025)."""
        return tools.poblacio_grafic(poble)

    @server.tool()
    def poblacio_ranking(creix: bool = True, limit: int = 10) -> list[dict]:
        """Andorran towns ranked by population growth % (creix=False for the most-shrinking)."""
        return tools.poblacio_ranking(creix, limit)

    @server.tool()
    def cerca_global(query: str) -> dict:
        """Unified search across Andorran news, BOPA and the events agenda for a term."""
        return tools.cerca_global(query)

    @server.tool()
    def poblacio_comparar(pobles: str) -> dict:
        """Living document comparing several Andorran towns' population (comma-separated names)."""
        return tools.poblacio_comparar(pobles)

    @server.tool()
    def esqui_estacions() -> list[dict]:
        """Andorra's ski resorts with official live snow-report and webcam links (Grandvalira, Pal Arinsal, Arcalís)."""
        return tools.esqui_estacions()

    @server.tool()
    def esqui_webcams(resort: str = "") -> list[dict]:
        """Live slope cameras of Andorra's ski resorts WITH the current image — like the road cameras: each has a direct live-image URL (`imatge`), its official Feratel page (`pagina`), and (almost all) an animated timelapse `video` (mp4, the GIF-like moving version). Grandvalira, Pal Arinsal, Ordino Arcalís. Optional `resort` fragment filters by resort or spot ('grandvalira', 'arcalís', 'pal', 'soldeu', 'pas de la casa'…). Real live feed; no snapshot invented. To show: put `imatge` in the photos array for the still, or `video` in the animations array for the moving clip."""
        return tools.esqui_webcams(resort or None)

    @server.tool()
    def forfait() -> dict:
        """Everything about the ski pass (forfait): where to buy (official platform + resorts), season passes (Andorra/Nord Pass), nordic (La Rabassa), the Govern subsidised procedure (tramit_cercar('forfet')), schoolchildren route and comunal subsidies. Official links only, no invented prices."""
        return tools.forfait()

    @server.tool()
    def telecom_andorra() -> dict:
        """Andorra Telecom & broadcast: the national operator's services (mobile, fibre/Internet, TV, landline, roaming) + the tourist eSIM, the public broadcaster RTVA, and radio stations with FM frequencies. Official links only, no prices (commercial); FM frequencies are orientative with rtva.ad as the official source."""
        return tools.telecom_andorra()

    @server.tool()
    def telecom_esports(categoria: str | None = None, query: str | None = None, nomes_bar: bool = False, limit: int = 80) -> dict:
        """Andorra Telecom's LIVE sports-TV schedule: every match with its competition, time, category and the channel(s) + dial it airs on. Filter by categoria (futbol, bàsquet, motor, golf, tennis, rugbi…), by team/competition (query, e.g. 'FC Andorra'), or nomes_bar=true for matches on a 'TV BAR' channel. Fetched live from Andorra Telecom's public API, nothing hardcoded."""
        return tools.telecom_esports(categoria, query, nomes_bar, limit)

    @server.tool()
    def aparcaments(parish: str | None = None, query: str | None = None, limit: int = 40) -> dict:
        """Andorra's public car parks live from OpenStreetMap: location, capacity and type (surface/underground/multi-storey), optionally filtered by parish or name. For LIVE free spaces use ocupacio_aparcaments; here the official comú counters are linked in `temps_real`."""
        return tools.aparcaments(parish, query, limit)

    @server.tool()
    def ocupacio_aparcaments(parish: str | None = None) -> dict:
        """LIVE free spaces per public car park in Andorra la Vella, from the comú's official real-time counter (sit.andorralavella.ad): free/total per park, how full each is (estat), the aggregate, and a TREND per park (s'està omplint / s'està buidant / estable) vs the previous reading. Only Andorra la Vella has an open live feed; for other parishes use aparcaments().temps_real. Real occupancy, never invented."""
        return tools.ocupacio_aparcaments(parish)

    @server.tool()
    def aparcaments_oficials(query: str | None = None, limit: int = 80) -> dict:
        """Official public car parks across ALL parishes, from the Govern mobility data (not OpenStreetMap): name + capacity (places) for the comuns' own list, covering parishes OSM may miss. Not live free spaces (use ocupacio_aparcaments for Andorra la Vella). Optional `query` filters by name."""
        return tools.aparcaments_oficials(query, limit)

    @server.tool()
    def punts_carrega(parish: str | None = None, query: str | None = None, limit: int = 40) -> list[dict] | dict:
        """Public EV CHARGING points in Andorra, official government mobility data: each gives the street address, how many sockets (`endolls`), the parish (from the AD postal code) and coordinates. Filter by `parish` (Canillo, Encamp, Ordino, La Massana, Andorra la Vella, Sant Julià de Lòria, Escaldes-Engordany) and/or a name `query`. Per-socket real-time availability is not published in this source."""
        return tools.punts_carrega(parish, query, limit)

    @server.tool()
    def cicland(query: str | None = None, limit: int = 40) -> dict:
        """Public Cicland secure bike-parking stations in Andorra (official government mobility data): each gives the place (`lloc`), how many anchoring points (`punts`) it has, and coordinates. Optional `query` filters by place name. Real-time occupancy is not published in this source."""
        return tools.cicland(query, limit)

    @server.tool()
    def gimnasos(parish: str = "", limit: int = 40) -> dict:
        """Gyms & sports centres (gimnasos) in Andorra from OpenStreetMap (name, phone, website, address, parish, coords), optionally by parish. Open data (ODbL), partial coverage, never invented."""
        return tools.gimnasos(parish or None, limit)

    @server.tool()
    def botigues(tipus: str = "", parish: str = "", limit: int = 40) -> dict:
        """Shops (botigues/tiendas) in Andorra from OpenStreetMap, optionally by TYPE (category fragment: 'roba', 'fleca', 'sabat', 'electr', 'joguin'…) and parish. For supermarkets use supermercats()."""
        return tools.botigues(tipus or None, parish or None, limit)

    @server.tool()
    def supermercats(parish: str = "", limit: int = 40) -> dict:
        """Supermarkets (supermercats) in Andorra from OpenStreetMap (name, chain, address, parish, coords), optionally by parish — plus honest PRICE guidance (`preus`). No official open per-product price feed exists, so it never invents/compares shelf prices: it links to Carrefour·Andorra 2000's real online shop and the official IPC/inflació. Use this when asked about food prices or comparing supermarkets."""
        return tools.supermercats(parish or None, limit)

    @server.tool()
    def transport_routes() -> list[dict]:
        """List Andorra's bus lines."""
        return tools.transport_routes()

    @server.tool()
    def transport_stops(query: str, limit: int = 10) -> list[dict]:
        """Find Andorra bus stops by name, with coordinates."""
        return tools.transport_stops(query, limit)

    @server.tool()
    def transport_next_bus(stop: str, after: str | None = None, limit: int = 6) -> dict:
        """Next bus departures from the stop matching the given name."""
        return tools.transport_next_bus(stop, after, limit)

    @server.tool()
    def cameras_list(query: str | None = None, limit: int = 12) -> list[dict]:
        """Live Andorran traffic cameras (coordinates + animated GIF URL)."""
        return tools.cameras_list(query, limit)

    @server.tool()
    def weather_forecast(place: str | None = None) -> dict:
        """Current weather and 5-day forecast for a place in Andorra."""
        return tools.weather_forecast(place)

    @server.tool()
    def meteo_estacions() -> list[dict]:
        """LIVE readings from Andorra's OFFICIAL weather stations (Servei Meteorològic Nacional, meteo.ad open observations feed): per station the current temperature (ºC), humidity (%), wind (direction/speed) and altitude, highest station first, with the observation time (UTC). Real measurements, never invented. Use this for 'quina temperatura fa ara a Pal/Arcalís/Andorra la Vella' type questions; for the multi-day forecast use meteo_muntanya."""
        return tools.meteo_estacions()

    @server.tool()
    def meteo_muntanya(place: str | None = None) -> dict:
        """Snow/mountain forecast for a place in Andorra (parish or ski point like Pas de la Casa, Grau Roig, Soldeu, Arcalís, Pal): freezing level (cota de neu), snow depth, whether it's snowing at that altitude, and a 5-day snowfall forecast (Open-Meteo, no key). Avalanche danger stays in butlleti_allaus."""
        return tools.meteo_muntanya(place)

    @server.tool()
    def qualitat_aire(place: str | None = None) -> dict:
        """Live air quality for a place in Andorra: European AQI with level and advice, pollutants (PM2.5/PM10/NO2/O3/SO2/CO) and UV index (Open-Meteo/CAMS, no key)."""
        return tools.qualitat_aire(place)

    @server.tool()
    def pollen(place: str | None = None) -> dict:
        """Live pollen levels for a place in Andorra (grass, birch, alder, olive, mugwort, ragweed) with grains/m³ and an indicative level. Seasonal (Open-Meteo/CAMS, no key)."""
        return tools.pollen(place)

    @server.tool()
    def butlleti_allaus() -> dict:
        """Andorra's avalanche danger bulletin reference: official source (meteo.ad/estatneu), the European 1-5 danger scale (Catalan) and the three zones. No live level (no open feed); never invented."""
        return tools.butlleti_allaus()

    @server.tool()
    def traffic_incidents() -> list[dict]:
        """Current road incidents: roadworks, accidents, queues, closures."""
        return tools.traffic_incidents()

    @server.tool()
    def snow_status() -> dict:
        """Snow alert status: whether a snow alert is active, the active road snow phases (fase/color/how many stretches, e.g. FASE NEGRA), and any snowplows currently out."""
        return tools.snow_status()

    @server.tool()
    def travel_times(query: str | None = None, limit: int = 40) -> list[dict]:
        """Live road travel times on Andorra's monitored corridors: each gives origin -> destination, `minuts` with current traffic, `minuts_lliure` (typical), `retard_min` (delay), `distancia_km`, a `transit` label (fluid/dens/congestionat) and when it was last updated. Optional `query` keeps corridors whose origin or destination contains the text (e.g. 'pas de la casa', 'sant julia'). Official government mobility feed; most corridors end at 'Km 0' (centre of Andorra la Vella)."""
        return tools.travel_times(query, limit)

    @server.tool()
    def bus_live() -> list[dict]:
        """Live bus positions across Andorra right now (real-time)."""
        return tools.bus_live()

    @server.tool()
    def bus_realtime(stop: str, limit: int = 8) -> dict:
        """Real-time departures with delays for a stop, by name."""
        return tools.bus_realtime(stop, limit)

    @server.tool()
    def bus_trip(origin: str, destination: str, limit: int = 3) -> list[dict]:
        """Plan bus journeys between two places in Andorra, by name."""
        return tools.bus_trip(origin, destination, limit)

    @server.tool()
    def bus_line_map(line: str) -> dict:
        """Render a map image of a bus line's route with all its stops."""
        return tools.bus_line_map(line)

    @server.tool()
    def bus_live_map() -> dict:
        """Render one map image with every bus circulating in Andorra right now."""
        return tools.bus_live_map()

    @server.tool()
    def bus_alerts() -> list[dict]:
        """Current public-transport service disruptions (empty if none)."""
        return tools.bus_alerts()

    @server.tool()
    def doc_create(title: str) -> dict:
        """Create a living web document (report/investigation) and return its URL."""
        return tools.doc_create(title)

    @server.tool()
    def doc_add_section(doc_id: str, heading: str = "", markdown: str = "") -> dict:
        """Append a Markdown section (tables, mermaid diagrams, charts) to a document."""
        return tools.doc_add_section(doc_id, heading, markdown)

    @server.tool()
    def doc_update_section(
        doc_id: str, section_id: str, heading: str | None = None, markdown: str | None = None
    ) -> dict:
        """Edit a section of a document (for corrections)."""
        return tools.doc_update_section(doc_id, section_id, heading, markdown)

    @server.tool()
    def doc_get(doc_id: str) -> dict | None:
        """Get a document's title and sections."""
        return tools.doc_get(doc_id)

    @server.tool()
    def doc_render(doc_id: str) -> dict:
        """Render the document and deliver it to the chat as a file."""
        return tools.doc_render(doc_id)

    return server


def main():  # pragma: no cover
    build_server().run()


if __name__ == "__main__":  # pragma: no cover
    main()
