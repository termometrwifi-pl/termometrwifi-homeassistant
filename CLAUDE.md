# Integracja Home Assistant (`termometrwifi-homeassistant`)

Zasady pracy i zapisu wiedzy: główny `CLAUDE.md` repozytorium `termometrwifiapk`. Plan i kontrakt po stronie Go:
`termometrwifiapk/docs/worker-go/HOME-ASSISTANT.md`. Kod jest źródłem prawdy; tu tylko „dlaczego” i pułapki.

## Pułapki i decyzje

- Integracja 2.0 napisana od zera (decyzja właściciela 2026-12-03), wydanie jako zwykła aktualizacja HACS: ta sama domena
  `termometrwifi`, wersja w `manifest.json`. Wpisy 1.x (klucz API) dostają ponowne uwierzytelnienie OAuth2.
- Encje powstają z `GET /api/ha/opis` (Go, `Type.Captions`) - tu nie ma tabel pól ani nastaw linii. Nowa linia w Go = nowe
  encje bez wydania dodatku. Brak nazwy w opisie = encja domyślnie wyłączona.
- Stan z SSE `GET /brama/zdarzenia` (`widok` całego dokumentu sztuki); REST tylko na starcie i po `przeladuj`. Zapytania
  zmieniające MUSZĄ mieć `Origin` adresu APP (`api.py`), inaczej brama daje 403.
- Sesja HA ma w Go ścisłą listę tras (`auth.haRoutes`): nowe wywołanie z dodatku wymaga wpisu tam.
- Bez kart Lovelace (decyzja 2026-12-03, później osobne repozytorium `termometrwifi-cards`) i bez odczytu układu pulpitów.
- Testy (`tests/`, `pytest-homeassistant-custom-component`) wymagają Linuksa albo WSL - Home Assistant nie działa na Windows
  (`fcntl`). Właściciel nie chce instalować HA na tym PC (2026-12-03): testy uruchamia CI albo osobne środowisko.
