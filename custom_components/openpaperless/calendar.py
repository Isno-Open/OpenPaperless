"""Un calendrier « Échéances » par fournisseur : chaque échéance, ou à défaut chaque date de facture.

Un calendrier par fournisseur, et non un seul : la carte calendrier donne à chacun sa couleur
et permet d'en masquer.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import OpenPaperlessCoordinator
from .entity import SUMMARY_DEVICE, OpenPaperlessEntity
from .model import Document, event_day, event_title
from .notifications import money
from .view import pdf_link

CALENDAR_KEY = "calendar"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    # L'ancien calendrier unique (appareil « Factures ») est remplacé par un par fournisseur.
    registry = er.async_get(hass)
    if old := registry.async_get_entity_id("calendar", DOMAIN, f"{entry.entry_id}_{SUMMARY_DEVICE}_{CALENDAR_KEY}"):
        registry.async_remove(old)
    coordinator = entry.runtime_data
    known: set[str] = set()

    def add_new() -> None:
        new = [cid for cid in coordinator.data.connectors if cid not in known]
        known.update(new)
        add(OpenPaperlessCalendar(coordinator, cid) for cid in new)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class OpenPaperlessCalendar(OpenPaperlessEntity, CalendarEntity):
    def __init__(self, coordinator: OpenPaperlessCoordinator, cid: str) -> None:
        super().__init__(coordinator, cid, CALENDAR_KEY)

    def _documents(self) -> list[Document]:
        return [d for d in self.coordinator.data.documents if d.connector == self.device_key]

    def _event(self, d: Document) -> CalendarEvent:
        day = event_day(d)
        lines = [f"Facture n° {d.number} du {d.issued:%d/%m/%Y}", f"Montant : {money(d.amount) or 'inconnu'}"]
        if link := pdf_link(self.hass, self.coordinator.config_entry.entry_id, d.document_id):
            lines.append(f"PDF : {link}")
        return CalendarEvent(
            start=day,
            end=day + timedelta(days=1),
            summary=event_title(d),
            description="\n".join(lines),
            uid=d.key,
        )

    @property
    def event(self) -> CalendarEvent | None:
        """Le prochain : la prochaine échéance, ou la facture du jour."""
        today = dt_util.now().date()
        coming = sorted((d for d in self._documents() if event_day(d) >= today), key=event_day)
        return self._event(coming[0]) if coming else None

    async def async_get_events(self, hass: HomeAssistant, start: datetime, end: datetime) -> list[CalendarEvent]:
        first, last = _as_date(start), _as_date(end)
        return [self._event(d) for d in self._documents() if first <= event_day(d) < last]


def _as_date(moment: datetime | date) -> date:
    return dt_util.as_local(moment).date() if isinstance(moment, datetime) else moment
