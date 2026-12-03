"""Listy wyboru: nastawy z listą wartości (typ procesu, program), parametry sprzętu z wyborem."""
from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import TwfConfigEntry, TwfCoordinator
from .entity import TwfEntity, entity_category, level_default_enabled, setup_platform


def raw(value: Any) -> Any:
    """Liczba całkowita z JSON-a bez końcówki .0 (klucz tekstów linii to „1”, nie „1.0”)."""
    return int(value) if isinstance(value, float) and value.is_integer() else value


class TwfSettingSelect(TwfEntity, SelectEntity):
    """Nastawa z zamkniętą listą: `wartosci` (liczby) albo `opcje` (teksty, np. program wędzarni)."""

    requires_presence = True

    def __init__(self, coordinator: TwfCoordinator, sn: str, setting: dict[str, Any]) -> None:
        super().__init__(coordinator, sn, "nastawa", setting["klucz"], setting.get("nazwa"))
        level = setting.get("poziom")
        self._attr_entity_category = entity_category(setting)
        self._attr_entity_registry_enabled_default = bool(setting.get("nazwa")) and level_default_enabled(level)
        self._raw = [raw(v) for v in (setting.get("wartosci") or setting.get("opcje") or [])]

    def _label(self, value: Any) -> str:
        return str(self.coordinator.text(self.sn, value))

    @property
    def options(self) -> list[str]:
        return [self._label(v) for v in self._raw]

    @property
    def current_option(self) -> str | None:
        value = raw((self.view.get("settings") or {}).get(self.key))
        return self._label(value) if value in self._raw else None

    async def async_select_option(self, option: str) -> None:
        for value in self._raw:
            if self._label(value) == option:
                await self.coordinator.async_command(self.sn, self.key, value)
                return


class TwfHardwareSelect(TwfEntity, SelectEntity):
    """Parametr sprzętu z listą (np. typ dymogeneratora)."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: TwfCoordinator, sn: str, item: dict[str, Any]) -> None:
        super().__init__(coordinator, sn, "sprzet", item["klucz"], item.get("nazwa"))
        self._attr_options = list(item["wybor"])

    @property
    def current_option(self) -> str | None:
        value = self.coordinator.hardware.get(self.sn, {}).get(self.key)
        return value if value in self._attr_options else None

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set_hardware(self.sn, self.key, option)


def build(coordinator: TwfCoordinator, sn: str) -> list[TwfEntity]:
    line = coordinator.line_of(sn)
    entities: list[TwfEntity] = [
        TwfSettingSelect(coordinator, sn, s)
        for s in line.get("nastawy", [])
        if s["rodzaj"] == "lista" or (s["rodzaj"] == "tekst" and s.get("opcje"))
    ]
    entities += [TwfHardwareSelect(coordinator, sn, h) for h in line.get("sprzet", []) if h.get("wybor")]
    return entities


async def async_setup_entry(hass: HomeAssistant, entry: TwfConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    setup_platform(entry, async_add_entities, build)
