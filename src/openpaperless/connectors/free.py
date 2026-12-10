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

from datetime import date
from urllib.parse import parse_qs, urljoin, urlparse

from playwright.async_api import Page
from playwright.async_api import TimeoutError as PlaywrightTimeout

from ..connector import Category, Connector, Invoice, LoginError, parse_amount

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


def number_of(href: str) -> str:
    return parse_qs(urlparse(href).query).get("no_facture", [""])[0]


class Free(Connector):
    id = "free"
    name = "Free"
    category = Category.subscriptions

    async def login(self, page: Page) -> None:
        await page.goto(LOGIN_URL, wait_until="networkidle")
        await self.shot(page, "connexion")
        await page.fill("input[name=login]", self.creds["login"])
        await page.fill("input[name=pass]", self.creds["password"])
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
