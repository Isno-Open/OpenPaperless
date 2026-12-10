"""Mémoire des factures déjà déposées, dans une base SQLite.

Sans elle, chaque passage retéléchargerait tout l'historique (plus de 70 PDF chez Free).
Paperless refuserait les doublons, mais après les avoir reçus : c'est du trafic et du
temps de reconnaissance de texte pour rien.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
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

    def remember(self, connector: str, invoice: Invoice, document_id: int | None) -> None:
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
        self.db.commit()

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

    def last_twelve_months_total(self, connector: str, today: datetime | None = None) -> Decimal:
        now = today or datetime.now(UTC)
        since = now.replace(year=now.year - 1).date().isoformat()
        rows = self.db.execute(
            "select amount from uploaded where connector = ? and issued > ? and amount is not null",
            (connector, since),
        )
        return sum((Decimal(r[0]) for r in rows), Decimal(0))
