"""Wspólne dane testów: opis linii i sztuka w kształcie odpowiedzi zaplecza Go (`/api/ha/opis`, `/brama/urzadzenia`)."""
from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Generator
from copy import deepcopy
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.termometrwifi.api import TwfApi
from custom_components.termometrwifi.const import DOMAIN

pytest_plugins = "pytest_homeassistant_custom_component"

SN = "12345678"

LINE = {
    "typ": "wedzarnia-2",
    "nazwa": "Wędzarnia",
    "pola": [
        {"klucz": "chamber", "nazwa": "Komora", "jednostka": "°C", "rodzaj": "liczba"},
        {"klucz": "heater", "nazwa": "Grzałka", "rodzaj": "flaga"},
        {"klucz": "ch1_alarm", "nazwa": "Alarm kanału 1", "rodzaj": "flaga"},
        {"klucz": "praca", "nazwa": "Stan pracy", "rodzaj": "lista", "wartosci": ["koniec", "praca", "stop"]},
        {"klucz": "rssi", "nazwa": "Sygnał WiFi", "jednostka": "dBm", "rodzaj": "liczba"},
        {"klucz": "alarm", "nazwa": "Kod alarmu", "rodzaj": "liczba"},
        {"klucz": "pytanie", "nazwa": "Pytanie wędzarni", "rodzaj": "lista", "wartosci": ["plus30"]},
        {"klucz": "uptime_s", "nazwa": "Czas pracy wędzarni", "jednostka": "s", "rodzaj": "liczba", "kategoria": "diagnostyka"},
    ],
    "nastawy": [
        {"klucz": "TDM", "nazwa": "Cel komory", "jednostka": "°C", "rodzaj": "liczba", "min": 0, "max": 100,
         "poziom": "sterowanie"},
        {"klucz": "LED", "nazwa": "Światło", "rodzaj": "wl_wyl", "poziom": "sterowanie"},
        {"klucz": "PROG", "nazwa": "Program", "rodzaj": "tekst", "opcje": ["MANUAL", "SZYNKA"], "poziom": "sterowanie"},
        {"klucz": "proces", "nazwa": "Typ procesu", "rodzaj": "lista", "wartosci": [1, 2], "poziom": "sterowanie"},
        {"klucz": "Czas", "nazwa": "Timer", "rodzaj": "tekst", "poziom": "sterowanie"},
        {"klucz": "KTD", "nazwa": "Kalibracja komory", "jednostka": "°C", "rodzaj": "liczba", "min": -10, "max": 10,
         "poziom": "sterowanie", "kategoria": "konfiguracja"},
        {"klucz": "lang", "nazwa": "Język ekranu", "rodzaj": "tekst", "opcje": ["PL", "EN"], "poziom": "restart"},
    ],
    "akcje": [
        {"klucz": "start", "nazwa": "Start", "poziom": "sterowanie"},
        {"klucz": "przedluz", "nazwa": "Przedłuż", "wartosci": ["15", "30"], "poziom": "sterowanie"},
        {"klucz": "potwierdz", "nazwa": "Potwierdź alarm", "wartosci": ["40", "42"], "z_pola": "alarm",
         "poziom": "sterowanie"},
        {"klucz": "odpowiedz", "nazwa": "Odpowiedź", "wartosci": ["TAK", "NIE"], "gdy_pole": "pytanie",
         "etykiety": {"TAK": "Odpowiedz: tak", "NIE": "Odpowiedz: nie"}, "poziom": "sterowanie"},
        {"klucz": "autotune", "nazwa": "Strojenie PID", "kategoria": "konfiguracja", "poziom": "sterowanie"},
        {"klucz": "pauza", "nazwa": "Pauza", "wartosci": ["0", "1"], "poziom": "sterowanie",
         "etykiety": {"1": "Pauza", "0": "Wznów po pauzie"}},
        {"klucz": "reset", "nazwa": "Restart urządzenia", "poziom": "restart"},
        {"klucz": "fabryczne", "nazwa": "Reset fabryczny", "poziom": "niszczaca"},
    ],
    "sprzet": [
        {"klucz": "heater_kw", "nazwa": "Moc grzałki", "jednostka": "kW", "min": 0, "max": 20},
        {"klucz": "smoke_gen_type", "nazwa": "Typ dymogeneratora", "wybor": ["a", "b"]},
        {"klucz": "insulated", "nazwa": "Izolacja termiczna", "min": 0, "max": 1, "krok": 1},
    ],
    "teksty": {"stop": "Zatrzymana", "praca": "Praca", "MANUAL": "Ręczny", "1": "Rektyfikacja", "2": "Wznowienie"},
}

VIEW = {
    "type": "wedzarnia-2",
    "presence": {"status": "online"},
    "fw": "2.2.21",
    "state": "MANUAL",
    "fields": {"chamber": 63.5, "heater": True, "ch1_alarm": False, "praca": "stop", "rssi": -61, "alarm": 0, "pytanie": None,
               "uptime_s": 120},
    "settings": {"TDM": 70, "LED": False, "PROG": "MANUAL", "proces": 1, "Czas": "00:30", "lang": "PL"},
}

DEVICE = {"sn": SN, "nazwa": "Moja wędzarnia", "typ": "wedzarnia-2", "rola": "wlasciciel", "widok": VIEW}

TOKEN = {
    "access_token": "t", "refresh_token": "t", "token_type": "Bearer", "expires_in": 86400,
    "expires_at": time.time() + 86400, "konto": 7,
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Pozwala ładować integracje z `custom_components` repozytorium."""


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, unique_id="7", data={"auth_implementation": DOMAIN, "token": deepcopy(TOKEN)})


@pytest.fixture
def stream_events() -> list[tuple[str, str | None, Any]]:
    """Zdarzenia, które sztuczny strumień poda zaraz po starcie (potem czeka bez końca)."""
    return []


@pytest.fixture
def api(stream_events: list[tuple[str, str | None, Any]]) -> Generator[dict[str, AsyncMock], None, None]:
    """Podmienia wywołania zaplecza; zwraca atrapy, żeby testy mogły sprawdzać komendy."""

    async def fake_stream(self: TwfApi, last_id: str | None) -> AsyncIterator[tuple[str, str | None, Any]]:
        for item in stream_events:
            yield item
        await asyncio.sleep(3600)

    mocks = {
        "description": AsyncMock(return_value=[deepcopy(LINE)]),
        "devices": AsyncMock(return_value=[deepcopy(DEVICE)]),
        "hardware": AsyncMock(return_value={"heater_kw": 3.0, "smoke_gen_type": "a", "insulated": 1}),
        "command": AsyncMock(return_value={"ok": True, "wynik": {"status": "wykonano"}}),
        "set_hardware": AsyncMock(return_value=4.5),
        "post_weather": AsyncMock(return_value=1),
        "set_load": AsyncMock(return_value={"ok": True}),
    }
    patches = [patch.object(TwfApi, name, new=mock) for name, mock in mocks.items()]
    patches.append(patch.object(TwfApi, "stream", new=fake_stream))
    for p in patches:
        p.start()
    yield mocks
    for p in patches:
        p.stop()
