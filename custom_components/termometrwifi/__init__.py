"""Integracja TermometrWifi: sztuki konta w Home Assistant przez zaplecze Go (OAuth2, strumień zdarzeń, bez MQTT)."""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.helpers.typing import ConfigType

from .api import TwfApi
from .const import PLATFORMS
from .coordinator import TwfConfigEntry, TwfCoordinator
from .oauth import register_implementation
from .services import async_setup_services
from .weather import async_setup_weather


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    register_implementation(hass)
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TwfConfigEntry) -> bool:
    try:
        implementation = await config_entry_oauth2_flow.async_get_config_entry_implementation(hass, entry)
    except config_entry_oauth2_flow.ImplementationUnavailableError as err:
        raise ConfigEntryNotReady("Logowanie OAuth2 niedostępne") from err
    api = TwfApi(config_entry_oauth2_flow.OAuth2Session(hass, entry, implementation))
    coordinator = TwfCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.start_stream()
    async_setup_weather(hass, entry, api)
    entry.async_on_unload(entry.add_update_listener(_reload_on_options))
    return True


async def _reload_on_options(hass: HomeAssistant, entry: TwfConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: TwfConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
