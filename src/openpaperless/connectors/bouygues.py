"""Bouygues Telecom, espace client : factures de la ligne fixe ou mobile.

Parcours relevé le 2026-12-10 :
- www.bouyguestelecom.fr/mon-compte/mes-factures, derrière une fenêtre de cookies
  (« Continuer sans accepter ») ; le formulaire de connexion vit dans un cadre intégré
  (`.../cas/login`, champs `#picasso-username` et `#picasso-password`) ;
- pour un nouvel appareil, un code est OBLIGATOIRE, envoyé par SMS ou par courriel au choix ;
  le connecteur choisit le SMS (Bouygues refuse les envois de courriel rapprochés) et demande
  le code dans la page Connecteurs ; la session gardée évite de le redemander.

- la page « Mes factures » charge sa liste par l'API GraphQL du site (`GetInvoices`, limitée
  aux 10 dernières par `n`). Le connecteur rejoue cette même requête, avec ses en-têtes et son
  jeton, en demandant tout l'historique (36 factures, de décembre 2023 à novembre 2026 sur le
  compte d'essai) ; l'API REST `/comptes-facturation/<id>/factures` n'en rend que 12 ;
- chaque facture porte un lien `facturePDF` dont la réponse donne l'action `telecharger`, qui
  rend le PDF.

Les dates de l'API sont en UTC (« 2026-11-26T23:00:00Z » = 27 novembre à Paris).
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from playwright.async_api import Frame, Page
from playwright.async_api import TimeoutError as PlaywrightTimeout

from ..connector import Category, Connector, Invoice, LoginError

INVOICES_URL = "https://www.bouyguestelecom.fr/mon-compte/mes-factures"
LOGIN_FRAME = re.compile(r"/cas/login")
COOKIES_REFUSE = "Continuer sans accepter"
SMS_CHOICE = re.compile(r"^0\d ")  # le numéro masqué « 06 ** ** ** 88 »
SEND_CODE = re.compile("Recevoir le code")
PROMPT = "Code Bouygues Telecom reçu par SMS :"
SUBMIT_CODE = re.compile("Valider|Confirmer")
CONTINUE = re.compile("^Continuer$")
WAIT_MS = 7_000
API = "https://api.bouyguestelecom.fr"
INVOICES_QUERY = "GetInvoices"
ALL_INVOICES = 1000  # le `n` de la requête du site : tout l'historique
PARIS = ZoneInfo("Europe/Paris")
LIST_WAIT_MS = 45_000
CODE_WAIT_MS = 30_000
POLL_MS = 1_000


def login_frame(page: Page) -> Frame | None:
    return next((f for f in page.frames if LOGIN_FRAME.search(f.url)), None)


class Bouygues(Connector):
    id = "bouygues"
    name = "Bouygues Telecom"
    portal = INVOICES_URL
    category = Category.subscriptions
    _auth = ""

    async def login(self, page: Page) -> None:
        await page.goto(INVOICES_URL, wait_until="networkidle")
        await page.wait_for_timeout(WAIT_MS // 2)
        for frame in page.frames:
            refuse = frame.get_by_text(COOKIES_REFUSE)
            if await refuse.count():
                await refuse.first.click()
                break
        frame = login_frame(page)
        if frame is None:
            return  # session gardée encore valable : pas de formulaire, pas de code
        await self.shot(page, "connexion")
        await self.trust_device(frame)
        await frame.fill("#picasso-username", self.creds["login"])
        await frame.fill("#picasso-password", self.creds["password"])
        await frame.locator("#picasso-password").press("Enter")
        await page.wait_for_timeout(WAIT_MS)
        frame = login_frame(page)
        if frame is None:
            return
        sms = frame.get_by_text(SMS_CHOICE)
        if not await sms.count():
            raise LoginError("bouygues : identifiant ou mot de passe refusé")
        await sms.first.click()
        await frame.get_by_role("button", name=SEND_CODE).click()
        await page.wait_for_timeout(WAIT_MS // 2)
        await self.shot(page, "code")
        code = await self.code(PROMPT)
        frame = login_frame(page) or frame
        await self.trust_device(frame)
        await frame.locator("input[type=tel]").first.click()
        await page.keyboard.type(code.strip(), delay=100)
        # Selon la version du site, le code part seul à la sixième case, ou par un bouton.
        submit = frame.get_by_role("button", name=SUBMIT_CODE)
        if await submit.count() and await submit.first.is_enabled():
            await submit.first.click()
        else:
            await page.keyboard.press("Enter")
        for _ in range(CODE_WAIT_MS // POLL_MS):
            await page.wait_for_timeout(POLL_MS)
            frame = login_frame(page)
            if frame is None:
                return
            # Code accepté : « C'est parfait, votre équipement est bien enregistré », puis un
            # bouton « Continuer » qu'il faut cliquer (relevé le 2026-12-11).
            done = frame.locator("button, a, [role=button]").filter(has_text=CONTINUE)
            if await done.count():
                await done.first.click()
        await self.shot(page, "code-refuse")
        # Ce que le cadre affiche dit pourquoi (code faux, expiré, trop d'essais).
        frame = login_frame(page)
        said = re.sub(r"\s+", " ", await frame.inner_text("body"))[:300] if frame else ""
        raise LoginError(f"bouygues : le code n'a pas ouvert la session ({said})")

    async def list_invoices(self, page: Page) -> list[Invoice]:
        # La connexion a déjà ouvert cette page : on la recharge en guettant la requête du site.
        try:
            async with page.expect_request(lambda r: is_invoices_query(r.post_data), timeout=LIST_WAIT_MS) as seen:
                await page.goto(INVOICES_URL, wait_until="networkidle")
        except PlaywrightTimeout as e:
            await self.shot(page, "factures-absentes")
            raise RuntimeError("bouygues : la page Mes factures n'a pas demandé la liste (site changé ?)") from e
        await self.shot(page, "factures")
        request = await seen.value
        headers = {
            k: v
            for k, v in (await request.all_headers()).items()
            if not k.startswith(":") and k not in ("content-length", "cookie")
        }
        # Le jeton de l'API sert aussi au téléchargement.
        self._auth = headers.get("authorization", "")
        body = json.loads(request.post_data or "{}")
        body.setdefault("variables", {})["n"] = ALL_INVOICES
        r = await page.request.post(request.url, data=json.dumps(body), headers=headers)
        if r.status != 200:
            raise RuntimeError(f"bouygues : la liste des factures a répondu {r.status}")
        return parse_invoices(await r.json())  # une réponse en erreur lève, elle ne rend pas « aucune facture »

    async def download(self, page: Page, invoice: Invoice) -> bytes:
        headers = {"Authorization": self._auth, "Accept": "*/*"}
        r = await page.request.get(API + invoice.url, headers=headers)
        if r.status != 200:
            raise RuntimeError(f"bouygues : {invoice.number} : lien du PDF en {r.status}")
        action = (await r.json())["_actions"]["telecharger"]["action"]
        r = await page.request.get(API + action, headers={**headers, "Accept": "application/pdf"})
        body = await r.body()
        if r.status != 200 or not body.startswith(b"%PDF"):
            raise RuntimeError(f"bouygues : {invoice.number} n'est pas un PDF (HTTP {r.status})")
        return body


def is_invoices_query(post_data: str | None) -> bool:
    try:
        return json.loads(post_data or "").get("operationName") == INVOICES_QUERY
    except (ValueError, AttributeError):
        return False


def paris_day(stamp: str | None) -> date | None:
    """« 2026-11-26T23:00:00.000Z » → 27 novembre : l'API date à minuit heure de Paris, en UTC."""
    if not stamp:
        return None
    return datetime.fromisoformat(stamp).astimezone(PARIS).date()


