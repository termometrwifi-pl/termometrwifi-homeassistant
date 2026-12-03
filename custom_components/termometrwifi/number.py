"""Liczby: nastawy sztuki (cele temperatur, moc wyjść, progi alarmów, kalibracje) i parametry sprzętu."""
from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import TwfConfigEntry, TwfCoordinator
from .entity import TwfEntity, entity_category, is_toggle_hardware, level_default_enabled, setup_platform

NO_LIMIT = 1_000_000  # nastawa bez granicy w opisie linii (np. czasy programu własnego)


def step_for(unit: str | None) -> float:
    """Krok pola wpisywania wg jednostki: stopnie co 0,5, kilowaty co 0,1, reszta całkowita."""
    return {"°C": 0.5, "kW": 0.1}.get(unit or "", 1)


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class TwfSettingNumber(TwfEntity, NumberEntity):
    """Nastawa o rodzaju liczba (komenda bramy o tej samej nazwie)."""

    requires_presence = True

    def __init__(self, coordinator: TwfCoordinator, sn: str, setting: dict[str, Any]) -> None:
        super().__init__(coordinator, sn, "nastawa", setting["klucz"], setting.get("nazwa"))
        level = setting.get("poziom")
        self._attr_entity_category = entity_category(setting)
        self._attr_entity_registry_enabled_default = bool(setting.get("nazwa")) and level_default_enabled(level)
        unit = setting.get("jednostka") or None
        self._attr_native_unit_of_measurement = unit
        self._attr_native_min_value = setting["min"] if setting.get("min") is not None else -NO_LIMIT
        self._attr_native_max_value = setting["max"] if setting.get("max") is not None else NO_LIMIT
        self._attr_native_step = step_for(unit)
        self._attr_mode = NumberMode.BOX

    @property
    def native_value(self) -> float | None:
        value = (self.view.get("settings") or {}).get(self.key)
        return float(value) if is_number(value) else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_command(self.sn, self.key, int(value) if float(value).is_integer() else value)


class TwfHardwareNumber(TwfEntity, NumberEntity):
    """Parametr sprzętu ustawiany przez klienta (moc grzałki, objętość komory); nieustawiony = nieznany."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator: TwfCoordinator, sn: str, item: dict[str, Any]) -> None:
        super().__init__(coordinator, sn, "sprzet", item["klucz"], item.get("nazwa"))
        unit = item.get("jednostka") or None
        self._attr_native_unit_of_measurement = unit
        self._attr_native_min_value = item["min"] if item.get("min") is not None else 0
        self._attr_native_max_value = item["max"] if item.get("max") is not None else NO_LIMIT
        self._attr_native_step = item.get("krok") or 0.01

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.hardware.get(self.sn, {}).get(self.key)
        return float(value) if is_number(value) else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_hardware(self.sn, self.key, value)


def build(coordinator: TwfCoordinator, sn: str) -> list[TwfEntity]:
    line = coordinator.line_of(sn)
    entities: list[TwfEntity] = [
        TwfSettingNumber(coordinator, sn, s) for s in line.get("nastawy", []) if s["rodzaj"] == "liczba"
    ]
    entities += [
        TwfHardwareNumber(coordinator, sn, h)
        for h in line.get("sprzet", [])
        if not h.get("wybor") and not is_toggle_hardware(h)
    ]
    return entities


async def async_setup_entry(hass: HomeAssistant, entry: TwfConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    setup_platform(entry, async_add_entities, build)
