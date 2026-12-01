from __future__ import annotations

from andorra_cli import tools
from andorra_cli.packs import events, news
from tests.conftest import FakeClient, load
from tests.test_transport import make_gtfs
from tests.test_moute import JD, JGP, JGP2, LM, SB, TS


def test_news_latest_tool():
    client = FakeClient(bodies={news.SOURCES["bondia"].url: load("bondia_sample.xml")})
    out = tools.news_latest(source="bondia", client=client)
    assert isinstance(out, list) and out[0]["source"] == "bondia"


def test_events_tool():
    client = FakeClient(
        bodies={
            events.SOURCES["setmana"].url: load("agenda_sample.xml"),
            events.SOURCES["avui"].url: b"<rss><channel></channel></rss>",
        }
    )
    out = tools.events_upcoming(client=client)
    assert out and "title" in out[0]


def test_places_tool():
    client = FakeClient(payload={"elements": [{"lat": 1, "lon": 2, "tags": {"name": "Bar"}}]})
    assert tools.places_search(client=client)[0]["name"] == "Bar"


def test_tramits_tool():
    assert any(t["key"] == "irpf" for t in tools.tramits_search(category="Impostos"))


def test_bopa_tool():
    from tests.test_bopa import PAYLOAD as BOPA

    out = tools.bopa_search("pressupost", year=2026, client=FakeClient(payload=BOPA))
    assert out["total"] == 3881 and out["documents"]
    assert tools.bopa_latest(client=FakeClient(payload=BOPA))["documents"]


def test_doc_tools(tmp_path):
    from andorra_cli.docs import DocStore

    store = DocStore(str(tmp_path), clock=lambda: 1.0)
    created = tools.doc_create("Recerca", store=store)
    did = created["id"]
    assert created["url"].endswith("/d/" + did)

    added = tools.doc_add_section(did, "Context", "text", store=store)
    assert added["ok"] and added["sections"] == 1
    assert tools.doc_update_section(did, added["section_id"], markdown="nou", store=store)["ok"]
    assert tools.doc_get(did, store=store)["title"] == "Recerca"

    rendered = tools.doc_render(did, store=store, out_dir=str(tmp_path / "out"))
    assert rendered["ok"] and rendered["path"].endswith(".html")

    assert tools.doc_add_section("missing", "x", "y", store=store)["ok"] is False
    assert tools.doc_update_section("missing", "s", store=store)["ok"] is False
    assert tools.doc_get("missing", store=store) is None
    assert tools.doc_render("missing", store=store, out_dir=str(tmp_path / "o2"))["ok"] is False


def test_bopa_watch_tools(tmp_path):
    from andorra_cli.alerts import WatchStore

    store = WatchStore(str(tmp_path / "w.json"), clock=lambda: 1.0)
    watch = tools.bopa_watch_add("joc", organism="03. Govern", store=store)
    assert watch["query"] == "joc"
    assert len(tools.bopa_watch_list(store=store)) == 1
    assert tools.bopa_watch_remove(watch["id"], store=store)["removed"] is True


def test_itv_tool():
    assert tools.itv_info()["booking_url"].startswith("https://www.itvserveis.ad")


def test_empresa_and_viatjar_tools():
    emp = tools.empresa_crear()
    assert [p["num"] for p in emp["passos"]] == [1, 2, 3, 4, 5, 6, 7]
    via = tools.viatjar_info()
    assert via["bus"]["web"] == "https://www.andbus.net"
    assert "€" not in str(emp) and "€" not in str(via)


def test_cita_watch_tools(tmp_path):
    from andorra_cli.cita_alerts import CitaWatchStore

    jsons = {
        "/services": [{"id": "s1", "name": "Renovació"}],
        "/branches": [{"id": "b1", "name": "Immigració"}],
    }
    store = CitaWatchStore(str(tmp_path / "w.json"), clock=lambda: 1.0)
    added = tools.cita_watch_add(
        "immig", "renov", before="2026-12-31", store=store, client=FakeClient(jsons=jsons)
    )
    assert added["ok"] and added["branch_id"] == "b1"

    miss = tools.cita_watch_add(
        "no existeix", "x", store=store, client=FakeClient(jsons=jsons)
    )
    assert miss["ok"] is False and "error" in miss

    assert tools.cita_watch_list(store=store)
    assert tools.cita_watch_remove(added["id"], store=store)["removed"] is True


