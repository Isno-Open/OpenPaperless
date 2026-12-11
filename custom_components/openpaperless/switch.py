"""Interrupteur « Notifier les nouvelles factures », un par fournisseur.

Son état survit aux redémarrages (RestoreEntity) ; désactivé par défaut, une installation
ne se met pas à notifier toute seule.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .entity import OpenPaperlessEntity

NOTIFY_KEY = "notify_new"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    def add_new() -> None:
        new = [cid for cid in coordinator.data.connectors if cid not in known]
        known.update(new)
        add(NotifySwitch(coordinator, cid) for cid in new)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class NotifySwitch(OpenPaperlessEntity, SwitchEntity, RestoreEntity):
    _attr_is_on = False

    def __init__(self, coordinator, cid: str) -> None:
        super().__init__(coordinator, cid, NOTIFY_KEY)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self._attr_is_on = last.state == STATE_ON
        self.coordinator.notify_new[self.device_key] = bool(self._attr_is_on)

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._set(False)

    def _set(self, on: bool) -> None:
        self._attr_is_on = on
        self.coordinator.notify_new[self.device_key] = on
        self.async_write_ha_state()
