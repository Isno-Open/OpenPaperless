"""Notifications : nouvelle facture, code demandé. Envoyées seulement si l'option est cochée."""

from __future__ import annotations

from collections.abc import Iterable

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant

from .const import DASHBOARD_URL, DOMAIN
from .model import Document

HOME_ASSISTANT = "Home Assistant"
"""Notification dans Home Assistant seul (la cloche)."""
ALL_PHONES = "Tous les téléphones"
PHONE_PREFIX = "mobile_app_"
"""Un téléphone de l'application mobile est un service « notify.mobile_app_<nom> »."""


def phones(services: Iterable[str]) -> dict[str, str]:
    """Libellé lisible → service de notification, pour chaque téléphone connu."""
    return {
        s.removeprefix(PHONE_PREFIX).replace("_", " ").capitalize(): s
        for s in sorted(services)
        if s.startswith(PHONE_PREFIX)
    }


def choices(known: dict[str, str]) -> list[str]:
    """Ce que propose la liste « Notifier sur »."""
    return [HOME_ASSISTANT, *known, *([ALL_PHONES] if len(known) > 1 else [])]


def targets(choice: str | None, known: dict[str, str]) -> list[str]:
    """Les services à appeler pour un choix ; vide = notification dans Home Assistant.

    Un téléphone choisi puis disparu (application désinstallée) retombe sur Home Assistant :
    une notification ne se perd pas en silence.
    """
    if choice == ALL_PHONES:
        return list(known.values())
    return [known[choice]] if choice in known else []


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
    choice: str | None,
    documents: list[Document],
    code_for: tuple[str, str] | None = None,
) -> None:
    """Vers les services de notification choisis (téléphones), sinon une notification persistante."""
    if code_for:
        provider, prompt = code_for
        title, message = f"Code demandé : {provider}", prompt
    else:
        title, message = invoice_message(documents)
    services = targets(choice, phones(hass.services.async_services_for_domain("notify")))
    if not services:
        # Une notification par facture (ou par demande de code d'un fournisseur) : la suivante
        # ne remplace pas une facture encore non lue dans la cloche.
        key = f"code_{code_for[0]}" if code_for else "_".join(d.key for d in documents)
        persistent_notification.async_create(hass, message, title, notification_id=f"{DOMAIN}_{key}")
        return
    for target in services:
        # « clickAction » et « url » : un appui ouvre le tableau de bord (Android et iOS).
        data = {"clickAction": f"/{DASHBOARD_URL}", "url": f"/{DASHBOARD_URL}"}
        await hass.services.async_call(
            "notify", target, {"title": title, "message": message, "data": data}, blocking=False
        )
