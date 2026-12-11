"""Bouygues Telecom, espace client : factures de la ligne fixe ou mobile.

Parcours relevé le 2026-12-10 :
- www.bouyguestelecom.fr/mon-compte/mes-factures, derrière une fenêtre de cookies
  (« Continuer sans accepter ») ; le formulaire de connexion vit dans un cadre intégré
  (`.../cas/login`, champs `#picasso-username` et `#picasso-password`) ;
- pour un nouvel appareil, un code est OBLIGATOIRE, envoyé par SMS ou par courriel au choix ;
  le connecteur choisit le SMS (Bouygues refuse les envois de courriel rapprochés) et demande
  le code dans la page Connecteurs ; la session gardée évite de le redemander.

La liste des factures reste à relever : elle se lit derrière ce code.
"""

from __future__ import annotations

import re

from playwright.async_api import Frame, Page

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
CODE_WAIT_MS = 30_000
POLL_MS = 1_000


def login_frame(page: Page) -> Frame | None:
    return next((f for f in page.frames if LOGIN_FRAME.search(f.url)), None)


class Bouygues(Connector):
    id = "bouygues"
    name = "Bouygues Telecom"
    category = Category.subscriptions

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
        await self.shot(page, "factures")
        raise NotImplementedError("bouygues : la liste des factures reste à relever")