def _accounts(data) -> list[dict]:
    """Les comptes de facturation de la réponse, où qu'ils soient dans l'arbre GraphQL."""
    if isinstance(data, dict):
        found = data.get("factures")
        if isinstance(found, dict) and "comptesFacturation" in found:
            return found["comptesFacturation"]
        for value in data.values():
            if accounts := _accounts(value):
                return accounts
    if isinstance(data, list):
        for value in data:
            if accounts := _accounts(value):
                return accounts
    return []


def parse_invoices(response: dict) -> list[Invoice]:
    """Réponse de GetInvoices → factures, la plus récente en premier.

    GraphQL répond 200 même en échec : des `errors`, ou aucun compte de facturation, sont une
    erreur. Rendre une liste vide ferait passer le passage pour réussi, sans rien déposer.
    """
    if response.get("errors"):
        raise RuntimeError(f"bouygues : GetInvoices a répondu en erreur : {str(response['errors'])[:200]}")
    if not _accounts(response):
        raise RuntimeError("bouygues : GetInvoices n'a rendu aucun compte de facturation (site changé ?)")
    out: dict[str, Invoice] = {}
    for account in _accounts(response):
        for f in account.get("factures") or []:
            links = f.get("facturePDF") or []
            issued = paris_day(f.get("dateFacturation"))
            if not links or issued is None:
                continue
            amount = f.get("mntTotFacture")
            out[f["id"]] = Invoice(
                number=f["id"],
                issued=issued,
                url=links[0]["href"],
                amount=None if amount is None else Decimal(str(amount)),
                due=paris_day(f.get("dateLimitePaieFacture")),
            )
    return sorted(out.values(), key=lambda i: i.issued, reverse=True)
