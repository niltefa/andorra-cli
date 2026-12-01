from __future__ import annotations

import pytest

from andorra_cli.packs import stats
from tests.conftest import FakeClient

# World Bank shape: [metadata, [ {value, date, ...}, ... ]]
PAYLOAD = [{"page": 1}, [{"value": 82904, "date": "2025"}]]
EMPTY = [{"page": 1}, []]


def test_parse_indicator():
    ind = stats.parse_indicator(PAYLOAD, key="poblacio", label="Població", unit="habitants")
    assert ind.value == 82904 and ind.year == "2025" and ind.to_dict()["label"] == "Població"
    assert stats.parse_indicator(EMPTY, key="x", label="x", unit="x") is None
    assert stats.parse_indicator({"bad": 1}, key="x", label="x", unit="x") is None


def test_indicator_known_and_unknown():
    out = stats.indicator("pib", client=FakeClient(payload=PAYLOAD))
    assert out.value == 82904 and out.unit == "US$"
    with pytest.raises(KeyError):
        stats.indicator("nope", client=FakeClient(payload=PAYLOAD))


def test_overview_full_and_empty():
    full = stats.overview(client=FakeClient(payload=PAYLOAD))
    assert len(full) == len(stats.INDICATORS)
    assert stats.overview(client=FakeClient(payload=EMPTY)) == []
