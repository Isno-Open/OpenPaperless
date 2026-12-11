"""Ce que l'intégration tire des réponses du service. Fonctions pures, sans Home Assistant.

Le service calcule déjà les chiffres du jour (`/api/summary`) ; ici, on en dérive ce qui est
propre à Home Assistant : l'état d'un connecteur, ses chiffres, les nouvelles factures depuis
le dernier passage, l'historique mensuel cumulé (statistiques) et les événements du calendrier.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from .const import ConnectorStatus, Flow


@dataclass(frozen=True)
class Document:
    connector: str
    provider: str
    flow: Flow
    number: str
    issued: date
    due: date | None
    amount: float | None
    document_id: int | None

    @property
    def key(self) -> str:
        """Identité stable d'un document : un connecteur ne réutilise jamais un numéro."""
        return f"{self.connector}:{self.number}"

    @classmethod
    def from_api(cls, d: dict[str, Any]) -> Document:
        return cls(
            connector=d["connector"],
            provider=d["provider"],
            flow=Flow(d["flow"]),
            number=d["number"],
            issued=date.fromisoformat(d["issued"]),
            due=date.fromisoformat(d["due"]) if d.get("due") else None,
            amount=d.get("amount"),
            document_id=d.get("document_id"),
        )


def connector_status(c: dict[str, Any]) -> ConnectorStatus:
    """Même ordre que les cartes de la page Connecteurs : le plus urgent d'abord."""
    if c.get("code_prompt"):
        return ConnectorStatus.code_needed
    if c.get("running"):
        return ConnectorStatus.running
    if not c.get("configured"):
        return ConnectorStatus.unconfigured
    if not c.get("enabled"):
        return ConnectorStatus.disabled
    last = c.get("last_run")
    if not last:
        return ConnectorStatus.never
    return ConnectorStatus.ok if last.get("ok") else ConnectorStatus.error


def latest(documents: list[Document], connector: str) -> Document | None:
    """Le document le plus récent d'un connecteur."""
    mine = [d for d in documents if d.connector == connector]
    return max(mine, key=lambda d: (d.issued, d.number)) if mine else None


def new_documents(documents: list[Document], seen: set[str] | None) -> list[Document]:
    """Documents apparus depuis le dernier relevé. `seen=None` = premier relevé : rien de neuf,
    sinon l'installation notifierait tout l'historique d'un coup."""
    if seen is None:
        return []
    return sorted((d for d in documents if d.key not in seen), key=lambda d: (d.issued, d.key))


HISTORY_MONTHS = 13
"""Mois montrés dans « Mois par mois » : le mois en cours et les douze précédents."""
MONTH_NAMES = (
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
)


@dataclass(frozen=True)
class Month:
    start: date
    expenses: float
    income: float
    documents: list[Document]

    @property
    def label(self) -> str:
        return f"{MONTH_NAMES[self.start.month - 1]} {self.start.year}"


def months(documents: list[Document], today: date, count: int = HISTORY_MONTHS) -> list[Month]:
    """Les `count` derniers mois, le plus récent en premier, chacun avec ses documents.

    Un mois sans document a sa ligne (à zéro) : le tableau suit le calendrier sans trou.
    """
    out, start = [], month_start(today)
    for _ in range(count):
        mine = sorted((d for d in documents if month_start(d.issued) == start), key=lambda d: (d.issued, d.provider))
        total = {flow: round(sum(d.amount or 0.0 for d in mine if d.flow == flow), 2) for flow in Flow}
        out.append(Month(start, total[Flow.expense], total[Flow.income], mine[::-1]))
        start = (start - timedelta(days=1)).replace(day=1)
    return out


def to_pay(documents: list[Document], today: date, days: int) -> list[Document]:
    """Les dépenses à régler dans les `days` jours, la plus proche en premier.

    Un avoir (montant négatif) a une date de remboursement, pas une échéance : il n'y est pas.
    """
    horizon = today + timedelta(days=days)
    found = (
        d
        for d in documents
        if d.flow == Flow.expense and d.due and today <= d.due <= horizon and d.amount is not None and d.amount > 0
    )
    return sorted(found, key=lambda d: (d.due, d.provider))


def month_expenses(documents: list[Document], today: date) -> list[Document]:
    """Les dépenses du mois en cours, avoirs compris, dans l'ordre des dates."""
    month = month_start(today)
    found = (d for d in documents if d.flow == Flow.expense and d.amount is not None and month_start(d.issued) == month)
    return sorted(found, key=lambda d: (d.issued, d.provider))


def month_start(day: date) -> date:
    return day.replace(day=1)


def monthly_sums(documents: list[Document], connector: str | None = None) -> list[tuple[date, float, float]]:
    """(premier jour du mois, total du mois, cumul) des dépenses, du plus ancien au plus récent.

    C'est la forme des statistiques de Home Assistant : un total « sum » croissant, dont le
    graphique en barres affiche la variation mois par mois. Les mois sans facture ont leur
    point (variation nulle), pour que les barres restent alignées sur le calendrier.
    """
    totals: dict[date, float] = defaultdict(float)
    for d in documents:
        if d.flow == Flow.expense and d.amount is not None and (connector is None or d.connector == connector):
            totals[month_start(d.issued)] += d.amount
    if not totals:
        return []
    out, running = [], 0.0
    month, last = min(totals), max(totals)
    while month <= last:
        running = round(running + totals.get(month, 0.0), 2)
        out.append((month, round(totals.get(month, 0.0), 2), running))
        month = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
    return out


def event_day(d: Document) -> date:
    """Un document se place à son échéance s'il en a une, sinon à sa date."""
    return d.due or d.issued


def event_title(d: Document) -> str:
    amount = "" if d.amount is None else f" {d.amount:.2f} €".replace(".", ",")
    return f"{d.provider}{amount}"
