"""Afedim Gestion, espace propriétaire : les comptes rendus de gérance d'un bien en location.

Parcours relevé le 2026-12-10 : formulaire `#_userid` / `#_pwduser`, puis
« Mes documents », carte « Comptes-rendus de gérance » (lien JavaScript, d'où le clic).
Une bannière de cookies en fenêtre modale couvre la page : le connecteur les refuse,
comme le ferait l'utilisateur. Chaque document est un lien `doc.html?action=view_doc&guid=...` téléchargeable
avec la session ; le site ne garde que les deux dernières années (20 documents sur le
compte d'essai, un par mois). La liste est paginée par 20 : le bouton image « Page
suivante » mène aux plus anciens (3 de plus sur le compte d'essai, 23 au total).

Ce ne sont pas des factures : le type de document est « Compte-rendu de gérance ».
"""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

from playwright.async_api import Page
from playwright.async_api import TimeoutError as PlaywrightTimeout

from ..connector import Category, Connector, Flow, Invoice, LoginError, parse_amount, pdf_text

LOGIN_URL = "https://proprietaires.afedim-gestion.fr/fr/identification/authentification.html"
DOCUMENTS_URL = "https://proprietaires.afedim-gestion.fr/fr/client/documents.html"
HOME = re.compile(r"/fr/client/")
TIMEOUT_MS = 30_000
DOC_LINKS = "a.act[href*='view_doc']"
NEXT_PAGE = "input[alt='Page suivante']"
MAX_PAGES = 50  # garde-fou : une pagination qui tournerait en rond ne bloque pas le passage
ROWS_JS = (
    "as => as.map(a => ({href: a.href, "
    "text: (a.closest('li')?.parentElement?.closest('li') || a.parentElement.parentElement).innerText}))"
)
# Le bouton « Refuser » visible de la bannière (relevé le 2026-12-10) ; d'autres éléments
# portent le même texte mais restent cachés.
COOKIE_REFUSE = "#cookieLB a.ei_btn_fn_forward"
COOKIE_TIMEOUT_MS = 5_000
CATEGORY_CARD = "Comptes-rendus de gérance"
GUID_CHARS = 12


# Le compte rendu a deux parties : le compte propriétaire, puis le détail de chaque mandat.
# Le montant du mois est la ligne « Montant reporté du mandat vers compte propriétaire de la
# période » du compte propriétaire (une par mandat). Le PDF perd ses colonnes Débit et Crédit :
# le sens se lit dans la phrase qui suit, « procéder au virement » quand Afedim verse,
# « régulariser la situation » quand le propriétaire doit (charges plus fortes que les loyers).
# Relevé le 2026-12-11 sur 23 comptes rendus : 283,19 € versés en novembre 2026, 33,20 € dus
# chaque mois de janvier à juin 2026, que les soldes cumulés (66,40, 99,60…) ne disent pas.
_OWNER_ACCOUNT = re.compile(r"COMPTE PROPRIETAIRE(.*?)(?:Nous vous prions|COMPTE MANDAT)", re.DOTALL)
_REPORTED = re.compile(r"Montant reporté du mandat vers compte propriétaire de la période\s+([\d\s.]*\d,\d{2})")
_OWNER_PAYS = "régulariser la situation"


async def refuse_cookies(page: Page) -> None:
    """Clique « Refuser » si la bannière est là ; sans bannière, ne fait rien."""
    button = page.locator(COOKIE_REFUSE)
    try:
        await button.click(timeout=COOKIE_TIMEOUT_MS)
    except PlaywrightTimeout:
        return


def parse_pdf(text: str) -> Decimal | None:
    """Ce que le mois rapporte au propriétaire : positif s'il est versé, négatif s'il doit."""
    owner = _OWNER_ACCOUNT.search(text)
    found = [parse_amount(x) for x in _REPORTED.findall(owner.group(1))] if owner else []
    if not found or None in found:
        return None
    total = sum(found, Decimal(0))
    return -total if _OWNER_PAYS in text[owner.end() :] else total


def parse_rows(rows: list[dict[str, str]]) -> list[Invoice]:
    """Liens bruts {href, text} → documents datés. `text` porte la date « 19/11/2026 »."""
    out: dict[str, Invoice] = {}
    for row in rows:
        m = re.search(r"\b(\d{2}/\d{2}/\d{4})\b", row["text"])
        guid = parse_qs(urlparse(row["href"]).query).get("guid", [""])[0]
        if not m or not guid:
            continue
        issued = datetime.strptime(m.group(1), "%d/%m/%Y").date()
        # Date lisible + début du guid : deux comptes rendus du même jour restent distincts.
        number = f"CRG-{issued.isoformat()}-{guid[:GUID_CHARS]}"
        out[guid] = Invoice(number=number, issued=issued, url=row["href"])
    return sorted(out.values(), key=lambda i: i.issued, reverse=True)


class Afedim(Connector):
    id = "afedim"
    name = "Afedim"
    portal = DOCUMENTS_URL
    category = Category.housing
    document_type = "Compte-rendu de gérance"
    flow = Flow.income  # le solde du compte rendu est viré au propriétaire
    reading = 3  # 3 : le montant reporté de la période, signé ; 2 relisait un solde cumulé

    def enrich(self, invoice: Invoice, pdf: bytes) -> Invoice:
        amount = parse_pdf(pdf_text(pdf))
        return invoice if amount is None else replace(invoice, amount=amount)

    async def login(self, page: Page) -> None:
        await page.goto(LOGIN_URL, wait_until="networkidle")
        await refuse_cookies(page)
        if HOME.search(page.url):
            return  # la session gardée du passage précédent est encore valable
        await self.shot(page, "connexion")
        await page.fill("#_userid", self.creds["login"])
        await page.fill("#_pwduser", self.creds["password"])
        await self.trust_device(page)
        await page.keyboard.press("Enter")
        try:
            await page.wait_for_url(HOME, timeout=TIMEOUT_MS)
        except PlaywrightTimeout as e:
            raise LoginError("afedim : identifiant ou mot de passe refusé") from e
        await refuse_cookies(page)
        await self.shot(page, "accueil")

    async def list_invoices(self, page: Page) -> list[Invoice]:
        await page.goto(DOCUMENTS_URL, wait_until="networkidle")
        await refuse_cookies(page)
        await page.locator("a", has_text=CATEGORY_CARD).first.click()
        await page.locator(DOC_LINKS).first.wait_for(timeout=TIMEOUT_MS)
        await self.shot(page, "comptes-rendus")
        rows = await page.eval_on_selector_all(DOC_LINKS, ROWS_JS)
        for _ in range(MAX_PAGES):
            if not await page.locator(NEXT_PAGE).count():
                break
            await page.locator(NEXT_PAGE).click()
            await page.wait_for_load_state("networkidle")
            rows += await page.eval_on_selector_all(DOC_LINKS, ROWS_JS)
        return parse_rows(rows)
