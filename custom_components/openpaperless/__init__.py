"""Intégration Home Assistant d'OpenPaperless : factures, échéances et codes, sans configuration.

Elle lit l'API du service OpenPaperless (celle de la page Connecteurs de Paperless) et en tire :
un appareil par fournisseur, l'appareil « Factures », un calendrier des échéances, l'historique
mensuel dans les statistiques, un tableau de bord tenu à jour, et des notifications facultatives.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import OpenPaperlessApi
from .const import CARD_URL, CONF_DASHBOARD, CONF_TOKEN, CONF_URL, DOMAIN, Flow
from .coordinator import OpenPaperlessCoordinator
from .dashboard import async_remove_dashboard, async_update_dashboard
from .model import month_key, month_label, month_starts
from .view import DocumentView

PLATFORMS = [Platform.SENSOR, Platform.BUTTON, Platform.TEXT, Platform.CALENDAR, Platform.SWITCH, Platform.SELECT]

CARD_FILE = Path(__file__).parent / "www" / "openpaperless-card.js"


async def _register_card(hass: HomeAssistant) -> None:
    """Sert la carte et la charge dans chaque page : rien à installer pour l'utilisateur.

    Son empreinte est dans l'adresse : une nouvelle version n'est pas masquée par le cache.
    """
    if hass.data.get(f"{DOMAIN}_card"):
        return
    digest = await hass.async_add_executor_job(lambda: hashlib.sha256(CARD_FILE.read_bytes()).hexdigest()[:12])
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(CARD_FILE), True)])
    frontend.add_extra_js_url(hass, f"{CARD_URL}?v={digest}")
    hass.data[f"{DOMAIN}_card"] = True


type OpenPaperlessConfigEntry = ConfigEntry[OpenPaperlessCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: OpenPaperlessConfigEntry) -> bool:
    api = OpenPaperlessApi(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_TOKEN])
    coordinator = OpenPaperlessCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await _register_card(hass)
    if not hass.data.get(f"{DOMAIN}_view"):
        hass.http.register_view(DocumentView())
        hass.data[f"{DOMAIN}_view"] = True

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Les préférences de notification sont restaurées : le relevé suivant peut annoncer.
    coordinator.ready = True
    await coordinator.async_request_refresh()

    if entry.options.get(CONF_DASHBOARD, True):

        @callback
        def refresh_dashboard() -> None:
            snap = coordinator.data
            providers = [(cid, c["name"]) for cid, c in snap.connectors.items()]
            hass.async_create_task(
                async_update_dashboard(
                    hass,
                    entry.entry_id,
                    providers,
                    [(month_key(s), month_label(s)) for s in month_starts(dt_util.now().date())],
                    any(d.flow == Flow.income for d in snap.documents),
                )
            )

        entry.async_on_unload(coordinator.async_add_listener(refresh_dashboard))
        refresh_dashboard()

    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def _reload(hass: HomeAssistant, entry: OpenPaperlessConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: OpenPaperlessConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        async_remove_dashboard(hass)
    return unloaded
