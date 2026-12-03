"""Klient zaplecza TermometrWifi: REST przez sesję OAuth2 i strumień zdarzeń SSE bramy."""
from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from typing import Any

import aiohttp
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.config_entry_oauth2_flow import OAuth2Session

from .const import BASE_URL

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)
# Brama wysyła komentarz podtrzymujący co 30 s - cisza dłuższa niż 90 s = zerwane połączenie.
STREAM_TIMEOUT = aiohttp.ClientTimeout(total=None, sock_connect=15, sock_read=90)


class TwfApiError(HomeAssistantError):
    """Błąd zaplecza (nie autoryzacji)."""


async def parse_sse(lines: AsyncIterator[bytes]) -> AsyncIterator[tuple[str, str | None, Any]]:
    """Dzieli strumień SSE na zdarzenia (nazwa, id, dane JSON). Komentarze podtrzymujące pomija."""
    event, eid, data = "message", None, []
    async for raw in lines:
        line = raw.decode("utf-8", "replace").rstrip("\r\n")
        if line == "":
            if data:
                text = "\n".join(data)
                try:
                    yield event, eid, json.loads(text)
                except ValueError:
                    _LOGGER.debug("SSE: pominięto niepoprawne dane zdarzenia %s", event)
            event, data = "message", []
            continue
        if line.startswith(":"):
            continue
        field, _, value = line.partition(":")
        value = value[1:] if value.startswith(" ") else value
        if field == "event":
            event = value
        elif field == "data":
            data.append(value)
        elif field == "id":
            eid = value


class TwfApi:
    """Wywołania zaplecza z żetonem sesji HA (odświeżanym przez OAuth2Session)."""

    def __init__(self, session: OAuth2Session) -> None:
        self._session = session

    async def _request(self, method: str, path: str, **kwargs: Any) -> aiohttp.ClientResponse:
        # Zapytania zmieniające brama przyjmuje tylko z Origin adresu APP (ochrona przed obcymi stronami).
        headers = {"Origin": BASE_URL, **kwargs.pop("headers", {})}
        kwargs.setdefault("timeout", REQUEST_TIMEOUT)
        try:
            resp = await self._session.async_request(method, f"{BASE_URL}{path}", headers=headers, **kwargs)
        except aiohttp.ClientResponseError as err:
            # Odświeżenie żetonu odrzucone (sesja odpięta, hasło zmienione) - trzeba połączyć od nowa.
            if err.status in (400, 401, 403):
                raise ConfigEntryAuthFailed("Sesja TermometrWifi wygasła") from err
            raise TwfApiError(f"Błąd odświeżenia sesji: {err}") from err
        except (aiohttp.ClientError, TimeoutError) as err:
            raise TwfApiError(f"Brak połączenia z TermometrWifi: {err}") from err
        if resp.status == 401:
            raise ConfigEntryAuthFailed("Sesja TermometrWifi wygasła")
        return resp

    async def _json(self, method: str, path: str, **kwargs: Any) -> Any:
        resp = await self._request(method, path, **kwargs)
        try:
            body = await resp.json(content_type=None)
        except (aiohttp.ClientError, ValueError):
            body = None
        if resp.status >= 400:
            reason = body.get("komunikat") or body.get("error") if isinstance(body, dict) else None
            raise TwfApiError(reason or f"HTTP {resp.status}")
        return body

    async def description(self) -> list[dict[str, Any]]:
        """Opis linii (pola, nastawy, akcje, sprzęt, nazwy) - z niego powstają encje."""
        return (await self._json("get", "/api/ha/opis"))["linie"]

    async def devices(self) -> list[dict[str, Any]]:
        """Sztuki konta z bieżącym widokiem."""
        return (await self._json("get", "/brama/urzadzenia"))["urzadzenia"]

    async def command(self, sn: str, name: str, value: Any = None) -> dict[str, Any]:
        """Komenda jak z APP; odrzucenie (np. warunek stanu) zwraca `wynik.status` = odrzucono."""
        body: dict[str, Any] = {"nazwa": name}
        if value is not None:
            body["wartosc"] = value
        resp = await self._request("post", f"/brama/urzadzenia/{sn}/komenda", json=body)
        try:
            data = await resp.json(content_type=None)
        except (aiohttp.ClientError, ValueError):
            data = {}
        if isinstance(data, dict) and "wynik" in data:
            return data
        reason = data.get("error") if isinstance(data, dict) else None
        if resp.status >= 400:
            raise TwfApiError(reason or f"HTTP {resp.status}")
        return data if isinstance(data, dict) else {}

    async def hardware(self, sn: str) -> dict[str, Any]:
        """Parametry sprzętu sztuki (moc grzałek, objętość...); nieustawione = None."""
        return (await self._json("get", f"/brama/urzadzenia/{sn}/sprzet")).get("wartosci", {})

    async def set_hardware(self, sn: str, key: str, value: Any) -> Any:
        return (await self._json("patch", f"/brama/urzadzenia/{sn}/sprzet", json={"klucz": key, "wartosc": value})).get(
            "wartosc"
        )

    async def post_weather(self, body: dict[str, float]) -> int:
        """Pogoda z czujników HA; zwraca liczbę trwających przebiegów, które ją dostały."""
        return (await self._json("post", "/api/ha/pogoda", json=body)).get("przebiegi", 0)

    async def set_load(self, sn: str, body: dict[str, Any]) -> dict[str, Any]:
        """Wsad trwającego przebiegu: kg, szt, wyroby, zdjecie (base64)."""
        return await self._json("post", f"/api/urzadzenia/{sn}/zaladunek", json=body)

    async def stream(self, last_id: str | None) -> AsyncIterator[tuple[str, str | None, Any]]:
        """Strumień zdarzeń bramy do zerwania połączenia; wznowienie po `Last-Event-ID`."""
        headers = {"Accept": "text/event-stream"}
        if last_id:
            headers["Last-Event-ID"] = last_id
        resp = await self._request("get", "/brama/zdarzenia", headers=headers, timeout=STREAM_TIMEOUT)
        if resp.status in (401, 403):
            raise ConfigEntryAuthFailed("Brak dostępu do strumienia zdarzeń")
        if resp.status != 200:
            raise TwfApiError(f"Strumień zdarzeń: HTTP {resp.status}")
        try:
            async for item in parse_sse(resp.content):
                yield item
        finally:
            resp.release()
