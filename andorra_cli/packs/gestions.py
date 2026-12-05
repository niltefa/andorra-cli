"""Gestions pack — resident-facing administrative procedures (Seu electrònica).

Oriented to people who *live* in Andorra and need to get things done with the
administration. The authoritative catalogue of procedures is the Govern's Seu
Electrònica at ``e-tramits.ad`` (server-rendered, public). This pack:

* lists the official **themes** and **applicant profiles** of that catalogue (links
  back to the source — public government taxonomy, not reproduced content), and the
  key **service portals** a resident needs (appointments, taxes, immigration, social
  security…), with verified official URLs and phone numbers;
* performs a **live, on-demand search** of the official catalogue (as a resident
  would on the website) and returns the matching procedures with their official link
  to actually carry them out. Nothing is stored or redistributed.

Doing a procedure still needs the resident's own digital certificate on the official
site; this pack gets them to the right official page, never invents requirements.
"""
from __future__ import annotations

import html as _html
import re
from urllib.parse import quote

from ..core import http

BASE = "https://www.e-tramits.ad"
SEARCH_URL = f"{BASE}/tramits/ca/search"

#: On-demand lookups only: honest UA, polite rate-limit, short in-memory TTL.
_client = http.HttpClient(timeout=15.0, cache_ttl=300)

#: Official catalogue themes (verified from the Seu Electrònica), name → catalog path.
TEMATIQUES: tuple[tuple[str, str], ...] = (
    ("Administració local, assumptes socials i legislació", "procedurethemes-020000000"),
    ("Transport", "procedurethemes-020000001"),
    ("Cultura, esport i turisme", "procedurethemes-020000002"),
    ("Educació, formació i recerca", "procedurethemes-020000004"),
    ("Ocupació i treball", "procedurethemes-020000005"),
    ("Empreses i entitats sense ànim de lucre", "procedurethemes-020000006"),
    ("Indústria i medi ambient", "procedurethemes-020000007"),
    ("Medi ambient, agricultura i sostenibilitat", "procedurethemes-020000008"),
    ("Salut", "procedurethemes-020000009"),
    ("Habitatge i urbanisme", "procedurethemes-020000011"),
)

#: Official applicant profiles ("per a qui"), name → catalog path.
PERFILS: tuple[tuple[str, str], ...] = (
    ("Infància i família", "applicantprofile-020000000"),
    ("Estudiants", "applicantprofile-020000001"),
    ("Joves", "applicantprofile-020000002"),
    ("Persones amb discapacitat o dependència", "applicantprofile-020000003"),
    ("Persones grans", "applicantprofile-020000004"),
    ("Persona immigrant", "applicantprofile-020000005"),
    ("Personal docent i d'investigació", "applicantprofile-020000006"),
    ("Personal sanitari", "applicantprofile-020000007"),
    ("Empreses, associacions i fundacions", "applicantprofile-020000009"),
    ("Empleats públics", "applicantprofile-020000011"),
)

#: Key service portals a resident needs, with verified official URLs.
PORTALS: tuple[dict, ...] = (
    {
        "clau": "seu-electronica",
        "nom": "Seu Electrònica (tràmits en línia)",
        "descripcio": "Catàleg i tramitació en línia de tots els tràmits del Govern.",
        "url": f"{BASE}/tramits/ca",
        "telefon": "150",
    },
    {
        "clau": "cita-previa",
        "nom": "Cita prèvia · Servei de Tràmits del Govern",
        "descripcio": "Demana cita per a gestions presencials del Govern (immigració, impostos, funció pública…). Sistema oficial de cita prèvia.",
        "url": "https://cita.govern.ad/qmaticwebbooking/#/",
        "telefon": "150",
    },
    {
        "clau": "impostos",
        "nom": "Departament de Tributs i de Fronteres (impostos)",
        "descripcio": "IGI, IRPF i altres impostos; declaracions i cita prèvia.",
        "url": "https://www.impostos.ad/",
        "telefon": None,
    },
    {
        "clau": "immigracio",
        "nom": "Servei d'Immigració",
        "descripcio": "Permisos de residència i treball, renovacions, reagrupament.",
        "url": "https://www.immigracio.ad/",
        "telefon": None,
    },
    {
        "clau": "cass",
        "nom": "CASS · Seguretat Social",
        "descripcio": "Cotitzacions, reembossaments, targeta sanitària, pensions.",
        "url": "https://www.cass.ad/",
        "telefon": None,
    },
    {
        "clau": "bopa",
        "nom": "BOPA · Butlletí Oficial",
        "descripcio": "Lleis, edictes, concursos i adjudicacions oficials.",
        "url": "https://www.bopa.ad/",
        "telefon": None,
    },
    {
        "clau": "horaris-contactes",
        "nom": "Horaris i contactes del Govern",
        "descripcio": "Horaris, adreces i telèfons de les oficines d'atenció.",
        "url": "https://www.govern.ad/ca/horaris-i-contactes",
        "telefon": None,
    },
)


