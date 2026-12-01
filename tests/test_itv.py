from __future__ import annotations

from andorra_cli.packs import itv


def test_info_shape():
    data = itv.info().to_dict()
    assert data["booking_url"].startswith("https://www.itvserveis.ad")
    assert data["manage_url"].endswith("/consultar-cita/")
    assert data["price_from_eur"] == 85.0
    assert "Permís de circulació (carta groga)" in data["documents"]
    assert data["lat"] and data["lon"]
    assert "127" in data["phone"]
