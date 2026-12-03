"""Encje z opisu linii: stany, sterowanie, odmowy, aktualizacje ze strumienia."""
from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import DEVICE, SN, VIEW


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def entity_id(hass: HomeAssistant, domain: str, unique: str) -> str:
    found = er.async_get(hass).async_get_entity_id(domain, "termometrwifi", f"{SN}_{unique}")
    assert found, f"brak encji {domain} {unique}"
    return found


async def test_states(hass: HomeAssistant, entry: MockConfigEntry, api: dict) -> None:
    await setup(hass, entry)
    assert hass.states.get(entity_id(hass, "sensor", "pole_chamber")).state == "63.5"
    assert hass.states.get(entity_id(hass, "sensor", "pole_chamber")).attributes["unit_of_measurement"] == "°C"
    assert hass.states.get(entity_id(hass, "sensor", "pole_praca")).state == "Zatrzymana"  # tekst linii
    assert hass.states.get(entity_id(hass, "sensor", "stan_state")).state == "Ręczny"
    assert hass.states.get(entity_id(hass, "binary_sensor", "flaga_heater")).state == "on"
    assert hass.states.get(entity_id(hass, "binary_sensor", "flaga_ch1_alarm")).state == "off"
    assert hass.states.get(entity_id(hass, "binary_sensor", "lacznosc_presence")).state == "on"
    assert hass.states.get(entity_id(hass, "number", "nastawa_TDM")).state == "70.0"
    assert hass.states.get(entity_id(hass, "switch", "nastawa_LED")).state == "off"
    assert hass.states.get(entity_id(hass, "select", "nastawa_PROG")).state == "Ręczny"
    assert hass.states.get(entity_id(hass, "select", "nastawa_proces")).state == "Rektyfikacja"
    assert hass.states.get(entity_id(hass, "text", "nastawa_Czas")).state == "00:30"
    assert hass.states.get(entity_id(hass, "number", "sprzet_heater_kw")).state == "3.0"
    assert hass.states.get(entity_id(hass, "select", "sprzet_smoke_gen_type")).state == "a"


async def test_dangerous_actions_disabled_by_default(hass: HomeAssistant, entry: MockConfigEntry, api: dict) -> None:
    await setup(hass, entry)
    registry = er.async_get(hass)
    factory = registry.async_get(entity_id(hass, "button", "akcja_fabryczne"))
    assert factory.disabled_by is er.RegistryEntryDisabler.INTEGRATION  # reset fabryczny trzeba włączyć świadomie
    assert registry.async_get(entity_id(hass, "button", "akcja_reset")).entity_category.value == "config"
    assert registry.async_get(entity_id(hass, "button", "akcja_start")).disabled_by is None
    entity_id(hass, "button", "akcja_przedluz_15")  # akcja z listą treści = przycisk na każdą
    entity_id(hass, "button", "akcja_przedluz_30")


async def test_number_sends_command(hass: HomeAssistant, entry: MockConfigEntry, api: dict) -> None:
    await setup(hass, entry)
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id(hass, "number", "nastawa_TDM"), "value": 75}, blocking=True
    )
    api["command"].assert_awaited_with(SN, "TDM", 75)


async def test_switch_select_button_text_hardware(hass: HomeAssistant, entry: MockConfigEntry, api: dict) -> None:
    await setup(hass, entry)
    await hass.services.async_call("switch", "turn_on", {"entity_id": entity_id(hass, "switch", "nastawa_LED")}, blocking=True)
    api["command"].assert_awaited_with(SN, "LED", 1)
    await hass.services.async_call(
        "select", "select_option", {"entity_id": entity_id(hass, "select", "nastawa_proces"), "option": "Wznowienie"}, blocking=True
    )
    api["command"].assert_awaited_with(SN, "proces", 2)
    await hass.services.async_call(
        "select", "select_option", {"entity_id": entity_id(hass, "select", "nastawa_PROG"), "option": "SZYNKA"}, blocking=True
    )
    api["command"].assert_awaited_with(SN, "PROG", "SZYNKA")
    await hass.services.async_call("button", "press", {"entity_id": entity_id(hass, "button", "akcja_start")}, blocking=True)
    api["command"].assert_awaited_with(SN, "start", None)
    await hass.services.async_call("button", "press", {"entity_id": entity_id(hass, "button", "akcja_przedluz_30")}, blocking=True)
    api["command"].assert_awaited_with(SN, "przedluz", "30")
    await hass.services.async_call(
        "text", "set_value", {"entity_id": entity_id(hass, "text", "nastawa_Czas"), "value": "01:15"}, blocking=True
    )
    api["command"].assert_awaited_with(SN, "Czas", "01:15")
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id(hass, "number", "sprzet_heater_kw"), "value": 4.5}, blocking=True
    )
    api["set_hardware"].assert_awaited_with(SN, "heater_kw", 4.5)


async def test_rejected_command_raises_with_reason(hass: HomeAssistant, entry: MockConfigEntry, api: dict) -> None:
    api["command"].return_value = {"ok": False, "wynik": {"status": "odrzucono", "komunikat": "Zmiana tylko w trybie MANUAL."}}
    await setup(hass, entry)
    with pytest.raises(HomeAssistantError, match="tylko w trybie MANUAL"):
        await hass.services.async_call(
            "number", "set_value", {"entity_id": entity_id(hass, "number", "nastawa_TDM"), "value": 80}, blocking=True
        )


