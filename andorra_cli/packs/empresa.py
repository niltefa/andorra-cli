"""Company formation pack — the official steps to set up a business in Andorra.

The *order* of the tràmits to create a company (SL/SA) is procedural knowledge,
but the tràmits themselves live in the official Seu Electrònica (``e-tramits.ad``).
So :func:`info` keeps the honest ordered checklist and **resolves each step to its
current official procedure live** (via :mod:`gestions`), instead of hardcoding
links. It invents no fees, capital figures or deadlines — those are at the
official procedure. A step done off the Seu (notary, CASS) carries no live lookup.
"""
from __future__ import annotations

from ..core import http

#: The two usual company types.
TIPUS = (
    {"sigla": "SL", "nom": "Societat Limitada", "nota": "La forma habitual per a pimes."},
    {"sigla": "SA", "nom": "Societat Anònima", "nota": "Per a projectes de més envergadura."},
)

#: The ordered steps. ``cerca`` is the term looked up LIVE in the Seu Electrònica;
#: ``None`` when the step is done off the Seu (notary) or by its own body (CASS).
PASSOS = (
    {
        "num": 1,
        "titol": "Denominació social",
        "organisme": "Govern · Registre de Societats",
        "descripcio": "Reserva el nom de la societat.",
        "cerca": "denominació social",
    },
    {
        "num": 2,
        "titol": "Inversió estrangera",
        "organisme": "Govern",
        "descripcio": "Autorització prèvia, només si algun soci no és resident.",
        "cerca": "inversió estrangera",
    },
    {
        "num": 3,
        "titol": "Constitució davant notari",
        "organisme": "Notaria",
        "descripcio": "Estatuts i aportació del capital social.",
        "cerca": None,
    },
    {
        "num": 4,
        "titol": "Inscripció al Registre de Societats Mercantils",
        "organisme": "Govern · Registre de Societats",
        "descripcio": "La societat passa a existir jurídicament.",
        "cerca": "registre de societats",
    },
    {
        "num": 5,
        "titol": "NRT (Número de Registre Tributari)",
        "organisme": "Govern · Tributs",
        "descripcio": "Identificació fiscal de l'empresa.",
        "cerca": "registre tributari",
    },
    {
        "num": 6,
        "titol": "Autorització de comerç / obertura",
        "organisme": "El teu Comú",
        "descripcio": "Permís d'activitat a la parròquia on obris.",
        "cerca": "comerç",
    },
    {
        "num": 7,
        "titol": "Alta a la CASS",
        "organisme": "CASS",
        "descripcio": "Empresa i treballadors a la seguretat social.",
        "cerca": None,
        "web": "https://www.cass.ad",
    },
)


def _resolve_step(step: dict, client: http.HttpClient | None) -> dict:
    """Attach the current official tràmit(s) to a step, looked up live."""
    from . import gestions

    out = dict(step)
    term = step.get("cerca")
    if not term:
        return out
    disponible = True
    try:
        rows = gestions.cercar(term, limit=3, client=client)["resultats"]
    except http.HttpError:
        rows = []
        disponible = False
    out["tramits_oficials"] = rows  # live {titol, codi, url}, [] if unreachable
    out["tramits_oficials_disponible"] = disponible  # False => source was down, not empty
    return out


def info(*, client: http.HttpClient | None = None) -> dict:
    """Guided checklist to create a company, with each step's tràmit resolved LIVE.

    The step order is procedural knowledge; the official procedures behind each
    step are fetched on demand from the Seu Electrònica, never hardcoded.
    """
    return {
        "resum": "Muntar una societat (SL o SA) a Andorra són uns 7 tràmits oficials, en ordre.",
        "tipus_societat": [dict(t) for t in TIPUS],
        "passos": [_resolve_step(p, client) for p in PASSOS],
        "relacionat": {
            "tramit_exacte": "tramit_cercar('crear societat') dona el formulari oficial concret.",
            "cita": "cita_previa / cita_watch_add per a l'hora on calgui presencialment.",
            "comerc": "comu_info per al tràmit de comerç del teu comú.",
        },
        "font": "Govern d'Andorra · Seu Electrònica (e-tramits.ad, en viu), CASS, Comuns",
        "nota": "No invento imports, capital mínim ni terminis; es confirmen al tràmit oficial.",
    }
