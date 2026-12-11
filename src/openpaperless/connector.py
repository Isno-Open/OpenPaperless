"""Le contrat d'un connecteur : se connecter, lister les factures, en télécharger une.

Un connecteur ne connaît ni Paperless ni Home Assistant. Il rend des `Invoice`, et le
`runner` décide quoi en faire. C'est ce qui permet d'ajouter un fournisseur sans toucher
au reste.
"""

from __future__ import annotations

import io
import re
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from pathlib import Path
from typing import ClassVar

from playwright.async_api import Page
from pypdf import PdfReader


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


class CodeRequired(RuntimeError):
    """Le site demande un code de sécurité et personne n'est là pour le saisir (--once, --dry-run)."""


AskCode = Callable[[str], Awaitable[str]]
SaveSecret = Callable[[str, str], None]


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


MONTHS = {
    m: i
    for i, m in enumerate(
        (
            "janvier",
            "février",
            "mars",
            "avril",
            "mai",
            "juin",
            "juillet",
            "août",
            "septembre",
            "octobre",
            "novembre",
            "décembre",
        ),
        start=1,
    )
}
_FRENCH_DATE = re.compile(r"(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(\d{4})", re.IGNORECASE)


def parse_french_date(text: str) -> date | None:
    """« 02 Décembre 2026 » → date(2026, 12, 2). Rend None si le texte n'en porte pas."""
    m = _FRENCH_DATE.search(text)
    if not m:
        return None
    return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))


def pdf_text(pdf: bytes) -> str:
    """Texte de la première page d'un PDF, là où les fournisseurs mettent date et montant."""
    reader = PdfReader(io.BytesIO(pdf))
    return reader.pages[0].extract_text() if reader.pages else ""


def env_name(connector_id: str, key: str) -> str:
    """Variable d'environnement d'un identifiant : eau-idf + login → EAU_IDF_LOGIN."""
    return f"{connector_id}_{key}".upper().replace("-", "_")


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
    document_type: ClassVar[str] = "Facture"
    """Type de document dans Paperless : une facture par défaut, autre chose s'il le faut."""
    credentials: ClassVar[tuple[str, ...]] = ("login", "password")
    """Ce que l'utilisateur saisit."""
    obtained: ClassVar[tuple[str, ...]] = ()
    """Ce que le connecteur obtient lui-même au premier passage (jeton d'API validé...) et garde."""

    def __init__(
        self,
        creds: dict[str, str],
        shots: Path | None = None,
        ask_code: AskCode | None = None,
        save_secret: SaveSecret | None = None,
    ) -> None:
        missing = [k for k in self.credentials if not creds.get(k)]
        if missing:
            raise ValueError(f"{self.id} : identifiants manquants {missing}")
        self.creds = creds
        self.shots = shots
        self._shot_no = 0
        self._ask_code = ask_code
        self._save_secret = save_secret

    def remember(self, key: str, value: str) -> None:
        """Garde un secret obtenu par le connecteur (voir `obtained`) pour les passages suivants."""
        if key not in self.obtained:
            raise ValueError(f"{self.id} : {key} n'est pas déclaré dans obtained")
        self.creds[key] = value
        if self._save_secret:
            self._save_secret(key, value)

    async def code(self, prompt: str) -> str:
        """Demande un code de sécurité à l'utilisateur et attend sa saisie."""
        if self._ask_code is None:
            raise CodeRequired(f"{self.id} : {prompt}")
        return await self._ask_code(prompt)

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

    def enrich(self, invoice: Invoice, pdf: bytes) -> Invoice:
        """Complète la facture avec ce que dit son PDF (date exacte, échéance, montant).

        Par défaut, rien : un connecteur dont le site donne déjà tout n'a pas à le surcharger.
        """
        return invoice

    async def download(self, page: Page, invoice: Invoice) -> bytes:
        """Le PDF d'une facture. Par défaut, un GET avec les cookies de la session."""
        r = await page.request.get(invoice.url)
        body = await r.body()
        if r.status != 200 or not body.startswith(b"%PDF"):
            raise RuntimeError(f"{self.id} : {invoice.number} n'est pas un PDF (HTTP {r.status})")
        return body
