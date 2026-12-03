"""Sensory: pola widoku sztuki (liczby, listy, teksty), stan procesu i wersja firmware."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import TwfConfigEntry, TwfCoordinator
from .entity import TwfEntity, setup_platform

# Jednostka z opisu linii → klasa urządzenia HA (tylko tam, gdzie jednostka jest pewna).
UNIT_CLASS = {
    "°C": SensorDeviceClass.TEMPERATURE,
    "W": SensorDeviceClass.POWER,
    "kW": SensorDeviceClass.POWER,
    "V": SensorDeviceClass.VOLTAGE,
    "hPa": SensorDeviceClass.PRESSURE,
    "dBm": SensorDeviceClass.SIGNAL_STRENGTH,
    "s": SensorDeviceClass.DURATION,
    "min": SensorDeviceClass.DURATION,
}
DIAGNOSTIC_KEYS = {"rssi"}


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class TwfFieldSensor(TwfEntity, SensorEntity):
    """Pole widoku o rodzaju liczba, lista albo tekst."""

    def __init__(self, coordinator: TwfCoordinator, sn: str, field: dict[str, Any]) -> None:
        super().__init__(coordinator, sn, "pole", field["klucz"], field.get("nazwa"))
        self._kind = field["rodzaj"]
        self._attr_entity_registry_enabled_default = bool(field.get("nazwa"))
        if field["klucz"] in DIAGNOSTIC_KEYS or field.get("kategoria") == "diagnostyka":
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if self._kind == "liczba":
            unit = field.get("jednostka") or None
            self._attr_native_unit_of_measurement = unit
            self._attr_device_class = UNIT_CLASS.get(unit or "")
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> float | str | None:
        value = (self.view.get("fields") or {}).get(self.key)
        if value is None:
            return None
        if self._kind == "liczba":
            return value if is_number(value) else None  # słowo zamiast liczby („LOW”) = brak odczytu
        return str(self.coordinator.text(self.sn, value))


class TwfProcessSensor(TwfEntity, SensorEntity):
    """Stan procesu linii (program wędzarni, faza kolumny) - `state` widoku."""

    def __init__(self, coordinator: TwfCoordinator, sn: str) -> None:
        super().__init__(coordinator, sn, "stan", "state", "Stan procesu")

    @property
    def native_value(self) -> str | None:
        value = self.view.get("state")
        return None if value in (None, "") else str(self.coordinator.text(self.sn, value))


class TwfFirmwareSensor(TwfEntity, SensorEntity):
    """Wersja firmware sztuki."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    requires_presence = False  # wersja jest znana także offline

    def __init__(self, coordinator: TwfCoordinator, sn: str) -> None:
        super().__init__(coordinator, sn, "wersja", "fw", "Wersja firmware")

    @property
    def native_value(self) -> str | None:
        return self.view.get("fw") or None


def build(coordinator: TwfCoordinator, sn: str) -> list[TwfEntity]:
    line = coordinator.line_of(sn)
    entities: list[TwfEntity] = [
        TwfFieldSensor(coordinator, sn, f) for f in line.get("pola", []) if f["rodzaj"] != "flaga"
    ]
    return [*entities, TwfProcessSensor(coordinator, sn), TwfFirmwareSensor(coordinator, sn)]


async def async_setup_entry(hass: HomeAssistant, entry: TwfConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    setup_platform(entry, async_add_entities, build)
