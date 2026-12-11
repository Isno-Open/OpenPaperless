"""OVHcloud, par l'API officielle : pas de navigateur, rien qui casse quand le site change.

L'utilisateur crée une fois une « application » OVH (clé et secret, voir docs/connectors/ovh.md).
Au premier passage, le connecteur demande lui-même un jeton en LECTURE SEULE (GET /me,
/me/bill, /me/bill/*) et affiche le lien de validation dans la page Connecteurs ; une fois
validé, le jeton est gardé chiffré et le connecteur ne redemande plus rien.

Relevé le 2026-12-10 sur un compte réel : 83 factures d'octobre 2020 à décembre 2026, chacune
avec `billId`, `date`, `priceWithTax.value` et `pdfUrl` (lien signé, sans authentification).
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from decimal import Decimal

import httpx
from playwright.async_api import Page

from ..connector import Category, Connector, Invoice, LoginError

API = "https://eu.api.ovh.com/1.0"
ACCESS_RULES = [
    {"method": "GET", "path": "/me"},
    {"method": "GET", "path": "/me/bill"},
    {"method": "GET", "path": "/me/bill/*"},
]
HTTP_FORBIDDEN = 403
HTTP_OK = 200
HTTP_ERROR = 400
TIMEOUT_SECONDS = 60
PROMPT = (
    "Ouvrez ce lien, connectez-vous à OVHcloud et validez l'accès en lecture seule à vos "
    "factures (durée : illimitée), puis confirmez ici : {url}"
)


def signature(secret: str, consumer: str, method: str, url: str, body: str, timestamp: str) -> str:
    """Signature d'une requête de l'API OVH (documentation « First steps with the API »)."""
    return "$1$" + hashlib.sha1(f"{secret}+{consumer}+{method}+{url}+{body}+{timestamp}".encode()).hexdigest()


def to_invoice(bill: dict) -> Invoice:
    return Invoice(
        number=bill["billId"],
        issued=datetime.fromisoformat(bill["date"]).date(),
        url=bill["pdfUrl"],
        amount=Decimal(str(bill["priceWithTax"]["value"])),
    )


class Ovh(Connector):
    id = "ovh"
    name = "OVHcloud"
    portal = "https://www.ovh.com/manager/#/dedicated/billing/history"
    category = Category.subscriptions
    credentials = ("application_key", "application_secret")
    obtained = ("consumer_key",)

    def __init__(self, *args, transport: httpx.AsyncBaseTransport | None = None, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.http = httpx.AsyncClient(timeout=TIMEOUT_SECONDS, transport=transport)

    async def _get(self, path: str):
        url = API + path
        ts = (await self.http.get(f"{API}/auth/time")).text.strip()
        ck = self.creds.get("consumer_key", "")
        r = await self.http.get(
            url,
            headers={
                "X-Ovh-Application": self.creds["application_key"],
                "X-Ovh-Consumer": ck,
                "X-Ovh-Timestamp": ts,
                "X-Ovh-Signature": signature(self.creds["application_secret"], ck, "GET", url, "", ts),
            },
        )
        if r.status_code == HTTP_FORBIDDEN:
            raise LoginError(f"ovh : accès refusé ({r.json().get('message', r.text)})")
        r.raise_for_status()
        return r.json()

    async def _obtain_consumer_key(self) -> None:
        r = await self.http.post(
            f"{API}/auth/credential",
            headers={"X-Ovh-Application": self.creds["application_key"]},
            json={"accessRules": ACCESS_RULES},
        )
        if r.status_code >= HTTP_ERROR:
            raise LoginError(f"ovh : clé d'application refusée ({r.text})")
        answer = r.json()
        # Le jeton n'existe pour OVH qu'une fois validé par l'utilisateur : on attend sa confirmation.
        await self.code(PROMPT.format(url=answer["validationUrl"]))
        self.creds["consumer_key"] = answer["consumerKey"]
        await self._get("/me")  # vérifie la validation avant de garder le jeton
        self.remember("consumer_key", answer["consumerKey"])

    async def login(self, page: Page) -> None:
        if self.creds.get("consumer_key"):
            try:
                await self._get("/me")
                return
            except LoginError:
                # Jeton gardé mais révoqué ou expiré chez OVH : on en redemande un, au lieu
                # d'échouer à chaque passage sans rien proposer.
                self.creds.pop("consumer_key", None)
        await self._obtain_consumer_key()

    async def list_invoices(self, page: Page) -> list[Invoice]:
        ids = await self._get("/me/bill")
        bills = [await self._get(f"/me/bill/{i}") for i in ids]
        return sorted((to_invoice(b) for b in bills), key=lambda i: i.issued, reverse=True)

    async def download(self, page: Page, invoice: Invoice) -> bytes:
        r = await self.http.get(invoice.url, follow_redirects=True)
        if r.status_code != HTTP_OK or not r.content.startswith(b"%PDF"):
            raise RuntimeError(f"ovh : {invoice.number} n'est pas un PDF (HTTP {r.status_code})")
        return r.content
