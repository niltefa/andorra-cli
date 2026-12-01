"""Ski-resorts pack — official live snow-report & webcam links for Andorra's resorts.

The resorts publish live slope/lift/snow status on their own sites, server-rendered
with no open API. Rather than scrape fragile figures (and risk being wrong), this
pack returns the authoritative links — verified to exist — so the user always gets
the current, official status. Pure and offline.
"""
from __future__ import annotations

ESTACIONS: tuple[dict, ...] = (
    {
        "nom": "Grandvalira",
        "sectors": "Encamp · Canillo · El Tarter · Soldeu · Grau Roig · Pas de la Casa",
        "web": "https://www.grandvalira.com/ca",
        "estat_pistes": "https://www.grandvalira.com/ca/estacio/estat-de-pistes",
        "webcams": "https://www.grandvalira.com/ca/estacio/webcams",
        "lat": 42.5760, "lon": 1.6670,  # base de Soldeu (aprox.)
    },
    {
        "nom": "Pal Arinsal (Vallnord)",
        "sectors": "Pal · Arinsal",
        "web": "https://www.palarinsal.com/ca",
        "estat_pistes": "https://www.palarinsal.com/ca/estacio/comunicat-neu",
        "webcams": "https://www.palarinsal.com/ca/webcams",
        "lat": 42.5720, "lon": 1.4860,  # base d'Arinsal (aprox.)
    },
    {
        "nom": "Ordino Arcalís",
        "sectors": "Arcalís (La Massana / Ordino)",
        "web": "https://www.ordinoarcalis.com/ca",
        "estat_pistes": "https://www.ordinoarcalis.com/ca/estacio/estat-de-pistes",
        "webcams": "https://www.ordinoarcalis.com/ca/webcams",
        "lat": 42.6320, "lon": 1.5190,  # base d'Arcalís (aprox.)
    },
)

#: All three alpine resorts stream their live slope cameras through Feratel's
#: ``webtv`` platform, embedded on each resort's own (verified) webcams page.
PROVEIDOR_WEBCAM = "Feratel (webtv)"

#: Stable, keyless live-image URL per Feratel camera id — verified to return the
#: CURRENT JPEG with no referer and no session token (so it behaves exactly like
#: the road cameras' ``gif_url``: the bridge/Telegram can fetch it directly and it
#: always shows the live frame). ``{id}`` is the Feratel camera id; ``35`` is the
#: Andorra package. The companion ``…/webcams/andorra/<slug>`` is the camera's own
#: official Feratel page.
FERATEL_IMATGE = "https://wtvpict.feratel.com/picture/35/{id}.jpeg"
FERATEL_PAGINA = "https://www.feratel.com/webcams/andorra/{slug}"
#: Short timelapse CLIP (mp4) of the camera's latest hours — the animated version
#: of the still, verified to exist for every camera except the FlyingCam. It is
#: referer-protected, so only the bridge (which fetches + transcodes it) uses it.
FERATEL_VIDEO = "https://stsfc001.feratel.com/streams/latest/1/{id}.mp4?dcsdesign=WTP_feratel.com"

#: Every live slope camera of the three alpine resorts. Ids, names and slugs are
#: verified against Feratel's own canonical webcam URLs (never invented); the
#: image URL above always serves that camera's current frame.
CAMERES: tuple[dict, ...] = (
    # Grandvalira
    {"id": 15045, "nom": "El Tarter · Pi de Migdia", "estacio": "Grandvalira", "slug": "canillo/el-tarter-pi-de-migdia-15045"},
    {"id": 15050, "nom": "Grau Roig", "estacio": "Grandvalira", "slug": "encamp/grau-roig-sector-grau-roig-15050"},
    {"id": 15055, "nom": "Pas de la Casa", "estacio": "Grandvalira", "slug": "encamp/pas-de-la-casa-15055"},
    {"id": 15056, "nom": "Pas de la Casa · Coll Blanc", "estacio": "Grandvalira", "slug": "encamp/pas-de-la-casa-coll-blanc-15056"},
    {"id": 15060, "nom": "Soldeu · Espiolets", "estacio": "Grandvalira", "slug": "canillo/soldeu-espiolets-15060"},
    {"id": 15061, "nom": "Soldeu · Estadi Creand", "estacio": "Grandvalira", "slug": "canillo/soldeu-estadi-creand-15061"},
    {"id": 15065, "nom": "Canillo · El Forn", "estacio": "Grandvalira", "slug": "canillo/canillo-el-forn-15065"},
    {"id": 15090, "nom": "Encamp · Cortals", "estacio": "Grandvalira", "slug": "encamp/encamp-cortals-15090"},
    {"id": 76100, "nom": "Grandvalira · FlyingCam", "estacio": "Grandvalira", "slug": "canillo/grandvalira-flyingcam-76100", "video": False},
    # Pal Arinsal
    {"id": 15035, "nom": "Arinsal · La Tossa", "estacio": "Pal Arinsal", "slug": "la-massana/arinsal-la-tossa-15035"},
    {"id": 15036, "nom": "Arinsal · Port Negre", "estacio": "Pal Arinsal", "slug": "la-massana/arinsal-port-negre-15036"},
    {"id": 15037, "nom": "Arinsal · Igloo", "estacio": "Pal Arinsal", "slug": "la-massana/arinsal-igloo-15037"},
    {"id": 15040, "nom": "Pal · La Caubella", "estacio": "Pal Arinsal", "slug": "la-massana/pal-la-caubella-15040"},
    {"id": 15085, "nom": "Pal · Pla de la Cot", "estacio": "Pal Arinsal", "slug": "la-massana/pal-pla-de-la-cot-15085"},
    {"id": 15086, "nom": "Pal · Coll de la Botella", "estacio": "Pal Arinsal", "slug": "la-massana/pal-coll-de-la-botella-15086"},
    # Ordino Arcalís
    {"id": 15030, "nom": "Arcalís · Cap de la Coma", "estacio": "Ordino Arcalís", "slug": "ordino/arcalis-cap-de-la-coma-15030"},
    {"id": 15031, "nom": "Arcalís · Base sector La Coma", "estacio": "Ordino Arcalís", "slug": "ordino/arcalis-base-sector-la-coma-15031"},
)

