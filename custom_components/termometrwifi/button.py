"""Przyciski: akcje sztuki (start, stop, następna faza, restart, reset...). Akcja z listą treści = przycisk na każdą."""
from __future__ import annotations

from typing import Any

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import TwfConfigEntry, TwfCoordinator
from .entity import TwfEntity, level_category, level_default_enabled, setup_platform


class TwfActionButton(TwfEntity, ButtonEntity):
    """Jedna akcja; `payload` None = treść stała w opisie linii, inaczej wybrana wartość z listy."""

    requires_presence = True

    def __init__(self, coordinator: TwfCoordinator, sn: str, action: dict[str, Any], payload: str | None) -> None:
        key = action["klucz"] if payload is None else f"{action['klucz']}_{payload}"
        label = action.get("nazwa")
        if label and payload is not None:
            label = f"{label}: {coordinator.text(sn, payload)}"
        super().__init__(coordinator, sn, "akcja", key, label)
        self._action = action["klucz"]
        self._payload = payload
        level = action.get("poziom")
        self._attr_entity_category = level_category(level)
        self._attr_entity_registry_enabled_default = bool(label) and level_default_enabled(level)
        if action["klucz"] == "reset":
            self._attr_device_class = ButtonDeviceClass.RESTART

    async def async_press(self) -> None:
        await self.coordinator.async_command(self.sn, self._action, self._payload)


def build(coordinator: TwfCoordinator, sn: str) -> list[TwfEntity]:
    entities: list[TwfEntity] = []
    for action in coordinator.line_of(sn).get("akcje", []):
        for payload in action.get("wartosci") or [None]:
            entities.append(TwfActionButton(coordinator, sn, action, payload))
    return entities


async def async_setup_entry(hass: HomeAssistant, entry: TwfConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    setup_platform(entry, async_add_entities, build)
