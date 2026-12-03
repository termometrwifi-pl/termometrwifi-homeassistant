"""Stałe integracji TermometrWifi."""
from __future__ import annotations

DOMAIN = "termometrwifi"
MANUFACTURER = "TermometrWifi"

# Adres APP (Worker → zaplecze Go). Ten sam adres obsługuje logowanie OAuth2, API i strumień zdarzeń.
BASE_URL = "https://app.termometrwifi.pl"
CLIENT_ID = "home-assistant"
AUTHORIZE_URL = f"{BASE_URL}/polacz/home-assistant"
TOKEN_URL = f"{BASE_URL}/api/oauth/token"

# Opcje: lokalne czujniki pogody (HA → aplikacja, trwające przebiegi wędzenia).
CONF_WEATHER_TEMP = "weather_temp_entity"
CONF_WEATHER_HUMIDITY = "weather_humidity_entity"
CONF_WEATHER_WIND = "weather_wind_entity"
CONF_WEATHER_PRESSURE = "weather_pressure_entity"
WEATHER_PUSH_INTERVAL = 600  # s - serwer przyjmuje najwyżej 30 zapisów na godzinę

# Zdarzenia magistrali HA z bramy (alarmy, przebiegi, wyniki komend).
EVENT_STREAM = f"{DOMAIN}_zdarzenie"
EVENT_RESULT = f"{DOMAIN}_wynik"

# Poziomy komend z opisu linii (`poziom`).
LEVEL_CONTROL = "sterowanie"
LEVEL_RESTART = "restart"
LEVEL_DESTRUCTIVE = "niszczaca"

# Statusy obecności w widoku, przy których sztuka przyjmuje komendy.
PRESENCE_REACHABLE = ("online", "bridge", "local")

PLATFORMS = ["sensor", "binary_sensor", "number", "select", "switch", "button", "text"]
