"""Czyste funkcje: parser SSE i przeliczenie jednostek pogody."""
from __future__ import annotations

from collections.abc import AsyncIterator

from homeassistant.core import State

from custom_components.termometrwifi.api import parse_sse
from custom_components.termometrwifi.const import CONF_WEATHER_PRESSURE, CONF_WEATHER_TEMP, CONF_WEATHER_WIND
from custom_components.termometrwifi.weather import FIELDS, read_state


async def chunks(*lines: str) -> AsyncIterator[bytes]:
    for line in lines:
        yield line.encode()


async def collect(*lines: str) -> list:
    return [item async for item in parse_sse(chunks(*lines))]


async def test_parse_sse_events_ids_and_comments() -> None:
    out = await collect(
        ": keepalive\n", "\n",
        "event: widok\n", "id: 7-1\n", 'data: {"sn": "1"}\n', "\n",
        "event: przeladuj\n", "data: {}\n", "\n",
        "id: 9\n", "data: {broken\n", "\n",  # uszkodzone dane pomijane, strumień idzie dalej
        "data: [1]\n", "\n",
    )
    assert out == [("widok", "7-1", {"sn": "1"}), ("przeladuj", "7-1", {}), ("message", "9", [1])]


async def test_parse_sse_multiline_data() -> None:
    out = await collect("event: x\n", 'data: {"a":\n', "data: 1}\n", "\n")
    assert out == [("x", None, {"a": 1})]


def test_weather_unit_conversion() -> None:
    temp = FIELDS[CONF_WEATHER_TEMP][1]
    wind = FIELDS[CONF_WEATHER_WIND][1]
    pressure = FIELDS[CONF_WEATHER_PRESSURE][1]
    assert read_state(State("sensor.t", "50", {"unit_of_measurement": "°F"}), temp) == 10.0
    assert read_state(State("sensor.w", "10", {"unit_of_measurement": "m/s"}), wind) == 36.0
    assert read_state(State("sensor.p", "101.3", {"unit_of_measurement": "kPa"}), pressure) == 1013.0
    assert read_state(State("sensor.t", "unavailable", {"unit_of_measurement": "°C"}), temp) is None
    assert read_state(State("sensor.t", "5", {"unit_of_measurement": "furlongs"}), temp) is None  # nieznana jednostka
    assert read_state(None, temp) is None
