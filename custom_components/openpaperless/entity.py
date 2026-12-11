"""Base commune : un appareil par fournisseur, et l'appareil « Factures » qui les regroupe."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import OpenPaperlessCoordinator

SUMMARY_DEVICE = "factures"


class OpenPaperlessEntity(CoordinatorEntity[OpenPaperlessCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: OpenPaperlessCoordinator, device: str, key: str) -> None:
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self.device_key = device
        self._attr_unique_id = f"{entry_id}_{device}_{key}"
        self._attr_translation_key = key
        if device == SUMMARY_DEVICE:
            info = DeviceInfo(name="Factures", model="Tous les fournisseurs")
        else:
            c = coordinator.data.connectors.get(device, {})
            info = DeviceInfo(name=c.get("name", device), model=c.get("category"))
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry_id}_{device}")}, manufacturer="OpenPaperless", **info
        )
