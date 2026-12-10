"""Connecteur OVH : le jeton est demandé et validé PAR le connecteur, puis gardé."""

import asyncio
import json
from datetime import date
from decimal import Decimal

import httpx
import pytest

from openpaperless.connector import CodeRequired, LoginError
from openpaperless.connectors.ovh import API, Ovh, signature

BILL = {
    "billId": "FR00000001",
    "date": "2026-12-01T17:15:58+01:00",
    "priceWithTax": {"value": 19.43, "currencyCode": "EUR", "text": "19.43 €"},
    "pdfUrl": "https://www.ovh.com/cgi-bin/order/bill.pdf?reference=FR00000001&esign=x",
}


def fake_ovh(validated: dict, seen: list):
    """Faux OVH : /auth/credential rend un jeton ; /me répond 403 tant qu'il n'est pas validé."""

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        path = request.url.path.removeprefix("/1.0")
        if path == "/auth/time":
            return httpx.Response(200, text="1796917000")
        if path == "/auth/credential":
            assert json.loads(request.content)["accessRules"][1] == {"method": "GET", "path": "/me/bill"}
            return httpx.Response(200, json={"consumerKey": "CK-NEW", "validationUrl": "https://ovh/valider?t=1"})
        if request.headers.get("X-Ovh-Consumer") not in validated:
            return httpx.Response(403, json={"message": "This credential is not valid"})
        if path == "/me":
            return httpx.Response(200, json={"nichandle": "xx1-ovh"})
        if path == "/me/bill":
            return httpx.Response(200, json=["FR00000001"])
        if path == "/me/bill/FR00000001":
            return httpx.Response(200, json=BILL)
        return httpx.Response(404)

    return httpx.MockTransport(handler)


def test_signature_matches_ovh_recipe():
    # $1$ + sha1(secret+consumer+method+url+body+timestamp)
    assert (
        signature("s", "c", "GET", f"{API}/me", "", "1")
        == "$1$" + __import__("hashlib").sha1(f"s+c+GET+{API}/me++1".encode()).hexdigest()
    )


def test_first_run_obtains_and_keeps_the_consumer_key():
    seen, saved, prompts = [], {}, []
    validated = {}

    async def ask(prompt):
        prompts.append(prompt)
        validated["CK-NEW"] = True  # l'utilisateur a cliqué « valider » chez OVH
        return "ok"

    ovh = Ovh(
        {"application_key": "AK", "application_secret": "AS"},
        ask_code=ask,
        save_secret=lambda k, v: saved.update({k: v}),
        transport=fake_ovh(validated, seen),
    )
    asyncio.run(ovh.login(None))
    assert "https://ovh/valider?t=1" in prompts[0]
    assert saved == {"consumer_key": "CK-NEW"}
    invoices = asyncio.run(ovh.list_invoices(None))
    assert [(i.number, i.issued, i.amount) for i in invoices] == [("FR00000001", date(2026, 12, 1), Decimal("19.43"))]


def test_unvalidated_token_is_not_kept():
    saved = {}

    async def ask(prompt):
        return "ok"  # confirmé sans avoir validé chez OVH

    ovh = Ovh(
        {"application_key": "AK", "application_secret": "AS"},
        ask_code=ask,
        save_secret=lambda k, v: saved.update({k: v}),
        transport=fake_ovh({}, []),
    )
    with pytest.raises(LoginError):
        asyncio.run(ovh.login(None))
    assert saved == {}


def test_known_key_is_reused_without_asking():
    ovh = Ovh(
        {"application_key": "AK", "application_secret": "AS", "consumer_key": "CK-OLD"},
        transport=fake_ovh({"CK-OLD": True}, []),
    )
    asyncio.run(ovh.login(None))  # pas d'ask_code : demander lèverait CodeRequired


def test_without_human_first_run_stops_cleanly():
    ovh = Ovh({"application_key": "AK", "application_secret": "AS"}, transport=fake_ovh({}, []))
    with pytest.raises(CodeRequired):
        asyncio.run(ovh.login(None))


def test_remember_refuses_undeclared_keys():
    ovh = Ovh({"application_key": "AK", "application_secret": "AS"})
    with pytest.raises(ValueError, match="obtained"):
        ovh.remember("application_secret", "x")


def test_revoked_key_is_replaced():
    saved, prompts = {}, []
    validated = {}

    async def ask(prompt):
        prompts.append(prompt)
        validated["CK-NEW"] = True
        return "ok"

    ovh = Ovh(
        {"application_key": "AK", "application_secret": "AS", "consumer_key": "CK-REVOKED"},
        ask_code=ask,
        save_secret=lambda k, v: saved.update({k: v}),
        transport=fake_ovh(validated, []),
    )
    asyncio.run(ovh.login(None))
    assert prompts and saved == {"consumer_key": "CK-NEW"}
