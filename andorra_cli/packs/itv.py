"""ITV pack — guide to Andorra's vehicle technical inspection.

Read-only, curated information: where the station is, what to bring, the price,
the hours and how to book. Actually booking a slot is a write action (personal +
vehicle data, likely a CAPTCHA) and would go through the action layer, so it is
not done here. Figures marked approximate come from the operator and third-party
guides; the official site is the source of truth.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ItvInfo:
    name: str
    operator: str
    address: str
    lat: float
    lon: float
    phone: str
    hours: str
    price_from_eur: float
    documents: tuple[str, ...]
    booking_url: str
    manage_url: str
    note: str

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "operator": self.operator,
            "address": self.address,
            "lat": self.lat,
            "lon": self.lon,
            "phone": self.phone,
            "hours": self.hours,
            "price_from_eur": self.price_from_eur,
            "documents": list(self.documents),
            "booking_url": self.booking_url,
            "manage_url": self.manage_url,
            "note": self.note,
        }


#: Curated ITV reference (approximate figures noted in ``note``).
INFO = ItvInfo(
    name="Inspecció Tècnica de Vehicles (ITV) d'Andorra",
    operator="ITV Serveis (tecnologia Applus+ iTeuve)",
    address="Carretera de Bixessarri, Aixovall, AD600 Sant Julià de Lòria",
    lat=42.4566,
    lon=1.4886,
    phone="127 (des d'Andorra) · +376 741 350 (des de l'estranger)",
    hours="Dilluns a divendres 7:00–20:45 (recepció fins 20:30) · dissabte 7:30–13:00",
    price_from_eur=85.0,
    documents=(
        "Permís de circulació (carta groga)",
        "Assegurança andorrana en vigor",
        "Dades del vehicle (matrícula i número de bastidor)",
    ),
    booking_url="https://www.itvserveis.ad/obtener-cita/",
    manage_url="https://www.itvserveis.ad/consultar-cita/",
    note=(
        "Preu i horaris aproximats; confirma a la web oficial. Es pot reservar "
        "online o per telèfon (127). Es recomana demanar hora amb ~1 mes "
        "d'antelació, sobretot abans de l'estiu i Nadal. Per consultar o canviar "
        "una cita cal l'email o mòbil amb què es va reservar i la matrícula."
    ),
)


def info() -> ItvInfo:
    """Return the curated ITV guide."""
    return INFO