#: Common resident tasks by service. Each is either a verified official URL or a
#: suggested catalogue search (`cerca`) to run with the live lookup — so we never
#: ship a guessed deep link that could 404.
ACCESSOS: tuple[dict, ...] = (
    {"servei": "CASS", "gestio": "Reembossament de despeses mèdiques", "cerca": "reembossament CASS"},
    {"servei": "CASS", "gestio": "Afiliació / cotització", "cerca": "afiliacio seguretat social"},
    {"servei": "CASS", "gestio": "Cita prèvia", "url": "https://www.cass.ad/no-faci-cues"},
    {"servei": "Impostos", "gestio": "Declaració IRPF", "cerca": "IRPF declaracio"},
    {"servei": "Impostos", "gestio": "Liquidació IGI", "cerca": "IGI liquidacio"},
    {"servei": "Impostos", "gestio": "Cita prèvia", "url": "https://www.impostos.ad/cita-previa"},
    {"servei": "Immigració", "gestio": "Renovació del permís de residència", "cerca": "renovacio residencia"},
    {"servei": "Vehicles", "gestio": "Matriculació / transferència", "cerca": "registre de vehicles"},
)


#: The digital certificate — the electronic identity that unlocks online procedures.
#: Every link below is an official govern.ad page, verified to resolve.
CERTIFICAT_BASE = (
    "https://www.govern.ad/ca/tematiques/ciutadania-i-documentacio/certificat-digital"
)
CERTIFICAT_DIGITAL: tuple[dict, ...] = (
    {"tema": "Què és i com obtenir-lo", "url": CERTIFICAT_BASE},
    {"tema": "Tipologies de certificat", "url": f"{CERTIFICAT_BASE}/tipologies-de-certificat-digital"},
    {"tema": "Activa el teu certificat", "url": f"{CERTIFICAT_BASE}/activa-el-teu-certificat"},
    {"tema": "Signatura electrònica", "url": f"{CERTIFICAT_BASE}/signatura"},
    {"tema": "Preus", "url": f"{CERTIFICAT_BASE}/preus"},
    {"tema": "Recuperar la contrasenya", "url": f"{CERTIFICAT_BASE}/recuperar-la-contrasenya-d-acces-al-certificat"},
    {"tema": "Ajuda", "url": f"{CERTIFICAT_BASE}/ajuda"},
    {"tema": "Contacta", "url": f"{CERTIFICAT_BASE}/contacta-ns"},
    {"tema": "Oficina d'Identificació Administrativa", "url": "https://www.govern.ad/ca/ministeris-i-secretaries-d-estat/ministeri-de-justicia-i-interior/oficina-d-identificacio-administrativa"},
    {"tema": "Identificació remota (suport)", "url": "https://aplicacions.govern.ad/IdentificacioRemota/Support"},
)


def _tema_url(path: str) -> str:
    return f"{BASE}/tramits/ca/c/subcategories/{path}"


def certificat_digital() -> dict:
    """The official digital-certificate guide (how to get, activate and use it).

    The certificat digital is the electronic identity a resident needs to carry out
    procedures online and sign documents — the practical prerequisite for everything
    on the Seu Electrònica. Returns the official govern.ad pages; invents nothing.
    """
    return {
        "descripcio": (
            "El certificat digital és la identitat electrònica per fer tràmits en línia "
            "amb l'Administració i signar documents. És el requisit per tramitar a la Seu "
            "Electrònica."
        ),
        "enllacos": [dict(e) for e in CERTIFICAT_DIGITAL],
        "font": "Govern d'Andorra · Certificat digital (signaturaelectronica.ad)",
    }