async def test_categories_from_description(hass: HomeAssistant, entry: MockConfigEntry, api: dict) -> None:
    await setup(hass, entry)
    registry = er.async_get(hass)
    cat = lambda dom, uid: registry.async_get(entity_id(hass, dom, uid)).entity_category  # noqa: E731
    assert cat("number", "nastawa_KTD").value == "config"  # kalibracja - konfiguracja, nie pulpit
    assert cat("number", "nastawa_TDM") is None  # cel komory zostaje na pulpicie
    assert cat("sensor", "pole_uptime_s").value == "diagnostic"
    assert cat("button", "akcja_autotune").value == "config"


async def test_two_state_hardware_is_switch(hass: HomeAssistant, entry: MockConfigEntry, api: dict) -> None:
    await setup(hass, entry)
    assert hass.states.get(entity_id(hass, "switch", "sprzet_insulated")).state == "on"
    assert er.async_get(hass).async_get_entity_id("number", "termometrwifi", f"{SN}_sprzet_insulated") is None
    await hass.services.async_call("switch", "turn_off", {"entity_id": entity_id(hass, "switch", "sprzet_insulated")}, blocking=True)
    api["set_hardware"].assert_awaited_with(SN, "insulated", 0)


async def test_answer_buttons_inactive_without_question(hass: HomeAssistant, entry: MockConfigEntry, api: dict) -> None:
    await setup(hass, entry)
    assert hass.states.get(entity_id(hass, "button", "akcja_odpowiedz_TAK")).state == "unavailable"


@pytest.mark.parametrize(
    "stream_events",
    [[("widok", "5-3", {"sn": SN, "widok": {**VIEW, "fields": {**VIEW["fields"], "pytanie": "plus30"}}})]],
)
async def test_answer_buttons_active_with_question(
    hass: HomeAssistant, entry: MockConfigEntry, api: dict, stream_events: list
) -> None:
    await setup(hass, entry)
    state = hass.states.get(entity_id(hass, "button", "akcja_odpowiedz_TAK"))
    assert state.state != "unavailable"
    await hass.services.async_call("button", "press", {"entity_id": state.entity_id}, blocking=True)
    api["command"].assert_awaited_with(SN, "odpowiedz", "TAK")


async def test_labels_for_action_values(hass: HomeAssistant, entry: MockConfigEntry, api: dict) -> None:
    await setup(hass, entry)
    assert hass.states.get(entity_id(hass, "button", "akcja_pauza_0")).attributes["friendly_name"].endswith("Wznów po pauzie")
    assert hass.states.get(entity_id(hass, "button", "akcja_pauza_1")).attributes["friendly_name"].endswith("Pauza")


async def test_confirm_alarm_is_single_button_unavailable_without_alarm(
    hass: HomeAssistant, entry: MockConfigEntry, api: dict
) -> None:
    await setup(hass, entry)
    assert hass.states.get(entity_id(hass, "button", "akcja_potwierdz")).state == "unavailable"  # alarm = 0
    assert er.async_get(hass).async_get_entity_id("button", "termometrwifi", f"{SN}_akcja_potwierdz_42") is None


@pytest.mark.parametrize(
    "stream_events",
    [[("widok", "5-2", {"sn": SN, "widok": {**VIEW, "fields": {**VIEW["fields"], "alarm": 42.0}}})]],
)
async def test_confirm_alarm_sends_active_code(
    hass: HomeAssistant, entry: MockConfigEntry, api: dict, stream_events: list
) -> None:
    await setup(hass, entry)
    button = entity_id(hass, "button", "akcja_potwierdz")
    assert hass.states.get(button).state != "unavailable"
    await hass.services.async_call("button", "press", {"entity_id": button}, blocking=True)
    api["command"].assert_awaited_with(SN, "potwierdz", "42")


@pytest.mark.parametrize(
    "stream_events",
    [[("widok", "5-1", {"sn": SN, "widok": {**VIEW, "fields": {**VIEW["fields"], "chamber": 71.0}}})]],
)
async def test_view_from_stream_updates_state(hass: HomeAssistant, entry: MockConfigEntry, api: dict, stream_events: list) -> None:
    await setup(hass, entry)
    assert hass.states.get(entity_id(hass, "sensor", "pole_chamber")).state == "71.0"


@pytest.mark.parametrize(
    "stream_events",
    [[("widok", None, {"sn": SN, "widok": {**VIEW, "presence": {"status": "offline"}}})]],
)
async def test_controls_unavailable_when_offline(hass: HomeAssistant, entry: MockConfigEntry, api: dict, stream_events: list) -> None:
    await setup(hass, entry)
    assert hass.states.get(entity_id(hass, "number", "nastawa_TDM")).state == "unavailable"
    # offline: odczyty też niedostępne (ostatnia wartość wprowadzałaby w błąd), tylko łączność mówi „off”
    assert hass.states.get(entity_id(hass, "sensor", "pole_chamber")).state == "unavailable"
    assert hass.states.get(entity_id(hass, "binary_sensor", "flaga_heater")).state == "unavailable"
    assert hass.states.get(entity_id(hass, "binary_sensor", "lacznosc_presence")).state == "off"


@pytest.mark.parametrize("stream_events", [[("urzadzenia", "1", {"urzadzenia": [DEVICE, {**DEVICE, "sn": "87654321"}]})]])
async def test_new_device_gets_entities(hass: HomeAssistant, entry: MockConfigEntry, api: dict, stream_events: list) -> None:
    await setup(hass, entry)
    found = er.async_get(hass).async_get_entity_id("sensor", "termometrwifi", "87654321_pole_chamber")
    assert found is not None
