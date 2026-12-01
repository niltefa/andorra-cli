"""Procedures (tràmits) pack — a curated index of common Andorran procedures.

Submitting or paying a procedure requires the citizen's **digital certificate**
and runs through the gated action layer, never silently. This pack is the safe,
read-only half: it tells you *what* a procedure is, whether it needs the
certificate, its fee, where it lives, and the steps to complete it.

The catalog is curated (not scraped) so it is stable and never returns broken
rows; each entry points at the official Seu electrònica (e-tramits.ad).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Tramit:
    """A single administrative procedure."""

    key: str
    name: str
    category: str
    requires_cert: bool
    url: str
    summary: str
    fee_eur: float | None = None
    steps: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "name": self.name,
            "category": self.category,
            "requires_cert": self.requires_cert,
            "url": self.url,
            "summary": self.summary,
            "fee_eur": self.fee_eur,
            "steps": list(self.steps),
        }


_SEU = "https://www.e-tramits.ad/tramits"

_COMMON_STEPS = (
    "Identifica't amb el certificat digital a la Seu electrònica.",
    "Omple el formulari i adjunta la documentació requerida.",
    "Revisa, signa electrònicament i envia.",
    "Paga la taxa si escau i desa el justificant.",
)

CATALOG: tuple[Tramit, ...] = (
    Tramit(
        key="certificat-digital",
        name="Sol·licitud del certificat digital",
        category="Identitat",
        requires_cert=False,
        url=_SEU,
        summary="Obtenció del certificat electrònic gratuït (OSCEPA) per operar a la Seu.",
        fee_eur=0.0,
        steps=(
            "Demana cita al Servei de Tràmits o al comú.",
            "Presenta't amb un document d'identitat vàlid.",
            "Signa el contracte de drets i obligacions i activa el certificat.",
        ),
    ),
    Tramit(
        key="certificat-residencia",
        name="Certificat de residència",
        category="Immigració",
        requires_cert=True,
        url=_SEU,
        summary="Acreditació oficial de la residència al Principat.",
        fee_eur=None,
        steps=_COMMON_STEPS,
    ),
    Tramit(
        key="irpf",
        name="Declaració de l'IRPF",
        category="Impostos",
        requires_cert=True,
        url=_SEU,
        summary="Presentació de la declaració de l'impost sobre la renda de les persones físiques.",
        fee_eur=None,
        steps=_COMMON_STEPS,
    ),
    Tramit(
        key="igi",
        name="Liquidació de l'IGI",
        category="Impostos",
        requires_cert=True,
        url=_SEU,
        summary="Declaració i liquidació de l'impost general indirecte per a empreses.",
        fee_eur=None,
        steps=_COMMON_STEPS,
    ),
    Tramit(
        key="permis-treball",
        name="Autorització de treball",
        category="Treball",
        requires_cert=True,
        url=_SEU,
        summary="Sol·licitud o renovació de l'autorització de treball i residència.",
        fee_eur=None,
        steps=_COMMON_STEPS,
    ),
    Tramit(
        key="registre-vehicle",
        name="Matriculació de vehicle",
        category="Mobilitat",
        requires_cert=True,
        url=_SEU,
        summary="Alta i matriculació d'un vehicle al Principat.",
        fee_eur=None,
        steps=_COMMON_STEPS,
    ),
    Tramit(
        key="certificat-penals",
        name="Certificat d'antecedents penals",
        category="Justícia",
        requires_cert=True,
        url=_SEU,
        summary="Emissió del certificat d'antecedents penals.",
        fee_eur=None,
        steps=_COMMON_STEPS,
    ),
    Tramit(
        key="empresa-nova",
        name="Constitució de societat / comerç",
        category="Empresa",
        requires_cert=True,
        url=_SEU,
        summary="Tràmits d'inici d'activitat econòmica i registre de comerç.",
        fee_eur=None,
        steps=_COMMON_STEPS,
    ),
)

_BY_KEY: dict[str, Tramit] = {t.key: t for t in CATALOG}


def catalog() -> list[Tramit]:
    """Return the full curated catalog."""
    return list(CATALOG)


def categories() -> list[str]:
    """Return the sorted set of procedure categories."""
    return sorted({t.category for t in CATALOG})


def get(key: str) -> Tramit:
    """Return a single procedure by key, or raise ``KeyError``."""
    try:
        return _BY_KEY[key]
    except KeyError:
        raise KeyError(f"unknown tràmit: {key!r}") from None


def search(
    query: str | None = None,
    *,
    category: str | None = None,
    requires_cert: bool | None = None,
) -> list[Tramit]:
    """Filter the catalog by free text, category and/or certificate requirement."""
    results = list(CATALOG)
    if query:
        needle = query.lower()
        results = [
            t
            for t in results
            if needle in t.name.lower() or needle in t.summary.lower()
        ]
    if category:
        where = category.lower()
        results = [t for t in results if t.category.lower() == where]
    if requires_cert is not None:
        results = [t for t in results if t.requires_cert is requires_cert]
    return results
