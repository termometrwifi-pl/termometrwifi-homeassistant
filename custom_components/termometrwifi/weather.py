"""Pogoda z lokalnych czujników HA do aplikacji: obserwacja dopisuje się do trwających przebiegów wędzenia."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers.event import async_track_time_interval

from .api import TwfApi, TwfApiError
from .const import (
    CONF_WEATHER_HUMIDITY,
    CONF_WEATHER_PRESSURE,
    CONF_WEATHER_TEMP,
    CONF_WEATHER_WIND,
    WEATHER_PUSH_INTERVAL,
)
from .coordinator import TwfConfigEntry

_LOGGER = logging.getLogger(__name__)

# opcja → (pole żądania serwera, przeliczenie jednostek HA na jednostkę serwera)
FIELDS: dict[str, tuple[str, dict[str, Any]]] = {
    CONF_WEATHER_TEMP: ("temperatura", {"°C": lambda v: v, "°F": lambda v: (v - 32) / 1.8, "K": lambda v: v - 273.15}),
    CONF_WEATHER_HUMIDITY: ("wilgotnosc", {"%": lambda v: v}),
    CONF_WEATHER_WIND: (
        "wiatr",  # km/h
        {"km/h": lambda v: v, "m/s": lambda v: v * 3.6, "mph": lambda v: v * 1.609344, "kn": lambda v: v * 1.852},
    ),
    CONF_WEATHER_PRESSURE: (
        "cisnienie",  # hPa
        {"hPa": lambda v: v, "mbar": lambda v: v, "kPa": lambda v: v * 10, "Pa": lambda v: v / 100,
         "inHg": lambda v: v * 33.8639, "mmHg": lambda v: v * 1.33322},
    ),
}


def read_state(state: State | None, conversions: dict[str, Any]) -> float | None:
    """Wartość czujnika w jednostce serwera; nieliczbowa albo w nieznanej jednostce = pomijana."""
    if state is None:
        return None
    convert = conversions.get(state.attributes.get("unit_of_measurement", ""))
    try:
        return round(convert(float(state.state)), 2) if convert else None
    except (TypeError, ValueError):
        return None


def build_payload(hass: HomeAssistant, options: dict[str, Any]) -> dict[str, float]:
    payload: dict[str, float] = {}
    for option, (field, conversions) in FIELDS.items():
        if entity_id := options.get(option):
            value = read_state(hass.states.get(entity_id), conversions)
            if value is not None:
                payload[field] = value
    return payload


def async_setup_weather(hass: HomeAssistant, entry: TwfConfigEntry, api: TwfApi) -> None:
    """Wysyła pogodę co 10 min (serwer przyjmuje 30 zapisów na godzinę); bez skonfigurowanych czujników nic nie robi."""

    async def push(_: Any = None) -> None:
        payload = build_payload(hass, dict(entry.options))
        if not payload:
            return
        try:
            runs = await api.post_weather(payload)
            _LOGGER.debug("Pogoda wysłana do %s przebiegów", runs)
        except TwfApiError as err:
            _LOGGER.debug("Pogoda niewysłana: %s", err)

    entry.async_on_unload(async_track_time_interval(hass, push, timedelta(seconds=WEATHER_PUSH_INTERVAL)))
    entry.async_create_background_task(hass, push(), "termometrwifi_weather_first")
