"""Citya, espace copropriétaire MyCitya : appels de fonds et décomptes de charges du syndic.

Parcours relevé le 2026-12-10 :
- connexion sur www.citya.com/mycitya (`#login`, `#mdp`), puis, pour un nouvel appareil, un
  CODE DE CONNEXION envoyé par courriel (valable 5 minutes), saisi dans six cases : le
  connecteur le demande dans la page Connecteurs ; la session gardée évite de le redemander ;
- my.citya.com/V5, « Documents », « Vos documents » : une application AngularJS dont le
  contenu vient d'une API JSON (`webservice/gedservice/...`). Le connecteur lit l'arborescence
  du copropriétaire (`GetEntityContentServlet`), liste les documents de chaque dossier
  (`SearchArborescenceContentServlet`, 100 par page) et télécharge par
  `getFileByFTPServlet?emplacement=...`, comme le fait le site (`GedService.genereURLDownload`).

Compte d'essai : 22 documents d'avril 2023 à janvier 2027 (20 appels de fonds, 2 décomptes).
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from datetime import datetime
from urllib.parse import urlencode

from playwright.async_api import Page
from playwright.async_api import TimeoutError as PlaywrightTimeout

from ..connector import Category, Connector, Invoice, LoginError, parse_amount, pdf_text

LOGIN_URL = "https://www.citya.com/mycitya"
SPACE_URL = "https://my.citya.com/V5/index.php"
DOCUMENTS_URL = "https://my.citya.com/V5/documents.html"
GED = "https://my.citya.com/V5/webservice/gedservice/"
SPACE = re.compile(r"^https://my\.citya\.com/V5/")
CODE_PAGE = re.compile(r"/2fa")
CODE_BOXES = "input:not([type=hidden]):not([type=checkbox]):not([type=radio])"
TIMEOUT_MS = 45_000
PAGE_SIZE = 100
PROMPT = "Code de connexion MyCitya reçu par courriel (valable 5 minutes) :"
# Types déclarés par Citya (`typeDocument`) → type de document dans Paperless.
DOCUMENT_TYPES = {
    "APPELS_DE_FONDS": "Appel de fonds",
    "DECOMPTE_DE_CHARGES": "Décompte de charges",
}
DEFAULT_TYPE = "Document de copropriété"

_NAME_DATE = re.compile(r"^(\d{8})\b")
_ISSUED = re.compile(r"\ble (\d{2}/\d{2}/\d{4})")
_TOTAL = re.compile(r"TOTAL A PAYER\s+(-?\d[\d\s]*[.,]\d{2})")
_CALL = re.compile(r"Montant de l'appel de fonds\s+(-?\d[\d\s]*[.,]\d{2})")


def to_invoice(doc: dict) -> Invoice:
    """Un document de l'API → facture. Le nom commence par la date d'échéance (AAAAMMJJ)."""
    m = _NAME_DATE.match(doc["nom"])
    due = datetime.strptime(m.group(1), "%Y%m%d").date() if m else None
    issued = datetime.strptime(doc["dateUpload"][:10], "%Y-%m-%d").date()
    return Invoice(
        number=doc["nomGed"],
        issued=issued,
        url=doc["emplacement"] + "|" + doc["nom"] + "|" + doc["extension"],
        due=due,
        document_type=DOCUMENT_TYPES.get(doc.get("typeDocument", ""), DEFAULT_TYPE),
    )


def parse_pdf(text: str) -> tuple[str | None, str | None]:
    """(date d'émission « le JJ/MM/AAAA », montant à payer) lus dans le PDF."""
    issued = _ISSUED.search(text)
    amount = _TOTAL.search(text) or _CALL.search(text)  # le total à payer d'abord
    return (issued.group(1) if issued else None, amount.group(1) if amount else None)


class Citya(Connector):
    id = "citya"
    name = "Citya"
    category = Category.housing
    document_type = DEFAULT_TYPE

    async def login(self, page: Page) -> None:
        await page.goto(SPACE_URL, wait_until="networkidle")
        if SPACE.match(page.url):
            return  # session gardée encore valable : pas de nouveau code
        await page.goto(LOGIN_URL, wait_until="networkidle")
        await self.shot(page, "connexion")
        await page.fill("#login", self.creds["login"])
        await page.fill("#mdp", self.creds["password"])
        await page.keyboard.press("Enter")
        try:
            await page.wait_for_url(lambda u: bool(SPACE.match(u) or CODE_PAGE.search(u)), timeout=TIMEOUT_MS)
        except PlaywrightTimeout as e:
            raise LoginError("citya : identifiant ou mot de passe refusé") from e
        if CODE_PAGE.search(page.url):
            await self.shot(page, "code")
            code = await self.code(PROMPT)
            # « Faire confiance à cet appareil » (14 jours) : la session gardée dure d'autant.
            trust = page.locator("input[type=checkbox]")
            if await trust.count() and not await trust.first.is_checked():
                await trust.first.check()
            # Six cases d'un chiffre, une par chiffre. La case à cocher n'en est pas une : depuis
            # qu'elle existe, cliquer le premier champ venu tapait le code dans le vide (2026-12-11).
            boxes = page.locator(CODE_BOXES)
            if await boxes.count() >= len(code):
                for i, digit in enumerate(code):
                    await boxes.nth(i).fill(digit)
            else:
                await boxes.first.click()
                await page.keyboard.type(code, delay=120)
            button = page.get_by_role("button", name=re.compile("Valider"))
            if await button.count() and await button.is_enabled():
                await button.click()
            try:
                await page.wait_for_url(SPACE, timeout=TIMEOUT_MS)
            except PlaywrightTimeout as e:
                await self.shot(page, "code-refuse")
                # Ce que la page affiche dit pourquoi (code faux, expiré, trop d'essais).
                said = re.sub(r"\s+", " ", await page.inner_text("body"))[:300]
                raise LoginError(f"citya : le code n'a pas ouvert la session ({said})") from e
        await page.wait_for_load_state("networkidle")
        await self.shot(page, "accueil")

    async def _json(self, page: Page, servlet: str, params: dict[str, str]) -> dict:
        r = await page.request.get(GED + servlet + "?" + urlencode(params))
        if r.status != 200:
            raise RuntimeError(f"citya : {servlet} a répondu {r.status}")
        return json.loads(await r.text())["payload"]

    async def list_invoices(self, page: Page) -> list[Invoice]:
        await page.goto(DOCUMENTS_URL, wait_until="networkidle")
        href = await page.locator("a[href^='documents-syndic']").first.get_attribute("href")
        async with page.expect_response(lambda r: "GetEntityContentServlet" in r.url, timeout=TIMEOUT_MS) as first:
            await page.goto(DOCUMENTS_URL.rsplit("/", 1)[0] + "/" + href, wait_until="networkidle")
        tree = json.loads(await (await first.value).text())["payload"]
        await self.shot(page, "documents")
        folders = [tree["directory"]]
        docs: dict[str, dict] = {}
        while folders:
            folder = folders.pop()
            for page_no in range(1, 50):
                found = await self._json(
                    page,
                    "SearchArborescenceContentServlet",
                    {
                        "cabinet": "true",
                        "droits": "Tous",
                        "id": folder["idArbo"],
                        "page": str(page_no),
                        "resultNumber": str(PAGE_SIZE),
                        "sortName": "DESCENDING_DATE",
                        "toJson": "true",
                    },
                )
                for d in found.get("docs", []):
                    docs[d["nomGed"]] = d
                if page_no == 1:
                    folders += [s for s in found.get("sons", []) if s.get("documentsCount") or s.get("foldersCount")]
                if len(found.get("docs", [])) < PAGE_SIZE:
                    break
        return sorted((to_invoice(d) for d in docs.values()), key=lambda i: i.issued, reverse=True)

    async def download(self, page: Page, invoice: Invoice) -> bytes:
        emplacement, name, extension = invoice.url.split("|")
        r = await page.request.get(
            GED
            + "getFileByFTPServlet?"
            + urlencode({"emplacement": emplacement, "cabinet": "true", "nomFile": name, "extension": extension})
        )
        body = await r.body()
        if r.status != 200 or not body.startswith(b"%PDF"):
            raise RuntimeError(f"citya : {invoice.number} n'est pas un PDF (HTTP {r.status})")
        return body

    def enrich(self, invoice: Invoice, pdf: bytes) -> Invoice:
        issued, amount = parse_pdf(pdf_text(pdf))
        return replace(
            invoice,
            issued=datetime.strptime(issued, "%d/%m/%Y").date() if issued else invoice.issued,
            amount=parse_amount(amount) if amount else invoice.amount,
        )
