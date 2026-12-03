# TermometrWifi dla Home Assistant

Twoje urządzenia TermometrWifi (wędzarnie, termometry, sterowniki kolumn) jako urządzenia w Home Assistant: odczyty,
ustawienia i przyciski, tak jak w aplikacji. Zmiany widać od razu, bez czekania na odświeżenie.

## Co dostajesz

- **Odczyty na żywo** - temperatury, moc, czasy, etap programu, ciśnienie, łączność urządzenia.
- **Sterowanie** - cele temperatur, dym, wentylatory, światło, program, timer, start/stop, następna faza, pauza.
- **Alarmy** - potwierdzasz jednym przyciskiem; alarmy i koniec przebiegu możesz wykorzystać w automatyzacjach.
- **Pogoda z Twoich czujników** - temperatura, wilgotność, wiatr i ciśnienie z Home Assistant trafiają do trwającego
  wędzenia, żeby aplikacja i analiza miały dokładne dane.
- **Wsad** - usługa `termometrwifi.set_load` ustawia masę, liczbę sztuk, rodzaj wyrobu i zdjęcie wsadu.

Nowe urządzenia i nowe funkcje z aplikacji pojawiają się w Home Assistant same, bez aktualizacji integracji.

## Wymagania

- Home Assistant 2024.11 lub nowszy,
- konto na [app.termometrwifi.pl](https://app.termometrwifi.pl) z co najmniej jednym urządzeniem,
- dostęp do Home Assistant przez adres zewnętrzny albo [My Home Assistant](https://my.home-assistant.io).

## Instalacja

1. HACS → **Integracje** → menu ⋮ → **Własne repozytoria**.
2. Dodaj `https://github.com/termometrwifi-pl/termometrwifi-homeassistant` (kategoria *Integracja*).
3. Zainstaluj **TermometrWifi** i zrestartuj Home Assistant.
4. **Ustawienia → Urządzenia i usługi → Dodaj integrację → TermometrWifi**. Otworzy się aplikacja TermometrWifi: zaloguj się
   i kliknij **Zezwól**.

### Aktualizacja z wersji 1.x

Zaktualizuj w HACS jak każdą integrację i zrestartuj Home Assistant. Integracja poprosi o ponowne zalogowanie
(klucze API z wersji 1.x już nie działają). Karty Lovelace z wersji 1.x zostały usunięte, a encje powstają od nowa.
Zobacz [CHANGELOG](CHANGELOG.md).

## Jak to jest ułożone

Każde urządzenie ma w Home Assistant kilka grup:

- **Sterowanie i Czujniki** - to, czego używasz na co dzień (cele, wyjścia, światło, program, start/stop).
- **Konfiguracja** - rzadko zmieniane ustawienia: kalibracje, program własny, opcje sterownika, restart.
- **Diagnostyka** - odczyty techniczne (sygnał WiFi, czasy pracy, wyjścia).

Reset WiFi i reset fabryczny są domyślnie wyłączone - włączysz je w rejestrze encji, jeśli ich potrzebujesz.
Gdy urządzenie jest offline, jego odczyty i sterowanie są niedostępne; pokazuje to encja **Łączność**.

## Pogoda z czujników

Przy integracji kliknij **Konfiguruj** i wskaż czujniki temperatury, wilgotności, wiatru i ciśnienia. Wartości są wysyłane
co 10 minut do trwających przebiegów wędzenia (jednostki przeliczają się automatycznie).

## Odłączenie

Dostęp możesz cofnąć w aplikacji TermometrWifi: **Ustawienia → Zalogowane urządzenia** (wpis „HA”), a potem usunąć
integrację w Home Assistant.

## Problemy

Napisz w [Issues](https://github.com/termometrwifi-pl/termometrwifi-homeassistant/issues): podaj wersję Home Assistant,
model urządzenia i co widzisz w dzienniku (*Ustawienia → System → Dzienniki*, szukaj „termometrwifi”).