def test_salut_centres_tool():
    out = tools.salut_centres(client=FakeClient())  # all Overpass queries fail -> empty, no raise
    assert out["total"] == 0 and out["centres"] == []


def test_viatjar_requisits_tool():
    from andorra_cli.packs import viatjar

    out = tools.viatjar_requisits(client=FakeClient(raise_for={viatjar.PORTAL_ESTRANGER}))
    assert out["portal"] == viatjar.PORTAL_ESTRANGER and out["recursos"] == []


def test_habitatge_cercar_tool():
    from tests.test_housing import _BUSCOCASA_HTML

    out = tools.habitatge_cercar(operation="rent", limit=1, client=FakeClient(body=_BUSCOCASA_HTML))
    assert out["total_sense_filtre"] == 3 and out["count"] == 1
    assert out["anuncis"][0]["operation"] == "rent"
    assert out["portals"] and "Portals immobiliaris" in out["font"]


def test_habitatge_cercar_all_portals_skipped():
    # Every portal's robots.txt forbids us -> no coverage; the tool degrades
    # gracefully with an empty result and a generic source label.
    blocked = FakeClient(body=b"User-agent: *\nDisallow: /\n")
    out = tools.habitatge_cercar(client=blocked)
    assert out["count"] == 0 and out["portals"] == []
    assert out["font"] == "Portals immobiliaris d'Andorra"


def test_segona_ma_cercar_tool():
    from tests.test_classificats import _BUSCO_HTML, _BUSCO_ROBOTS, _ROBOTS_OK

    client = FakeClient(bodies={_BUSCO_ROBOTS: _ROBOTS_OK, tools.classificats.BUSCO.url: _BUSCO_HTML})
    out = tools.segona_ma_cercar(max_price=10, limit=5, client=client)
    assert out["total_sense_filtre"] == 2 and out["count"] == 1
    assert out["anuncis"][0]["title"] == "Joier"
    assert "privat" in out["font"]


def test_feina_ofertes_tool():
    from tests.test_bopa import PAYLOAD as BOPA
    from tests.test_classificats import _FEINA_HTML, _FEINA_ROBOTS, _ROBOTS_OK

    client = FakeClient(
        bodies={_FEINA_ROBOTS: _ROBOTS_OK, tools.classificats.BUSCOFEINA.url: _FEINA_HTML},
        payload=BOPA,
    )
    out = tools.feina_ofertes(limit=5, client=client)
    assert out["oficial"]["nom"].startswith("Servei d'Ocupació")
    assert out["total_sense_filtre"] == 1 and out["count"] == 1
    assert out["ofertes"][0]["title"] == "Cambrer/a"
    assert "convocatories_publiques" in out


def test_bopa_document_tool():
    from tests.test_bopa import DOC_PAYLOAD

    out = tools.bopa_document("2026-111-CSC_2026_09_24_10_00_46", client=FakeClient(payload=DOC_PAYLOAD))
    assert out["text"].startswith("Text complet")
    missing = tools.bopa_document("", client=FakeClient(payload=DOC_PAYLOAD))
    assert missing["found"] is False


def test_subhastes_actives_tool():
    from tests.test_bopa import PAYLOAD as BOPA

    out = tools.subhastes_actives("subhasta", limit=5, client=FakeClient(payload=BOPA))
    assert out["query"] == "subhasta"
    assert out["count"] == len(out["subhastes"])
    assert "BOPA" in out["font"]


def test_stats_tools():
    from tests.test_stats import PAYLOAD as WB

    assert tools.stats_overview(client=FakeClient(payload=WB))
    assert tools.stats_indicator("pib", client=FakeClient(payload=WB))["value"] == 82904
    assert tools.stats_indicator("pib", client=FakeClient(payload=[{}, []])) is None


