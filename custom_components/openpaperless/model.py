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


def new_documents(documents: list[Document], seen: set[str] | None, ready: set[str]) -> list[Document]:
    """Documents apparus depuis le dernier relevé. `seen=None` = premier relevé : rien de neuf,
    sinon l'installation notifierait tout l'historique d'un coup.

    `ready` : les fournisseurs dont un passage a déjà réussi avant ce relevé. Le premier passage
    d'un fournisseur configuré plus tard dépose tout son historique, qui n'est pas neuf ; un
    fournisseur déjà en place, même sans aucun document encore, annonce sa première facture.
    """
    if seen is None:
        return []
    fresh = (d for d in documents if d.key not in seen and d.connector in ready)
    return sorted(fresh, key=lambda d: (d.issued, d.key))


def succeeded(connectors: dict[str, dict]) -> set[str]:
    """Les fournisseurs dont le dernier passage a réussi : leur historique est arrivé."""
    return {cid for cid, c in connectors.items() if (c.get("last_run") or {}).get("ok")}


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


HISTORY_MONTHS = 13
"""Lignes du tableau « Mois par mois » : le mois en cours et les douze précédents."""
MONTH_SHORT = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")


@dataclass(frozen=True)
class Expected:
    """La prochaine facture attendue d'un fournisseur, d'après le service (rythme et montant habituels)."""

    connector: str
    day: date
    amount: float | None

    @classmethod
    def from_api(cls, connector: str, e: dict[str, Any] | None) -> Expected | None:
        return None if not e else cls(connector, date.fromisoformat(e["date"]), e.get("amount"))


def month_starts(today: date, count: int = HISTORY_MONTHS) -> list[date]:
    """Premiers jours des `count` derniers mois, le mois en cours d'abord."""
    starts = [month_start(today)]
    while len(starts) < count:
        starts.append((starts[-1] - timedelta(days=1)).replace(day=1))
    return starts


def month_label(start: date) -> str:
    return f"{MONTH_SHORT[start.month - 1]} {start.year}"


def month_key(start: date) -> str:
    """« 2026-12 » : l'identifiant d'un mois dans les attributs et les adresses du tableau de bord."""
    return f"{start.year:04d}-{start.month:02d}"


@dataclass(frozen=True)
class MonthRow:
    start: date
    cells: dict[str, list[Document]]
    """Fournisseur → ses dépenses du mois."""
    expected: dict[str, float]
    """Fournisseur → montant attendu, pas encore facturé (mois en cours seulement)."""
    expenses: float
    rental: float
    """Solde du locatif (comptes rendus de gérance) : ni une dépense, ni vraiment un revenu."""
    documents: list[Document]
    """Tous les documents du mois, dépenses et locatif, dans l'ordre des dates."""

    @property
    def label(self) -> str:
        return month_label(self.start)

    @property
    def key(self) -> str:
        return month_key(self.start)

    @property
    def forecast(self) -> float:
        return round(self.expenses + sum(self.expected.values()), 2)


def month_table(
    documents: list[Document], expected: list[Expected], today: date, count: int = HISTORY_MONTHS
) -> tuple[list[str], list[MonthRow]]:
    """Tableau croisé : une ligne par mois (le plus récent d'abord), une colonne par fournisseur.

    Sur le mois en cours, un fournisseur dont la facture est attendue ce mois-ci et pas encore
    arrivée a son montant habituel en prévision : la ligne dit ce que le mois coûtera en tout.
    """
    current = month_start(today)
    starts = month_starts(today, count)
    names = {d.connector: d.provider for d in documents}
    spenders = {d.connector for d in documents if d.flow == Flow.expense}
    rows = []
    for start in starts:
        mine = [d for d in documents if month_start(d.issued) == start and d.amount is not None]
        cells: dict[str, list[Document]] = defaultdict(list)
        for d in sorted(mine, key=lambda d: d.issued):
            if d.flow == Flow.expense:
                cells[d.provider].append(d)
        # Arrivée ce mois-ci, même sans montant lu : elle n'est plus « attendue ».
        billed = {d.connector for d in documents if month_start(d.issued) == start}
        coming = {
            names[e.connector]: e.amount
            for e in expected
            if start == current
            and e.connector in spenders
            and e.amount
            and month_start(e.day) == current
            and e.connector not in billed
        }
        rows.append(
            MonthRow(
                start,
                dict(cells),
                coming,
                round(sum(d.amount for d in mine if d.flow == Flow.expense), 2),
                round(sum(d.amount for d in mine if d.flow == Flow.income), 2),
                sorted((d for d in documents if month_start(d.issued) == start), key=lambda d: (d.issued, d.provider)),
            )
        )
    totals: dict[str, float] = defaultdict(float)
    for r in rows:
        for provider, docs in r.cells.items():
            totals[provider] += sum(d.amount or 0.0 for d in docs)
        for provider, amount in r.expected.items():
            totals[provider] += amount
    providers = sorted(totals, key=lambda p: -totals[p])
    return providers, rows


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
