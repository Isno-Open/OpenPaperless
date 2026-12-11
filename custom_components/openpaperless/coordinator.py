"""Relevé périodique du service, et ce qui en découle : nouvelles factures, codes, historique."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import AuthError, OpenPaperlessApi, OpenPaperlessError
from .const import (
    CONF_NOTIFY_CODE,
    DOMAIN,
    EVENT_CODE_REQUESTED,
    EVENT_NEW_INVOICE,
    SCAN_INTERVAL,
)
from .history import import_statistics
from .model import Document, new_documents, succeeded
from .notifications import notify

_LOGGER = logging.getLogger(__name__)
STORE_VERSION = 1


@dataclass
class Snapshot:
    connectors: dict[str, dict[str, Any]] = field(default_factory=dict)
    summary: dict[str, Any] = field(default_factory=dict)
    documents: list[Document] = field(default_factory=list)


class OpenPaperlessCoordinator(DataUpdateCoordinator[Snapshot]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: OpenPaperlessApi) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=SCAN_INTERVAL)
        self.api = api
        # Documents déjà vus, gardés d'un redémarrage à l'autre : une nouvelle facture se
        # signale une fois, et l'installation ne signale pas tout l'historique.
        self._store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}.seen")
        self._seen: set[str] | None = None
        self._prompts: dict[str, str | None] = {}
        self._ready: set[str] = set()
        # Fournisseurs dont les nouvelles factures se notifient : tenu par leurs interrupteurs.
        self.notify_new: dict[str, bool] = {}
        # Où partent les notifications : tenu par la liste « Notifier sur » du tableau de bord.
        self.notify_choice: str | None = None
        # Vrai une fois les plateformes en place : interrupteurs et liste ont alors retrouvé leur
        # état. Avant, rien ne s'annonce ni ne se marque « vu », sinon une facture arrivée
        # pendant l'arrêt se perdrait sans notification.
        self.ready = False
        self._loaded = False

    async def _async_update_data(self) -> Snapshot:
        if not self._loaded:
            stored = await self._store.async_load()
            self._seen = set(stored["seen"]) if stored else None
            # Codes déjà signalés : un redémarrage ou un rechargement ne les renotifie pas.
            self._prompts = dict(stored.get("prompts", {})) if stored else {}
            # Fournisseurs en place (un passage réussi) ; une ancienne sauvegarde sans cette liste
            # les déduit des documents déjà vus.
            if stored:
                self._ready = set(stored.get("ready", {key.split(":", 1)[0] for key in stored["seen"]}))
            self._loaded = True
        try:
            connectors = await self.api.connectors()
            summary = await self.api.summary(dt_util.now().date())
        except AuthError as e:
            raise ConfigEntryAuthFailed(str(e)) from e
        except OpenPaperlessError as e:
            raise UpdateFailed(str(e)) from e
        snap = Snapshot(
            connectors={c["id"]: c for c in connectors},
            summary=summary,
            documents=[Document.from_api(d) for d in summary.get("documents", [])],
        )
        await self._announce(snap)
        await import_statistics(self.hass, self.config_entry.entry_id, snap.documents)
        return snap

    async def _announce(self, snap: Snapshot) -> None:
        if not self.ready:
            return
        options = self.config_entry.options
        fresh = new_documents(snap.documents, self._seen, self._ready)
        for d in fresh:
            self.hass.bus.async_fire(
                EVENT_NEW_INVOICE,
                {
                    "connector": d.connector,
                    "provider": d.provider,
                    "number": d.number,
                    "issued": d.issued.isoformat(),
                    "due": d.due.isoformat() if d.due else None,
                    "amount": d.amount,
                    "document_id": d.document_id,
                },
            )
        if wanted := [d for d in fresh if self.notify_new.get(d.connector)]:
            await notify(self.hass, self.notify_choice, wanted)
        prompts = dict(self._prompts)
        for cid, c in snap.connectors.items():
            prompt = c.get("code_prompt")
            # Une demande se reconnaît à son identifiant : le texte se répète d'une demande à l'autre.
            request = c.get("code_request") or prompt
            if prompt and request != self._prompts.get(cid):
                self.hass.bus.async_fire(
                    EVENT_CODE_REQUESTED, {"connector": cid, "provider": c["name"], "prompt": prompt}
                )
                if options.get(CONF_NOTIFY_CODE, True):
                    await notify(self.hass, self.notify_choice, [], code_for=(c["name"], prompt))
            prompts[cid] = request if prompt else None
        seen = {d.key for d in snap.documents}
        ready = self._ready | succeeded(snap.connectors)
        if seen != self._seen or prompts != self._prompts or ready != self._ready:
            self._seen, self._prompts, self._ready = seen, prompts, ready
            await self._store.async_save({"seen": sorted(seen), "prompts": prompts, "ready": sorted(ready)})
