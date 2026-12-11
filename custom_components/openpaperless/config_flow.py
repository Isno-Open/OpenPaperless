"""Ajout de l'intégration : l'adresse du service et son jeton ; options : notifications, tableau."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AuthError, OpenPaperlessApi, OpenPaperlessError
from .const import (
    CONF_DASHBOARD,
    CONF_NOTIFY_CODE,
    CONF_NOTIFY_NEW_INVOICE,
    CONF_NOTIFY_TARGETS,
    CONF_TOKEN,
    CONF_URL,
    DOMAIN,
)

DEFAULT_URL = "http://openpaperless:8080"


class OpenPaperlessConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input[CONF_URL].rstrip("/")
            api = OpenPaperlessApi(async_get_clientsession(self.hass), url, user_input[CONF_TOKEN])
            try:
                await api.connectors()
            except AuthError:
                errors["base"] = "invalid_auth"
            except OpenPaperlessError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(url)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="OpenPaperless", data={CONF_URL: url, CONF_TOKEN: user_input[CONF_TOKEN]}
                )
        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=DEFAULT_URL): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.URL)
                ),
                vol.Required(CONF_TOKEN): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return OpenPaperlessOptionsFlow()


class OpenPaperlessOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        # Les services de notification existants : un téléphone de l'application mobile est un
        # « notify.mobile_app_<nom> ».
        services = sorted(self.hass.services.async_services_for_domain("notify"))
        schema = vol.Schema(
            {
                vol.Optional(CONF_NOTIFY_NEW_INVOICE, default=options.get(CONF_NOTIFY_NEW_INVOICE, False)): bool,
                vol.Optional(CONF_NOTIFY_CODE, default=options.get(CONF_NOTIFY_CODE, True)): bool,
                vol.Optional(
                    CONF_NOTIFY_TARGETS, default=options.get(CONF_NOTIFY_TARGETS, [])
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=services, multiple=True, mode=selector.SelectSelectorMode.DROPDOWN
                    )
                ),
                vol.Optional(CONF_DASHBOARD, default=options.get(CONF_DASHBOARD, True)): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
