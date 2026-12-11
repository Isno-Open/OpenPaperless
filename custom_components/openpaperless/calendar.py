"""Calendrier « Factures » : chaque échéance (ou, à défaut, chaque date de facture)."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import OpenPaperlessCoordinator
from .entity import SUMMARY_DEVICE, OpenPaperlessEntity
from .model import Document, event_day, event_title
from .notifications import money
from .view import pdf_link


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    add([OpenPaperlessCalendar(entry.runtime_data)])


class OpenPaperlessCalendar(OpenPaperlessEntity, CalendarEntity):
    def __init__(self, coordinator: OpenPaperlessCoordinator) -> None:
        super().__init__(coordinator, SUMMARY_DEVICE, "calendar")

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
        coming = sorted((d for d in self.coordinator.data.documents if event_day(d) >= today), key=event_day)
        return self._event(coming[0]) if coming else None

    async def async_get_events(self, hass: HomeAssistant, start: datetime, end: datetime) -> list[CalendarEvent]:
        first, last = _as_date(start), _as_date(end)
        return [self._event(d) for d in self.coordinator.data.documents if first <= event_day(d) < last]


def _as_date(moment: datetime | date) -> date:
    return dt_util.as_local(moment).date() if isinstance(moment, datetime) else moment
