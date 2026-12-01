"""CASS pack — Caixa Andorrana de la Seguretat Social (the resident's social security).

The CASS is where every Andorran worker, self-employed and pensioner does their
social-security business: health reimbursements, pensions, maternity/paternity,
the CASS card, and the register of convened doctors and clinics. Its site
(``www.cass.ad``) is a Drupal 10 install that exposes two things cleanly, with no
private API and no JavaScript needed:

* a public **RSS feed** (``/rss.xml``) of the newest procedures and news, which
  :func:`novetats` reads live; and
* a server-rendered **directory of convened health providers in Andorra**
  (``professionals_salut_centre_convencionats_andorra``) — the list of doctors
  and clinics where a CASS-covered resident gets the official reimbursement —
  which :func:`metges` reads and filters live.

Everything else a resident needs to *act* (the online portal "CASS en línia", the
pension simulator, the reimbursement rules, the autónom contributions…) is a set
of stable official pages, returned by :func:`hub` as honest deep links. Nothing
here is invented: an item missing a title or link is dropped rather than guessed.
"""
from __future__ import annotations

import html as _html
import re
import unicodedata

from ..core import http

#: Canonical host (``cass.ad`` redirects to ``www.cass.ad``).
BASE = "https://www.cass.ad"

#: Live feed of the newest procedures / news (Drupal RSS).
FEED_URL = f"{BASE}/rss.xml"

#: Server-rendered directory of convened health providers in Andorra (paginated).
PROVEIDORS_URL = f"{BASE}/professionals_salut_centre_convencionats_andorra"

#: Hard cap on directory pages fetched in one call (the view has ~24 pages).
MAX_PAGES = 24

_ITEM_RE = re.compile(r"<item\b[^>]*>(.*?)</item>", re.S | re.I)
_TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S | re.I)
_LINK_RE = re.compile(r"<link>(.*?)</link>", re.S | re.I)
_DESC_RE = re.compile(r"<description>(.*?)</description>", re.S | re.I)
_DATE_RE = re.compile(r"<pubDate>(.*?)</pubDate>", re.S | re.I)
_TIME_RE = re.compile(r'datetime="([^"]+)"')
_TAG_RE = re.compile(r"<[^>]+>")

_PROVIDER_RE = re.compile(r'<li class="llistat-metges">(.*?)</li>', re.S)
_METGE_RE = re.compile(r'<span class="tramit-metge">(.*?)</span>', re.S)
_STRONG_RE = re.compile(r"<strong>(.*?)</strong>", re.S | re.I)
_DBLOCK_RE = re.compile(r'<div class="d-block">(.*?)</div>', re.S)

#: Andorra's parishes, used to pick the parish line out of a provider's address.
_PARISHES = (
    "Andorra la Vella",
    "Escaldes-Engordany",
    "Encamp",
    "La Massana",
    "Ordino",
    "Sant Julià de Lòria",
    "Canillo",
)


def _strip_tags(text: str) -> str:
    """HTML (or RSS-escaped HTML) → collapsed plain text.

    The feed escapes the body once (``&lt;p&gt;``): a single unescape turns it
    back into HTML, which the tag regex then strips.
    """
    plain = _TAG_RE.sub(" ", _html.unescape(text or ""))
    return " ".join(plain.split()).strip()


def _clean_link(raw: str) -> str:
    """Normalize a feed link: force https and drop the stray ``%20%09`` the CMS
    injects before some paths (an encoded space+tab)."""
    link = _html.unescape((raw or "").strip())
    link = re.sub(r"/(?:%20|%09|\s)+", "/", link)
    if link.startswith("http://"):
        link = "https://" + link[len("http://"):]
    return link