def test_estadistica_tools():
    from tests.test_estadistica import CATALOG, RECORDS

    cat = tools.estadistica_search("poblacio", client=FakeClient(payload=CATALOG), size=5)
    assert cat[0]["title"] == "Població 2010-2025"
    rows = tools.estadistica_data("https://sig.govern.ad/x/FeatureServer/0", client=FakeClient(payload=RECORDS))
    assert rows[0]["NOM"] == "Encamp"
    stations = tools.benzineres(client=FakeClient(payload=RECORDS))
    assert stations[0]["nom"] == "Repsol Encamp"


def test_muntanya_and_serveis_tools():
    from tests.test_muntanya import FEATS

    refs = tools.refugis(client=FakeClient(payload=FEATS))
    assert refs[0]["nom"] == "Refugi A" and refs[0]["lat"] == 42.59
    directori = tools.serveis_utils()
    assert directori["emergencies"][0]["valor"] == "112"
    rutes = tools.wikiloc_rutes("btt")
    assert rutes["url"].endswith("/mountain-biking/andorra") and rutes["activitats_disponibles"]


def test_festius_tool():
    from datetime import date

    out = tools.festius_andorra(2026, today=date(2026, 1, 1))
    assert out["any"] == 2026 and len(out["festius"]) == 13 and len(out["propers"]) == 3
    live = tools.festius_andorra()  # defaults to today()/current year
    assert live["any"] >= 2026 and live["festius"]


def test_camins_and_poblacio_tools():
    from tests.test_muntanya import GR_ROWS
    from tests.test_poblacio import ROWS

    gr = tools.camins_gr(client=FakeClient(payload=GR_ROWS))
    assert gr[0]["nom"] == "GR-11" and len(gr) == 8
    pobl = tools.poblacio_andorra(client=FakeClient(payload=ROWS))
    assert pobl[0]["poblacio"] == "Aixirivall"
    agg = tools.poblacio_andorra(per_parroquia=True, client=FakeClient(payload=ROWS))
    assert agg[0]["parroquia"] == "Sant Julià de Lòria"


def test_poblacio_ranking_tool():
    from tests.test_poblacio import ROWS
    r = tools.poblacio_ranking(client=FakeClient(payload=ROWS))
    assert isinstance(r, list) and all("pct" in x for x in r)


def test_berenadors_tool():
    from tests.test_places import PICNIC_PAYLOAD
    out = tools.berenadors(client=FakeClient(payload=PICNIC_PAYLOAD))
    assert out[0]["nom"] == "Berenador de Besurt" and out[0]["tipus"] == "Berenador"


def test_pagines_grogues_tool():
    from tests.test_grogues import PAYLOAD as BIZ

    out = tools.pagines_grogues(categoria="advocat", client=FakeClient(payload=BIZ))
    assert out["total"] == 1
    assert out["empreses"][0]["nom"] == "Advocats Forné"
    # official is a plain link-out only (no reproduced taxonomy)
    assert out["oficial"]["web"].endswith("paginesgrogues.ad")
    assert "nota" in out["oficial"]
    assert out["font"] == "OpenStreetMap (ODbL)"


def test_gestions_andorra_tool():
    out = tools.gestions_andorra()
    assert any(p["clau"] == "seu-electronica" for p in out["portals"])
    assert len(out["tematiques"]) >= 10 and out["cercador"].endswith("/search")
    assert any(a["servei"] == "CASS" for a in out["accessos"])


def test_calendari_fiscal_tool():
    from datetime import date
    out = tools.calendari_fiscal(today=date(2026, 5, 1))
    assert out["any"] == 2026
    assert any(e["impost"] == "IRPF" for e in out["calendari"])
    assert any(p["impost"] == "IRPF" and p["obert"] for p in out["propers"])


def test_punts_reciclatge_tool():
    from tests.test_residus import PAYLOAD as REC
    out = tools.punts_reciclatge(client=FakeClient(payload=REC))
    assert out["punts"][0]["tipus"] == "Deixalleria"
    assert out["recursos"]


def test_educacio_andorra_tool():
    out = tools.educacio_andorra()
    assert len(out["sistemes"]) == 3 and out["calendari_oficial"].startswith("http")


