"""Educació pack — the three school systems and how residents enrol.

Andorra runs three publicly funded school systems in parallel (Andorran, French and
Spanish), each with its own calendar set yearly. There is no clean open feed for the
exact dates, so we don't hard-code them: we give residents the three systems, the
official links (calendar, enrolment) and where enrolment is done, and point to the
Seu Electrònica / Ministeri d'Educació for the authoritative, current dates.
"""
from __future__ import annotations

MINISTERI = "https://www.govern.ad/ca/educacio"

#: The three school systems, with a short note and the official reference.
SISTEMES: tuple[dict, ...] = (
    {
        "sistema": "Sistema educatiu andorrà",
        "nota": "Escola andorrana (maternal, primera i segona ensenyança, batxillerat).",
        "url": "https://www.educand.ad/",
    },
    {
        "sistema": "Sistema educatiu francès",
        "nota": "Escoles franceses a Andorra (gestió Ministère + Govern).",
        "url": "https://www.govern.ad/ca/educacio",
    },
    {
        "sistema": "Sistema educatiu espanyol",
        "nota": "Escoles espanyoles (congregacionals i estatals) a Andorra.",
        "url": "https://www.educacionyfp.gob.es/andorra.html",
    },
)

#: Key resident education procedures, each resolvable on the Seu Electrònica.
GESTIONS: tuple[dict, ...] = (
    {"gestio": "Matrícula escolar", "cerca": "matricula escolar"},
    {"gestio": "Beques i ajuts a l'estudi", "cerca": "beca estudi"},
    {"gestio": "Targeta magna / transport escolar", "cerca": "transport escolar"},
)


def info() -> dict:
    """The three school systems, enrolment procedures and official links."""
    return {
        "sistemes": [dict(s) for s in SISTEMES],
        "gestions": [dict(g) for g in GESTIONS],
        "calendari_oficial": MINISTERI,
        "nota": (
            "Andorra té tres sistemes escolars amb calendaris propis fixats cada any. "
            "No dono dates concretes; consulta el calendari oficial del Ministeri "
            "d'Educació. La matrícula i les beques es fan a la Seu Electrònica "
            "(usa tramit_cercar)."
        ),
        "font": MINISTERI,
    }
