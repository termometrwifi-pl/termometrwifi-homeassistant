# Historia zmian

## 2.0.0 - 2026-12-03

Integracja napisana od nowa.

### Nowe
- Logowanie kontem TermometrWifi: klikasz **Zezwól** w aplikacji, bez kopiowania kluczy. Dostęp cofniesz w aplikacji
  (*Ustawienia → Zalogowane urządzenia*).
- Odczyty i zmiany widać od razu, bez odpytywania.
- Wszystko, co jest w aplikacji, jest w Home Assistant: odczyty, ustawienia, przyciski, parametry sprzętu (np. moc grzałek).
  Nowe urządzenia i funkcje z aplikacji pojawiają się same.
- Obsługa wędzarni 2.x i 3.0, termometrów T4, T3.4 i T3.6 oraz sterowników kolumn (NOW i 6.5.0).
- Potwierdzenie alarmu jednym przyciskiem. Odpowiedzi „tak/nie” na pytania wędzarni są aktywne tylko, gdy wędzarnia o coś pyta.
- Przejrzysty podział encji: Sterowanie i Czujniki, Konfiguracja, Diagnostyka. Reset WiFi i reset fabryczny są domyślnie wyłączone.
- Pogoda z Twoich czujników trafia do trwającego wędzenia (opcje integracji: **Konfiguruj**).
- Zdarzenia dla automatyzacji: alarmy, początek i koniec przebiegu, wyniki poleceń.
- Usługa `termometrwifi.set_load` do ustawiania wsadu (masa, sztuki, rodzaj wyrobu, zdjęcie).

### Zmienione
- Gdy urządzenie jest offline, jego odczyty i sterowanie są niedostępne (zamiast ostatniej znanej wartości). Stan łączności pokazuje encja **Łączność**.
- **Po aktualizacji z 1.x trzeba zalogować się ponownie.** Encje powstają od nowa, mogą mieć inne nazwy i identyfikatory,
  więc automatyzacje i pulpity oparte na starych encjach trzeba poprawić.
- Wymagany Home Assistant 2024.11 lub nowszy.

### Usunięte
- Logowanie kluczem API i połączenie przez MQTT.
- Karty Lovelace z wersji 1.x (wędzarnia i piec) oraz blueprint powiadomienia.
- Usługi `send_command` i `upload_run_photo` (sterowanie jest teraz przez encje i przyciski).

### Znane ograniczenia
- Piec i tablet pokazują na razie tylko łączność, stan i wersję oprogramowania.
- To pierwsze wydanie nowej integracji: jeśli coś nie działa, daj znać w [Issues](https://github.com/termometrwifi-pl/termometrwifi-homeassistant/issues).

## 0.5.2 i starsze

Wersje 0.x (klucz API, MQTT, karty Lovelace) - zobacz historię repozytorium.
