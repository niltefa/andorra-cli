# Andorra CLI

🌐 [Català](README.md) · [Español](README.es.md) · **English** · [Français](README.fr.md)

**All of Andorra, in one voice.**
Andorra's data and services are scattered across dozens of sites, PDFs and portals
that don't talk to each other. Andorra CLI unifies them behind a single clean
interface so you can **just ask in plain words** —from your agent (Claude Desktop
or your own, over MCP) or from the terminal— and get a **real, live, verifiable**
answer. Nothing invented.

> Andorra has almost no official open APIs. That's exactly the gap Andorra CLI
> fills: normalizing what's scattered (RSS, open data, official GIS, polite
> scraping) and serving it coherently and honestly.

---

## What you can ask it

Real examples, the way you'd actually say them:

🚗 **Mobility & traffic**
- "How many free spaces are there **right now** at Parc Central?" → official
  real-time counter, with a trend (filling up / emptying out).
- "Show me the CG-2 traffic cameras" · "Any incidents on the roads?" · "How long
  from Encamp to Andorra la Vella right now?"
- "Where's my nearest bus and when does it come?" (real time) · "EV charging
  points in Escaldes".

🏔️ **Weather, snow & mountains**
- "What's the snow line tomorrow in Ordino?" · "Depth and snowfall forecast for
  the next 5 days."
- "Air quality and UV today" · "Pollen level this week."
- "Mountain refuges and GR trails" · "Hiking routes nearby."

📋 **Paperwork & administration**
- "What documents do I need to **renew my residency**?" (who, requirements, steps,
  price, deadline) · "Any **appointment** slots at the Govern this week?"
- "What does today's **BOPA** (official gazette) say about…?" (search + **full
  text**) · "Tax calendar: when is IGI due?"
- "Contact and procedures for my comú" · "**CASS** (social security) news" ·
  "Contracted doctors nearby."

🏠 **Everyday life**
- "**Rental** flats in Encamp under €1,200" → **live** listings from several
  Andorran real-estate portals.
- "**On-call pharmacy** tonight" · "Cheapest **petrol** right now" · "Any **power
  cut** in my area?"
- "Italian restaurant in Escaldes" · "Gyms open nearby" · "Recycling points".

🎭 **Leisure & culture**
- "What's on this weekend?" (cultural agenda) · "Today's news headlines" · "Ski
  resort webcams".
- "Where's the match on tonight and on which channel?" (sports TV schedule).

Everything comes from **official or verifiable sources**, fetched **on the spot**.
If a fact doesn't exist or can't be confirmed, the system tells you —it never makes
it up.

---

## How to use it

**From the terminal**, with nothing else installed:

```bash
python -m andorra_cli news --limit 5
python -m andorra_cli places --kind restaurant --query pizza
python -m andorra_cli bopa "llei del joc"
python -m andorra_cli doctor            # what each tool needs configured
```

**From your agent (MCP)** — Claude Desktop or any MCP client:

```bash
pip install -e ".[mcp]"
python -m andorra_cli.server            # stdio
```

```json
{
  "mcpServers": {
    "andorra": { "command": "python", "args": ["-m", "andorra_cli.server"] }
  }
}
```

Then you can ask it things like *"find me a rental flat in Encamp under €1,100"* or
*"what tax procedures are there?"*. The step-by-step setup is in
**[`SETUP.md`](SETUP.md)**.

---

## Why you can trust it

- **Nothing invented.** Every answer comes from a real, cited source; whatever
  can't be verified is clearly flagged.
- **Live.** Prices, free spaces, appointment slots or the BOPA are fetched on every
  query, not from a frozen list.
- **Legal and a good citizen.** It only contacts allow-listed domains, with an
  honest User-Agent, rate-limiting and caching; and each portal is read **only if
  its `robots.txt` allows it**.
- **Safe.** Reading is automatic; **doing** a transaction (pay, book, sign) goes
  through a layer with human confirmation and never stores your credentials.
