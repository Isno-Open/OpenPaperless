"""Engie, espace client particuliers : factures d'électricité et de gaz.

Parcours relevé le 2026-12-10 :
- particuliers.engie.fr refuse (403, CloudFront) un navigateur qui s'annonce
  « HeadlessChrome » : le service s'annonce comme un Chrome ordinaire (voir runner.USER_AGENT) ;
- l'espace client renvoie vers `login-page/authentification.html` : adresse, mot de passe,
  case « Rester connecté », derrière une fenêtre de cookies (« Continuer sans accepter ») ;
- un nouvel appareil reçoit un code de sécurité par courriel : le connecteur le demande dans la
  page Connecteurs ; la session gardée évite de le redemander.

La page du code et la liste des factures restent à relever : elles se lisent derrière ce code.
"""

from __future__ import annotations

import re

from playwright.async_api import Page

from ..connector import Category, Connector, Invoice, LoginError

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
WAIT_MS = 45_000
POLL_MS = 1_000


class Engie(Connector):
    id = "engie"
    name = "Engie"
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
        raise NotImplementedError("engie : la liste des factures reste à relever")