def test_tramit_cercar_tool_ok_and_fallback():
    from tests.test_gestions import SEARCH_HTML
    from andorra_cli.packs import gestions

    ok = tools.tramit_cercar("permís", client=FakeClient(body=SEARCH_HTML))
    assert ok["ok"] is True and ok["resultats"][0]["codi"] == "GV000303"
    url = f"{gestions.SEARCH_URL}?q=perm%C3%ADs"
    bad = tools.tramit_cercar("permís", client=FakeClient(raise_for={url}))
    assert bad["ok"] is False and bad["url"] == url and "missatge" in bad


def _cita_jsons(*, times="ok"):
    # ordered so first-substring-match resolves each Qmatic endpoint correctly
    return {
        "/times": ([{"time": "09:00"}, {"time": "09:15"}] if times == "ok" else "__raise__"),
        "/dates": [{"date": "2026-12-10"}, {"date": "2026-12-11"}],
        "/services": [{"id": "s1", "name": "Sol·licitud inicial Immigració"}],
        "/branches": [{"id": "b1", "name": "Immigració", "addressLine1": "Camí X", "addressCity": "Andorra la Vella"}],
    }


def test_cita_previa_lists_offices():
    out = tools.cita_previa(client=FakeClient(jsons=_cita_jsons()))
    assert out["ok"] is True and out["oficines"][0]["nom"] == "Immigració"
    assert "cita.govern.ad" in out["book_url"]


def test_cita_previa_office_not_found():
    out = tools.cita_previa("Narnia", client=FakeClient(jsons=_cita_jsons()))
    assert out["ok"] is True and out["trobat"] is False and out["oficines"]


def test_cita_previa_lists_services():
    out = tools.cita_previa("immig", client=FakeClient(jsons=_cita_jsons()))
    assert out["oficina"]["nom"] == "Immigració"
    assert out["serveis"][0]["nom"].startswith("Sol·licitud inicial")


def test_cita_previa_service_not_found():
    out = tools.cita_previa("immig", "res de res", client=FakeClient(jsons=_cita_jsons()))
    assert out["servei_trobat"] is False and out["serveis"]


def test_cita_previa_slots():
    out = tools.cita_previa("immig", "inicial", client=FakeClient(jsons=_cita_jsons()))
    assert out["servei"]["nom"].startswith("Sol·licitud inicial")
    assert out["primera"] == "2026-12-10"
    assert out["disponibilitat"][0]["hores"] == ["09:00", "09:15"]
    assert len(out["disponibilitat"]) == 2


def test_cita_previa_resilient_to_time_glitch_and_total_failure():
    # times raise on every date → those dates are skipped, no slots, still ok
    out = tools.cita_previa("immig", "inicial", client=FakeClient(jsons=_cita_jsons(times="fail")))
    assert out["ok"] is True and out["disponibilitat"] == [] and out["primera"] is None
    # branches unreachable, no office/service → ok False link-out
    bad = tools.cita_previa(client=FakeClient(jsons={"/branches": "__raise__"}))
    assert bad["ok"] is False and "book_url" in bad and "missatge" in bad


def test_cita_previa_falls_back_to_snapshot(tmp_path):
    (tmp_path / "availability.json").write_text(
        '{"generat":"2026-11-26T18:30","serveis":['
        '{"oficina":"Immigració","servei":"Sol·licitud inicial Immigració",'
        '"disponibilitat":[{"data":"2026-12-10","hores":["09:00"]}],"primera":"2026-12-10"}]}',
        encoding="utf-8",
    )
    # live endpoint down, but office+service requested → serve the warmer snapshot
    out = tools.cita_previa(
        "immig", "inicial", data_dir=str(tmp_path),
        client=FakeClient(jsons={"/branches": "__raise__"}),
    )
    assert out["ok"] is True and out["cache"] is True
    assert out["generat"] == "2026-11-26T18:30" and out["primera"] == "2026-12-10"
    assert out["servei"]["nom"].startswith("Sol·licitud inicial")


def test_cita_previa_no_snapshot_gives_link_out(tmp_path):
    out = tools.cita_previa(
        "immig", "inicial", data_dir=str(tmp_path),
        client=FakeClient(jsons={"/branches": "__raise__"}),
    )
    assert out["ok"] is False and "missatge" in out


