"""Notifications : nouvelle facture, code demandé. Envoyées seulement si l'option est cochée."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant

from .const import CONF_NOTIFY_TARGETS, DASHBOARD_URL, DOMAIN
from .model import Document


def money(amount: float | None) -> str:
    return "" if amount is None else f"{amount:.2f} €".replace(".", ",")


def invoice_line(d: Document) -> str:
    """« Bouygues Telecom : 20,98 €, échéance le 09/12/2026 »."""
    line = f"{d.provider} : {money(d.amount) or 'montant inconnu'}"
    return line + (f", échéance le {d.due:%d/%m/%Y}" if d.due else "")


def invoice_message(documents: list[Document]) -> tuple[str, str]:
    title = "Nouvelle facture" if len(documents) == 1 else f"{len(documents)} nouvelles factures"
    return title, "\n".join(invoice_line(d) for d in documents)


async def notify(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    documents: list[Document],
    code_for: tuple[str, str] | None = None,
) -> None:
    """Vers les services de notification choisis (téléphones), sinon une notification persistante."""
    if code_for:
        provider, prompt = code_for
        title, message = f"Code demandé : {provider}", prompt
    else:
        title, message = invoice_message(documents)
    targets = options.get(CONF_NOTIFY_TARGETS) or []
    if not targets:
        persistent_notification.async_create(hass, message, title, notification_id=f"{DOMAIN}_{title}")
        return
    for target in targets:
        # « clickAction » et « url » : un appui ouvre le tableau de bord (Android et iOS).
        data = {"clickAction": f"/{DASHBOARD_URL}", "url": f"/{DASHBOARD_URL}"}
        await hass.services.async_call(
            "notify", target, {"title": title, "message": message, "data": data}, blocking=False
        )