- **Open and auditable.** MIT-licensed, a standard-library-only core and **100%
  test coverage**.

---

## Everything it covers

Each tool declares its **real source** and its **status**.

| Area | What it does | Real source | Status |
|------|--------|-----------|-------|
| **News** | Andorran press headlines | bondia, diari, altaveu, el poble, El Periòdic, La Veu Lliure (RSS) | ✅ live |
| **RTVA** | Headlines + **TV/radio schedule** (what's on and when) | `rtva.ad` | ✅ live |
| **Agenda** | **Multi-source** cultural agenda | agenda.ad + aggregator | ✅ live |
| **Places (OSM)** | Restaurants, POIs, car parks, picnic areas | OpenStreetMap / Overpass | ✅ live |
| **Bus (schedules)** | Stops, departures and line route | GTFS (community feed) | ✅ live |
| **Bus (real time)** | Live positions, departures and routes | FEDA/Mou-te (HAFAS) | ✅ live |
| **Roads** | Cameras, snowplows, incidents, travel time | `app.mobilitat.ad` | ✅ live |
| **Car parks** | Location and capacity + **free spaces IN REAL TIME** (A. la Vella, with trend) | OSM + Comú A. la Vella (SIT) | ✅ live |
| **EV / bike** | EV charging points and secure bike parking | Govern · mobility | ✅ live |
| **Weather** | Weather forecast | Open-Meteo (no sign-up) | ✅ live |
| **Snow / mountain** | Snow line, depth and snowfall over 5 days | Open-Meteo | ✅ live |
| **Air** | Air quality (AQI) + UV + pollen | Open-Meteo / CAMS | ✅ live |
| **Avalanches** | Danger bulletin (1-5 scale) + official source | meteo.ad/estatneu | 🔗 official link |
| **Fuel** | **Official prices** per station, live (volatile) | Govern · Energy Office | ✅ live |
| **Electricity** | FEDA **outage warnings** (is there a cut now?) | FEDA · virtual office | ✅ live |
| **Statistics** | Government open data (GIS) | ArcGIS `sig.govern.ad` | ✅ live |
| **Population / macro** | Population 2003–2025 · GDP (World Bank) | Govern GIS · World Bank | ✅ live |
| **Tourism / heritage** | ~395 POIs · ~126 cultural assets · ~269 trees · ~182 lakes | Government GIS | ✅ live |
| **Addresses / terrain** | Forward & reverse geocoder · buildability · geological risk · protected areas | INSPIRE registry · IDE Andorra | ✅ live |
| **Pharmacies** | **On-call** (day/night + Pas de la Casa) | official monthly PDF → JSON | ✅ live |
| **Yellow pages** | Businesses (OSM) + official lookup | OSM + paginesgrogues.ad | ✅ live |
| **Shopping** | Gyms, shops and supermarkets | OpenStreetMap | ✅ live |
| **Health** | Emergencies 116/112 + live health centres | Govern/SAAS + OSM | ✅ live |
| **CASS** | News + contracted doctors + procedures hub | `cass.ad` | ✅ live |
| **Procedures** | Catalogue + **procedure sheet** (requirements, price, deadline) live | Seu Electrònica `e-tramits.ad` | ✅ live |
| **Comuns** | Contact for the 7 comuns + live procedures catalogue | official sites + ecityclic | ✅ live |
| **Appointments** | Government availability live (read-only) | `cita.govern.ad` (Qmatic) | ✅ live |
| **Tax** | Calendar (IRPF, IGI, corporate) + upcoming deadlines | legal calendar + impostos.ad | 🔗 computed + official link |
| **Waste** | Recycling points + official resources | OSM + official services | ✅ live |
| **Education / business** | School systems + create an SL/SA step by step, live | official links + e-tramits.ad | business ✅ live · education 🔗 links |
| **Telecom / TV** | Andorra Telecom + FM radios + **sports TV schedule** | public `dxp-bff` API + OSM | ✅ live |
| **Travel / customs** | Leaving Andorra (buses/airports) + requirements + allowances | operators + Foreign Affairs + Customs | ✅ live / 📘 guide |
| **BOPA** | Search + **FULL TEXT** + alerts | openbopa.org + official PDF | ✅ live |
| **Auctions** | **Saig** judicial auctions + tenders, with full text | BOPA (Saig) | ✅ live |
| **Housing** | **Live** rentals/sales from **several portals** + filters | BuscoCasa, Nou Aire, … | ✅ live |
| **Jobs** | **Live** job offers + official Servei d'Ocupació hub + public-sector calls (BOPA) | Servei d'Ocupació (official) + BuscoFeina.ad | ✅ live |
| **Second-hand** | **Live** second-hand classifieds + filters (price, parish) | Busco.ad (private portal) | ✅ live |
| **Official meteo** | Live stations + official forecast | `meteo.ad` | 🟡 IP registration needed |
| **Actions** | Book, pay, sign a procedure | providers + certificate | 🔒 safe layer |

---

## Getting started

A few functions need a configuration step from you:

1. **Official meteo** → the `meteo.ad` API grants access **by fixed IP** after a
   form (Open Data). Until then the pack says so clearly, and weather already works
   via Open-Meteo with no sign-up.
2. **Paying or signing a procedure** → requires your **digital certificate** and
   signature. You act **on your own affairs**, with explicit confirmation and zero
   stored credentials.

`python -m andorra_cli doctor` tells you exactly what's left to configure.

---

## How it works

Every query follows the same path: an **official source** is read, a **pack** (pure
parser) normalizes it, and `tools.py` serves it to both the **CLI** and any
**agent over MCP**. All outbound traffic goes through a shared gatekeeper
(allowlist, rate-limit, cache and `robots.txt`).

```mermaid
flowchart LR
    SRC["Official / verifiable sources<br/>RSS · GIS · open data · portals"]
    GUARD{{"Network gatekeeper<br/>allowlist · rate-limit · cache · robots.txt"}}
    PACK["Domain pack<br/>(pure parser)"]
    MODEL["Normalized model"]
    TOOLS["tools.py<br/>(source of truth)"]
    CLI["CLI · terminal"]
    MCP["MCP server · agent"]

    SRC --> GUARD --> PACK --> MODEL --> TOOLS
    TOOLS --> CLI
    TOOLS --> MCP
```

**Reading** is automatic. **Acting** (pay, book, sign) goes through a separate
layer with four guarantees:

```mermaid
flowchart LR
    U["Agent / person"] --> Q{"Read or act?"}
    Q -->|Read| T["tools.py → live source"]
    Q -->|"Act (pay/book/sign)"| A["Actions layer<br/>scope · dry-run · human confirmation · audit"]
    A --> P["Provider + your certificate"]
```

---

## For developers

The flow is always the same: **source → pack (pure parser) → normalized model →
`tools.py` → CLI or MCP**. Adding a new domain = add a `pack`, its test with a
fixture, and register it.

- **Standard-library-only core** → portable, auditable, minimal attack surface.
  Heavy dependencies are optional.
- **Atomic and modular**: one *pack* per domain, pure functions, dependency
  injection (nothing hits the network without an injectable `client`).
- **100% coverage** (`--cov-fail-under=100`, branch) · outbound **allowlist** ·
  rate-limiting · caching · a **`robots.txt` gate** per portal.

```bash
pip install -e ".[dev]"
pytest                   # 560 tests, 100% coverage (branch)
python health_check.py   # live health harness for the external sources
```

> This repository contains **only the tools** (the `andorra_cli` package).
> Deployment components (document/map server, cron alert pollers, chatbot bridges,
> the [dedicated Overpass](deploy/overpass/README.md)) are install-specific and
> configured via environment variables.

Full architecture and configuration detail: **[`SETUP.md`](SETUP.md)**.

---

## License

MIT — see [`LICENSE`](LICENSE). Open project; data belongs to its respective
sources and citation is requested (e.g. busos.ad, agenda.ad, OSM).
