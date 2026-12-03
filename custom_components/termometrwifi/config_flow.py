"""Konfiguracja: logowanie OAuth2 (zgoda w aplikacji TermometrWifi) i opcje pogody z czujników HA."""
from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import config_entry_oauth2_flow, selector

from .const import (
    CONF_WEATHER_HUMIDITY,
    CONF_WEATHER_PRESSURE,
    CONF_WEATHER_TEMP,
    CONF_WEATHER_WIND,
    DOMAIN,
)
from .coordinator import TwfConfigEntry
from .oauth import register_implementation

_LOGGER = logging.getLogger(__name__)

SENSOR_PICKER = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))


class OAuth2FlowHandler(config_entry_oauth2_flow.AbstractOAuth2FlowHandler, domain=DOMAIN):
    """Jeden wpis na konto TermometrWifi (identyfikator = numer konta z odpowiedzi tokenu)."""

    DOMAIN = DOMAIN

    @property
    def logger(self) -> logging.Logger:
        return _LOGGER

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        register_implementation(self.hass)  # kreator może wystartować przed `async_setup` integracji
        return await super().async_step_user(user_input)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(step_id="reauth_confirm")
        return await self.async_step_user()

    async def async_oauth_create_entry(self, data: dict[str, Any]) -> ConfigFlowResult:
        account = str(data["token"].get("konto") or "")
        if not account:
            return self.async_abort(reason="no_account")
        await self.async_set_unique_id(account)
        if self.source == "reauth":
            self._abort_if_unique_id_mismatch(reason="wrong_account")
            return self.async_update_reload_and_abort(self._get_reauth_entry(), data_updates=data)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="TermometrWifi", data=data)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: TwfConfigEntry) -> OptionsFlow:
        return TwfOptionsFlow()


class TwfOptionsFlow(OptionsFlow):
    """Czujniki HA, z których pogoda trafia do trwających przebiegów (zamiast pogody z internetu)."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={k: v for k, v in user_input.items() if v})
        schema = vol.Schema(
            {
                vol.Optional(CONF_WEATHER_TEMP): SENSOR_PICKER,
                vol.Optional(CONF_WEATHER_HUMIDITY): SENSOR_PICKER,
                vol.Optional(CONF_WEATHER_WIND): SENSOR_PICKER,
                vol.Optional(CONF_WEATHER_PRESSURE): SENSOR_PICKER,
            }
        )
        return self.async_show_form(
            step_id="init", data_schema=self.add_suggested_values_to_schema(schema, self.config_entry.options)
        )
