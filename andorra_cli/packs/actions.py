"""Write actions — reservations and procedure payments, via the gated registry.

These are the side-effecting half of Andorra CLI. Each action is registered into
an :class:`~andorra_cli.core.actions.ActionRegistry`, so it inherits scope checks,
dry-run-by-default, human confirmation and auditing. The real-world provider (a
booking backend, a payment/certificate flow) is injected; with no provider the
action cannot execute, by design — nothing is faked.
"""
from __future__ import annotations

from typing import Callable

from ..core.actions import ActionRegistry, ActionRequest, ActionResult, Risk

#: A provider takes the action params and returns a receipt dict.
Provider = Callable[[dict], dict]

RESERVE_SCOPE = "reserve"
PAY_SCOPE = "pay"


class ProviderNotConfigured(RuntimeError):
    """A real action was attempted but no provider backend is wired up."""


def _reservation_handler(provider: Provider | None):
    def handler(request: ActionRequest) -> ActionResult:
        if provider is None:
            raise ProviderNotConfigured("no reservation provider configured")
        receipt = provider(dict(request.params))
        return ActionResult(
            name=request.name,
            ok=True,
            dry_run=False,
            detail="reserva confirmada",
            receipt=receipt,
        )

    return handler


def _payment_handler(provider: Provider | None):
    def handler(request: ActionRequest) -> ActionResult:
        if provider is None:
            raise ProviderNotConfigured("no payment provider configured")
        receipt = provider(dict(request.params))
        return ActionResult(
            name=request.name,
            ok=True,
            dry_run=False,
            detail="pagament processat",
            receipt=receipt,
        )

    return handler


def register(
    registry: ActionRegistry,
    *,
    reservation_provider: Provider | None = None,
    payment_provider: Provider | None = None,
) -> None:
    """Register the write actions into *registry* with optional providers."""
    registry.register(
        "restaurant.reserve", RESERVE_SCOPE, _reservation_handler(reservation_provider)
    )
    registry.register("tramit.pay", PAY_SCOPE, _payment_handler(payment_provider))


def reserve_request(
    *,
    restaurant: str,
    date: str,
    time: str,
    people: int,
    name: str,
    phone: str = "",
    notes: str = "",
) -> ActionRequest:
    """Build a restaurant reservation request (to pass to ``registry.execute``)."""
    return ActionRequest(
        name="restaurant.reserve",
        params={
            "restaurant": restaurant,
            "date": date,
            "time": time,
            "people": people,
            "name": name,
            "phone": phone,
            "notes": notes,
        },
        risk=Risk.MEDIUM,
        summary=f"Reserva a {restaurant} per a {people} el {date} a les {time}",
    )


def pay_request(
    *,
    tramit: str,
    amount_eur: float,
    reference: str = "",
) -> ActionRequest:
    """Build a procedure payment request (to pass to ``registry.execute``)."""
    return ActionRequest(
        name="tramit.pay",
        params={"tramit": tramit, "amount_eur": amount_eur, "reference": reference},
        risk=Risk.HIGH,
        cost_eur=amount_eur,
        summary=f"Pagament de {amount_eur:.2f} € del tràmit {tramit}",
    )
