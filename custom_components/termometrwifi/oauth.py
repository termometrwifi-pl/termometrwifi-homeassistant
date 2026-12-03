"""Implementacja OAuth2 (kod autoryzacji + PKCE, klient publiczny `home-assistant`, bez sekretu)."""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_entry_oauth2_flow

from .const import AUTHORIZE_URL, CLIENT_ID, DOMAIN, TOKEN_URL


class TwfOAuth2Implementation(config_entry_oauth2_flow.LocalOAuth2ImplementationWithPkce):
    """Zgoda klienta jest na ekranie APP (`/polacz/home-assistant`); żeton to sesja konta widoczna na liście sesji."""

    @property
    def name(self) -> str:
        return "TermometrWifi"


def register_implementation(hass: HomeAssistant) -> None:
    """Rejestruje jedyną implementację (wołane przy starcie integracji i przy otwarciu kreatora)."""
    config_entry_oauth2_flow.async_register_implementation(
        hass, DOMAIN, TwfOAuth2Implementation(hass, DOMAIN, CLIENT_ID, AUTHORIZE_URL, TOKEN_URL)
    )