def test_certificat_digital_tool():
    from andorra_cli.packs import gestions

    d = tools.certificat_digital()
    assert d["enllacos"][0]["url"] == gestions.CERTIFICAT_BASE
    assert any("Activa" in e["tema"] for e in d["enllacos"])
    # surfaced in the gestions hub too
    assert tools.gestions_andorra()["certificat_digital"] == gestions.CERTIFICAT_BASE


def test_salut_andorra_tool():
    d = tools.salut_andorra()
    assert d["hospital"]["nom"].startswith("Hospital")
    assert any(u["numero"] == "116" for u in d["urgencies"])
    assert any("saas.ad" in r["url"] for r in d["recursos"])


def test_comu_info_tool():
    allc = tools.comu_info()
    assert allc["trobat"] is True and len(allc["comuns"]) == 7
    one = tools.comu_info("Encamp")
    assert one["trobat"] is True and one["comuns"][0]["parroquia"] == "Encamp"
    assert one["comuns"][0]["seu"].startswith("https://")
    none = tools.comu_info("Narnia")
    assert none["trobat"] is False and none["comuns"] == []


def test_tramit_detall_tool_ok_and_fallback():
    from tests.test_gestions import DETALL_HTML
    from andorra_cli.packs import gestions

    ok = tools.tramit_detall("GV000365", client=FakeClient(body=DETALL_HTML))
    assert ok["ok"] is True and ok["titol"].startswith("Primera matriculació")
    assert any(s["titol"] == "Preu" for s in ok["seccions"])
    url = gestions._detall_url("GV000365")
    bad = tools.tramit_detall("GV000365", client=FakeClient(raise_for={url}))
    assert bad["ok"] is False and bad["url"] == url and "missatge" in bad


def test_pagines_grogues_oficial_tool():
    from tests.test_grogues import OFICIAL_HTML
    from andorra_cli.packs import grogues

    ok = tools.pagines_grogues_oficial("Advocats", client=FakeClient(body=OFICIAL_HTML))
    assert ok["ok"] is True and ok["total_oficial"] == 114
    assert ok["resultats"][0]["nom"] == "ABC ADVOCATS & FILLS"
    # when the official site can't be reached, fail gracefully with the link
    url = grogues.oficial_consulta_url("Advocats")
    bad = tools.pagines_grogues_oficial("Advocats", client=FakeClient(raise_for={url}))
    assert bad["ok"] is False and bad["url"] == url and "missatge" in bad


def test_punts_recarrega_tool():
    from tests.test_places import PAYLOAD as OVERPASS

    out = tools.punts_recarrega(client=FakeClient(payload=OVERPASS))
    assert isinstance(out, list) and out and all(p["kind"] == "charging_station" for p in out)


def test_qualitat_aire_tool():
    from tests.test_aire import PAYLOAD as AQI

    out = tools.qualitat_aire("Encamp", client=FakeClient(payload=AQI))
    assert out["lloc"] == "Encamp" and out["aqi"] == 18 and out["nivell"] == "Bona"


def test_pollen_tool():
    from tests.test_aire import POLLEN_PAYLOAD as POL

    out = tools.pollen("Ordino", client=FakeClient(payload=POL))
    assert out["lloc"] == "Ordino" and out["nivell"] == "Molt alta"


def test_preus_carburants_tool():
    from tests.test_carburants import PAYLOAD as FUEL

    out = tools.preus_carburants(carburant="SP95", parish="Andorra", client=FakeClient(payload=FUEL))
    assert out["preus"][0]["estacio"] == "Arap-BP" and out["preus"][0]["preu"] == 1.337
    # resum covers the parish's fuels (cheapest each); SP95 cheapest is Arap-BP
    sp95 = next(r for r in out["resum"] if r["codi"] == "SP95")
    assert sp95["preu"] == 1.337
    assert "sig.govern.ad" in out["font"]


def test_butlleti_allaus_tool():
    out = tools.butlleti_allaus()
    assert out["font"].endswith("meteo.ad/estatneu")
    assert len(out["escala"]) == 5 and out["zones"] == ["Nord", "Centre", "Sud"]


def test_forfait_tool():
    f = tools.forfait()
    assert f["comprar"]["plataforma"].startswith("https://") and len(f["estacions"]) == 3


def test_telecom_tool():
    d = tools.telecom_andorra()
    assert d["andorra_telecom"]["web"].startswith("https://") and len(d["radios"]) >= 5


