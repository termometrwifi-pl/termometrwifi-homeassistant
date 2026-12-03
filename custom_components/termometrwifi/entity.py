"""Wspólna baza encji: urządzenie, dostępność, widok sztuki."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, LEVEL_CONTROL, LEVEL_DESTRUCTIVE, MANUFACTURER, PRESENCE_REACHABLE
from .coordinator import TwfConfigEntry, TwfCoordinator


class TwfEntity(CoordinatorEntity[TwfCoordinator]):
    """Encja jednej pozycji opisu linii (pole, nastawa, akcja, sprzęt) jednej sztuki."""

    _attr_has_entity_name = True
    # Odczyty i sterowanie są dostępne tylko, gdy sztuka jest osiągalna: ostatnia znana wartość offline wprowadza w błąd
    # (komora „78 °C” przy wyłączonej wędzarni). Wyjątek: łączność i wersja firmware (requires_presence = False).
    requires_presence = True

    def __init__(self, coordinator: TwfCoordinator, sn: str, kind: str, key: str, name: str | None) -> None:
        super().__init__(coordinator)
        self.sn = sn
        self.key = key
        self._attr_unique_id = f"{sn}_{kind}_{key}"
        self._attr_name = name or key

    @property
    def device(self) -> dict[str, Any]:
        return (self.coordinator.data or {}).get(self.sn) or {}

    @property
    def view(self) -> dict[str, Any]:
        return self.device.get("widok") or {}

    @property
    def device_info(self) -> DeviceInfo:
        dev = self.device
        line = self.coordinator.line_of(self.sn)
        return DeviceInfo(
            identifiers={(DOMAIN, self.sn)},
            name=dev.get("nazwa") or f"{line.get('nazwa', 'TermometrWifi')} {self.sn}",
            manufacturer=MANUFACTURER,
            model=line.get("nazwa") or dev.get("typ"),
            serial_number=self.sn,
            sw_version=self.view.get("fw") or None,
        )

    @property
    def reachable(self) -> bool:
        return (self.view.get("presence") or {}).get("status") in PRESENCE_REACHABLE

    @property
    def available(self) -> bool:
        if not super().available or self.sn not in (self.coordinator.data or {}):
            return False
        return self.reachable if self.requires_presence else True


def level_category(level: str | None) -> EntityCategory | None:
    """Restart i resety to konfiguracja, nie sterowanie na pulpicie."""
    return None if level in (None, LEVEL_CONTROL) else EntityCategory.CONFIG


def entity_category(item: dict[str, Any]) -> EntityCategory | None:
    """Kategoria z opisu linii (`kategoria`: konfiguracja / diagnostyka); bez niej wg poziomu komendy."""
    match item.get("kategoria"):
        case "konfiguracja":
            return EntityCategory.CONFIG
        case "diagnostyka":
            return EntityCategory.DIAGNOSTIC
    return level_category(item.get("poziom"))


def is_toggle_hardware(item: dict[str, Any]) -> bool:
    """Parametr sprzętu 0/1 (np. izolacja termiczna) to przełącznik, nie liczba."""
    return not item.get("wybor") and item.get("min") == 0 and item.get("max") == 1 and item.get("krok") == 1


def level_default_enabled(level: str | None) -> bool:
    """Reset WiFi i fabryczny (niszczące) są domyślnie wyłączone w rejestrze encji."""
    return level != LEVEL_DESTRUCTIVE


def setup_platform(
    entry: TwfConfigEntry,
    async_add_entities: AddEntitiesCallback,
    build: Callable[[TwfCoordinator, str], list[TwfEntity]],
) -> None:
    """Dodaje encje obecnych sztuk i tych, które pojawią się później."""
    coordinator = entry.runtime_data

    @callback
    def add(serials: list[str]) -> None:
        entities: list[TwfEntity] = []
        for sn in serials:
            entities.extend(build(coordinator, sn))
        if entities:
            async_add_entities(entities)

    add(list(coordinator.data or {}))
    entry.async_on_unload(coordinator.async_add_new_device_listener(add))
