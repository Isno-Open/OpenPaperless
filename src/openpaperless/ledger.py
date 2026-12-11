"""Le registre des factures déposées : ce que le tableau de bord de Home Assistant affiche.

Fonctions pures, à partir des lignes de l'état : totaux par mois et par fournisseur, ce qui
reste à payer, le prochain prélèvement. Les montants viennent des documents eux-mêmes ; un
avoir est négatif, un compte rendu de gérance est un revenu, compté à part.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from .connector import Flow
from .state import one_year_before

UPCOMING_DAYS = 30
"""Fenêtre de « à payer bientôt »."""
HISTORY_MONTHS = 13
"""Mois montrés dans le tableau : le mois en cours et les douze précédents."""


@dataclass(frozen=True)
class Record:
    connector: str
    name: str
    flow: Flow
    number: str
    issued: date
    due: date | None
    amount: Decimal | None
    document_id: int | None


def month_key(day: date) -> str:
    return f"{day.year:04d}-{day.month:02d}"


def previous_months(today: date, count: int) -> list[str]:
    """Les `count` derniers mois, le plus récent en premier, le mois en cours compris."""
    year, month, out = today.year, today.month, []
    for _ in range(count):
        out.append(f"{year:04d}-{month:02d}")
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return out


def monthly(records: list[Record], flow: Flow) -> dict[str, dict[str, Decimal]]:
    """Mois « AAAA-MM » → fournisseur → total, pour un sens de l'argent. Date = date du document."""
    out: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for r in records:
        if r.flow == flow and r.amount is not None:
            out[month_key(r.issued)][r.name] += r.amount
    return {m: dict(by) for m, by in out.items()}


def upcoming(records: list[Record], today: date) -> list[Record]:
    """Les dépenses dont l'échéance n'est pas passée, la plus proche en premier.

    Un avoir (montant négatif) a une date de remboursement, pas une échéance à payer.
    """
    found = [
        r
        for r in records
        if r.flow == Flow.expense and r.due is not None and r.due >= today and r.amount and r.amount > 0
    ]
    return sorted(found, key=lambda r: (r.due, r.name))


def _money(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01")))


def paperless_link(record: Record, paperless_url: str | None) -> str | None:
    if not paperless_url or record.document_id is None:
        return None
    return f"{paperless_url.rstrip('/')}/documents/{record.document_id}/details"


def document_json(record: Record, paperless_url: str | None = None) -> dict:
    """Un document déposé, tel que l'API le rend à l'intégration Home Assistant."""
    return {
        "connector": record.connector,
        "provider": record.name,
        "flow": record.flow.name,
        "number": record.number,
        "issued": record.issued.isoformat(),
        "due": None if record.due is None else record.due.isoformat(),
        "amount": None if record.amount is None else _money(record.amount),
        "document_id": record.document_id,
        "link": paperless_link(record, paperless_url),
    }


def summary(records: list[Record], today: date, paperless_url: str | None = None) -> dict:
    """L'état publié pour l'appareil « Factures » : chiffres du jour et listes en attributs."""
    expenses = monthly(records, Flow.expense)
    incomes = monthly(records, Flow.income)
    this_month = month_key(today)
    soon = upcoming(records, today)
    horizon = today + timedelta(days=UPCOMING_DAYS)
    since = one_year_before(today)
    last_year = [r for r in records if r.flow == Flow.expense and r.amount is not None and r.issued > since]
    nxt = soon[0] if soon else None

    def link(r: Record) -> str | None:
        return paperless_link(r, paperless_url)

    return {
        "month_total": _money(sum(expenses.get(this_month, {}).values(), Decimal(0))),
        "due_30d": _money(sum((r.amount for r in soon if r.due <= horizon), Decimal(0))),
        "next_amount": None if nxt is None else _money(nxt.amount),
        "next_date": None if nxt is None else nxt.due.isoformat(),
        "next_provider": None if nxt is None else nxt.name,
        "total_12m": _money(sum((r.amount for r in last_year), Decimal(0))),
        "income_month": _money(sum(incomes.get(this_month, {}).values(), Decimal(0))),
        "attributes": {
            "a_venir": [
                {"fournisseur": r.name, "echeance": r.due.isoformat(), "montant": _money(r.amount), "lien": link(r)}
                for r in soon
            ],
            "mois": [
                {
                    "mois": m,
                    "depenses": _money(sum(expenses.get(m, {}).values(), Decimal(0))),
                    "revenus": _money(sum(incomes.get(m, {}).values(), Decimal(0))),
                    "par_fournisseur": {k: _money(v) for k, v in sorted(expenses.get(m, {}).items())},
                }
                for m in previous_months(today, HISTORY_MONTHS)
            ],
            "dernieres": [
                {
                    "fournisseur": r.name,
                    "date": r.issued.isoformat(),
                    "montant": None if r.amount is None else _money(r.amount),
                    "echeance": None if r.due is None else r.due.isoformat(),
                    "numero": r.number,
                    "lien": link(r),
                }
                for r in sorted(records, key=lambda r: r.issued, reverse=True)
                if r.issued > since
            ],
        },
    }