def test_esqui_and_aparcaments_tools():
    es = tools.esqui_estacions()
    assert len(es) == 3 and es[0]["nom"] == "Grandvalira"
    from tests.test_places import PAYLOAD as OVERPASS  # reuse an Overpass fixture
    parks = tools.aparcaments(client=FakeClient(payload=OVERPASS))
    assert isinstance(parks, dict) and "aparcaments" in parks and "temps_real" in parks


def test_compra_tools():
    from tests.test_compra import PAYLOAD
    g = tools.gimnasos(client=FakeClient(payload=PAYLOAD))
    assert {r["nom"] for r in g["gimnasos"]} == {"Gym Fit", "Centre Esportiu"}
    assert g["font"].startswith("OpenStreetMap")
    b = tools.botigues("roba", client=FakeClient(payload=PAYLOAD))
    assert len(b["botigues"]) == 1 and b["botigues"][0]["nom"] == "Moda XY"
    s = tools.supermercats("encamp", client=FakeClient(payload=PAYLOAD))
    assert len(s["supermercats"]) == 1 and s["supermercats"][0]["nom"] == "Supermercat Casa"
    # honest price guidance, no invented prices
    assert s["preus"]["preus_reals_en_linia"]["web"].startswith("https://")
    assert "€" not in str(s)


def test_esqui_webcams_tool():
    allcams = tools.esqui_webcams()
    assert len(allcams) >= 12
    assert all(c["imatge"].startswith("https://wtvpict.feratel.com/picture/35/") for c in allcams)
    assert all(c["pagina"].startswith("https://www.feratel.com/webcams/andorra/") for c in allcams)
    assert all(c["proveidor"] == "Feratel (webtv)" for c in allcams)
    arc = tools.esqui_webcams("arcalís")
    assert len(arc) == 2 and all(c["estacio"] == "Ordino Arcalís" for c in arc)
    assert "€" not in str(allcams)


def test_transport_routes_tool():
    client = FakeClient(body=make_gtfs())
    assert {r["name"] for r in tools.transport_routes(client=client)} == {"L1", "Long Only"}


def test_transport_stops_tool():
    client = FakeClient(body=make_gtfs())
    stops = tools.transport_stops("esta", client=client)
    assert stops and stops[0]["name"] == "Estació"


def test_transport_next_bus_match_default_and_nomatch():
    client = FakeClient(body=make_gtfs())
    res = tools.transport_next_bus("Plaça", after="00:00:00", client=client)
    assert res["stop"]["stop_id"] == "S1" and res["departures"]

    # after=None exercises _now_hms()
    assert "departures" in tools.transport_next_bus("Plaça", client=client)

    missing = tools.transport_next_bus("inexistent", client=client)
    assert missing["stop"] is None and "message" in missing


def test_cameras_tool():
    payload = {"success": True, "result": [{"id": 1, "title": "CG2", "lat": "42.5", "lng": "1.5", "url_gif": "https://imgs.mobilitat.ad/a.gif", "category_id": 4}]}
    out = tools.cameras_list(client=FakeClient(payload=payload))
    assert out[0]["gif_url"].endswith("a.gif")


def test_weather_tool():
    payload = {"current": {"temperature_2m": 5.0, "weather_code": 0}, "daily": {"time": ["2026-11-24"], "temperature_2m_max": [9.0], "temperature_2m_min": [1.0], "weather_code": [0]}}
    out = tools.weather_forecast("Encamp", client=FakeClient(payload=payload))
    assert out["current"]["temp"] == 5.0 and out["days"][0]["description"] == "Clar"


def test_meteo_muntanya_tool():
    payload = {
        "current": {"temperature_2m": -5.0, "snowfall": 1.0, "snow_depth": 0.1, "freezing_level_height": 1800.0, "weather_code": 71},
        "daily": {"time": ["2026-11-26"], "snowfall_sum": [3.0], "temperature_2m_max": [-2.0], "temperature_2m_min": [-7.0], "weather_code": [71]},
    }
    out = tools.meteo_muntanya("Pas de la Casa", client=FakeClient(payload=payload))
    assert out["current"]["cota_neu"] == 1800.0 and out["current"]["neva"] is True
    assert out["current"]["snow_depth_cm"] == 10.0 and out["days"][0]["snowfall_cm"] == 3.0


