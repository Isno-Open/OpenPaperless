"""Champ « Code de sécurité » : répondre depuis Home Assistant au code qu'un site demande."""

from __future__ import annotations

from homeassistant.components.text import TextEntity, TextMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import OpenPaperlessError
from .entity import OpenPaperlessEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    def add_new() -> None:
        new = [cid for cid in coordinator.data.connectors if cid not in known]
        known.update(new)
        add(CodeText(coordinator, cid) for cid in new)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class CodeText(OpenPaperlessEntity, TextEntity):
    """Vide en temps normal ; on y tape le code quand l'état du connecteur dit « code demandé »."""

    _attr_mode = TextMode.TEXT
    _attr_native_max = 64

    def __init__(self, coordinator, cid: str) -> None:
        super().__init__(coordinator, cid, "code")

    @property
    def native_value(self) -> str:
        return ""

    @property
    def available(self) -> bool:
        """Saisissable seulement quand le connecteur attend un code."""
        c = self.coordinator.data.connectors.get(self.device_key, {})
        return super().available and bool(c.get("code_prompt"))

    async def async_set_value(self, value: str) -> None:
        code = value.strip()
        if not code:
            return
        try:
            await self.coordinator.api.send_code(self.device_key, code)
        except OpenPaperlessError as e:
            raise HomeAssistantError(f"Code refusé : {e}") from e
        await self.coordinator.async_request_refresh()
