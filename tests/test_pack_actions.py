from __future__ import annotations

import pytest

from andorra_cli.core.actions import ActionRegistry
from andorra_cli.packs import actions


def _registry(**providers):
    reg = ActionRegistry(
        enabled_scopes={actions.RESERVE_SCOPE, actions.PAY_SCOPE},
        confirmer=lambda r: True,
        dry_run=False,
    )
    actions.register(reg, **providers)
    return reg


def test_reserve_and_pay_requests_shape():
    req = actions.reserve_request(
        restaurant="Can Benet", date="2026-12-01", time="21:00", people=2, name="Nil"
    )
    assert req.name == "restaurant.reserve" and req.params["people"] == 2

    pay = actions.pay_request(tramit="irpf", amount_eur=42.5, reference="R1")
    assert pay.name == "tramit.pay" and pay.cost_eur == 42.5


def test_execute_with_providers():
    reg = _registry(
        reservation_provider=lambda params: {"booking": "B1", **params},
        payment_provider=lambda params: {"paid": True, **params},
    )
    res = reg.execute(actions.reserve_request(restaurant="X", date="d", time="t", people=1, name="n"))
    assert res.ok and res.receipt["booking"] == "B1"

    pay = reg.execute(actions.pay_request(tramit="irpf", amount_eur=10))
    assert pay.receipt["paid"] is True


def test_execute_without_providers_raises():
    reg = _registry()  # no providers
    with pytest.raises(actions.ProviderNotConfigured):
        reg.execute(actions.reserve_request(restaurant="X", date="d", time="t", people=1, name="n"))
    with pytest.raises(actions.ProviderNotConfigured):
        reg.execute(actions.pay_request(tramit="irpf", amount_eur=10))
