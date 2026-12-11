"""Attente d'un code de sécurité (SMS, courriel) pendant qu'un connecteur est connecté.

Le connecteur demande un code et attend ; la page Connecteurs (ou Home Assistant) montre
la demande ; l'utilisateur tape le code ; le connecteur reprend là où il s'était arrêté,
avec la même session de navigateur. Sans réponse avant `timeout`, le passage échoue
proprement et le connecteur réessaiera au passage suivant.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from uuid import uuid4

DEFAULT_TIMEOUT_SECONDS = 15 * 60


class CodeTimeout(RuntimeError):
    """Personne n'a saisi le code à temps."""


@dataclass
class Pending:
    prompt: str
    future: asyncio.Future[str]
    # Une demande se reconnaît à son identifiant, pas à son texte : Bouygues, Engie et Citya
    # posent toujours la même question, et une nouvelle demande doit se signaler à nouveau.
    id: str = field(default_factory=lambda: uuid4().hex)


class CodeBroker:
    def __init__(self, on_change: Callable[[str, str | None], None] | None = None) -> None:
        self._pending: dict[str, Pending] = {}
        self._on_change = on_change

    def pending(self, connector: str) -> str | None:
        """Le texte de la demande en cours pour ce connecteur, ou None."""
        p = self._pending.get(connector)
        return p.prompt if p else None

    def pending_id(self, connector: str) -> str | None:
        """L'identifiant de la demande en cours : il change à chaque nouvelle demande."""
        p = self._pending.get(connector)
        return p.id if p else None

    async def request(self, connector: str, prompt: str, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> str:
        future: asyncio.Future[str] = asyncio.get_running_loop().create_future()
        self._pending[connector] = Pending(prompt, future)
        if self._on_change:
            self._on_change(connector, prompt)
        try:
            return await asyncio.wait_for(future, timeout)
        except TimeoutError as e:
            raise CodeTimeout(f"{connector} : code non saisi dans les {int(timeout // 60)} minutes") from e
        finally:
            self._pending.pop(connector, None)
            if self._on_change:
                self._on_change(connector, None)

    def submit(self, connector: str, code: str) -> bool:
        """Transmet le code au connecteur qui l'attend. Rend False si personne n'attend."""
        p = self._pending.get(connector)
        if not p or p.future.done():
            return False
        p.future.set_result(code.strip())
        return True
