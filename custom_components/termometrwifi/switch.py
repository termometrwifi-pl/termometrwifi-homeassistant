"""Przełączniki: nastawy włącz/wyłącz (światło, tryby, opcje sterownika)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import TwfConfigEntry, TwfCoordinator
from .entity import TwfEntity, level_category, level_default_enabled, setup_platform


class TwfSettingSwitch(TwfEntity, SwitchEntity):
    """Nastawa o rodzaju wl_wyl: komenda 1 albo 0."""

    requires_presence = True

    def __init__(self, coordinator: TwfCoordinator, sn: str, setting: dict[str, Any]) -> None:
        super().__init__(coordinator, sn, "nastawa", setting["klucz"], setting.get("nazwa"))
        level = setting.get("poziom")
        self._attr_entity_category = level_category(level)
        self._attr_entity_registry_enabled_default = bool(setting.get("nazwa")) and level_default_enabled(level)

    @property
    def is_on(self) -> bool | None:
        value = (self.view.get("settings") or {}).get(self.key)
        if isinstance(value, bool):
            return value
        return {0: False, 1: True}.get(value) if isinstance(value, (int, float)) else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_command(self.sn, self.key, 1)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_command(self.sn, self.key, 0)


def build(coordinator: TwfCoordinator, sn: str) -> list[TwfEntity]:
    return [
        TwfSettingSwitch(coordinator, sn, s) for s in coordinator.line_of(sn).get("nastawy", []) if s["rodzaj"] == "wl_wyl"
    ]


async def async_setup_entry(hass: HomeAssistant, entry: TwfConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    setup_platform(entry, async_add_entities, build)
