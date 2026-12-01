"""Useful-services pack — Andorra's emergency numbers and official online services.

A small, curated, offline reference (no network): the numbers people actually
need in a hurry plus the canonical links to the official services this assistant
already talks to. Figures are the stable, widely-published ones; when in doubt in
a real emergency, 112 is the single number that always works.
"""
from __future__ import annotations

from dataclasses import dataclass

#: (name, phone, note) — the core emergency numbers.
EMERGENCIES: tuple[tuple[str, str, str], ...] = (
    ("Emergències (número únic)", "112", "Qualsevol emergència, inclòs rescat de muntanya. En cas de dubte, truca aquí."),
    ("Policia", "110", "Línia alternativa: +376 872 000."),
    ("Bombers i ambulàncies", "118", "Incendis, accidents de trànsit i ambulància."),
    ("Urgències mèdiques (SAAS)", "116", "Consulta mèdica urgent; truca abans d'anar a urgències si pots."),
    ("Hospital Nostra Senyora de Meritxell", "+376 871 000", "Hospital de referència, a Escaldes-Engordany."),
)

#: (name, url) — official online services (all hosts this assistant can query).
SERVEIS_WEB: tuple[tuple[str, str], ...] = (
    ("Estat de carreteres, càmeres i incidències", "https://www.mobilitat.ad"),
    ("Temps i previsió meteorològica", "https://www.meteo.ad"),
    ("Tràmits en línia del Govern", "https://www.e-tramits.ad"),
    ("Butlletí Oficial (BOPA)", "https://www.bopa.ad"),
    ("Departament d'Estadística", "https://www.estadistica.ad"),
    ("Autobús en temps real", "https://www.busos.ad"),
    ("Turisme oficial d'Andorra", "https://www.visitandorra.com"),
)


@dataclass(frozen=True, slots=True)
class Servei:
    nom: str
    valor: str
    nota: str

    def to_dict(self) -> dict:
        return {"nom": self.nom, "valor": self.valor, "nota": self.nota}


def emergencies() -> list[Servei]:
    """The core emergency phone numbers for Andorra."""
    return [Servei(nom=n, valor=tel, nota=nota) for n, tel, nota in EMERGENCIES]


def serveis_web() -> list[Servei]:
    """Canonical links to Andorra's official online services."""
    return [Servei(nom=n, valor=url, nota="") for n, url in SERVEIS_WEB]


def directori() -> dict:
    """The full useful-services directory: emergency numbers and official links."""
    return {
        "emergencies": [s.to_dict() for s in emergencies()],
        "serveis_web": [s.to_dict() for s in serveis_web()],
    }