def test_traffic_incidents_tool():
    payload = {"success": True, "result": [{"id": 1, "category": {"title": "Accident", "classification": "VERMELL"}, "title": "Accident CG1", "lat": 42.5, "lng": 1.5, "image": "", "important": True}]}
    out = tools.traffic_incidents(client=FakeClient(payload=payload))
    assert out[0]["severity"] == "VERMELL" and out[0]["category"] == "Accident"


def test_snow_status_tool():
    out = tools.snow_status(client=FakeClient(payload={"success": True, "result": []}))
    assert out["alert"] is False and out["snowplows"] == [] and out["phases"] == []


def test_travel_times_tool():
    payload = {"success": True, "result": [
        {"id": 5, "title_init": "Pas de la Casa", "title_final": "Km 0",
         "current_duration": 2000, "current_duration_traffic": 2580, "distance": 32000},
    ]}
    out = tools.travel_times(client=FakeClient(payload=payload))
    assert out[0]["origen"] == "Pas de la Casa" and out[0]["minuts"] == 43
    assert out[0]["transit"] == "dens" and out[0]["distancia_km"] == 32.0


def test_bus_live_tool():
    assert tools.bus_live(client=FakeClient(payload=JGP))[0]["line"] == "Bus L5"


def test_bus_alerts_tool():
    him = {"svcResL": [{"res": {"msgL": [{"head": "X", "text": "y", "prio": 10}]}}]}
    assert tools.bus_alerts(client=FakeClient(payload=him))[0]["title"] == "X"


def test_bus_realtime_tool_match_and_nomatch():
    client = FakeClient(posts={"LocMatch": LM, "StationBoard": SB})
    out = tools.bus_realtime("Costes", client=client)
    assert out["stop"]["name"] == "Les Costes - 409" and out["departures"]

    empty = {"svcResL": [{"res": {"match": {"locL": []}}}]}
    missing = tools.bus_realtime("xyz", client=FakeClient(posts={"LocMatch": empty}))
    assert missing["stop"] is None and "message" in missing


def test_bus_trip_tool():
    client = FakeClient(posts={"LocMatch": LM, "TripSearch": TS})
    trips = tools.bus_trip("La Massana", "Andorra la Vella", client=client)
    assert trips and trips[0]["legs"][0]["line"] == "Bus L4"


def test_bus_line_map_tool(tmp_path):
    captured = {}

    def fake_render(polyline, stops, out_path, **kwargs):
        captured["stops"] = stops
        captured["title"] = kwargs.get("title")
        return out_path

    client = FakeClient(posts={"JourneyGeoPos": JGP2, "JourneyDetails": JD})
    out = tools.bus_line_map("L4", client=client, render=fake_render, map_dir=str(tmp_path))
    assert out["map_path"].endswith("line_l4.png") and len(out["stops"]) == 2
    assert captured["title"] == "Línia L4" and len(captured["stops"]) == 2
    assert out["interactive_url"] == "/mapa?line=L4"


def test_bus_live_map_tool(tmp_path):
    captured = {}

    def fake_render(buses, out_path, **kwargs):
        captured["n"] = len(buses)
        return out_path

    out = tools.bus_live_map(client=FakeClient(payload=JGP), render=fake_render, map_dir=str(tmp_path))
    assert out["map_path"].endswith("live_buses.png") and out["count"] == 2
    assert captured["n"] == 2


def test_bus_live_map_no_buses():
    empty = {"svcResL": [{"res": {"common": {"prodL": []}, "jnyL": []}}]}
    out = tools.bus_live_map(client=FakeClient(payload=empty))
    assert out["map_path"] is None and "message" in out


def test_bus_line_map_no_bus_running():
    none_jgp = {"svcResL": [{"res": {"common": {"prodL": []}, "jnyL": []}}]}
    empty_match = {"svcResL": [{"res": {"match": {"locL": []}}}]}
    client = FakeClient(posts={"JourneyGeoPos": none_jgp, "LocMatch": empty_match})
    out = tools.bus_line_map("L9", client=client)
    assert out["map_path"] is None and "message" in out
