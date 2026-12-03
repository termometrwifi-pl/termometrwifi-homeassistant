# TermometrWifi - integracja Home Assistant

Sztuki z konta TermometrWifi (wędzarnie, termometry, sterowniki kolumn) jako urządzenia w Home Assistant: odczyty,
nastawy, przyciski, alarmy. Zmiany widać od razu (strumień zdarzeń, bez odpytywania), a sterowanie przechodzi przez
te same reguły co w aplikacji.

## Wymagania

- Home Assistant 2024.11 lub nowszy
- Konto na [app.termometrwifi.pl](https://app.termometrwifi.pl) z co najmniej jedną sztuką
- Adres zewnętrzny Home Assistant albo [My Home Assistant](https://my.home-assistant.io) (powrót po logowaniu)

## Instalacja (HACS)

HACS → Integracje → menu ⋮ → *Własne repozytoria* → `https://github.com/termometrwifi-pl/termometrwifi-homeassistant`
(kategoria *Integracja*) → zainstaluj *TermometrWifi* i zrestartuj Home Assistant.

Aktualizacja z wersji 1.x: HACS pokaże ją jako zwykłą aktualizację. Po restarcie integracja poprosi o ponowne
zalogowanie (klucze API z wersji 1.x już nie działają).

## Konfiguracja

*Ustawienia → Urządzenia i usługi → Dodaj integrację → TermometrWifi*. Otworzy się aplikacja TermometrWifi: zaloguj się
i wybierz *Zezwól*. Zgodę cofniesz w aplikacji: *Ustawienia → Zalogowane urządzenia* (wpis „HA”).

## Co powstaje

Encje powstają z opisu linii pobieranego z serwera, więc nowa linia albo nowe pole w aplikacji pojawia się w Home Assistant
bez aktualizacji integracji.

| Encja | Źródło |
|---|---|
| Czujnik, czujnik binarny | pola widoku (temperatury, moc, czasy, flagi, alarmy kanałów), stan procesu, łączność |
| Liczba, przełącznik, lista, tekst | nastawy (cele temperatur, moc wyjść, progi alarmów, kalibracje, program) |
| Przycisk | akcje (start, stop, następna faza, restart); akcja z listą wartości = przycisk na każdą |
| Liczba, lista (konfiguracja) | parametry sprzętu (moc grzałek, pojemność komory) |

Restart i resety to encje w kategorii *Konfiguracja*; **reset WiFi i reset fabryczny są domyślnie wyłączone** - włącz je
w rejestrze encji, jeśli ich potrzebujesz. Sterowanie działa tylko na sztuce osiągalnej (online); odmowę urządzenia
(np. „zmiana tylko w trybie MANUAL”) widać jako komunikat błędu.

## Pogoda z czujników

*Konfiguruj* przy integracji: wskaż czujniki temperatury, wilgotności, wiatru i ciśnienia. Ich wartości (z automatycznym
przeliczeniem jednostek) trafiają co 10 minut do trwających przebiegów wędzenia zamiast pogody z internetu.

## Zdarzenia i usługi

- Zdarzenia magistrali: `termometrwifi_zdarzenie` (alarmy, początek i koniec przebiegu; pola `sn`, `rodzaj`, `ts`, `dane`)
  oraz `termometrwifi_wynik` (wynik komendy). Użyj ich w automatyzacjach, np. do powiadomień o alarmie.
- Usługa `termometrwifi.set_load`: masa, liczba sztuk, rodzaj wyrobu i zdjęcie wsadu trwającego przebiegu.
