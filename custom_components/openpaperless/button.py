"""Bouton « Récupérer » : lance tout de suite un passage du connecteur."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import OpenPaperlessEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    def add_new() -> None:
        new = [cid for cid in coordinator.data.connectors if cid not in known]
        known.update(new)
        add(FetchButton(coordinator, cid) for cid in new)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class FetchButton(OpenPaperlessEntity, ButtonEntity):
    def __init__(self, coordinator, cid: str) -> None:
        super().__init__(coordinator, cid, "fetch")

    async def async_press(self) -> None:
        await self.coordinator.api.run(self.device_key)
        await self.coordinator.async_request_refresh()
