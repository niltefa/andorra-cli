"""Central configuration: outbound allowlist, identity and cache/rate policy.

Keeping this in one place is a security feature: the set of hosts the whole
system may ever contact is enumerable and reviewable here, nowhere else.
"""
from __future__ import annotations

import os
from urllib.parse import urlsplit

__version__ = "0.1.0"

#: User-Agent sent on every request. Honest and contactable, per the
#: busos.ad ``llms.txt`` citation request and good-citizen scraping.
USER_AGENT = (
    "AndorraCLI/0.1 (+https://github.com/niltefa/andorra-cli; "
    "open-source Andorra assistant)"
)

#: Hard timeout (seconds) for any single HTTP request.
HTTP_TIMEOUT = 8.0

#: Default cache time-to-live (seconds) for fetched resources.
CACHE_TTL = 300

#: Minimum seconds between two requests to the same host (politeness).
MIN_REQUEST_INTERVAL = 0.5

def _dedicated_overpass_hosts() -> set[str]:
    """The host of a self-hosted Overpass server, if ``ANDORRA_OVERPASS_URL`` is set.

    A dedicated/local Overpass instance (see :mod:`andorra_cli.packs.places`) is only
    trusted when the operator explicitly configures it; its host is then allowed so the
    OSM tools can reach it. Nothing is hard-coded — the value comes from the environment.
    """
    raw = (os.environ.get("ANDORRA_OVERPASS_URL") or "").strip()
    host = (urlsplit(raw).hostname or "").lower() if raw else ""
    return {host} if host else set()


#: The ONLY hosts the system may contact. A request to anything else raises.
#: A host matches if it equals an entry or is a sub-domain of one.
ALLOWED_DOMAINS: frozenset[str] = frozenset(
    _dedicated_overpass_hosts() | {
        # News
        "bondia.ad",
        "diariandorra.ad",
        "elperiodic.ad",
        "altaveu.com",
        "ana.ad",
        "pobleandorra.ad",
        "laveulliure.ad",
        # RTVA / Andorra Difusió (public broadcaster). Section pages under /ca/ only,
        # which the site's robots.txt allows for user-triggered fetches; never /api/.
        "rtva.ad",
        # Real-estate listings (server-rendered). On-demand, user-initiated reads of
        # the public listing pages only — never crawled or stored, and each fetch is
        # gated live on the site's robots.txt (see packs/housing.py::robots_allows).
        "buscocasa.ad",
        "nouaire.com",
        # Classifieds siblings of BuscoCasa (same CMS): second-hand goods and jobs.
        "busco.ad",
        "buscofeina.ad",
        # Andorra Telecom — public sports-TV schedule API (dxp-bff), read-only.
        "andorratelecom.ad",
        # Comuns on the ecityclic platform — public tràmits catalogue (server-rendered),
        # read on demand (one catalogue page per request).
        "comuencamp.ad",
        "ordino.ad",
        # FEDA (national electricity utility) — public outage-warning API, read-only.
        "feda.ad",
        # CASS (social security) — public RSS feed of procedures/news and the
        # server-rendered directory of convened health providers. Read-only.
        "cass.ad",
        # Comú d'Andorra la Vella — its GIS (sit.andorralavella.ad) serves the
        # official real-time car-park occupancy as an ArcGIS feature layer.
        "andorralavella.ad",
        # Transport
        "busos.ad",
        "bus.ad",
        "raw.githubusercontent.com",  # community GTFS feed for Andorra buses
        "feda.hafas.cloud",  # Mou-te real-time bus backend (HAFAS)
        # Weather
        "meteo.ad",
        "api.open-meteo.com",  # forecast without registration
        "air-quality-api.open-meteo.com",  # air quality & UV (CAMS), no key
        # Official procedures catalogue (Seu Electrònica) — on-demand resident lookups
        "e-tramits.ad",
        "api.worldbank.org",  # Andorra macro indicators (population, GDP…)
        # Departament d'Estadística — ArcGIS Enterprise open-data portal.
        # (The feature services live on sig.govern.ad, already covered by govern.ad.)
        "estadistica.ad",
        # Government mobility open API (traffic cameras, snowplows, snow alert)
        "app.mobilitat.ad",
        "imgs.mobilitat.ad",  # camera GIFs
        # Official gazette & law
        "bopa.ad",
        "openbopa.org",
        "portaljuridicandorra.ad",
        # Government & procedures
        "govern.ad",
        "e-tramits.ad",
        "tramits.ad",
        # Justice — the Saig (judicial auctions / subhastes)
        "cambradelssaigs.ad",
        # Tourism, events & cultural agenda (official)
        "visitandorra.com",
        "agenda.ad",
        "andorra.ad",
        "cultura.ad",
        # Open geodata (places/restaurants)
        "overpass-api.de",
        "overpass.kumi.systems",  # Overpass mirror
        "maps.mail.ru",  # public Overpass mirror (most reliable); read-only bbox queries, no user data
        "nominatim.openstreetmap.org",
        # Official business directory (Andorra Telecom). ONLY for on-demand, single
        # user-initiated lookups (one category page per request) — never crawled,
        # stored or redistributed; honest User-Agent and rate-limited.
        "paginesgrogues.ad",
    }
)


def host_allowed(host: str) -> bool:
    """Return True if *host* is in the allowlist or is a sub-domain of one."""
    host = (host or "").lower().strip().rstrip(".")
    if not host:
        return False
    for domain in ALLOWED_DOMAINS:
        if host == domain or host.endswith("." + domain):
            return True
    return False
