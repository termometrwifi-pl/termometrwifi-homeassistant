"""Wspólne helpery encji TermometrWifi."""
from __future__ import annotations

import re
from datetime import datetime, timezone

from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, SMOKER_MARKER_SUFFIXES


def device_info(coordinator, sn: str) -> DeviceInfo:
    """DeviceInfo dla sterownika (jedno urządzenie HA per SN)."""
    dev = (coordinator.data or {}).get("devices", {}).get(sn, {})
    return DeviceInfo(
        identifiers={(DOMAIN, sn)},
        name=dev.get("name") or sn,
        manufacturer=MANUFACTURER,
        model=dev.get("category") or None,
        sw_version=dev.get("fw_version"),
    )


def friendly_name(suffix: str) -> str:
    """Topic suffix → czytelna nazwa encji (np. 'PUB/KOMORA' → 'Komora').

    Firmware nazywa topiki camelCase-em (`SUB/tempZbiornik`, `SUB/czasRozgrzewania`),
    a samo `.title()` sklejało z tego „Tempzbiornik" — słowo, którego nikt nie przeczyta
    na liście encji. Rozcinamy więc granicę mała→wielka litera, zanim złożymy nazwę.

    Cięcie wymaga DWÓCH znaków przed granicą i to jest cała ochrona przed rozbiciem
    nazw, które camelCase-em nie są: `kWh` zostaje w całości (przed `W` stoi samo `k`),
    a `KOMORA` nie rozsypuje się na litery, bo znak przed granicą musi być mały.
    """
    s = suffix
    for prefix in ("PUB/", "SUB/", "pub/", "sub/"):
        if s.startswith(prefix):
            s = s[len(prefix):]
            break
    s = s.replace("/", " ").replace("_", " ").strip()
    s = re.sub(r"(?<=\w[a-z0-9])(?=[A-Z])", " ", s)
    return s.title() if s else suffix


def to_number(value):
    """Zwraca float gdy wartość jest liczbą, inaczej None."""
    if value is None:
        return None
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def ts_to_iso(ts):
    """Unix ts → ISO8601 (UTC). None gdy brak."""
    if not ts:
        return None
    try:
        return datetime.fromtimestamp(int(ts), tz=timezone.utc).isoformat()
    except (TypeError, ValueError, OSError):
        return None


def device_values(coordinator, sn: str) -> dict:
    """Mapa raw {suffix: {v, ts}} dla danego sterownika."""
    return (
        (coordinator.data or {})
        .get("devices", {})
        .get(sn, {})
        .get("values", {})
    ) or {}


def resolve_suffix(values: dict, wanted: str) -> str | None:
    """Znajduje rzeczywisty klucz suffiksu w `values` (case-insensitive).

    Firmware używa mieszanej wielkości liter (PUB/T/tDym, PUB/przepis, PUB/ocCW…),
    a admin może je nadpisać — dlatego dopasowujemy bez uwzględniania wielkości liter.
    """
    if wanted in values:
        return wanted
    low = wanted.lower()
    for key in values:
        if key.lower() == low:
            return key
    return None


def is_smoker(values: dict) -> bool:
    """True gdy urządzenie wygląda na wędzarnię (ma charakterystyczne topiki temperatur)."""
    return any(resolve_suffix(values, m) is not None for m in SMOKER_MARKER_SUFFIXES)


def device_online(values: dict) -> bool:
    """Czy sterownik jest online — wyłącznie z realnego topiku obecności EMQX `status`.

    Bierzemy DOWOLNY suffix kończący się na `status` (np. `status`, `SUB/status`) i jego NAJŚWIEŻSZĄ
    wartość (największy ts): online/1 → online, offline/0 → offline. Gdy topiku brak — zakładamy
    online (nie wygaszamy urządzeń, które nie publikują obecności).
    """
    raw, _key, _ts = presence_raw(values)
    if raw is not None and raw.strip().lower() in ("offline", "off line", "off", "0", "false"):
        return False
    return True


def presence_raw(values: dict):
    """Najświeższa surowa wartość topiku obecności `…/status` → (wartość, klucz, ts) lub (None,…).

    Diagnostyka: pozwala zobaczyć, co integracja faktycznie dostała z EMQX.
    """
    best_ts = -1.0
    best = (None, None, None)
    for key, entry in values.items():
        if not isinstance(entry, dict) or key.rsplit("/", 1)[-1].lower() != "status":
            continue
        ts = float(entry.get("ts") or 0)
        if ts >= best_ts:
            best_ts = ts
            best = (str(entry.get("v", "")), key, entry.get("ts"))
    return best


class TermometrWifiSmokerEntity(CoordinatorEntity):
    """Baza encji wędzarni — wspólne device_info, dostęp do wartości i publikacja komend."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, sn: str, key: str, read_suffix: str | None) -> None:
        super().__init__(coordinator)
        self._sn = sn
        self._key = key
        self._read_suffix = read_suffix

    @property
    def device_info(self) -> DeviceInfo:
        return device_info(self.coordinator, self._sn)

    def _values(self) -> dict:
        return device_values(self.coordinator, self._sn)

    def _raw(self, suffix: str | None = None):
        """Surowa wartość spod (rozwiązanego) suffiksu lub None."""
        values = self._values()
        suffix = suffix or self._read_suffix
        if not suffix:
            return None
        actual = resolve_suffix(values, suffix)
        if actual is None:
            return None
        entry = values.get(actual)
        return entry.get("v") if isinstance(entry, dict) else None

    @property
    def available(self) -> bool:
        if not super().available:
            return False
        # Offline (LWT) → encje wędzarni niedostępne, żeby nie pokazywać starych retained wartości.
        if not device_online(self._values()):
            return False
        if self._read_suffix is None:
            return True
        return self._raw() is not None

    async def _publish(
        self, write_suffix: str, payload: str, echo_suffix: str | None = None
    ) -> None:
        """Wyślij komendę na SUB/* i odśwież dane (optymistycznie + realny poll)."""
        await self.coordinator.async_send_command(
            self._sn, write_suffix, payload, echo_suffix or self._read_suffix
        )