#: The real e-tràmit signing flow — identical on e-tramits.ad and the comuns' seus
#: (Absis seu + the Govern's SAML identity provider + the Cartera Digital mobile app).
SIGNATURA_PASSOS: tuple[str, ...] = (
    "Obre l'enllaç oficial del tràmit a la Seu Electrònica.",
    "A identificar-te, tria 'Cartera Digital' (la identitat digital del Govern).",
    "Introdueix el teu NIA i confirma: arribarà una petició a l'app Cartera Digital del mòbil.",
    "Obre l'app al mòbil i APROVA la petició (la web espera uns segons mentrestant).",
    "Ja autenticat, omple el formulari (algunes dades ja vénen omplertes del teu perfil).",
    "Revisa el resum i SIGNA amb la Cartera Digital per presentar la sol·licitud.",
    "Desa el rebut/justificant que et dóna la Seu.",
)

#: What the resident needs on hand before starting.
SIGNATURA_REQUISITS: tuple[str, ...] = (
    "El teu NIA (Número d'Identificació Administrativa).",
    "L'app Cartera Digital instal·lada i activada al mòbil.",
    "El certificat digital actiu, si el tràmit concret el requereix.",
)


def gestio_assistida(text: str, *, client: http.HttpClient | None = None) -> dict:
    """Guide to actually DOING a procedure: the live official tràmit + how to sign it.

    Resolves the matching official tràmit(s) live on the Seu Electrònica and returns
    the step-by-step to complete it with the **Cartera Digital** app. It never submits
    anything: authenticating and signing in the app is a mandatory human step (by
    design, that is what protects the resident) — this takes you right up to it.
    """
    resultats_disponible = True
    try:
        resultats = cercar(text, limit=5, client=client)["resultats"]
    except http.HttpError:
        resultats = []
        resultats_disponible = False
    # Public detail of the best match: what to prepare before signing (who can
    # request it, requirements, documents needed, price, deadlines).
    fitxa: dict | None = None
    if resultats:
        try:
            fitxa = detall(resultats[0]["codi"], client=client)
        except http.HttpError:
            fitxa = None
    return {
        "tramit": text,
        "tramits_oficials": resultats,
        "resultats_disponible": resultats_disponible,
        "fitxa": fitxa,
        "preparacio": (
            "Abans de signar, recull les dades i documents que demana la 'fitxa' "
            "(requisits i documentació). L'assistent pot preparar-te els valors perquè "
            "només els enganxis i els revisis al formulari oficial; les teves dades "
            "personals ja venen omplertes de la Seu. Tu revises i signes a l'app."
        ),
        "com_signar": {
            "requisits": list(SIGNATURA_REQUISITS),
            "passos": list(SIGNATURA_PASSOS),
            "nota": (
                "L'aprovació i la signatura a l'app Cartera Digital les fas tu: cap eina "
                "pot signar per tu (és el control que t'identifica i et protegeix)."
            ),
        },
        "certificat": [dict(e) for e in CERTIFICAT_DIGITAL],
        "font": "Seu Electrònica · Govern d'Andorra (tràmit + fitxa en viu) + guia de signatura",
    }


def accessos() -> list[dict]:
    """Common resident tasks per service (verified link or suggested catalogue search)."""
    return [dict(a) for a in ACCESSOS]


def tematiques() -> list[dict]:
    """Official catalogue themes with their link, for browsing by subject."""
    return [{"nom": nom, "url": _tema_url(path)} for nom, path in TEMATIQUES]


def perfils() -> list[dict]:
    """Official applicant profiles ("per a qui") with their link."""
    return [{"nom": nom, "url": _tema_url(path)} for nom, path in PERFILS]


def portals() -> list[dict]:
    """The key service portals a resident needs (verified official URLs)."""
    return [dict(p) for p in PORTALS]