def parse_feed(payload: bytes) -> list[dict]:
    """Parse ``/rss.xml`` into ``{titol, url, resum, data}`` items (pure function).

    Tolerant by design: the feed carries an undefined ``&nbsp;`` entity and
    whitespace-polluted links, so this does not use a strict XML parser. An item
    without a title or link is skipped.
    """
    text = payload.decode("utf-8", errors="replace")
    items: list[dict] = []
    for block in _ITEM_RE.findall(text):
        tm = _TITLE_RE.search(block)
        lm = _LINK_RE.search(block)
        if not tm or not lm:
            continue
        titol = _html.unescape(tm.group(1).strip())
        url = _clean_link(lm.group(1))
        if not titol or not url:
            continue
        dm = _DATE_RE.search(block)
        data = dm.group(1).strip() if dm else None
        if not data:
            desc_raw = _DESC_RE.search(block)
            if desc_raw:
                tmv = _TIME_RE.search(_html.unescape(desc_raw.group(1)))
                data = tmv.group(1) if tmv else None
        resum = ""
        dm2 = _DESC_RE.search(block)
        if dm2:
            resum = _strip_tags(dm2.group(1))[:220]
        items.append({"titol": titol, "url": url, "resum": resum, "data": data})
    return items


def _parish_of(lines: list[str]) -> str | None:
    """The parish named in a provider's address lines, if any."""
    for line in lines:
        for parish in _PARISHES:
            if parish.lower() in line.lower():
                return parish
    return None


def parse_metges(payload: bytes) -> list[dict]:
    """Parse a providers-directory page into provider dicts (pure function).

    Each provider is ``{nom, especialitat, adreca, parroquia, telefon}``. A row
    without a name is skipped; empty fields are left as ``None``/``""`` rather
    than guessed.
    """
    text = payload.decode("utf-8", errors="replace")
    out: list[dict] = []
    for block in _PROVIDER_RE.findall(text):
        head = _METGE_RE.search(block)
        if not head:
            continue
        inner = head.group(1)
        strong = _STRONG_RE.search(inner)
        especialitat = _html.unescape(strong.group(1).strip()) if strong else ""
        # Name is the text before the <br>/<strong>.
        name_part = re.split(r"<br\s*/?>|<strong>", inner, maxsplit=1)[0]
        nom = _strip_tags(name_part)
        if not nom:
            continue
        lines = [_strip_tags(d) for d in _DBLOCK_RE.findall(block)]
        lines = [ln for ln in lines if ln]
        telefon = None
        address_lines: list[str] = []
        for ln in lines:
            low = ln.lower()
            if low.startswith("tel"):
                telefon = ln.split(":", 1)[-1].strip() if ":" in ln else ln
            else:
                address_lines.append(ln)
        parroquia = _parish_of(address_lines)
        adreca_parts = [ln for ln in address_lines if ln != parroquia]
        out.append(
            {
                "nom": nom,
                "especialitat": especialitat,
                "adreca": ", ".join(adreca_parts),
                "parroquia": parroquia,
                "telefon": telefon,
            }
        )
    return out


def _norm(text: str) -> str:
    """Lowercase, accent-folded, for forgiving substring matching."""
    folded = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in folded if not unicodedata.combining(c)).lower()


def novetats(
    *, limit: int = 15, client: http.HttpClient | None = None
) -> list[dict]:
    """The newest CASS procedures and news, live from ``cass.ad``'s RSS feed."""
    client = client or http.default_client
    data = client.get(FEED_URL)
    return parse_feed(data)[: max(0, limit)]


def metges(
    *,
    especialitat: str | None = None,
    parroquia: str | None = None,
    query: str | None = None,
    limit: int = 30,
    pages: int = 1,
    client: http.HttpClient | None = None,
) -> list[dict]:
    """Convened health providers in Andorra (where CASS reimburses), live.

    Fetches up to *pages* directory pages (capped at :data:`MAX_PAGES`) and filters
    locally, accent-insensitively, by *especialitat*, *parroquia* and/or a free
    *query* over name/specialty/address. Returns at most *limit* providers.
    """
    client = client or http.default_client
    pages = max(1, min(int(pages), MAX_PAGES))
    providers: list[dict] = []
    for page in range(pages):
        data = client.get(f"{PROVEIDORS_URL}?page={page}")
        batch = parse_metges(data)
        if not batch and page > 0:
            break  # ran past the last populated page
        providers.extend(batch)

    esp = _norm(especialitat) if especialitat else None
    par = _norm(parroquia) if parroquia else None
    qn = _norm(query) if query else None
    result: list[dict] = []
    for prov in providers:
        if esp and esp not in _norm(prov["especialitat"]):
            continue
        if par and par not in _norm(prov["parroquia"] or ""):
            continue
        if qn:
            hay = _norm(f"{prov['nom']} {prov['especialitat']} {prov['adreca']}")
            if qn not in hay:
                continue
        result.append(prov)
    return result[: max(0, limit)]


