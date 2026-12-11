"""Engie, espace client particuliers : factures d'électricité et de gaz.

Parcours relevé le 2026-12-10 :
- particuliers.engie.fr refuse (403, CloudFront) un navigateur qui s'annonce
  « HeadlessChrome » : le service s'annonce comme un Chrome ordinaire (voir runner.USER_AGENT) ;
- l'espace client renvoie vers `login-page/authentification.html` : adresse, mot de passe,
  case « Rester connecté », derrière une fenêtre de cookies (« Continuer sans accepter ») ;
- un nouvel appareil reçoit un code de sécurité par courriel : le connecteur le demande dans la
  page Connecteurs ; la session gardée évite de le redemander.

- la page « Mes factures » lit tout dans une API JSON du site
  (`cel-facturation-ws/api/private/situation-comptable/facture`) : `factureAnnuelle` (la
  dernière facture annuelle, avec son échéance) et `historiqueFacture.factures`, rangé par
  année (régularisations, souscription, avoirs). Compte d'essai : 9 documents, 2022 à 2026 ;
- chaque document porte une adresse d'archive, déjà encodée une fois ; le site la télécharge
  par `cel-ws/api/private/document/mobile/<adresse encodée une seconde fois>/<nom>.pdf`, et
  sans ce nom final la réponse est un 404.

Client mensualisé : les mensualités ne sont pas des factures, seules les factures et avoirs
sont déposés.
"""

from __future__ import annotations

import re
from dataclasses import replace
from decimal import Decimal
from urllib.parse import parse_qs, quote, unquote, urlparse

from playwright.async_api import Page

from ..connector import Category, Connector, Invoice, LoginError, parse_french_date

INVOICES_URL = "https://particuliers.engie.fr/espace-client/prive/mes-factures.html"
LOGIN_PAGE = re.compile(r"/login-page/")
COOKIES_REFUSE = "Continuer sans accepter"
LOGIN_BUTTON = "Me connecter"  # exact : « Je ne parviens pas à me connecter » le contient aussi
PROMPT = "Code de sécurité Engie reçu par courriel :"
# Champ du code : tout champ visible qui n'est ni l'adresse, ni le mot de passe, ni une case.
CODE_FIELD = (
    "input:visible:not([type=hidden]):not([type=checkbox]):not([type=radio])"
    ":not([type=email]):not([type=password]):not([type=search])"
)
SUBMIT_CODE = re.compile("Valider|Confirmer|Continuer|Envoyer")
SITE = "https://particuliers.engie.fr"
SITUATION_API = SITE + "/cel-facturation-ws/api/private/situation-comptable/facture"
DOCUMENT_API = SITE + "/cel-ws/api/private/document/mobile/"
PDF_NAME = "/facture.pdf"  # le site exige un nom de fichier au bout de l'adresse
CREDIT_NOTE = "Avoir"
NEGATIVE = "NEGATIVE"  # type Engie d'un document en faveur du client
# La facture annuelle n'a pas de type : son sens est dans `statut`, et son montant vient sans
# signe (« 10.33 » pour « Montant TTC en votre faveur = - 10,33 € », relevé le 2026-12-11).
ANNUAL_REFUND = "NEGATIF"
WAIT_MS = 45_000
POLL_MS = 1_000


