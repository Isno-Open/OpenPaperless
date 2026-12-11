"""L'intégration de bout en bout, contre un faux service OpenPaperless."""

import json
from pathlib import Path

import jsonschema
import pytest
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.openpaperless.const import (
    CONF_TOKEN,
    CONF_URL,
    DASHBOARD_URL,
    DOMAIN,
    EVENT_CODE_REQUESTED,
    EVENT_NEW_INVOICE,
)

URL = "http://op:8080"
SCHEMA = json.loads((Path(__file__).parents[1] / "custom_components/openpaperless/attributes.schema.json").read_text())


@pytest.fixture(autouse=True)
def integration_ready(recorder_mock, enable_custom_integrations):
    """L'enregistreur d'abord (il doit précéder Home Assistant), puis l'intégration du dépôt."""
    yield


CONNECTORS = [
    {
        "id": "free",
        "name": "Free",
        "category": "Abonnements",
        "configured": True,
        "enabled": True,
        "running": False,
        "invoices": 2,
        "code_prompt": None,
        "last_run": {"at": "2026-12-11T10:00:00+00:00", "ok": True, "message": ""},
        "next_check": "2026-12-30T00:00:00+00:00",
        "portal": "https://subscribe.free.fr/login/",
    },
    {
        "id": "bouygues",
        "name": "Bouygues Telecom",
        "category": "Abonnements",
        "configured": True,
        "enabled": True,
        "running": True,
        "invoices": 0,
        "code_prompt": "Code Bouygues Telecom reçu par SMS :",
        "code_request": "r1",
        "last_run": None,
    },
]


def document(number, issued, amount, due=None, doc_id=None):
    return {
        "connector": "free",
        "provider": "Free",
        "flow": "expense",
        "number": number,
        "issued": issued,
        "due": due,
        "amount": amount,
        "document_id": doc_id,
        "link": None,
    }


def summary(documents):
    return {
        "month_total": 49.99,
        "due_30d": 49.99,
        "next_amount": 49.99,
        "next_date": "2099-12-15",
        "next_provider": "Free",
        "total_12m": 599.88,
        "income_month": 0.0,
        "attributes": {"mois": [{"mois": "2026-12", "depenses": 49.99, "revenus": 0.0, "par_fournisseur": {}}]},
        "documents": documents,
    }


def mock_service(aioclient_mock, documents, code_request="r1"):
    aioclient_mock.clear_requests()
    connectors = [{**c, "code_request": code_request} if c.get("code_prompt") else c for c in CONNECTORS]
    aioclient_mock.get(f"{URL}/api/connectors", json=connectors)
    aioclient_mock.get(f"{URL}/api/summary", json=summary(documents))
    aioclient_mock.get(f"{URL}/api/documents/7/pdf", content=b"%PDF-1.7 facture")


async def setup(hass: HomeAssistant, aioclient_mock, documents, options=None) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "lovelace", {})
    mock_service(aioclient_mock, documents)
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_URL: URL, CONF_TOKEN: "t"}, options=options or {})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def entity(hass, device, key, domain="sensor"):
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    for e in registry.entities.values():
        if e.platform == DOMAIN and e.unique_id.endswith(f"_{device}_{key}") and e.domain == domain:
            return e.entity_id
    raise AssertionError(f"pas d'entité {device} {key}")