#: Curated, stable official entry points grouped by what the resident wants to do.
#: These are navigation (official URLs), not fabricated data — the live data lives
#: in :func:`novetats` and :func:`metges`.
HUB: dict[str, list[dict]] = {
    "En línia": [
        {"titol": "CASS en línia (àrea privada)", "url": f"{BASE}/acces-cass-online",
         "nota": "Portal transaccional: consultes i gestions amb certificat/credencials."},
        {"titol": "Sol·licitud de certificats", "url": f"{BASE}/sollicitud-de-certificats",
         "nota": "Certificats d'estar al corrent, de cotització, etc."},
        {"titol": "Modificació de dades personals", "url": f"{BASE}/modificacio-de-dades-personals",
         "nota": "Actualitzar adreça, compte bancari i altres dades."},
    ],
    "Salut i reemborsaments": [
        {"titol": "Reemborsament fins al 100%", "url": f"{BASE}/reemborsament-fins-100",
         "nota": "Qui té dret a la cobertura íntegra i com demanar-la."},
        {"titol": "Condicions d'abonament de despeses mèdiques", "url": f"{BASE}/condicions-abonament-de-despeses-mediques",
         "nota": "Com es reemborsen les despeses mèdiques."},
        {"titol": "Metges i centres convencionats", "url": f"{BASE}/convenis-prestadors",
         "nota": "Directori viu disponible a la tool cass_metges."},
        {"titol": "Targeta CASS", "url": f"{BASE}/targeta",
         "nota": "La targeta d'assegurat i com obtenir-la o renovar-la."},
    ],
    "Prestacions": [
        {"titol": "Prestació econòmica de jubilació", "url": f"{BASE}/prestacio-economica-jubilacio",
         "nota": "Requisits i càlcul de la pensió de jubilació."},
        {"titol": "Simulador de pensions", "url": f"{BASE}/simulador-de-pensions",
         "nota": "Estima la teva pensió segons els punts cotitzats."},
        {"titol": "Maternitat, paternitat i risc d'embaràs", "url": f"{BASE}/prestacions-de-maternitat-paternitat-risc-embaras",
         "nota": "Prestacions econòmiques per naixement i risc."},
    ],
    "Autònoms i empreses": [
        {"titol": "Compte propi (autònoms)", "url": f"{BASE}/compte-propi",
         "nota": "Alta i obligacions del treballador per compte propi."},
        {"titol": "Cotitzacions per compte propi", "url": f"{BASE}/cotitzacions-del-treballadors-per-compte-propi",
         "nota": "Bases i quotes de cotització."},
    ],
}

#: Contact / in-person point.
CONTACTE = {"titol": "Contacte i Àrea d'Atenció al Públic", "url": f"{BASE}/contacte"}


def hub() -> dict:
    """The resident's map of CASS: grouped official entry points + contact.

    Pure, offline navigation data (official ``cass.ad`` URLs); the live content is
    served by :func:`novetats` and :func:`metges`.
    """
    return {
        "font": BASE,
        "seccions": {name: list(items) for name, items in HUB.items()},
        "contacte": dict(CONTACTE),
        "nota": (
            "Per fer gestions cal entrar a 'CASS en línia' amb certificat digital "
            "o credencials; aquesta eina dona els accessos oficials i la informació "
            "en viu, mai no desa ni suplanta credencials."
        ),
    }
