"""Przyciski: akcje sztuki (start, stop, następna faza, restart, reset...).

Akcja z listą treści = przycisk na każdą treść, z nazwą z opisu linii („Pauza”, „Wznów po pauzie”). Akcja z treścią
z pola (potwierdzenie alarmu) = jeden przycisk, aktywny tylko, gdy pole ma dozwoloną treść (trwa alarm do potwierdzenia).
"""
from __future__ import annotations

from typing import Any

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import TwfConfigEntry, TwfCoordinator
from .entity import TwfEntity, entity_category, level_default_enabled, setup_platform


class TwfActionButton(TwfEntity, ButtonEntity):
    """Jedna akcja; `payload` None = treść stała w opisie linii albo z pola (`z_pola`), inaczej wybrana z listy."""

    requires_presence = True

    def __init__(self, coordinator: TwfCoordinator, sn: str, action: dict[str, Any], payload: str | None) -> None:
        self._action_data = action
        self._from_field: str | None = action.get("z_pola")
        key = action["klucz"] if payload is None else f"{action['klucz']}_{payload}"
        label = action.get("nazwa")
        if payload is not None:
            label = (action.get("etykiety") or {}).get(payload) or (
                f"{label}: {coordinator.text(sn, payload)}" if label else None
            )
        super().__init__(coordinator, sn, "akcja", key, label)
        self._action = action["klucz"]
        self._payload = payload
        level = action.get("poziom")
        self._attr_entity_category = entity_category(action)
        self._when_field: str | None = action.get("gdy_pole")
        self._attr_entity_registry_enabled_default = bool(label) and level_default_enabled(level)
        if action["klucz"] == "reset":
            self._attr_device_class = ButtonDeviceClass.RESTART

    def _live_payload(self) -> str | None:
        """Treść z pola widoku, jeśli jest dozwolona dla akcji (np. kod trwającego alarmu); inaczej None."""
        value = (self.view.get("fields") or {}).get(self._from_field)
        if isinstance(value, float) and value.is_integer():
            value = int(value)  # JSON podaje kod jako 42.0
        text = None if value is None else str(value)
        return text if text in (self._action_data.get("wartosci") or []) else None

    @property
    def available(self) -> bool:
        if not super().available:
            return False
        if self._from_field:
            return self._live_payload() is not None
        if self._when_field:  # np. odpowiedź tak/nie tylko, gdy wędzarnia o coś pyta
            return (self.view.get("fields") or {}).get(self._when_field) is not None
        return True

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Treść pytania wędzarni przy przyciskach odpowiedzi - widać, na co się odpowiada."""
        if not self._when_field:
            return None
        value = (self.view.get("fields") or {}).get(self._when_field)
        return None if value is None else {"pytanie": self.coordinator.text(self.sn, value)}

    async def async_press(self) -> None:
        payload = self._payload
        if self._from_field:
            payload = self._live_payload()
            if payload is None:
                raise HomeAssistantError("Nie ma alarmu do potwierdzenia.")
        await self.coordinator.async_command(self.sn, self._action, payload)


def build(coordinator: TwfCoordinator, sn: str) -> list[TwfEntity]:
    entities: list[TwfEntity] = []
    for action in coordinator.line_of(sn).get("akcje", []):
        if action.get("z_pola"):
            entities.append(TwfActionButton(coordinator, sn, action, None))
            continue
        for payload in action.get("wartosci") or [None]:
            entities.append(TwfActionButton(coordinator, sn, action, payload))
    return entities


async def async_setup_entry(hass: HomeAssistant, entry: TwfConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    setup_platform(entry, async_add_entities, build)
