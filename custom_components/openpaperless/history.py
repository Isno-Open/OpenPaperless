"""Historique mensuel des dépenses dans les statistiques de Home Assistant, mois passés compris."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.recorder.models import StatisticData, StatisticMeanType, StatisticMetaData
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import CURRENCY, DOMAIN, STATISTIC_TOTAL
from .model import Document, monthly_sums

_LAST = f"{DOMAIN}_statistics_signature"


def statistic_id(entry_id: str, connector: str | None) -> str:
    """Propre à l'entrée de configuration : deux services OpenPaperless dans le même Home
    Assistant gardent chacun leur historique au lieu d'écraser celui de l'autre."""
    base = f"{DOMAIN}:{STATISTIC_TOTAL}_{entry_id.lower()}"
    return base if connector is None else f"{base}_{connector.replace('-', '_')}"


async def import_statistics(hass: HomeAssistant, entry_id: str, documents: list[Document]) -> None:
    """Réimporte les totaux mensuels quand les documents changent. L'import remplace les
    points existants : relancé à l'identique, il ne double rien."""
    signature = hash(tuple(sorted((d.key, d.amount, d.issued) for d in documents)))
    done: dict[str, int] = hass.data.setdefault(_LAST, {})
    if done.get(entry_id) == signature:
        return
    done[entry_id] = signature
    providers = {d.connector: d.provider for d in documents}
    for connector, name in [(None, "Factures : dépenses"), *((c, f"Factures : {p}") for c, p in providers.items())]:
        rows = monthly_sums(documents, connector)
        if not rows:
            continue
        metadata = StatisticMetaData(
            mean_type=StatisticMeanType.NONE,
            has_sum=True,
            name=name,
            source=DOMAIN,
            statistic_id=statistic_id(entry_id, connector),
            unit_class=None,
            unit_of_measurement=CURRENCY,
        )
        tz = dt_util.get_default_time_zone()
        stats = [
            StatisticData(start=datetime(m.year, m.month, 1, tzinfo=tz), state=total, sum=cumul)
            for m, total, cumul in rows
        ]
        async_add_external_statistics(hass, metadata, stats)
