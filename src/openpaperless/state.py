"""Mémoire des factures déjà déposées, dans une base SQLite.

Sans elle, chaque passage retéléchargerait tout l'historique (plus de 70 PDF chez Free).
Paperless refuserait les doublons, mais après les avoir reçus : c'est du trafic et du
temps de reconnaissance de texte pour rien.
"""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from .connector import Invoice

SCHEMA = """
create table if not exists uploaded (
    connector   text not null,
    number      text not null,
    issued      text not null,
    amount      text,
    document_id integer,
    at          text not null,
    primary key (connector, number)
);
create table if not exists details (
    connector text not null,
    number    text not null,
    issued    text not null,
    due       text,
    primary key (connector, number)
);
create table if not exists pending_permissions (
    connector text not null,
    number    text not null,
    primary key (connector, number)
);
create table if not exists foreign_documents (
    connector text not null,
    number    text not null,
    primary key (connector, number)
);
create table if not exists attempts (
    connector text not null,
    number    text not null,
    primary key (connector, number)
);
create table if not exists readings (
    connector text primary key,
    version   integer not null
);
create table if not exists runs (
    connector text primary key,
    at        text not null,
    ok        integer not null,
    message   text
);
"""


class State:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)

    def known(self, connector: str) -> set[str]:
        rows = self.db.execute("select number from uploaded where connector = ?", (connector,))
        return {r[0] for r in rows}

    def permissions_pending(self, connector: str, number: str) -> bool:
        """Document créé par ce service dont les droits n'ont pas pu être posés."""
        row = self.db.execute(
            "select 1 from pending_permissions where connector = ? and number = ?", (connector, number)
        ).fetchone()
        return row is not None

    def mark_permissions_pending(self, connector: str, number: str) -> None:
        self.db.execute("insert or ignore into pending_permissions values (?, ?)", (connector, number))
        self.db.commit()

    def remember(self, connector: str, invoice: Invoice, document_id: int | None, foreign: bool = False) -> None:
        """`foreign` : Paperless avait déjà ce document, venu d'ailleurs (import à la main, autre
        collecteur). Il compte dans les chiffres, mais le service ne le corrige jamais."""
        if foreign:
            self.db.execute("insert or ignore into foreign_documents values (?, ?)", (connector, invoice.number))
        self.db.execute(
            "insert or replace into uploaded values (?, ?, ?, ?, ?, ?)",
            (
                connector,
                invoice.number,
                invoice.issued.isoformat(),
                None if invoice.amount is None else str(invoice.amount),
                document_id,
                datetime.now(UTC).isoformat(),
            ),
        )
        # Date exacte et échéance lues dans le PDF : sans elles, l'état publié reprendrait la
        # ligne du site (souvent le 1er du mois, sans échéance) une fois la facture déposée.
        self.db.execute(
            "insert or replace into details values (?, ?, ?, ?)",
            (connector, invoice.number, invoice.issued.isoformat(), invoice.due and invoice.due.isoformat()),
        )
        self.db.execute(
            "delete from pending_permissions where connector = ? and number = ?", (connector, invoice.number)
        )
        self.db.commit()

    def completed(self, connector: str, invoice):
        """La facture du site complétée par ce que son dépôt a appris (date exacte, échéance, montant)."""
        row = self.db.execute(
            "select issued, due from details where connector = ? and number = ?", (connector, invoice.number)
        ).fetchone()
        amount = self.amounts(connector).get(invoice.number)
        if row is None and amount is None:
            return invoice
        return replace(
            invoice,
            issued=date.fromisoformat(row[0]) if row else invoice.issued,
            due=date.fromisoformat(row[1]) if row and row[1] else invoice.due,
            amount=amount[1] if amount else invoice.amount,
        )

    def record_run(self, connector: str, ok: bool, message: str = "") -> None:
        self.db.execute(
            "insert or replace into runs values (?, ?, ?, ?)",
            (connector, datetime.now(UTC).isoformat(), int(ok), message),
        )
        self.db.commit()

    def count(self, connector: str) -> int:
        return self.db.execute("select count(*) from uploaded where connector = ?", (connector,)).fetchone()[0]

    def last_run(self, connector: str) -> dict | None:
        row = self.db.execute("select at, ok, message from runs where connector = ?", (connector,)).fetchone()
        return None if row is None else {"at": row[0], "ok": bool(row[1]), "message": row[2] or ""}

    def amounts(self, connector: str) -> dict[str, tuple[date, Decimal]]:
        """Numéro → (date, montant) des documents déposés dont le montant est connu."""
        rows = self.db.execute(
            "select number, issued, amount from uploaded where connector = ? and amount is not null", (connector,)
        )
        return {r[0]: (date.fromisoformat(r[1]), Decimal(r[2])) for r in rows}

    def document_id(self, connector: str, number: str) -> int | None:
        row = self.db.execute(
            "select document_id from uploaded where connector = ? and number = ?", (connector, number)
        ).fetchone()
        return None if row is None else row[0]

    def mark_attempt(self, connector: str, number: str) -> None:
        """Noté quand Paperless a reçu le PDF mais ne l'a pas fini à temps : il le créera quand
        même, et le « doublon » du passage suivant est reconnu comme un document de ce service."""
        self.db.execute("insert or ignore into attempts values (?, ?)", (connector, number))
        self.db.commit()

    def attempted(self, connector: str, number: str) -> bool:
        row = self.db.execute(
            "select 1 from attempts where connector = ? and number = ?", (connector, number)
        ).fetchone()
        return row is not None

    def own_document_id(self, connector: str, number: str) -> int | None:
        """L'id Paperless d'un document que ce service a créé : seuls ceux-là se corrigent."""
        if self.foreign(connector, number):
            return None
        return self.document_id(connector, number)

    def foreign(self, connector: str, number: str) -> bool:
        row = self.db.execute(
            "select 1 from foreign_documents where connector = ? and number = ?", (connector, number)
        ).fetchone()
        return row is not None

    def correct_amount(self, connector: str, number: str, amount: Decimal) -> None:
        self.db.execute(
            "update uploaded set amount = ? where connector = ? and number = ?", (str(amount), connector, number)
        )
        self.db.commit()

    def reading(self, connector: str) -> int:
        """Version de lecture des PDF déjà déposés ; 1 pour ceux d'avant cette table."""
        row = self.db.execute("select version from readings where connector = ?", (connector,)).fetchone()
        return 1 if row is None else row[0]

    def set_reading(self, connector: str, version: int) -> None:
        self.db.execute("insert or replace into readings values (?, ?)", (connector, version))
        self.db.commit()

    def deposited(self, document_id: int) -> bool:
        """Ce document Paperless a-t-il été déposé par ce service ? Seuls ceux-là se relaient."""
        row = self.db.execute("select 1 from uploaded where document_id = ?", (document_id,)).fetchone()
        return row is not None

    def documents(self, connector: str) -> list[tuple[str, date, date | None, Decimal | None, int | None]]:
        """(numéro, date, échéance, montant, id Paperless) de chaque document déposé : date exacte du PDF."""
        rows = self.db.execute(
            "select u.number, coalesce(d.issued, u.issued), d.due, u.amount, u.document_id"
            " from uploaded u left join details d on d.connector = u.connector and d.number = u.number"
            " where u.connector = ?",
            (connector,),
        )
        return [
            (n, date.fromisoformat(i), date.fromisoformat(d) if d else None, Decimal(a) if a else None, doc)
            for n, i, d, a, doc in rows
        ]

    def last_twelve_months_total(self, connector: str, today: datetime | None = None) -> Decimal:
        return twelve_months_total(self.amounts(connector).values(), (today or datetime.now(UTC)).date())


def one_year_before(day: date) -> date:
    """Le même jour un an plus tôt ; le 29 février devient le 28 (l'année d'avant n'en a pas)."""
    try:
        return day.replace(year=day.year - 1)
    except ValueError:
        return day.replace(year=day.year - 1, day=day.day - 1)


def twelve_months_total(items, today: date) -> Decimal:
    """Somme des montants datés de moins d'un an. `items` : couples (date, montant)."""
    since = one_year_before(today)
    return sum((amount for issued, amount in items if issued > since), Decimal(0))
