"""Pola tekstowe: nastawy tekstowe bez zamkniętej listy (nazwa kanału, timer HH:MM, język)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.text import TextEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import TwfConfigEntry, TwfCoordinator
from .entity import TwfEntity, entity_category, level_default_enabled, setup_platform


class TwfSettingText(TwfEntity, TextEntity):
    """Nastawa tekstowa; długość i format sprawdza brama (odmowa wraca do użytkownika z powodem)."""

    requires_presence = True
    _attr_native_min = 0
    _attr_native_max = 64

    def __init__(self, coordinator: TwfCoordinator, sn: str, setting: dict[str, Any]) -> None:
        super().__init__(coordinator, sn, "nastawa", setting["klucz"], setting.get("nazwa"))
        level = setting.get("poziom")
        self._attr_entity_category = entity_category(setting)
        self._attr_entity_registry_enabled_default = bool(setting.get("nazwa")) and level_default_enabled(level)

    @property
    def native_value(self) -> str | None:
        value = (self.view.get("settings") or {}).get(self.key)
        return None if value is None else str(value)

    async def async_set_value(self, value: str) -> None:
        await self.coordinator.async_command(self.sn, self.key, value)


def build(coordinator: TwfCoordinator, sn: str) -> list[TwfEntity]:
    return [
        TwfSettingText(coordinator, sn, s)
        for s in coordinator.line_of(sn).get("nastawy", [])
        if s["rodzaj"] == "tekst" and not s.get("opcje")
    ]


async def async_setup_entry(hass: HomeAssistant, entry: TwfConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    setup_platform(entry, async_add_entities, build)
