"""Essais du service : coffre chiffré, attente d'un code, API de la page Connecteurs."""

import asyncio
import sqlite3

import pytest
from cryptography.fernet import Fernet

from openpaperless.codes import CodeBroker, CodeTimeout
from openpaperless.connector import CodeRequired
from openpaperless.connectors import CONNECTORS
from openpaperless.connectors.free import Free
from openpaperless.server import Service, build_app
from openpaperless.state import State
from openpaperless.vault import Vault, load_key

TOKEN = "jeton-de-test"


def test_vault_encrypts_and_prefers_page_over_env(tmp_path, monkeypatch):
    v = Vault(tmp_path / "v.sqlite", Fernet.generate_key())
    monkeypatch.setenv("FREE_LOGIN", "depuis-env")
    monkeypatch.setenv("FREE_PASSWORD", "mdp-env")
    assert v.credentials("free", ("login", "password")) == {"login": "depuis-env", "password": "mdp-env"}
    v.set_credentials("free", {"login": "fbx1", "password": "secret"})
    assert v.credentials("free", ("login", "password")) == {"login": "fbx1", "password": "secret"}
    v.set_credentials("free", {"password": ""})  # vide : l'ancien reste
    assert v.credentials("free", ("login", "password"))["password"] == "secret"
    raw = b"".join(r[0] for r in sqlite3.connect(tmp_path / "v.sqlite").execute("select value from credentials"))
    assert b"secret" not in raw and b"fbx1" not in raw