#: Nordic skiing (esquí de fons): La Rabassa, managed by Naturlandia (Sant Julià).
NORDICA: tuple[dict, ...] = (
    {"nom": "Naturlandia · La Rabassa", "disciplina": "Esquí de fons / raquetes", "web": "https://www.naturlandia.ad"},
)

#: Official online platform to buy/recharge the season pass for all three alpine
#: resorts (Andorra Pass, Nord Pass, Mobile Pass; payment in instalments).
PLATAFORMA_FORFET = "https://temporada.grandvaliraresorts.com"

#: The official Govern procedure for a subsidised forfait (non-schooled people):
#: a live catalogue search so it never ships a guessed/expiring deep link.
FORFET_TRAMIT = "Forfet universitari i extraescolar (per a no escolaritzats)"
FORFET_TRAMIT_CERCA = "https://www.e-tramits.ad/tramits/ca/search?q=forfet"


def estacions() -> list[dict]:
    """The ski resorts with their official live snow-report and webcam links."""
    return [dict(e) for e in ESTACIONS]


def webcams(resort: str | None = None) -> list[dict]:
    """Live slope CAMERAS of Andorra's ski resorts — each with its current image.

    Just like the road cameras, every entry carries a direct live-image URL
    (``imatge``) that shows the camera's current frame, plus the camera's own
    official Feratel page (``pagina``). Pass ``resort`` to filter by a
    case-insensitive fragment of either the resort or the camera name — e.g.
    ``"grandvalira"`` / ``"arcalís"`` / ``"pal"`` for a whole resort, or
    ``"soldeu"`` / ``"pas de la casa"`` for a single spot. Ids and names are
    verified against Feratel; the image is always the real live frame, never a
    fabricated or cached snapshot.
    """
    needle = resort.lower().strip() if resort else None
    out: list[dict] = []
    for c in CAMERES:
        if needle and needle not in c["estacio"].lower() and needle not in c["nom"].lower():
            continue
        cam = {
            "estacio": c["estacio"],
            "nom": c["nom"],
            "imatge": FERATEL_IMATGE.format(id=c["id"]),
            "pagina": FERATEL_PAGINA.format(slug=c["slug"]),
            "proveidor": PROVEIDOR_WEBCAM,
        }
        if c.get("video", True):
            # animated timelapse clip (mp4); the bridge turns it into a GIF-like clip
            cam["video"] = FERATEL_VIDEO.format(id=c["id"])
        out.append(cam)
    return out


def forfait() -> dict:
    """Everything about the ski pass (forfait) — official links only, no invented prices.

    Covers buying it (the official Grandvalira Resorts platform + each resort's site),
    the season passes (Andorra Pass / Nord Pass), the Govern's subsidised procedure
    (searched live on the Seu Electrònica), the schoolchildren route and comunal
    subsidies. Prices change daily and are commercial, so this never states them — it
    sends the resident to the authoritative source.
    """
    return {
        "comprar": {
            "plataforma": PLATAFORMA_FORFET,
            "nota": "Compra i recàrrega en línia del forfet de temporada per a les tres estacions (Andorra Pass, Nord Pass, Mobile Pass; pagament a terminis). També a la botiga de Grandvalira Resorts.",
        },
        "estacions": [{"nom": e["nom"], "sectors": e["sectors"], "web": e["web"], "estat_pistes": e["estat_pistes"]} for e in ESTACIONS],
        "nordica": [dict(n) for n in NORDICA],
        "passis_temporada": ["Andorra Pass (3 estacions)", "Nord Pass (accés de vianants a les telecabines)"],
        "tramit_oficial": {
            "titol": FORFET_TRAMIT,
            "descripcio": "Forfet subvencionat per a persones no escolaritzades (universitaris i extraescolar) — tràmit del Govern.",
            "cerca": FORFET_TRAMIT_CERCA,
            "nota": "Fes servir tramit_cercar('forfet') per obtenir el tràmit oficial exacte amb el seu enllaç.",
        },
        "forfet_escolar": "Per als escolars es gestiona a través de l'escola / l'esport escolar (cerca 'esport escolar' amb tramit_cercar).",
        "subvencions": "Alguns comuns subvencionen el forfet dels seus residents; consulta el teu comú amb comu_info.",
        "preus": "No els indico perquè són comercials i canvien cada dia; mira'ls a la plataforma o a la web de l'estació.",
        "font": "Estacions d'esquí d'Andorra · Grandvalira Resorts · Seu Electrònica (enllaços oficials)",
    }