def _clean(fragment: str) -> str:
    """Strip tags, decode HTML entities (named & numeric) and collapse whitespace."""
    text = re.sub(r"<[^>]+>", " ", fragment)
    text = re.sub(r"<[^>]*$", " ", text)  # drop a trailing unclosed tag fragment
    text = _html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def parse_search(html: str) -> list[dict]:
    """Parse the official search page into ``{titol, codi, url}`` procedures (pure)."""
    results: list[dict] = []
    seen: set[str] = set()
    for match in re.finditer(
        r'<a href="(/tramits/[^"]+/p/([A-Za-z0-9]+))">(.*?)</a>', html, re.S
    ):
        href, codi, inner = match.group(1), match.group(2), match.group(3)
        if codi in seen:
            continue
        seen.add(codi)
        heading = re.search(r"<h2[^>]*>(.*?)</h2>", inner, re.S)
        titol = _clean(heading.group(1)) if heading else _clean(inner)
        results.append({"titol": titol, "codi": codi, "url": f"{BASE}{href}"})
    return results


def cercar(
    text: str,
    *,
    limit: int = 15,
    client: http.HttpClient | None = None,
) -> dict:
    """Live, on-demand search of the official procedure catalogue (Seu Electrònica).

    Returns the matching procedures with their official link. Raises
    :class:`http.HttpError` if the catalogue can't be reached.
    """
    client = client or _client
    url = f"{SEARCH_URL}?q={quote(text or '')}"
    html = client.get_text(url)
    rows = parse_search(html)
    return {
        "query": text,
        "url": url,
        "resultats": rows[: max(0, limit)],
        "total": len(rows),
        "font": "Seu Electrònica · Govern d'Andorra (e-tramits.ad)",
    }


#: A procedure detail section: its heading followed by the section content.
_SECTION_RE = re.compile(
    r'product-details__card__tit"?>\s*<h2>(.*?)</h2>\s*</div>', re.S
)
#: Where a section's content ends: the next section, the aside form, or a script.
_SECTION_STOP = re.compile(
    r"product-details__card__tit|product-details__aside|<script|<style"
)


def _detall_url(tramit: str) -> str:
    """Build the official detail URL from a bare code, a path, or a full URL.

    The slug in the path is decorative, so a procedure code alone (e.g.
    ``GV000303``) resolves to ``/tramits/p/GV000303``.
    """
    value = (tramit or "").strip()
    if value.startswith(BASE):
        return value
    code = re.sub(r"[^A-Za-z0-9]", "", value.rsplit("/p/", 1)[-1])
    return f"{BASE}/tramits/p/{quote(code)}"


def parse_detall(html: str) -> dict:
    """Parse a procedure detail page into ``{titol, resum, seccions}`` (pure).

    ``seccions`` is an ordered list of ``{titol, contingut}`` — the official
    headings a citizen needs (who can request it, prior requirements, steps,
    when, price, resolution time, appeals…). Nothing is invented: every value is
    the text the Seu Electrònica itself publishes.
    """
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
    titol = _clean(h1.group(1)) if h1 else None
    meta = re.search(r'<meta name="description" content="([^"]*)"', html)
    resum = _clean(meta.group(1)) if meta else None

    seccions: list[dict] = []
    for match in _SECTION_RE.finditer(html):
        heading = _clean(match.group(1))
        rest = html[match.end():]
        stop = _SECTION_STOP.search(rest)
        chunk = rest[: stop.start()] if stop else rest[:2000]
        contingut = _clean(chunk)
        if heading and contingut:
            seccions.append({"titol": heading, "contingut": contingut})
    return {"titol": titol, "resum": resum, "seccions": seccions}


def detall(
    tramit: str,
    *,
    client: http.HttpClient | None = None,
) -> dict:
    """Live, on-demand read of a procedure's official detail page.

    ``tramit`` is a procedure code (``GV000303``), a catalogue path, or a full
    e-tramits.ad URL (as returned by :func:`cercar`). Returns the requirements,
    steps, price and deadlines the Seu Electrònica publishes, plus the official
    link to carry it out. Raises :class:`http.HttpError` if it can't be reached.
    """
    client = client or _client
    url = _detall_url(tramit)
    html = client.get_text(url)
    data = parse_detall(html)
    data["url"] = url
    data["font"] = "Seu Electrònica · Govern d'Andorra (e-tramits.ad)"
    return data
