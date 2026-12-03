"""Sensory binarne: pola typu flaga (grzałka, alarm kanału...) i łączność sztuki."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import TwfConfigEntry, TwfCoordinator
from .entity import TwfEntity, setup_platform


class TwfFlagSensor(TwfEntity, BinarySensorEntity):
    """Pole widoku o rodzaju flaga; brak odczytu = nieznany."""

    def __init__(self, coordinator: TwfCoordinator, sn: str, field: dict[str, Any]) -> None:
        super().__init__(coordinator, sn, "flaga", field["klucz"], field.get("nazwa"))
        self._attr_entity_registry_enabled_default = bool(field.get("nazwa"))
        if "alarm" in field["klucz"]:
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM
        if field.get("kategoria") == "diagnostyka":
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self) -> bool | None:
        value = (self.view.get("fields") or {}).get(self.key)
        return value if isinstance(value, bool) else None


class TwfConnectivity(TwfEntity, BinarySensorEntity):
    """Łączność sztuki z serwerem: online, przez tablet albo w zasięgu = włączona."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    requires_presence = False  # pokazuje właśnie brak łączności

    def __init__(self, coordinator: TwfCoordinator, sn: str) -> None:
        super().__init__(coordinator, sn, "lacznosc", "presence", "Łączność")

    @property
    def is_on(self) -> bool:
        return self.reachable


def build(coordinator: TwfCoordinator, sn: str) -> list[TwfEntity]:
    line = coordinator.line_of(sn)
    flags = [TwfFlagSensor(coordinator, sn, f) for f in line.get("pola", []) if f["rodzaj"] == "flaga"]
    return [*flags, TwfConnectivity(coordinator, sn)]


async def async_setup_entry(hass: HomeAssistant, entry: TwfConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    setup_platform(entry, async_add_entities, build)
