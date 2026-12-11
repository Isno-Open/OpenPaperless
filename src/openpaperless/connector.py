"""Le contrat d'un connecteur : se connecter, lister les factures, en télécharger une.

Un connecteur ne connaît ni Paperless ni Home Assistant. Il rend des `Invoice`, et le
`runner` décide quoi en faire. C'est ce qui permet d'ajouter un fournisseur sans toucher
au reste.
"""

from __future__ import annotations

import io
import logging
import re
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from pathlib import Path
from typing import ClassVar

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Frame, Page
from pypdf import PdfReader


class Flow(StrEnum):
    """Sens de l'argent pour l'utilisateur : ce qu'il paie, ou ce qu'il reçoit."""

    expense = "dépense"
    income = "revenu"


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
    document_type: str | None = None
    """Type propre à ce document quand un connecteur en sert plusieurs ; sinon celui du connecteur."""


@dataclass(frozen=True)
class Classification:
    """Comment ranger les documents d'un connecteur dans Paperless. C'est l'utilisateur qui
    décide ; chaque champ laissé à None garde le comportement par défaut indiqué.

    Les valeurs sont des identifiants Paperless (ceux que la page Connecteurs propose).
    """

    correspondent: int | None = None
    """None : le correspondant au nom du connecteur, créé au besoin."""
    document_type: int | None = None
    """None : le type déclaré par le connecteur (« Facture » par défaut), créé au besoin."""
    tags: tuple[int, ...] | None = None
    """None : l'étiquette de la catégorie du connecteur ; () : aucune étiquette."""
    storage_path: int | None = None
    """None : le chemin de stockage par défaut de Paperless."""
    owner: int | None = None
    """None : l'utilisateur du jeton d'API d'OpenPaperless."""
    view_users: tuple[int, ...] = ()
    view_groups: tuple[int, ...] = ()
    change_users: tuple[int, ...] = ()
    change_groups: tuple[int, ...] = ()

    @property
    def has_permissions(self) -> bool:
        return self.owner is not None or any((self.view_users, self.view_groups, self.change_users, self.change_groups))

    @classmethod
    def from_dict(cls, data: dict) -> Classification:
        """Depuis le JSON de l'API ; refuse une clé inconnue ou une valeur qui n'est pas un id."""
        allowed = set(cls.__dataclass_fields__)
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"réglages inconnus : {sorted(unknown)}")
        out: dict = {}
        for key, value in data.items():
            many = key == "tags" or key.endswith(("_users", "_groups"))
            if value is None:
                if many and key != "tags":
                    raise ValueError(f"{key} doit être une liste")
                out[key] = None
            elif many:
                if not isinstance(value, list) or not all(
                    isinstance(v, int) and not isinstance(v, bool) for v in value
                ):
                    raise ValueError(f"{key} doit être une liste d'identifiants")
                out[key] = tuple(value)
            elif isinstance(value, int) and not isinstance(value, bool):
                out[key] = value
            else:
                raise ValueError(f"{key} doit être un identifiant")
        return cls(**out)

    def to_dict(self) -> dict:
        return {k: (list(v) if isinstance(v, tuple) else v) for k, v in self.__dict__.items()}


log = logging.getLogger("openpaperless")
TRUST_CLICK_MS = 5_000

# Libellés des cases qui font garder la session plus longtemps, relevés sur les sites :
# Citya « Faire confiance à cet appareil pendant 14 jours ».
TRUST_DEVICE = re.compile(
    r"confiance à cet (appareil|équipement)|se souvenir de moi|rester connecté|mémoriser (cet|mon) appareil|remember me",
    re.IGNORECASE,
)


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
    """Texte de toutes les pages d'un PDF, dans l'ordre : un solde peut tomber en page 2."""
    reader = PdfReader(io.BytesIO(pdf))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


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
    flow: ClassVar[Flow] = Flow.expense
    """Une facture se paie ; un compte rendu de gérance rapporte. Le tableau de bord les sépare."""
    portal: ClassVar[str] = ""
    """L'espace client du fournisseur, où l'utilisateur va voir lui-même (lien du tableau de bord)."""
    reading: ClassVar[int] = 1
    """Version de la lecture des PDF (`enrich`). À augmenter quand elle change : le service
    relit alors depuis Paperless les documents déjà déposés et corrige leur montant."""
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
        self.classification = Classification()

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

    async def trust_device(self, where: Page | Frame) -> bool:
        """Coche « faire confiance à cet appareil » (ou « se souvenir de moi ») si le site le propose.

        Règle commune à tous les connecteurs : un code demandé une fois doit servir le plus
        longtemps possible, la session gardée ne vaut que ce que le site accepte de retenir.
        Rend True si une case a été trouvée.
        """
        box = where.get_by_label(TRUST_DEVICE)
        if not await box.count():
            # Case sans étiquette reliée : celle dont le bloc porte le texte.
            box = (
                where.locator(":is(div, p, li, span, label):has(> input[type=checkbox])")
                .filter(has_text=TRUST_DEVICE)
                .locator("input[type=checkbox]")
            )
        if not await box.count():
            return False
        box = box.first
        if await box.is_checked():
            return True
        try:
            await box.check(timeout=TRUST_CLICK_MS)
        except PlaywrightError:
            # Case stylisée (Engie) : l'input est caché sous son dessin, le clic normal n'aboutit
            # pas. Le clic direct sur l'élément déclenche les mêmes événements.
            await box.evaluate("e => e.click()")
        if not await box.is_checked():
            # Une case qui ne se coche pas ne doit pas empêcher la connexion : le code sera
            # simplement redemandé plus tôt.
            log.warning("%s : « faire confiance à cet appareil » n'a pas pu être coché", self.id)
            return False
        return True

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
