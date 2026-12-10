"""Le contrat d'un connecteur : se connecter, lister les factures, en télécharger une.

Un connecteur ne connaît ni Paperless ni Home Assistant. Il rend des `Invoice`, et le
`runner` décide quoi en faire. C'est ce qui permet d'ajouter un fournisseur sans toucher
au reste.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from pathlib import Path
from typing import ClassVar

from playwright.async_api import Page


class Category(StrEnum):
    """Catégorie d'un fournisseur, posée en étiquette dans Paperless."""

    subscriptions = "Abonnements"
    energy_water = "Énergie et eau"
    housing = "Logement"
    taxes = "Impôts et État"


@dataclass(frozen=True)
class Invoice:
    """Une facture telle que le fournisseur la décrit, avant téléchargement."""

    number: str
    issued: date
    url: str
    amount: Decimal | None = None
    due: date | None = None


class LoginError(RuntimeError):
    """Identifiants refusés, ou page de connexion qui ne mène pas à l'espace client."""


_AMOUNT = re.compile(r"-?\d[\d\s  ]*(?:[.,]\d{1,2})?")


def parse_amount(text: str) -> Decimal | None:
    """« 1 234,56 € » → Decimal("1234.56"). Rend None si le texte ne porte pas de montant."""
    m = _AMOUNT.search(text)
    if not m:
        return None
    raw = re.sub(r"[\s  ]", "", m.group(0)).replace(",", ".")
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


class Connector(ABC):
    """Base de tous les connecteurs.

    Chaque sous-classe DÉCLARE son identité dans ses attributs de classe ; rien de ce qui
    décrit un fournisseur ne s'écrit ailleurs.
    """

    id: ClassVar[str]
    """Identifiant stable : préfixe des variables d'environnement (FREE_LOGIN...) et clé d'état."""
    name: ClassVar[str]
    """Nom du correspondant dans Paperless et de l'appareil dans Home Assistant."""
    category: ClassVar[Category]
    credentials: ClassVar[tuple[str, ...]] = ("login", "password")

    def __init__(self, creds: dict[str, str], shots: Path | None = None) -> None:
        missing = [k for k in self.credentials if not creds.get(k)]
        if missing:
            raise ValueError(f"{self.id} : identifiants manquants {missing}")
        self.creds = creds
        self.shots = shots
        self._shot_no = 0

    async def shot(self, page: Page, step: str) -> None:
        """Capture d'écran d'une étape, pour la documentation. Sans dossier, ne fait rien."""
        if self.shots is None:
            return
        self._shot_no += 1
        self.shots.mkdir(parents=True, exist_ok=True)
        await page.screenshot(path=self.shots / f"{self.id}-{self._shot_no:02d}-{step}.png", full_page=True)

    @abstractmethod
    async def login(self, page: Page) -> None:
        """Ouvre une session. Lève LoginError si le site refuse."""

    @abstractmethod
    async def list_invoices(self, page: Page) -> list[Invoice]:
        """Toutes les factures que l'espace client propose, la plus récente en premier."""

    async def download(self, page: Page, invoice: Invoice) -> bytes:
        """Le PDF d'une facture. Par défaut, un GET avec les cookies de la session."""
        r = await page.request.get(invoice.url)
        body = await r.body()
        if r.status != 200 or not body.startswith(b"%PDF"):
            raise RuntimeError(f"{self.id} : {invoice.number} n'est pas un PDF (HTTP {r.status})")
        return body
