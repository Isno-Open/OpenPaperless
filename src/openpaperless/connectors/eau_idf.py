"""L'Eau d'Île-de-France (anciennement Veolia Eau d'Île-de-France), espace particuliers.

Parcours relevé le 2026-12-10 : connexion.leaudiledefrance.fr/s/login (identifiant et mot de
passe, sans code), puis « Factures & Paiements ». Le site est un portail Salesforce : chaque
facture est une ligne `.slds-grid` (date, numéro, montant, statut) dont le bloc
`div.download[data-numfacture]` déclenche, au clic, le téléchargement du PDF. La facture est
annuelle ; l'échéancier de mensualisation affiché plus bas n'est pas une facture.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from playwright.async_api import Page
from playwright.async_api import TimeoutError as PlaywrightTimeout

from ..connector import Category, Connector, Invoice, LoginError, parse_amount

SPACE_URL = "https://connexion.leaudiledefrance.fr/espace-particuliers/s/"
HOME = re.compile(r"^/espace-particuliers/")
TIMEOUT_MS = 30_000
DOWNLOAD = "div.download[data-numfacture]"


def parse_rows(rows: list[dict[str, str]]) -> list[Invoice]:
    """Lignes brutes {num, text} → factures. `text` = « 04/05/2026\\n<numéro>\\n454,07 €\\nPayée »."""
    out = []
    for row in rows:
        date_match = re.search(r"\b(\d{2}/\d{2}/\d{4})\b", row["text"])
        if not row["num"] or not date_match:
            continue
        amount_line = next((line for line in row["text"].splitlines() if "€" in line), "")
        out.append(
            Invoice(
                number=row["num"],
                issued=datetime.strptime(date_match.group(1), "%d/%m/%Y").date(),
                url=row["num"],  # le PDF s'obtient en cliquant sur la ligne, pas par une adresse
                amount=parse_amount(amount_line),
            )
        )
    return sorted(out, key=lambda i: i.issued, reverse=True)


class EauIdf(Connector):
    id = "eau-idf"
    name = "Eau d'Île-de-France"
    portal = SPACE_URL
    category = Category.energy_water

    async def login(self, page: Page) -> None:
        # On vise l'espace client, pas la page de connexion : avec une session encore valable,
        # celle-ci s'affiche VIDE, sans formulaire ni redirection (constaté le 2026-12-10 sur le
        # service déployé). L'espace client, lui, s'ouvre, ou renvoie vers la connexion.
        await page.goto(SPACE_URL, wait_until="networkidle")
        if HOME.search(urlparse(page.url).path):
            return  # session gardée encore valable
        await self.shot(page, "connexion")
        await page.fill("input[type=text]", self.creds["login"])
        await page.fill("input[type=password]", self.creds["password"])
        await self.trust_device(page)
        await page.keyboard.press("Enter")
        try:
            await page.wait_for_url(lambda u: bool(HOME.search(urlparse(u).path)), timeout=TIMEOUT_MS)
        except PlaywrightTimeout as e:
            raise LoginError("eau-idf : identifiant ou mot de passe refusé") from e
        await page.wait_for_load_state("networkidle")
        await self.shot(page, "accueil")

    async def list_invoices(self, page: Page) -> list[Invoice]:
        await page.click("text=Factures & Paiements")
        await page.locator(DOWNLOAD).first.wait_for(timeout=TIMEOUT_MS)
        await self.shot(page, "factures")
        rows = await page.eval_on_selector_all(
            DOWNLOAD,
            """ds => ds.map(d => ({num: d.dataset.numfacture,
                                  text: (d.closest('.slds-grid') || d).innerText}))""",
        )
        return parse_rows(rows)

    async def download(self, page: Page, invoice: Invoice) -> bytes:
        async with page.expect_download(timeout=TIMEOUT_MS) as pending:
            await page.click(f'{DOWNLOAD}[data-numfacture="{invoice.number}"]')
        path = await (await pending.value).path()
        body = Path(path).read_bytes()
        if not body.startswith(b"%PDF"):
            raise RuntimeError(f"eau-idf : {invoice.number} n'est pas un PDF")
        return body