class Engie(Connector):
    id = "engie"
    name = "Engie"
    portal = INVOICES_URL
    category = Category.energy_water

    async def _refuse_cookies(self, page: Page) -> None:
        refuse = page.get_by_role("button", name=COOKIES_REFUSE)
        if await refuse.count() and await refuse.first.is_visible():
            await refuse.first.click()

    async def login(self, page: Page) -> None:
        await page.goto(INVOICES_URL, wait_until="networkidle")
        if not LOGIN_PAGE.search(page.url):
            return  # session gardée encore valable : pas de formulaire, pas de code
        await self._refuse_cookies(page)
        await self.shot(page, "connexion")
        await page.fill("input[type=email]", self.creds["login"])
        await page.fill("input[type=password]", self.creds["password"])
        await self.trust_device(page)
        await page.get_by_role("button", name=LOGIN_BUTTON, exact=True).click()
        # Deux issues : l'espace client (session ouverte), ou la page du code de sécurité.
        for _ in range(WAIT_MS // POLL_MS):
            await page.wait_for_timeout(POLL_MS)
            if not LOGIN_PAGE.search(page.url):
                return
            if await page.locator(CODE_FIELD).count():
                break
        else:
            raise LoginError(f"engie : identifiant ou mot de passe refusé ({await self._said(page)})")
        await self.shot(page, "code")
        code = await self.code(PROMPT)
        await self.trust_device(page)
        boxes = page.locator(CODE_FIELD)
        if await boxes.count() >= len(code) > 1:
            for i, digit in enumerate(code):
                await boxes.nth(i).fill(digit)
        else:
            await boxes.first.fill(code)
        submit = page.get_by_role("button", name=SUBMIT_CODE)
        if await submit.count() and await submit.first.is_enabled():
            await submit.first.click()
        else:
            await page.keyboard.press("Enter")
        for _ in range(WAIT_MS // POLL_MS):
            await page.wait_for_timeout(POLL_MS)
            if not LOGIN_PAGE.search(page.url):
                return
        await self.shot(page, "code-refuse")
        raise LoginError(f"engie : le code n'a pas ouvert la session ({await self._said(page)})")

    async def _said(self, page: Page) -> str:
        """Ce que la page affiche, pour savoir pourquoi (code faux, expiré, trop d'essais)."""
        return re.sub(r"\s+", " ", await page.inner_text("body"))[:300]

    async def list_invoices(self, page: Page) -> list[Invoice]:
        await self.shot(page, "factures")
        r = await page.request.get(SITUATION_API)
        if r.status != 200:
            raise RuntimeError(f"engie : la liste des factures a répondu {r.status}")
        return parse_situation(await r.json())

    async def download(self, page: Page, invoice: Invoice) -> bytes:
        r = await page.request.get(DOCUMENT_API + quote(invoice.url, safe="") + PDF_NAME)
        body = await r.body()
        if r.status != 200 or not body.startswith(b"%PDF"):
            raise RuntimeError(f"engie : {invoice.number} n'est pas un PDF (HTTP {r.status})")
        return body


def doc_id(archive_url: str) -> str | None:
    """Le docId de l'adresse d'archive, identifiant stable du document."""
    found = parse_qs(urlparse(unquote(archive_url)).query).get("docId")
    return found[0] if found else None


def _invoice(url: str | None, issued: str | None, amount: str | None, kind: str | None, due=None) -> Invoice | None:
    number = doc_id(url or "")
    day = parse_french_date(issued or "")
    if number is None or day is None:
        return None
    value = None if amount is None else Decimal(amount)
    if value is not None and kind == NEGATIVE:
        value = -abs(value)  # en faveur du client, quel que soit le signe que le site donne
    invoice = Invoice(number=number, issued=day, url=url or "", amount=value, due=due)
    # Un document en faveur du client est un avoir, pas une facture.
    return replace(invoice, document_type=CREDIT_NOTE) if kind == NEGATIVE else invoice


def parse_situation(data: dict) -> list[Invoice]:
    """Réponse de situation-comptable/facture → factures et avoirs, le plus récent en premier."""
    out: dict[str, Invoice] = {}
    annual = data.get("factureAnnuelle") or {}
    if found := _invoice(
        annual.get("url"),
        annual.get("dateEmission"),
        annual.get("montant"),
        NEGATIVE if ANNUAL_REFUND in (annual.get("statut") or "") else None,
        due=parse_french_date(annual.get("dateEcheance") or ""),
    ):
        out[found.number] = found
    for documents in ((data.get("historiqueFacture") or {}).get("factures") or {}).values():
        for d in documents:
            found = _invoice(d.get("url"), d.get("dateFormated"), d.get("montant"), d.get("type"))
            if found is None:
                continue
            known = out.get(found.number)
            if known is None:
                out[found.number] = found
            elif found.document_type == CREDIT_NOTE:
                # La facture annuelle, déjà lue, figure aussi dans l'historique comme avoir :
                # l'historique dit le sens, la facture annuelle garde son échéance.
                out[found.number] = replace(known, document_type=CREDIT_NOTE, amount=found.amount)
    return sorted(out.values(), key=lambda i: i.issued, reverse=True)
