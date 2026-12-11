"""Free, espace abonné Freebox (subscribe.free.fr).

Parcours relevé le 2026-12-10 : formulaire `login` / `pass`, puis l'accueil adsl.free.fr.
Pas de code SMS à la connexion.

Deux sources, parce qu'aucune ne suffit seule :
- l'ACCUEIL porte, dans des blocs repliés, un lien `facture_pdf.pl?...&mois=AAAAMM&no_facture=N`
  pour TOUTE l'histoire du compte (78 factures, de juillet 2020 à décembre 2026), sans montant ;
- « Mes factures » (facture_liste.pl) n'affiche que les deux dernières années, mais avec le
  montant TTC de chaque ligne `<li>`.
On prend la liste complète sur l'accueil et le montant sur la page des factures quand il y est.
"""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import date
from urllib.parse import parse_qs, urljoin, urlparse

from playwright.async_api import Page
from playwright.async_api import TimeoutError as PlaywrightTimeout

from ..connector import Category, Connector, Invoice, LoginError, parse_amount, parse_french_date, pdf_text

LOGIN_URL = "https://subscribe.free.fr/login/"
LOGIN_TIMEOUT_MS = 30_000
PDF_LINKS = "a[href*='facture_pdf.pl']"


def parse_rows(base_url: str, rows: list[dict[str, str]], amounts: dict[str, str] | None = None) -> list[Invoice]:
    """Liens bruts {href} → factures, montants pris dans `amounts` (n° → texte) s'ils y sont.

    Séparé du navigateur pour être testé.
    """
    amounts = amounts or {}
    out: dict[str, Invoice] = {}
    for row in rows:
        href = urljoin(base_url, row["href"])
        q = parse_qs(urlparse(href).query)
        month, number = q.get("mois", [""])[0], q.get("no_facture", [""])[0]
        if len(month) != 6 or not number:
            continue
        out[number] = Invoice(
            number=number,
            # Free ne donne que le mois de facturation : on date au premier du mois.
            issued=date(int(month[:4]), int(month[4:]), 1),
            url=href,
            amount=parse_amount(amounts.get(number, "")),
        )
    return sorted(out.values(), key=lambda i: i.issued, reverse=True)


# Deux mises en page relevées sur 78 factures (2020 à 2026). Seules les lignes utiles sont lues.
# Récente :  « n°1521123251 du 02 Décembre 2026 » / « Somme à payer le 04 Décembre 2026 49,99€ »
# Ancienne : « Facture n°962142550 du 02 Juillet 2020 » / « Date limite de paiement le 04 Juillet 2020 »
#            et « 68.9911.1357.86Total facture » (TTC, TVA, HT collés : le TTC vient en premier).
_ISSUED = re.compile(r"n°\s*\d+\s+du\s+(.+)")
_DUE_NEW = re.compile(r"Somme à payer le\s+(.+?\d{4})\s+([\d\s.,]+)€")
_DUE_OLD = re.compile(r"Date limite de paiement le\s+(.+?\d{4})")
_TOTAL_OLD = re.compile(r"^(\d+\.\d{2})\d+\.\d{2}\d+\.\d{2}Total facture", re.MULTILINE)


def parse_pdf(text: str) -> tuple[date | None, date | None, str | None]:
    """Texte d'une facture Free → (date d'émission, échéance, montant TTC brut)."""
    issued = due = amount = None
    if m := _ISSUED.search(text):
        issued = parse_french_date(m.group(1))
    if m := _DUE_NEW.search(text):
        due, amount = parse_french_date(m.group(1)), m.group(2)
    else:
        if m := _DUE_OLD.search(text):
            due = parse_french_date(m.group(1))
        if m := _TOTAL_OLD.search(text):
            amount = m.group(1)
    return issued, due, amount


def number_of(href: str) -> str:
    return parse_qs(urlparse(href).query).get("no_facture", [""])[0]


class Free(Connector):
    id = "free"
    name = "Free"
    portal = LOGIN_URL
    category = Category.subscriptions

    def enrich(self, invoice: Invoice, pdf: bytes) -> Invoice:
        issued, due, amount = parse_pdf(pdf_text(pdf))
        return replace(
            invoice,
            # Le PDF prime : la liste du site ne donne que le mois, et pas d'échéance.
            issued=issued or invoice.issued,
            due=due or invoice.due,
            amount=parse_amount(amount) if amount else invoice.amount,
        )

    async def login(self, page: Page) -> None:
        await page.goto(LOGIN_URL, wait_until="networkidle")
        if "/login" not in page.url:
            return  # la session gardée du passage précédent est encore valable
        await self.shot(page, "connexion")
        await page.fill("input[name=login]", self.creds["login"])
        await page.fill("input[name=pass]", self.creds["password"])
        await self.trust_device(page)
        await page.keyboard.press("Enter")
        try:
            # Le formulaire renvoie vers adsl.free.fr/home.pl ; rester sur /login = refus.
            await page.wait_for_url(lambda u: "/login" not in u, timeout=LOGIN_TIMEOUT_MS)
        except PlaywrightTimeout as e:
            raise LoginError("free : identifiant ou mot de passe refusé") from e
        await page.wait_for_load_state("networkidle")
        await self.shot(page, "accueil")

    async def list_invoices(self, page: Page) -> list[Invoice]:
        # 1. Accueil : tous les liens, y compris ceux des blocs repliés.
        links = await page.eval_on_selector_all(PDF_LINKS, "ls => ls.map(a => ({href: a.getAttribute('href')}))")
        home = page.url
        # 2. Page des factures : les montants des deux dernières années.
        href = await page.get_attribute("a[href*='facture_liste.pl']", "href")
        await page.goto(urljoin(home, href), wait_until="networkidle")
        await self.shot(page, "factures")
        priced = await page.eval_on_selector_all(
            PDF_LINKS,
            """ls => ls.map(a => {
                const cols = a.closest('li').querySelectorAll('.col');
                return {href: a.getAttribute('href'), amount: cols[2] ? cols[2].innerText : ''};
            })""",
        )
        amounts = {number_of(r["href"]): r["amount"] for r in priced}
        return parse_rows(home, links, amounts)
