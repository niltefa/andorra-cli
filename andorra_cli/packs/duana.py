"""Duana pack — what you may bring across Andorra's border (the traveller's franquícies).

Andorra is not in the EU customs union, so leaving the country means clearing
customs into Spain or France, each with its own traveller allowances
("franquícies"): tobacco, alcohol, perfume and a general value limit. Those
figures are set by law and the exact amounts — and whether the categories may be
combined — are fixed by the customs authorities, not by this tool.

So this pack does **not** pretend to serve a live figure. It gives the resident a
faithful map of the rules: the categories, an **orientative** summary of the usual
per-adult allowances (clearly flagged as such), the fact that the limits depend on
the destination country, and the **authoritative official sources** to check the
amounts in force before travelling. This mirrors how the ``fiscal`` and ``festius``
packs handle official-but-not-live figures: orientative guidance, official source
to verify, never an invented number passed off as current.
"""
from __future__ import annotations

#: The official customs page of the Andorran government (the authoritative source).
FONT_OFICIAL = "https://www.govern.ad/impostos-taxes-i-duana/duana"

#: Authoritative sources, by who governs the crossing.
FONTS: tuple[dict, ...] = (
    {"titol": "Govern d'Andorra · Duana", "url": FONT_OFICIAL,
     "nota": "Font oficial andorrana (franquícies, mercaderies, vehicles)."},
    {"titol": "Duana francesa (douane.gouv.fr)", "url": "https://www.douane.gouv.fr/fiche/particuliers-voyage-en-andorre",
     "nota": "Límits en entrar a França des d'Andorra."},
    {"titol": "Agència Tributària espanyola (viatgers)", "url": "https://sede.agenciatributaria.gob.es/Sede/aduanas/viajeros.html",
     "nota": "Límits en entrar a Espanya des d'Andorra."},
)

#: Orientative per-adult traveller allowances. These are the usual published
#: quantities; the amounts in force and whether they combine are set by the
#: destination country's customs — hence ``orientatiu`` and the sources above.
FRANQUICIES: tuple[dict, ...] = (
    {"categoria": "Tabac (a partir de 17 anys)",
     "orientatiu": "300 cigarrets, o 150 cigarros petits, o 75 cigars, o 400 g de tabac per fumar"},
    {"categoria": "Begudes alcohòliques",
     "orientatiu": "1,5 L de més de 22°, o 3 L de 22° o menys; a més de 5 L de vi tranquil"},
    {"categoria": "Perfumeria",
     "orientatiu": "75 g de perfum i 37,5 cl d'aigua de colònia"},
    {"categoria": "Altres mercaderies (valor)",
     "orientatiu": "fins a 900 € per adult (450 € per a menors de 15 anys)"},
    {"categoria": "Cafè i te",
     "orientatiu": "1 kg de cafè (o 200 g d'extracte) i 200 g de te"},
)

#: Which authority governs each direction out of Andorra.
DIRECCIONS: tuple[dict, ...] = (
    {"sortida": "Cap a Espanya", "regit_per": "Duana andorrana + Agència Tributària espanyola"},
    {"sortida": "Cap a França", "regit_per": "Duana andorrana + Duana francesa"},
)

_NOTA = (
    "Valors ORIENTATIUS i per persona. Els límits vigents i si es poden acumular "
    "els fixa la Duana segons el país de destí (Espanya o França); poden canviar. "
    "Verifica sempre a la font oficial abans de viatjar. Mai s'inventen quantitats."
)


def info() -> dict:
    """The traveller's customs guide: franquícia categories, orientative amounts,
    the governing authority per direction, and the official sources to verify.

    Pure, offline curated guidance (no live figure is fabricated); the amounts in
    force always live at the official sources in :data:`FONTS`.
    """
    return {
        "franquicies": [dict(f) for f in FRANQUICIES],
        "direccions": [dict(d) for d in DIRECCIONS],
        "fonts": [dict(s) for s in FONTS],
        "font_oficial": FONT_OFICIAL,
        "nota": _NOTA,
    }
