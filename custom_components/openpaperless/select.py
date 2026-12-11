"""Liste « Notifier sur » : où partent les notifications, choisie dans le tableau de bord.

Home Assistant seul (la cloche), un téléphone de l'application mobile, ou tous. Le choix
survit aux redémarrages (RestoreEntity) ; la liste suit les téléphones connus.
"""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .entity import SUMMARY_DEVICE, OpenPaperlessEntity
from .notifications import HOME_ASSISTANT, choices, phones

TARGET_KEY = "notify_target"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    add([NotifyTargetSelect(entry.runtime_data)])


class NotifyTargetSelect(OpenPaperlessEntity, SelectEntity, RestoreEntity):
    _attr_current_option = HOME_ASSISTANT

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, SUMMARY_DEVICE, TARGET_KEY)

    @property
    def options(self) -> list[str]:
        known = choices(phones(self.hass.services.async_services_for_domain("notify")))
        # Le téléphone choisi reste dans la liste même s'il n'est pas (encore) connu : au
        # démarrage, l'application mobile peut s'enregistrer après nous. Le choix n'est pas
        # perdu ; tant que le téléphone manque, l'envoi retombe sur Home Assistant (targets).
        current = self._attr_current_option
        return known if current in known else [*known, current]

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None and last.state not in (
            STATE_UNKNOWN,
            STATE_UNAVAILABLE,
        ):
            self._attr_current_option = last.state
        self.coordinator.notify_choice = self._attr_current_option

    async def async_select_option(self, option: str) -> None:
        self._attr_current_option = option
        self.coordinator.notify_choice = option
        self.async_write_ha_state()