async def test_sensors_calendar_and_dashboard(hass, aioclient_mock):
    docs = [document("F1", "2026-11-02", 49.99, "2026-11-04", 5), document("F2", "2099-12-02", 49.99, "2099-12-15", 7)]
    entry = await setup(hass, aioclient_mock, docs)

    assert hass.states.get(entity(hass, "free", "last_amount")).state == "49.99"
    assert hass.states.get(entity(hass, "free", "last_due")).state == "2099-12-15"
    assert hass.states.get(entity(hass, "free", "status")).state == "ok"
    assert hass.states.get(entity(hass, "bouygues", "status")).state == "code_needed"
    assert hass.states.get(entity(hass, "factures", "month_total")).state == "49.99"
    # Le champ du code n'est saisissable que si le connecteur en attend un.
    assert hass.states.get(entity(hass, "free", "code", "text")).state == "unavailable"
    assert hass.states.get(entity(hass, "bouygues", "code", "text")).state != "unavailable"

    lists = hass.states.get(entity(hass, "factures", "month_total")).attributes
    # Le contrat de la carte : le schéma unique des attributs, d'où ses types sont engendrés.
    jsonschema.validate(dict(lists), SCHEMA, format_checker=jsonschema.FormatChecker())
    assert [r["numero"] for r in lists["dernieres"]][:1] == ["F2"]
    assert "authSig=" in lists["dernieres"][0]["pdf"]
    assert lists["ce_mois"] == []  # ni F1 (novembre) ni F2 (2099) ne sont du mois en cours

    cal = hass.states.get(entity(hass, "free", "calendar", "calendar"))
    assert cal.attributes["message"] == "Free 49,99 €"
    assert (
        "message" not in hass.states.get(entity(hass, "bouygues", "calendar", "calendar")).attributes
    )  # rien chez lui
    assert hass.states.get(entity(hass, "free", "next_check")).state == "2026-12-30T00:00:00+00:00"

    dashboard = hass.data[LOVELACE_DATA].dashboards[DASHBOARD_URL]
    config = await dashboard.async_load(False)
    overview = {c.get("title"): c for c in config["views"][0]["cards"]}
    lists_id = entity(hass, "factures", "month_total")
    for title, view in (("Dépenses du mois", "month"), ("À payer", "upcoming"), ("Dernières factures", "recent")):
        assert overview[title]["type"] == "custom:openpaperless-card" and overview[title]["view"] == view
        assert overview[title]["entity"] == lists_id
        assert overview[title]["month_path"] == "/openpaperless-factures/mois-"
    paths = [v["path"] for v in config["views"]]
    assert paths[:3] == ["vue", "mois", "fournisseurs"] and len(paths) == 3 + 13  # une sous-page par mois
    november = next(v for v in config["views"] if v["path"] == "mois-2026-11")
    assert november["subview"] and november["cards"][0]["view"] == "detail"
    assert november["cards"][0]["month"] == "2026-11" and config["views"][1]["cards"][0]["view"] == "table"
    assert [c["title"] for c in config["views"][2]["cards"]] == ["Notifications", "Free", "Bouygues Telecom"]
    table = lists["tableau"]
    assert table["liens"] == {"Free": "https://subscribe.free.fr/login/"}  # Bouygues n'en déclare pas ici
    assert table["fournisseurs"] == ["Free"] and table["mois"][1]["libelle"] == "nov. 2026"
    assert "authSig=" in table["mois"][1]["cellules"]["Free"][0]["pdf"]
    assert table["mois"][1]["cle"] == "2026-11" and [r["numero"] for r in table["mois"][1]["documents"]] == ["F1"]
    calendar = next(c for c in config["views"][0]["cards"] if c["type"] == "calendar")
    assert len(calendar["entities"]) == 2  # un calendrier par fournisseur

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert DASHBOARD_URL not in hass.data[LOVELACE_DATA].dashboards


async def test_new_invoice_event_and_notification(hass, aioclient_mock):
    entry = await setup(hass, aioclient_mock, [document("F1", "2026-11-02", 49.99)])
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": entity(hass, "free", "notify_new", "switch")}, blocking=True
    )
    events = []
    hass.bus.async_listen(EVENT_NEW_INVOICE, events.append)

    # Premier relevé fait : rien d'annoncé. Une facture arrive au relevé suivant.
    mock_service(
        aioclient_mock, [document("F1", "2026-11-02", 49.99), document("F2", "2026-12-02", 20.98, "2026-12-09")]
    )
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    assert [e.data["number"] for e in events] == ["F2"]
    notes = hass.states.async_all("persistent_notification")
    from homeassistant.components.persistent_notification import _async_get_or_create_notifications

    messages = [n["message"] for n in _async_get_or_create_notifications(hass).values()]
    assert any("Free : 20,98 €, échéance le 09/12/2026" in m for m in messages), (notes, messages)


async def test_pdf_view_needs_auth(hass, aioclient_mock, hass_client, hass_client_no_auth):
    docs = [document("F2", "2099-12-02", 49.99, "2099-12-15", 7)]
    entry = await setup(hass, aioclient_mock, docs)
    path = f"/api/openpaperless/{entry.entry_id}/document/7"
    assert (await (await hass_client_no_auth()).get(path)).status == 401
    r = await (await hass_client()).get(path)
    assert r.status == 200 and await r.read() == b"%PDF-1.7 facture"


async def test_no_notification_when_the_provider_switch_is_off(hass, aioclient_mock):
    entry = await setup(hass, aioclient_mock, [document("F1", "2026-11-02", 49.99)])
    events = []
    hass.bus.async_listen(EVENT_NEW_INVOICE, events.append)
    mock_service(aioclient_mock, [document("F1", "2026-11-02", 49.99), document("F2", "2026-12-02", 20.98)])
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    from homeassistant.components.persistent_notification import _async_get_or_create_notifications

    assert [e.data["number"] for e in events] == ["F2"]  # l'événement part toujours, pour les automatisations
    assert not any("20,98" in n["message"] for n in _async_get_or_create_notifications(hass).values())


async def test_notification_goes_to_the_phone_chosen_in_the_dashboard(hass, aioclient_mock):
    sent = []
    hass.services.async_register("notify", "mobile_app_pixel_8", lambda call: sent.append(call.data))
    entry = await setup(hass, aioclient_mock, [document("F1", "2026-11-02", 49.99)])
    select = entity(hass, "factures", "notify_target", "select")
    assert hass.states.get(select).attributes["options"] == ["Home Assistant", "Pixel 8"]
    await hass.services.async_call("select", "select_option", {"entity_id": select, "option": "Pixel 8"}, blocking=True)
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": entity(hass, "free", "notify_new", "switch")}, blocking=True
    )
    mock_service(aioclient_mock, [document("F1", "2026-11-02", 49.99), document("F2", "2026-12-02", 20.98)])
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert [d["title"] for d in sent] == ["Nouvelle facture"] and "20,98" in sent[0]["message"]


