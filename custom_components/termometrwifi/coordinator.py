"""Koordynator: stan sztuk z lokalnej kopii zasilanej strumieniem zdarzeń bramy (bez odpytywania)."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TwfApi, TwfApiError
from .const import DOMAIN, EVENT_RESULT, EVENT_STREAM

_LOGGER = logging.getLogger(__name__)

RECONNECT_MIN = 5
RECONNECT_MAX = 300

type TwfConfigEntry = ConfigEntry[TwfCoordinator]


class TwfCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """`data` = numer sztuki → sztuka z bramy (`widok`, `typ`, `rola`, `nazwa`...). Opis linii w `lines`."""

    config_entry: TwfConfigEntry

    def __init__(self, hass: HomeAssistant, entry: TwfConfigEntry, api: TwfApi) -> None:
        # update_interval=None: odświeżenie z REST tylko na starcie i po `przeladuj` - resztę niesie strumień.
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=None)
        self.api = api
        self.lines: dict[str, dict[str, Any]] = {}
        self.hardware: dict[str, dict[str, Any]] = {}
        self._last_id: str | None = None
        self._new_device_listeners: list[Callable[[list[str]], None]] = []
        self._known: set[str] = set()

    # --- dane -----------------------------------------------------------------

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            self.lines = {line["typ"]: line for line in await self.api.description()}
            devices = {d["sn"]: d for d in await self.api.devices()}
            hardware = {}
            for sn, dev in devices.items():
                if self.lines.get(dev["typ"], {}).get("sprzet"):
                    try:
                        hardware[sn] = await self.api.hardware(sn)
                    except TwfApiError as err:
                        _LOGGER.debug("Sprzęt %s niedostępny: %s", sn, err)
            self.hardware = hardware
        except ConfigEntryAuthFailed:
            raise
        except TwfApiError as err:
            raise UpdateFailed(str(err)) from err
        return devices

    def line_of(self, sn: str) -> dict[str, Any]:
        """Opis linii sztuki (pusty, gdy serwer nie zna typu)."""
        dev = (self.data or {}).get(sn) or {}
        return self.lines.get(dev.get("typ", ""), {})

    def text(self, sn: str, value: Any) -> Any:
        """Wartość kodu firmware dla człowieka (`teksty` linii); nieznana zostaje bez zmian."""
        return self.line_of(sn).get("teksty", {}).get(str(value), value)

    # --- nowe sztuki ----------------------------------------------------------

    @callback
    def async_add_new_device_listener(self, listener: Callable[[list[str]], None]) -> Callable[[], None]:
        """Platforma dostaje numery sztuk, które pojawiły się po starcie (nowe przypisanie, udostępnienie)."""
        self._new_device_listeners.append(listener)
        return lambda: self._new_device_listeners.remove(listener)

    @callback
    def _publish(self, devices: dict[str, dict[str, Any]]) -> None:
        fresh = [sn for sn in devices if sn not in self._known]
        self._known |= set(devices)
        self.async_set_updated_data(devices)
        if fresh:
            for listener in list(self._new_device_listeners):
                listener(fresh)

    # --- strumień -------------------------------------------------------------

    @callback
    def start_stream(self) -> None:
        """Uruchamia czytanie strumienia (zadanie w tle wpisu - kończy się z wpisem)."""
        self._known = set(self.data or {})
        self.config_entry.async_create_background_task(self.hass, self._run_stream(), f"{DOMAIN}_stream")

    async def _run_stream(self) -> None:
        delay = RECONNECT_MIN
        while True:
            try:
                async for event, eid, data in self.api.stream(self._last_id):
                    delay = RECONNECT_MIN
                    if eid:
                        self._last_id = eid
                    await self._handle(event, data)
            except ConfigEntryAuthFailed:
                self.config_entry.async_start_reauth(self.hass)
                return
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001 - strumień ma żyć dalej po każdym błędzie sieci
                _LOGGER.debug("Strumień zdarzeń przerwany: %s", err)
            await asyncio.sleep(delay)
            delay = min(delay * 2, RECONNECT_MAX)

    async def _handle(self, event: str, data: Any) -> None:
        if not isinstance(data, dict):
            return
        devices = dict(self.data or {})
        if event == "urzadzenia":
            self._publish({d["sn"]: d for d in data.get("urzadzenia", [])})
        elif event == "widok" and data.get("sn") in devices:
            devices[data["sn"]] = {**devices[data["sn"]], "widok": data.get("widok")}
            self._publish(devices)
        elif event == "zdarzenie":
            self.hass.bus.async_fire(EVENT_STREAM, data)
        elif event == "wynik":
            self.hass.bus.async_fire(EVENT_RESULT, data)
        elif event == "przeladuj":
            await self.async_request_refresh()
        elif event == "wyloguj":
            self.config_entry.async_start_reauth(self.hass)
        elif event == "brak_dostepu":
            await self.async_request_refresh()

    # --- komendy --------------------------------------------------------------

    async def async_command(self, sn: str, name: str, value: Any = None) -> None:
        """Wysyła komendę; odmowa bramy (offline, warunek stanu, zakres) to błąd z powodem po polsku."""
        reply = await self.api.command(sn, name, value)
        result = reply.get("wynik") or {}
        if result.get("status") == "odrzucono":
            raise HomeAssistantError(result.get("komunikat") or "Urządzenie odrzuciło komendę.")

    async def async_set_hardware(self, sn: str, key: str, value: Any) -> None:
        saved = await self.api.set_hardware(sn, key, value)
        self.hardware.setdefault(sn, {})[key] = saved
        self.async_update_listeners()
