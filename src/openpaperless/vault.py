"""Identifiants et réglages des connecteurs saisis depuis la page Connecteurs.

Les valeurs sont chiffrées (Fernet) avec une clé tirée au premier démarrage et rangée à
côté de la base, lisible du seul propriétaire. Une variable d'environnement
`<CONNECTEUR>_<CLÉ>` reste possible et passe APRÈS ce qui a été saisi dans la page :
la page est l'endroit où l'utilisateur corrige.
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

from cryptography.fernet import Fernet

from .connector import Classification, env_name

SCHEMA = """
create table if not exists credentials (
    connector text not null,
    key       text not null,
    value     blob not null,
    primary key (connector, key)
);
create table if not exists classification (
    connector text primary key,
    settings  text not null
);
create table if not exists enabled (
    connector text primary key,
    on_       integer not null
);
"""
KEY_FILE = "secret.key"


def load_key(data_dir: Path) -> bytes:
    """Clé de chiffrement : OPENPAPERLESS_SECRET_KEY, sinon le fichier, sinon une nouvelle."""
    if env := os.environ.get("OPENPAPERLESS_SECRET_KEY"):
        return env.encode()
    path = data_dir / KEY_FILE
    if path.exists():
        return path.read_bytes().strip()
    data_dir.mkdir(parents=True, exist_ok=True)
    key = Fernet.generate_key()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key)
    return key


class Vault:
    def __init__(self, db_path: Path, key: bytes) -> None:
        self.db = sqlite3.connect(db_path)
        self.db.executescript(SCHEMA)
        self.fernet = Fernet(key)

    def set_credentials(self, connector: str, values: dict[str, str]) -> None:
        """Enregistre les valeurs non vides ; une valeur vide laisse l'ancienne en place."""
        for k, v in values.items():
            if v:
                self.db.execute(
                    "insert or replace into credentials values (?, ?, ?)",
                    (connector, k, self.fernet.encrypt(v.encode())),
                )
        self.db.commit()

    def credentials(self, connector: str, keys: tuple[str, ...]) -> dict[str, str]:
        rows = dict(self.db.execute("select key, value from credentials where connector = ?", (connector,)))
        out = {}
        for k in keys:
            if k in rows:
                out[k] = self.fernet.decrypt(rows[k]).decode()
            else:
                out[k] = os.environ.get(env_name(connector, k), "")
        return out

    def configured(self, connector: str, keys: tuple[str, ...]) -> bool:
        return all(self.credentials(connector, keys).values())

    def set_enabled(self, connector: str, on: bool) -> None:
        self.db.execute("insert or replace into enabled values (?, ?)", (connector, int(on)))
        self.db.commit()

    def enabled(self, connector: str, default: bool) -> bool:
        row = self.db.execute("select on_ from enabled where connector = ?", (connector,)).fetchone()
        return default if row is None else bool(row[0])

    def set_classification(self, connector: str, c: Classification) -> None:
        self.db.execute("insert or replace into classification values (?, ?)", (connector, json.dumps(c.to_dict())))
        self.db.commit()

    def classification(self, connector: str) -> Classification:
        row = self.db.execute("select settings from classification where connector = ?", (connector,)).fetchone()
        return Classification() if row is None else Classification.from_dict(json.loads(row[0]))
