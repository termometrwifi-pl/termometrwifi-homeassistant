"""Usługa `termometrwifi.set_load`: wsad trwającego przebiegu (masa, sztuki, rodzaj wyrobu, zdjęcie do analizy AI)."""
from __future__ import annotations

import base64
from pathlib import Path

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN
from .coordinator import TwfCoordinator

SERVICE_SET_LOAD = "set_load"
PHOTO_MAX_BYTES = 8 * 1024 * 1024

SET_LOAD_SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional("kg"): vol.All(vol.Coerce(float), vol.Range(min=0)),
        vol.Optional("pcs"): vol.All(vol.Coerce(int), vol.Range(min=0)),
        vol.Optional("categories"): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional("photo_path"): cv.string,
    }
)


def _coordinators(hass: HomeAssistant) -> list[TwfCoordinator]:
    return [e.runtime_data for e in hass.config_entries.async_entries(DOMAIN) if hasattr(e, "runtime_data")]


def _serial(hass: HomeAssistant, device_id: str) -> tuple[TwfCoordinator, str]:
    device = dr.async_get(hass).async_get(device_id)
    for domain, sn in device.identifiers if device else ():
        if domain == DOMAIN:
            for coordinator in _coordinators(hass):
                if sn in (coordinator.data or {}):
                    return coordinator, sn
    raise ServiceValidationError(f"Urządzenie {device_id} nie jest sztuką TermometrWifi")


async def _set_load(call: ServiceCall) -> None:
    hass = call.hass
    body: dict[str, object] = {}
    if "kg" in call.data:
        body["kg"] = call.data["kg"]
    if "pcs" in call.data:
        body["szt"] = call.data["pcs"]
    if "categories" in call.data:
        body["wyroby"] = call.data["categories"]
    if path := call.data.get("photo_path"):
        if not hass.config.is_allowed_path(path):
            raise ServiceValidationError(f"Ścieżka {path} nie jest dozwolona (allowlist_external_dirs)")
        data = await hass.async_add_executor_job(Path(path).read_bytes)
        if len(data) > PHOTO_MAX_BYTES:
            raise ServiceValidationError("Zdjęcie jest za duże (limit 8 MB)")
        body["zdjecie"] = base64.b64encode(data).decode()
    if not body:
        raise ServiceValidationError("Podaj masę, liczbę sztuk, rodzaj wyrobu albo zdjęcie")
    for device_id in call.data["device_id"]:
        coordinator, sn = _serial(hass, device_id)
        await coordinator.api.set_load(sn, body)


def async_setup_services(hass: HomeAssistant) -> None:
    hass.services.async_register(DOMAIN, SERVICE_SET_LOAD, _set_load, schema=SET_LOAD_SCHEMA)