def test_vault_key_is_created_once_and_private(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENPAPERLESS_SECRET_KEY", raising=False)
    k1 = load_key(tmp_path)
    assert load_key(tmp_path) == k1
    assert (tmp_path / "secret.key").stat().st_mode & 0o777 == 0o600


def test_broker_delivers_code_and_times_out():
    async def scenario():
        changes = []
        b = CodeBroker(on_change=lambda c, p: changes.append((c, p)))
        assert b.submit("free", "1") is False  # personne n'attend
        waiter = asyncio.create_task(b.request("free", "Code reçu par SMS ?"))
        await asyncio.sleep(0)
        assert b.pending("free") == "Code reçu par SMS ?"
        assert b.submit("free", " 123456 ")
        assert await asyncio.wait_for(waiter, 1) == "123456"  # un code perdu échoue, il ne bloque pas
        assert b.pending("free") is None
        with pytest.raises(CodeTimeout):
            await b.request("free", "encore ?", timeout=0.01)
        return changes

    changes = asyncio.run(scenario())
    assert changes[0] == ("free", "Code reçu par SMS ?") and changes[1] == ("free", None)


def test_each_code_request_has_its_own_id_even_with_the_same_question():
    """Bouygues repose la même question : Home Assistant doit pouvoir voir que c'est une autre demande."""

    async def scenario():
        b = CodeBroker()
        ids = []
        for _ in range(2):
            waiter = asyncio.create_task(b.request("bouygues", "Code reçu par SMS :"))
            await asyncio.sleep(0)
            ids.append(b.pending_id("bouygues"))
            b.submit("bouygues", "1")
            await waiter
        return ids, b.pending_id("bouygues")

    (first, second), after = asyncio.run(scenario())
    assert first and second and first != second and after is None


def test_connector_without_human_refuses_to_wait():
    with pytest.raises(CodeRequired):
        asyncio.run(Free({"login": "a", "password": "b"}).code("Code ?"))


def make_service(tmp_path, runner):
    return Service(
        tmp_path,
        State(tmp_path / "s.sqlite"),
        Vault(tmp_path / "v.sqlite", Fernet.generate_key()),
        None,
        None,
        default_enabled=set(),
        runner=runner,
    )


async def test_api_requires_token(aiohttp_client, tmp_path):
    client = await aiohttp_client(build_app(make_service(tmp_path, None), TOKEN))
    assert (await client.get("/api/connectors")).status == 401
    r = await client.get("/api/connectors", headers={"Authorization": "Bearer faux"})
    assert r.status == 401


async def test_api_configure_run_and_code(aiohttp_client, tmp_path):
    seen = {}

    async def runner(connector_id):
        # Un connecteur qui demande un code, comme Free Mobile.
        seen["code"] = await service.broker.request(connector_id, "Code reçu par SMS ?")

    service = make_service(tmp_path, runner)
    client = await aiohttp_client(build_app(service, TOKEN))
    h = {"Authorization": f"Bearer {TOKEN}"}

    free = next(c for c in await (await client.get("/api/connectors", headers=h)).json() if c["id"] == "free")
    assert (free["configured"], free["enabled"], free["credentials"]) == (False, False, ["login", "password"])

    assert (await client.post("/api/connectors/free/run", headers=h)).status == 409  # pas d'identifiants
    await client.put("/api/connectors/free/enabled", headers=h, json={"enabled": True})
    assert service.enabled_ids() == []  # activé mais sans identifiants : pas planifié
    r = await client.put("/api/connectors/free/credentials", headers=h, json={"pin": "1"})
    assert r.status == 400
    r = await client.put("/api/connectors/free/credentials", headers=h, json={"login": "fbx1", "password": "x"})
    assert (await r.json())["configured"] is True
    r = await client.put("/api/connectors/free/enabled", headers=h, json={"enabled": True})
    assert (await r.json())["enabled"] is True
    assert service.enabled_ids() == ["free"]

    assert (await client.post("/api/connectors/free/run", headers=h)).status == 202
    assert (await client.post("/api/connectors/free/run", headers=h)).status == 409  # déjà en cours
    await asyncio.sleep(0.05)
    listed = await (await client.get("/api/connectors", headers=h)).json()
    assert next(c for c in listed if c["id"] == "free")["code_prompt"] == "Code reçu par SMS ?"

    assert (await client.post("/api/connectors/free/code", headers=h, json={"code": ""})).status == 400
    assert (await client.post("/api/connectors/free/code", headers=h, json={"code": "654321"})).status == 200
    await asyncio.sleep(0.05)
    assert seen["code"] == "654321"
    assert "free" not in service.running
    assert (await client.post("/api/connectors/free/code", headers=h, json={"code": "1"})).status == 409
    assert (await client.get("/api/connectors/nope/run", headers=h)).status in (404, 405)
    assert (await client.post("/api/connectors/nope/run", headers=h)).status == 404


def test_service_keeps_secrets_obtained_by_a_connector(tmp_path):
    service = make_service(tmp_path, None)
    service.vault.set_credentials("ovh", {"application_key": "AK", "application_secret": "AS"})
    service.build("ovh").remember("consumer_key", "CK")
    assert service.build("ovh").creds["consumer_key"] == "CK"


def test_env_names_are_valid_for_hyphenated_ids(tmp_path, monkeypatch):
    from openpaperless.connector import env_name

    assert env_name("eau-idf", "login") == "EAU_IDF_LOGIN"
    monkeypatch.setenv("EAU_IDF_LOGIN", "moi")
    v = Vault(tmp_path / "v.sqlite", Fernet.generate_key())
    assert v.credentials("eau-idf", ("login",)) == {"login": "moi"}


async def test_api_classification_is_kept_and_applied(aiohttp_client, tmp_path):
    service = make_service(tmp_path, None)
    client = await aiohttp_client(build_app(service, TOKEN))
    h = {"Authorization": f"Bearer {TOKEN}"}
    r = await client.put("/api/connectors/free/classification", headers=h, json={"tags": ["x"]})
    assert r.status == 400
    r = await client.put("/api/connectors/free/classification", headers=h, json={"tags": [3], "owner": 1})
    assert r.status == 200
    assert (await r.json())["classification"]["tags"] == [3]
    service.vault.set_credentials("free", {"login": "a", "password": "b"})
    built = service.build("free")
    assert built.classification.tags == (3,) and built.classification.owner == 1


async def test_credentials_must_be_strings_and_reset_the_session(aiohttp_client, tmp_path):
    service = make_service(tmp_path, None)
    client = await aiohttp_client(build_app(service, TOKEN))
    h = {"Authorization": f"Bearer {TOKEN}"}
    assert (await client.put("/api/connectors/free/credentials", headers=h, json={"password": None})).status == 400
    assert (await client.put("/api/connectors/free/credentials", headers=h, json=["x"])).status == 400
    session = service.session_path("free")
    session.parent.mkdir(parents=True)
    session.write_text("{}")
    r = await client.put("/api/connectors/free/credentials", headers=h, json={"login": "autre", "password": "x"})
    assert r.status == 200 and not session.exists()


def test_limit_is_refused_in_service_mode(monkeypatch, capsys):
    import sys

    from openpaperless.__main__ import main

    monkeypatch.setattr(sys, "argv", ["openpaperless", "--limit", "3"])
    with pytest.raises(SystemExit) as e:
        main()
    assert e.value.code == 2
    assert "--limit ne vaut qu'avec --once" in capsys.readouterr().err  # refusé, pas un service mal configuré


def test_unreachable_mqtt_is_not_fatal(monkeypatch):
    import openpaperless.__main__ as m

    class Down:
        def __init__(self, *a):
            raise ConnectionRefusedError("broker éteint")

    monkeypatch.setenv("MQTT_HOST", "nulle-part")
    monkeypatch.setattr(m, "HomeAssistant", Down)
    assert m.home_assistant() is None


def test_service_gives_connectors_their_screenshot_folder(tmp_path):
    """Sans captures, un échec de connexion dans le service ne laisse rien à regarder."""
    s = Service(
        tmp_path,
        State(tmp_path / "s.sqlite"),
        Vault(tmp_path / "v.sqlite", Fernet.generate_key()),
        None,
        None,
        default_enabled=set(),
        screenshots=str(tmp_path / "shots"),
    )
    s.vault.set_credentials("free", {"login": "a", "password": "b"})
    assert s.build("free").shots == tmp_path / "shots" / "free"
    bare = make_service(tmp_path / "sans", None)
    bare.vault.set_credentials("free", {"login": "a", "password": "b"})
    assert bare.build("free").shots is None


async def test_api_summary_lists_every_document(aiohttp_client, tmp_path):
    from datetime import date
    from decimal import Decimal

    from openpaperless.connector import Invoice

    service = make_service(tmp_path, None)
    service.paperless_public_url = "http://p:8000"
    service.state.remember("free", Invoice("F1", date(2020, 7, 2), "u", Decimal("19.99")), 3)
    client = await aiohttp_client(build_app(service, TOKEN))
    assert (await client.get("/api/summary")).status == 401
    body = await (await client.get("/api/summary", headers={"Authorization": f"Bearer {TOKEN}"})).json()
    assert body["documents"] == [
        {
            "connector": "free",
            "provider": "Free",
            "flow": "expense",
            "number": "F1",
            "issued": "2020-07-02",
            "due": None,
            "amount": 19.99,
            "document_id": 3,
            "link": "http://p:8000/documents/3/details",
        }
    ]
    assert {"month_total", "due_30d", "next_amount", "attributes"} <= body.keys()


async def test_api_summary_uses_the_date_of_the_caller(aiohttp_client, tmp_path):
    """Home Assistant a son fuseau : son mois peut ne pas être encore celui du service, en UTC."""
    from datetime import date
    from decimal import Decimal

    from openpaperless.connector import Invoice

    service = make_service(tmp_path, None)
    service.state.remember("free", Invoice("F1", date(2026, 12, 2), "u", Decimal("19.99")), 3)
    client = await aiohttp_client(build_app(service, TOKEN))
    auth = {"Authorization": f"Bearer {TOKEN}"}

    async def month_total(today: str) -> float:
        return (await (await client.get("/api/summary", params={"today": today}, headers=auth)).json())["month_total"]

    assert await month_total("2026-12-31") == 19.99
    assert await month_total("2027-01-01") == 0
    assert (await client.get("/api/summary", params={"today": "demain"}, headers=auth)).status == 400


async def test_api_pdf_only_for_documents_this_service_deposited(aiohttp_client, tmp_path):
    from datetime import date

    from openpaperless.connector import Invoice

    class Library:
        async def download(self, document_id):
            return b"%PDF-" + str(document_id).encode()

    service = make_service(tmp_path, None)
    service.uploader = Library()
    service.state.remember("free", Invoice("F1", date(2026, 12, 2), "u"), 42)
    client = await aiohttp_client(build_app(service, TOKEN))
    auth = {"Authorization": f"Bearer {TOKEN}"}
    assert (await client.get("/api/documents/42/pdf")).status == 401
    r = await client.get("/api/documents/42/pdf", headers=auth)
    assert r.status == 200 and r.content_type == "application/pdf" and await r.read() == b"%PDF-42"
    assert (await client.get("/api/documents/43/pdf", headers=auth)).status == 404  # pas déposé ici
    assert (await client.get("/api/documents/abc/pdf", headers=auth)).status == 404


def test_only_connectors_due_are_run(tmp_path, monkeypatch):
    monkeypatch.setenv("TZ", "UTC")  # l'heure de la machine ne doit rien changer
    from datetime import UTC, date, datetime, timedelta
    from decimal import Decimal

    from openpaperless.connector import Invoice
    from openpaperless.planning import daytime

    ran = []

    async def runner(cid):
        ran.append(cid)

    service = make_service(tmp_path, runner)
    for cid in ("free", "ovh"):
        service.vault.set_credentials(cid, {k: "x" for k in CONNECTORS[cid].credentials})
        service.vault.set_enabled(cid, True)
    for m in range(1, 13):  # Free : une facture le 2 de chaque mois, la dernière vue hier
        service.state.remember("free", Invoice(f"F{m}", date(2026, m, 2), "u", Decimal(1)), m)
    service.state.record_run("free", ok=True)
    now = daytime(datetime.now(UTC), UTC)  # les passages automatiques n'ont lieu que de jour
    assert service.due_ids(now) == ["ovh"]  # jamais passé chez OVH ; Free vient de passer
    assert "free" in service.due_ids(now + timedelta(days=32))  # un mois de silence au plus
    published = []

    class Publisher:
        def publish_summary(self, summary):
            published.append(summary["month_total"])

    service.publisher = Publisher()
    asyncio.run(service.tick(now))
    assert ran == ["ovh"]
    service.vault.set_enabled("ovh", False)
    before = len(published)
    asyncio.run(service.tick(now))
    assert ran == ["ovh"] and len(published) == before + 1  # aucun passage dû : republié quand même
    described = service.describe(CONNECTORS["free"])
    assert described["expected"] == {"date": "2027-01-02", "amount": 1.0}
    assert described["portal"] == CONNECTORS["free"].portal
    assert service.expected("ovh") is None
    assert described["next_check"] is not None
    assert service.describe(CONNECTORS["ovh"])["next_check"] is None  # désactivé : aucun passage prévu
    assert service.describe(CONNECTORS["engie"])["next_check"] is None  # sans identifiants : non plus


def test_a_run_that_cannot_even_start_is_recorded_as_failed(tmp_path, monkeypatch):
    """Navigateur qui ne démarre pas, coffre illisible : l'échec se voit, et la reprise attend demain."""
    from datetime import UTC, datetime

    async def runner(cid):
        raise RuntimeError("chromium : exécutable introuvable")

    service = make_service(tmp_path, runner)
    service.vault.set_credentials("ovh", {k: "x" for k in CONNECTORS["ovh"].credentials})
    service.vault.set_enabled("ovh", True)
    from openpaperless.planning import daytime

    monkeypatch.setenv("TZ", "UTC")
    now = daytime(datetime.now(UTC), UTC)
    asyncio.run(service.tick(now))
    run = service.state.last_run("ovh")
    assert run and not run["ok"] and "chromium" in run["message"]
    assert service.due_ids(now) == []  # pas relancé au quart d'heure suivant


def test_planned_visits_follow_the_user_time_zone(tmp_path, monkeypatch):
    """TZ du conteneur : à Auckland, 9 h UTC est la nuit. Le passage doit tomber de jour là-bas."""
    from datetime import UTC, date, datetime
    from decimal import Decimal
    from zoneinfo import ZoneInfo

    from openpaperless.connector import Invoice
    from openpaperless.planning import DAY_ENDS, DAY_STARTS

    monkeypatch.setenv("TZ", "Pacific/Auckland")
    service = make_service(tmp_path, None)
    for m in range(1, 13):
        service.state.remember("free", Invoice(f"F{m}", date(2026, m, 2), "u", Decimal(1)), m)
    service.state.record_run("free", ok=True)
    when = service.next_check("free", datetime.now(UTC)).astimezone(ZoneInfo("Pacific/Auckland")).time()
    assert DAY_STARTS <= when < DAY_ENDS, when


def test_no_automatic_visit_at_night_even_when_overdue(tmp_path, monkeypatch):
    """Service redémarré à 23 h avec un passage en retard : il attend le matin."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    monkeypatch.setenv("TZ", "Europe/Paris")
    service = make_service(tmp_path, None)
    service.vault.set_credentials("ovh", {k: "x" for k in CONNECTORS["ovh"].credentials})
    service.vault.set_enabled("ovh", True)  # jamais passé : dû tout de suite
    paris = ZoneInfo("Europe/Paris")
    assert service.due_ids(datetime(2026, 12, 3, 23, 0, tzinfo=paris)) == []
    assert service.due_ids(datetime(2026, 12, 4, 3, 0, tzinfo=paris)) == []
    assert service.due_ids(datetime(2026, 12, 4, 9, 0, tzinfo=paris)) == ["ovh"]