async def test_the_card_is_served_and_loaded(hass, aioclient_mock, hass_client_no_auth):
    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL

    from custom_components.openpaperless.const import CARD_URL

    await setup(hass, aioclient_mock, [document("F1", "2026-11-02", 49.99)])
    assert any(u.startswith(f"{CARD_URL}?v=") for u in hass.data[DATA_EXTRA_MODULE_URL].urls)
    r = await (await hass_client_no_auth()).get(CARD_URL)
    assert r.status == 200 and "openpaperless-card" in await r.text()


async def test_nothing_is_announced_or_marked_seen_before_preferences_are_restored(hass, aioclient_mock):
    entry = await setup(hass, aioclient_mock, [document("F1", "2026-11-02", 49.99)])
    coordinator = entry.runtime_data
    events = []
    hass.bus.async_listen(EVENT_NEW_INVOICE, events.append)
    coordinator.ready = False  # comme au démarrage, avant les interrupteurs
    mock_service(aioclient_mock, [document("F1", "2026-11-02", 49.99), document("F2", "2026-12-02", 20.98)])
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert events == []
    coordinator.ready = True
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert [e.data["number"] for e in events] == ["F2"]  # pas perdue : annoncée une fois prêt


async def test_the_summary_is_asked_for_home_assistant_local_date(hass, aioclient_mock):
    """Le mois et les échéances du service sont ceux du jour de Home Assistant, pas de l'UTC."""
    await setup(hass, aioclient_mock, [])
    asked = [str(url) for method, url, *_ in aioclient_mock.mock_calls if url.path == "/api/summary"]
    assert asked and all(f"today={dt_util.now().date().isoformat()}" in u for u in asked)


async def test_only_one_openpaperless_per_home_assistant(hass, aioclient_mock):
    """Un tableau de bord, des statistiques et des notifications : une seule entrée les possède."""
    await setup(hass, aioclient_mock, [])
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "abort" and result["reason"] == "single_instance_allowed"


async def test_an_unread_invoice_is_not_replaced_by_the_next_one(hass, aioclient_mock):
    from homeassistant.components.persistent_notification import _async_get_or_create_notifications

    entry = await setup(hass, aioclient_mock, [document("F1", "2026-11-02", 49.99)])
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": entity(hass, "free", "notify_new", "switch")}, blocking=True
    )
    docs = [document("F1", "2026-11-02", 49.99)]
    for number, amount in (("F2", 20.98), ("F3", 30.5)):
        docs.append(document(number, "2026-12-02", amount))
        mock_service(aioclient_mock, docs)
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    messages = [n["message"] for n in _async_get_or_create_notifications(hass).values()]
    assert any("20,98" in m for m in messages) and any("30,50" in m for m in messages), messages


async def test_the_chosen_phone_survives_a_restart_before_the_mobile_app_is_ready(hass, aioclient_mock):
    """Au démarrage, l'application mobile peut enregistrer son service après nous."""
    from homeassistant.core import State
    from pytest_homeassistant_custom_component.common import mock_restore_cache

    mock_restore_cache(hass, [State("select.factures_notify_on", "Pixel 8")])
    entry = await setup(hass, aioclient_mock, [document("F1", "2026-11-02", 49.99)])
    select = entity(hass, "factures", "notify_target", "select")
    assert select == "select.factures_notify_on"
    assert hass.states.get(select).state == "Pixel 8" and entry.runtime_data.notify_choice == "Pixel 8"


async def test_a_pending_code_is_not_notified_again_after_a_reload(hass, aioclient_mock):
    events = []
    hass.bus.async_listen(EVENT_CODE_REQUESTED, events.append)
    entry = await setup(hass, aioclient_mock, [document("F1", "2026-11-02", 49.99)])
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert [e.data["connector"] for e in events] == ["bouygues"]  # signalé une fois
    assert await hass.config_entries.async_reload(entry.entry_id)  # un changement d'option recharge
    await hass.async_block_till_done()
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert len(events) == 1
    # Arrêt, la demande expire, une nouvelle arrive avec le même texte : elle se signale.
    mock_service(aioclient_mock, [document("F1", "2026-11-02", 49.99)], code_request="r2")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert len(events) == 2


async def test_the_backlog_of_a_provider_still_on_its_first_run_is_not_announced(hass, aioclient_mock):
    """Bouygues dépose son historique pendant son premier passage (pas encore réussi) : silence.
    Free, en place, annonce sa nouvelle facture."""
    entry = await setup(hass, aioclient_mock, [document("F1", "2026-11-02", 49.99)])
    events = []
    hass.bus.async_listen(EVENT_NEW_INVOICE, events.append)
    backlog = [{**document(f"B{m}", f"2026-{m:02d}-05", 20.0), "connector": "bouygues"} for m in (9, 10, 11)]
    mock_service(aioclient_mock, [document("F1", "2026-11-02", 49.99), document("F2", "2026-12-02", 20.98), *backlog])
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert [e.data["number"] for e in events] == ["F2"]
