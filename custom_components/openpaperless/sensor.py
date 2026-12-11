"""Capteurs : chiffres de chaque fournisseur, et ceux de l'appareil « Factures »."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import CURRENCY, ConnectorStatus, Flow
from .coordinator import OpenPaperlessCoordinator, Snapshot
from .entity import SUMMARY_DEVICE, OpenPaperlessEntity
from .model import Document, Expected, MonthRow, connector_status, latest, month_expenses, month_table, to_pay
from .view import pdf_link

RECENT_DAYS = 365
UPCOMING_DAYS = 60


@dataclass(frozen=True, kw_only=True)
class ConnectorSensor(SensorEntityDescription):
    value: Callable[[Snapshot, str], Any]


@dataclass(frozen=True, kw_only=True)
class SummarySensor(SensorEntityDescription):
    value: Callable[[Snapshot], Any]


def _money(**kw) -> dict:
    return {"device_class": SensorDeviceClass.MONETARY, "native_unit_of_measurement": CURRENCY, **kw}


def _last(snap: Snapshot, cid: str) -> Document | None:
    return latest(snap.documents, cid)


def _total_12m(snap: Snapshot, cid: str) -> float:
    since = dt_util.now().date() - timedelta(days=RECENT_DAYS)
    return round(sum(d.amount or 0 for d in snap.documents if d.connector == cid and d.issued > since), 2)


def _table(snap: Snapshot) -> tuple[list[str], list[MonthRow]]:
    expected = [e for cid, c in snap.connectors.items() if (e := Expected.from_api(cid, c.get("expected")))]
    return month_table(snap.documents, expected, dt_util.now().date())


def _last_run(snap: Snapshot, cid: str) -> datetime | None:
    run = snap.connectors[cid].get("last_run")
    return dt_util.parse_datetime(run["at"]) if run else None


CONNECTOR_SENSORS = (
    ConnectorSensor(
        key="status",
        device_class=SensorDeviceClass.ENUM,
        options=[s.value for s in ConnectorStatus],
        value=lambda s, c: connector_status(s.connectors[c]).value,
    ),
    ConnectorSensor(key="last_amount", **_money(), value=lambda s, c: (d := _last(s, c)) and d.amount),
    ConnectorSensor(
        key="last_date", device_class=SensorDeviceClass.DATE, value=lambda s, c: (d := _last(s, c)) and d.issued
    ),
    ConnectorSensor(
        key="last_due", device_class=SensorDeviceClass.DATE, value=lambda s, c: (d := _last(s, c)) and d.due
    ),
    ConnectorSensor(key="total_12m", **_money(), value=_total_12m),
    ConnectorSensor(
        key="documents", native_unit_of_measurement="documents", value=lambda s, c: s.connectors[c].get("invoices")
    ),
    ConnectorSensor(key="last_run", device_class=SensorDeviceClass.TIMESTAMP, value=_last_run),
    ConnectorSensor(
        key="next_check",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda s, c: (v := s.connectors[c].get("next_check")) and dt_util.parse_datetime(v),
    ),
)

SUMMARY_SENSORS = (
    SummarySensor(key="month_total", **_money(), value=lambda s: s.summary.get("month_total")),
    SummarySensor(key="forecast_month", **_money(), value=lambda s: _table(s)[1][0].forecast),
    SummarySensor(key="due_30d", **_money(), value=lambda s: s.summary.get("due_30d")),
    SummarySensor(key="next_amount", **_money(), value=lambda s: s.summary.get("next_amount")),
    SummarySensor(
        key="next_date",
        device_class=SensorDeviceClass.DATE,
        value=lambda s: (v := s.summary.get("next_date")) and date.fromisoformat(v),
    ),
    SummarySensor(key="next_provider", value=lambda s: s.summary.get("next_provider")),
    SummarySensor(key="total_12m", **_money(), value=lambda s: s.summary.get("total_12m")),
    SummarySensor(key="income_month", **_money(), value=lambda s: s.summary.get("income_month")),
)

LISTS_SENSOR = "month_total"
"""Le capteur qui porte les listes (à payer, dépenses du mois, dernières factures) en attributs."""


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coordinator: OpenPaperlessCoordinator = entry.runtime_data
    known: set[str] = set()

    def add_new() -> None:
        new = [cid for cid in coordinator.data.connectors if cid not in known]
        known.update(new)
        add(OpenPaperlessConnectorSensor(coordinator, cid, d) for cid in new for d in CONNECTOR_SENSORS)

    add(OpenPaperlessSummarySensor(coordinator, d) for d in SUMMARY_SENSORS)
    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class OpenPaperlessConnectorSensor(OpenPaperlessEntity, SensorEntity):
    entity_description: ConnectorSensor

    def __init__(self, coordinator: OpenPaperlessCoordinator, cid: str, description: ConnectorSensor) -> None:
        super().__init__(coordinator, cid, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        if self.device_key not in self.coordinator.data.connectors:
            return None
        return self.entity_description.value(self.coordinator.data, self.device_key)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.key == "status":
            c = self.coordinator.data.connectors.get(self.device_key, {})
            run = c.get("last_run") or {}
            return {"code_prompt": c.get("code_prompt"), "message": run.get("message") or None}
        if self.entity_description.key == "last_amount" and (d := _last(self.coordinator.data, self.device_key)):
            return {
                "numero": d.number,
                "pdf": pdf_link(self.hass, self.coordinator.config_entry.entry_id, d.document_id),
            }
        return None


class OpenPaperlessSummarySensor(OpenPaperlessEntity, SensorEntity):
    entity_description: SummarySensor
    # Des listes de plusieurs dizaines de lignes : utiles à l'affichage, pas à l'historique
    # (l'enregistreur refuse de toute façon des attributs de plus de 16 Ko).
    _unrecorded_attributes = frozenset({"a_venir", "ce_mois", "dernieres", "tableau"})

    def __init__(self, coordinator: OpenPaperlessCoordinator, description: SummarySensor) -> None:
        super().__init__(coordinator, SUMMARY_DEVICE, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.key != LISTS_SENSOR:
            return None
        snap, today = self.coordinator.data, dt_util.now().date()
        entry_id = self.coordinator.config_entry.entry_id

        def row(d: Document) -> dict[str, Any]:
            return {
                "fournisseur": d.provider,
                "date": d.issued.isoformat(),
                "echeance": d.due.isoformat() if d.due else None,
                "montant": d.amount,
                "numero": d.number,
                "pdf": pdf_link(self.hass, entry_id, d.document_id),
            }

        recent = sorted(
            (d for d in snap.documents if d.issued > today - timedelta(days=RECENT_DAYS)),
            key=lambda d: (d.issued, d.number),
            reverse=True,
        )
        providers, rows = _table(snap)
        table = {
            "fournisseurs": providers,
            # Espace client de chaque fournisseur, déclaré par son connecteur dans le service.
            "liens": {c["name"]: c["portal"] for c in snap.connectors.values() if c.get("portal")},
            "locatif": any(r.rental for r in rows),
            "mois": [
                {
                    "cle": r.key,
                    "libelle": r.label,
                    "documents": [{**row(d), "locatif": d.flow == Flow.income} for d in r.documents],
                    "cellules": {
                        p: [{"montant": d.amount, "pdf": row(d)["pdf"]} for d in docs] for p, docs in r.cells.items()
                    },
                    "prevu": r.expected,
                    "total": r.expenses,
                    "prevision": r.forecast if r.expected else None,
                    "locatif": r.rental,
                }
                for r in rows
            ],
        }
        return {
            "tableau": table,
            "a_venir": [row(d) for d in to_pay(snap.documents, today, UPCOMING_DAYS)],
            "ce_mois": [row(d) for d in month_expenses(snap.documents, today)],
            "dernieres": [row(d) for d in recent],
        }
