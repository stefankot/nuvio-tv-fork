# Nuvio IPTV — plan wdrożenia (do akceptacji)

Stan na 6.12.2026 · gałąź `claude/iptv-app-audit-guidelines-pb63os` · dokument wiążący: audyt wydajnościowy
architektury IPTV (werdykt: **Opcja A**). Audyt i wcześniejsza architektura to dokumenty właściciela — nie są kopiowane
do repozytorium (repozytorium jest publiczne), tutaj są tylko wymagania i liczby potrzebne do wdrożenia
(załącznik A). Nazwy dostawców IPTV celowo pomijam: w planie są „źródło 1–6”.

---

## 0. W skrócie

- **Co:** osobna aplikacja **„Nuvio IPTV”** na bazie ahXN00/OwnTV + ahXN00/OwnTV_Core (Opcja A z audytu). Kod
  upstreamu zostaje nietknięty poza **cienkimi szwami S0–S8 (cel ≤ 180 linii łącznie)**; cała logika skali
  (1,18 mln pozycji, 2,2 mln programów EPG, boks 2 GB RAM) siedzi w module **`:ext`**, w większości jako **kopie 1:1
  kodu dawców** (licencje sprawdzone — wszystkie zgodne z GPLv3).
- **Gdzie:** w tym forku, w nowym katalogu `iptv/` (osobny build Gradle — tak jak już istniejący
  `ai-narrator/worker-arm32` na `aktualizacja-1205`). Kod upstreamu wchodzi jako `git subtree --squash`, więc nowe
  wersje OwnTV/OwnTV_Core wciąga się jednym poleceniem.
- **Część forka:** pozycja menu „Live TV” w Nuvio może otwierać „Nuvio IPTV” (szew **N1**: nowy plik + ~3 linie
  w pliku Reshaped, który jest identyczny na `main` i `aktualizacja-1205`). Nic nie zmieniam w plikach upstreamu
  NuvioTV.
- **Jak:** fazy **F0–F7** (F5 = DVR, jak w audycie), każda kończy się testami, commitem i wpisem w `iptv/docs/STAN.md`.
  Testy w pełnej skali na syntetycznym serwerze (kopia serwera z Nuvio-ReSeq + generator 1,18 mln pozycji), testy
  na emulatorze Android TV z 2 GB RAM, a pomiary czasów P11 na boksie właściciela — gotowymi skryptami.
- **Blokada tej sesji:** brak dostępu sieciowego do Google Maven, Gradle i repozytorium Maven OwnTV oraz brak
  `/dev/kvm` — build i emulator ruszą w **nowej sesji w środowisku „Nuvio Niunia”** (sekcja 10).
- **Do akceptacji:** decyzje D1–D12 (sekcja 2); dwie wymagają wyraźnego „tak”: **D6** (domyślne zachowanie menu
  Live TV w forku) i **D11** (zakres P12 — hasła w adresach strumieni zapisywanych przez rdzeń OwnTV).

---

## 1. Stan wyjściowy (sprawdzony w kodzie 6.12.2026)

### 1.1 Repozytoria i wersje

| Repozytorium | Wersja | Uwagi |
|---|---|---|
| fork `main` | `7056307` | baza NuvioTV + łatka Reshaped; z niego wychodzi ta gałąź |
| fork `aktualizacja-1205` | `1721f91` | aktywna gałąź właściciela, 768 commitów przed `main`; `main` jest jej przodkiem → katalog `iptv/` scali się bez konfliktów |
| ahXN00/OwnTV | `61ef7d6` (2.12.2026) | GPL-3.0; aplikacja pinuje rdzeń `owntvCore = "1.0.72"` |
| ahXN00/OwnTV_Core | `3edf94b` (2.12.2026) | GPL-3.0; `coreVersion` 1.0.73 w toku; tag `core-1.0.72` = `2f5ff53` (180 plików różnicy); numery linii w audycie odnoszą się do `3edf94b` |

Narzędzia OwnTV: AGP 9.4.0, Kotlin 2.4.20, Gradle 9.8.2, compileSdk 37, minSdk 26, Koin 4.2.2, Room 2.8.5
(BundledSQLiteDriver), Paging 3.5.1, Media3 1.11.1 + libmpv (z repozytorium Maven OwnTV). Fork: AGP 8.13.2,
Kotlin 2.3.0, Gradle 8.13, Hilt 2.58, Media3 1.8.0 → jeden build Gradle dla obu jest niemożliwy (i zbędny):
`iptv/` ma własny build.

### 1.2 Co OwnTV już ma — nie piszemy tego od nowa

| Wymóg audytu | Dowód w kodzie upstreamu |
|---|---|
| Room + Paging 3, okno 80/400 (Live) i 60/300 (VOD) | `features/live/LiveViewModel.kt:740`, `features/movies/MovieViewModel.kt:454`, `features/series/SeriesViewModel.kt:558` |
| WAL, `synchronous=NORMAL`, `cache_size=-8000` (8 MB) | `core/di/DatabaseModule.kt:37–63` (callback `onOpen`) |
| FTS4 (unicode61) dla nazw kanałów/VOD | `core/database/entity/FtsEntities.kt` |
| Kursory (sortOrder, id) dla okna wokół kanału | `core/database/dao/ChannelDao.kt:254–270` |
| Budżet odtwarzacza po fizycznym RAM (progi < 3 GB) | `core/player/PlayerBudget.kt:52` |
| Wyłączony backup i reguły ekstrakcji | `app/src/main/AndroidManifest.xml:56–59` (`allowBackup=false`, `dataExtractionRules`, `fullBackupContent`) |
| AES-GCM w Android Keystore (wzorzec) | `core/subtitles/OpenSubtitlesAuthStore.kt`, `core/backup/BackupCrypto.kt:75` |
| Filtr przyjęcia EPG, ochrona przed „skurczeniem” katalogu | `core/repository/EpgRepository.kt` (`neededEpgIds`), `core/sync/SyncSupport.kt` |
| Catch-up, timeshift, nagrywanie, Multiview, limit połączeń, alternatywne źródła | OwnTV v5.1–v5.2.3 (parytet potwierdzony w audycie) |
| Polski interfejs | `core/src/main/res/values-pl` |

### 1.3 Luki potwierdzone w kodzie (to robi `:ext`)

| Luka | Miejsce | Pozycja audytu |
|---|---|---|
| Mapy ID w RAM podczas syncu: `StoredRows` (`Map<String, StoredRow>` + `HashMap<Int,Int>`), `HashSet<String> remoteIds`, 3 fazy naraz | `core/sync/XtreamSyncer.kt:55, 241, 264, 511`; `core/sync/SyncSupport.kt` | P3 (krytyczna) |
| Brak stagingu i atomowej publikacji | `XtreamSyncer.syncXtreamPhase` (`:228`), `M3uSyncer.kt` | P2 |
| Paging przez LIMIT/OFFSET (źródła generowane przez Room) | `core/live/LiveQueries.kt:27`, `core/content/VodQueries.kt:27, 79`, `ChannelDao.kt:277+` | P1 |
| Brak trwałych grup scalania (reguły wersji liczone w locie) | `core/live/ChannelVersions.kt`, `core/catalog/ProviderCatalogMetadata.kt` | P5, słaby punkt #3 |
| Szukanie w EPG: `LIKE` / skan w Kotlinie dla znaków spoza ASCII, brak FTS EPG, brak odrzucania pustych wpisów, brak ETag/304 | `core/database/dao/EpgDao.kt:152–169` | P7 (krytyczna) |
| `#EXTGRP` ignorowane | `core/parser/M3uParser.kt:132` | S2 |
| Cache Coil liczony od sterty, nie od fizycznego RAM: bez flagi `isLowRamDevice` = 15% sterty (max 64 MB) → przy `heapgrowthlimit` > ~213 MB przekracza budżet 24–32 MB | `app/.../OwnTVApp.kt:184, 205, 255` | P6 (krytyczna) |
| Brak współdzielonego połączenia (StreamHub) | `player-core` | P8 |
| Login i hasło źródła jawnym tekstem w Room; adresy strumieni Xtream z loginem/hasłem budowane w syncu i zapisywane w każdym wierszu | `core/database/entity/ProfileEntities.kt:53–54`; `core/parser/XtreamClient.kt:614–616`; `XtreamSyncer.kt:92, 139` | P12 → decyzja D11 |

### 1.4 Środowisko tej sesji

Polityka sieci tej sesji blokuje m.in. `dl.google.com` (Google Maven, SDK), `jitpack.io`, `ahxn00.github.io`
(Maven OwnTV z libmpv) i `downloads.gradle.org`; nie ma `/dev/kvm` ani Android SDK. Zapisane dla tego repozytorium
środowisko „Nuvio Niunia” ma pełny dostęp do sieci, ale trwającej sesji nie da się na nie przenieść — implementacja
startuje w nowej sesji (sekcja 10).

---

## 2. Decyzje (akceptacja planu = akceptacja tych ustawień domyślnych)

| # | Decyzja | Wybór | Dlaczego / co odrzucam |
|---|---|---|---|
| D1 | Produkt | Osobny APK **„Nuvio IPTV”**, `applicationId = com.nuvioreshaped.iptv`, wersja `<wersja OwnTV>-nuvio.<n>` | Opcja A z audytu. Inny identyfikator niż fork (`com.nuvioreshaped.tv`) i oryginalny OwnTV (`tv.own.owntv`) → można mieć wszystkie trzy naraz. Opcje B i C odrzucone w audycie. |
| D2 | Kod upstreamu | `git subtree --squash`: `iptv/upstream/owntv` ← OwnTV `61ef7d6`, `iptv/upstream/owntv-core` ← OwnTV_Core `3edf94b` | Jedno repozytorium i jedna gałąź, build bez dodatkowych kroków, szwy to zwykłe commity, które `git subtree pull` scala automatycznie. Submoduł odrzucony (szwy wymagałyby forka OwnTV). |
| D3 | Rdzeń | Ze źródeł przez mechanizm samego OwnTV (`owntv.corePath` → `includeBuild`), rdzeń `3edf94b` | Szwy S1–S5/S8 są w rdzeniu; binarny 1.0.72 z Maven tego nie pozwala. Zapas: `core-1.0.72` (`2f5ff53`), jeśli para `61ef7d6`+`3edf94b` się nie zbuduje (sprawdzenie w F0). |
| D4 | Rozszerzenia | Moduł **`:ext`** (Koin, jak OwnTV) + mała nakładka **`ext-core`** kompilowana do modułu rdzenia (rejestr `NuvioExtHooks` i kod, który musi widzieć klasy `internal` rdzenia) | Szwy wołają hooki; **hook niezarejestrowany = zachowanie 1:1 jak upstream** (bezpieczny powrót i łatwe szukanie błędów). Hilt odrzucony (konflikt DI z audytu). |
| D5 | Kopiowanie | Pliki dawców 1:1 w `iptv/ext/src/main/java/.../donor/<dawca>/` z nagłówkiem `repo@sha:ścieżka, licencja`; zmieniam tylko `package`/importy, dopasowanie w osobnych adapterach; rejestr w `iptv/docs/DAWCY.md` | Zasada nadrzędna „kopiuj, nie pisz”. Z projektów NC/bez licencji (Lumora, StreamVault, crispy-tivi, ChuchPlayer) — wyłącznie koncepcje, zero kodu. |
| D6 ⚠ | Integracja z forkiem (N1) | Nowy plik `NuvioIptvLink.kt` w forku + ~3 linie w `ui/reshaped/livetv/LiveTvNavigation.kt` + przełącznik w ustawieniach Live TV: **„Otwieraj Telewizję w Nuvio IPTV” — domyślnie WYŁĄCZONY**; po włączeniu wejście w Live TV uruchamia `com.nuvioreshaped.iptv`, a gdy aplikacji nie ma — zostaje obecna Live TV | Nie podmieniam po cichu obecnej Live TV (Niunia/Kicia na `aktualizacja-1205`). Plik Reshaped jest identyczny na `main` i `aktualizacja-1205`; wpięcie zapisane też jako łatka do ponownego nałożenia. **Do potwierdzenia: domyślnie wyłączone czy włączone.** |
| D7 | Dane testowe | Syntetyczny serwer Xtream/M3U/XMLTV: kopia `baselineprofile/fixtures/server.py` z Nuvio-ReSeq + deterministyczny generator pełnej skali (załącznik A) z duplikatami, tagami jakości, pustymi wpisami EPG, ETag/304, błędami 404/405/501/502, limitem 3 połączeń, rotującymi tokenami | Powtarzalne testy bez kont dostawców. Jeśli właściciel prześle w nowej sesji swoją paczkę danych i serwer odtwarzający, użyję jej dodatkowo — nigdy nie trafi do repozytorium. |
| D8 | Poziomy testów | (a) JVM na hoście w pełnej skali — warstwa danych `:ext` pisana na `androidx.sqlite` (`SQLiteConnection`), testowana z `sqlite-bundled-jvm` (ten sam SQLite co BundledSQLiteDriver na urządzeniu); (b) emulator Android TV 2 GB RAM (instrumentacyjne, pamięć, poprawność); (c) boks właściciela: progi czasowe P11 (skrypty `iptv/tools/device/`) | Emulator nie odwzoruje czasów Cortex-A53/eMMC: progi czasowe P11 formalnie zalicza tylko boks; host i emulator pilnują pamięci, kompletności, zapisów i regresji. |
| D9 | Kolejność | Live (F2) przed VOD (F3) przed EPG (F4); DVR (F5) po EPG | Live to najczęstszy scenariusz i najmniejsze ryzyko; VOD ma największe ryzyko P3 (794 605 filmów). |
| D10 | Dostawcy | Żadnych testów na prawdziwych kontach w chmurze, żadnych danych logowania w repo/logach | Prywatność. Test z prawdziwymi źródłami robi właściciel na boksie (skrypt + lista kontrolna). |
| D11 ⚠ | Zakres P12 | Robię: Keystore AES-GCM (kopia `SourceVault.kt` z ottplay) dla danych logowania w kopiach zapasowych/eksporcie/synchronizacji, redakcja logów (kopia `LogSanitizer.kt` z ultra-tv) w logach i diagnostyce, maskowanie w UI, ulubione/historia po stabilnym `ext_group_id`, weryfikacja reguł backupu. **Nie robię:** szyfrowania loginu/hasła w tabelach rdzenia i adresów strumieni — rdzeń buduje adresy z hasłem w syncu i zapisuje je w ~1,18 mln wierszy (`XtreamClient.kt:614–616`); zmiana to przepisanie rdzenia (29 miejsc używa hasła) i narzut CPU, przed którym ostrzega sam audyt | Baza leży w prywatnym katalogu aplikacji i jest wyłączona z backupu i transferu. Pełne P12 = łamanie zasady minimalnej ingerencji. **Do potwierdzenia: akceptujesz to odstępstwo?** |
| D12 | Wydania | Buildy testowe podpisane kluczem debug; wydanie podpisuje właściciel swoim kluczem (skrypt `iptv/tools/build.sh --release`), klucz nigdy w repo | Bez sekretów w chmurze. |

---

## 3. Architektura

### 3.1 Układ katalogów

```
iptv/
  README.md                     krótki opis + jak zbudować
  docs/
    PLAN_WDROZENIA.md           ten dokument
    STAN.md                     stan prac i „następny krok” (aktualizowany po każdej fazie)
    SZWY.md                     rejestr szwów (generowany i sprawdzany skryptem)
    DAWCY.md                    pochodzenie każdego skopiowanego pliku (repo@sha:ścieżka, licencja)
    WYNIKI.md                   wyniki testów i pomiarów P11
  upstream/
    owntv/                      subtree ahXN00/OwnTV       (+ szwy S0, S7, S8-Coil)
    owntv-core/                 subtree ahXN00/OwnTV_Core  (+ szwy S1–S5, S8)
  gradle/
    nuvio-iptv.settings.gradle.kts   dołącza :ext, ustawia rdzeń ze źródeł
    nuvio-iptv.app.gradle            applicationId, nazwa, wersja, zależność od :ext (Groovy — jak app/reshaped.gradle w forku)
    nuvio-iptv.core.gradle           dodaje nakładkę ext-core do źródeł modułu rdzenia
  ext-core/src/main/java/tv/own/owntv/core/nuvioext/   nakładka kompilowana do :core (hooki + kod wymagający internal)
  ext/                          moduł :ext
    src/main/java/com/nuvioreshaped/iptv/ext/
      di/        ExtModule (Koin), instalacja hooków
      memory/    P6: regulator, klasa urządzenia, PSI
      sync/      P2/P3/P10: delta-staging, generacje, ETag/hash, strażnik HTTP
      db/        S1: schemat ext_*, wersjonowanie, kontrola tożsamości rdzenia
      paging/    P1: KeysetPagingSource + listy porządkowe
      merge/     P5 + słaby punkt #3: grupowanie VOD w SQL, Union-Find Live, failover
      epg/       P4/P7: filtr, puste wpisy, FTS delta, GuideRangeCache, pożyczanie EPG
      player/    P9: LoadControl, „ostatnie żądanie wygrywa”, polityka failoveru
      stream/    P8 (F5): StreamHub, odczyt rosnącego nagrania
      security/  P12: sejf Keystore, sanitizer logów
      ui/        S7: wejścia ustawień, Tidy View, diagnostyka DB/WAL
      donor/<dawca>/   kopie 1:1
    src/test/        JVM, pełna skala
    src/androidTest/ instrumentacyjne
  tools/
    build.sh                    build (debug/release, flavor standard/x86_64)
    subtree-sync.sh             pobranie nowej wersji upstreamu + kontrola szwów
    seams-check.sh              każdy szew ma znacznik, suma ≤ 180 linii, zgodność z SZWY.md
    fixtures/                   server.py (kopia z Nuvio-ReSeq) + gen_catalog.py
    emulator/                   instalacja SDK/AVD, start, instalacja APK
    device/                     adb-optimize.sh (kopia z NuvioTV-Lite), memsample, P11 (Perfetto)
  integration/
    n1-fork.patch               wpięcie N1 do ponownego nałożenia po aktualizacji łatki Reshaped
app/src/main/java/com/nuvio/tv/reshaped/iptvlink/NuvioIptvLink.kt   N1 (fork, nowy plik)
```

### 3.2 Build

- Root buildu to `iptv/upstream/owntv` (niezmieniony `settings.gradle.kts` upstreamu + 1 linia
  `apply(from = "../../gradle/nuvio-iptv.settings.gradle.kts")`). Skrypt dołącza `:ext` i ustawia
  `owntv.corePath=../owntv-core`, więc rdzeń budowany jest ze źródeł dokładnie tak, jak robi to autor OwnTV.
- `app/build.gradle.kts` i `core/build.gradle.kts` dostają po 1 linii `apply(from = …)`; reszta konfiguracji
  (identyfikator, nazwa, zależność od `:ext`, katalog nakładki) jest w naszych skryptach.
- libmpv pochodzi z repozytorium Maven OwnTV (`tv.own.owntv:libmpv:2026.12.0`). Zapas: lokalne repozytorium
  (`-Powntv.libmpvLocalRepo`, mechanizm upstreamu) z kopią AAR trzymaną poza gitem.
- `iptv/tools/build.sh` = jedno polecenie dla wszystkich wariantów; `seams-check.sh` uruchamiany przed każdym
  buildem.

### 3.3 Hooki zamiast przeróbek

`NuvioExtHooks` (nakładka w rdzeniu) to zbiór pól typu „funkcja albo null”. Szew w upstreamie ma postać
`NuvioExtHooks.x?.invoke(...) ?: <oryginalny kod>` albo jednego wywołania w callbacku. `:ext` rejestruje
implementacje przy starcie (S0). Skutki: (1) bez `:ext` aplikacja działa jak czysty OwnTV, (2) każdą funkcję da się
wyłączyć przełącznikiem diagnostycznym, (3) konflikty przy `subtree pull` dotyczą tylko pojedynczych linii
oznaczonych `// [NUVIO-IPTV Sx]`.

### 3.4 Dane: tabele `ext_*` (S1, bez zmian w migracjach Room)

Tworzone w `RoomDatabase.Callback.onOpen` przez `CREATE … IF NOT EXISTS` (Room sprawdza tylko własne tabele):

| Tabela | Rola |
|---|---|
| `ext_meta` | wersja schematu `ext`, tożsamość schematu rdzenia (po destrukcyjnej migracji rdzenia `ext` przebudowuje swoje dane) |
| `ext_generation` | generacja katalogu per (źródło, typ), stan importu, ETag/Last-Modified, hash treści |
| `ext_stage_live`, `ext_stage_vod`, `ext_stage_series` | delta importu (tylko nowe/zmienione wiersze) do atomowej publikacji |
| `ext_group`, `ext_member` | tożsamość kanału/tytułu oddzielona od ofert dostawców (+ ręczne rozłączenie) |
| `ext_failover_groups` | kolejność kopii kanału do failoveru (wzorzec clubTivi `failover_groups`) |
| `ext_list_ord` | gęsta numeracja `ord` list scalonych per (lista, tryb sortowania) — podstawa paginacji keyset |
| `ext_epg_fts` | FTS4 tytułów EPG (`unicode61 remove_diacritics=2` — polskie znaki), aktualizowany przyrostowo |
| `ext_http_cache` | ETag/Last-Modified/hash dla playlist i przewodników |

### 3.5 Synchronizacja (P2, P3, P6, P10)

1. **Sekwencyjnie:** współbieżność faz z regulatora (`XtreamSyncer.kt:55/511` przez hook): na LOW_RAM = 1, kolejność
   Live → filmy → seriale, jedno źródło naraz; wstrzymanie na czas odtwarzania i do pierwszej klatki po starcie.
2. **Bez map obiektowych:** strumieniowy parser (JsonReader, jak w rdzeniu) w partiach 256–500 (kalibracja w F0).
   Dla każdej partii jedno zapytanie po indeksie `(sourceId, remoteId)` o zapisane hashe — w RAM tylko bieżąca partia.
   Widziane identyfikatory: `BitSet`/`IntArray` dla numerycznych ID Xtream (≈ 0,3–6 MB), tabela TEMP dla pozostałych.
3. **Delta-staging + atomowa publikacja:** do `ext_stage_*` trafiają tylko wiersze nowe i zmienione; po pełnym przebiegu
   (z dociągnięciem pominiętych kategorii) jedna transakcja: wstaw/zmień/usuń brakujące. Przerwany import albo
   HTTP 404/405/500/501/502 → staging do kosza, poprzednia generacja nietknięta. Brak zmian u dostawcy → **0 zapisów**.
   Pierwszy import nowego źródła zostaje jak w upstreamie (wstawianie na bieżąco — użytkownik szybciej widzi listę).
   Pełny staging całego katalogu (fijerena) stosuję tam, gdzie atomowość jest najważniejsza: przewodnik EPG per źródło,
   przebudowa grup scalania i list `ord`.
4. **M3U:** `If-None-Match`/`If-Modified-Since` (304 = 0 zapisów, kopia `EtagStore.kt` z ultra-tv), hash treści gdy
   serwer nie zwraca ETag, przeładowanie bez drugiego bufora, `#EXTGRP`.
5. **Zapas z audytu:** gdy delta-staging okaże się za wolny na eMMC — tablica prymitywna Long→Long (32 MB dla
   795 tys. filmów) + import kategoria po kategorii (XtreamlyTV).

### 3.6 Listy, scalanie, failover (P1, P5)

- **Live:** Union-Find na dwóch `IntArray` (≈ 1,5 MB) łączący kanały po regułach: znormalizowana nazwa
  (`ChannelNames`/`ChannelDupes` z `aktualizacja-1205` — własny, przetestowany kod forka), `ChannelVersionRules` i
  `ProviderTags` (OwnTV), regexy kopii zapasowych (NuvioPlusIPTV), ID EPG i aliasy. Wynik → `ext_group`/`ext_member`
  + `ext_failover_groups` (kolejność: jakość, działające archiwum, ostatnie sukcesy).
- **VOD:** jedno przejście `ORDER BY title_signature, parsed_year` po indeksie pokrywającym — w RAM tylko bieżąca grupa
  (< 2 MB); wybór kopii przy „Odtwórz”; ręczne rozłączenie.
- **Paginacja keyset:** `KeysetPagingSource` (kopia `ChannelCatalogPagingSource.kt` ze strix) czyta
  `WHERE ord >= :key LIMIT :n` z `ext_list_ord` — klucz pozostaje `Int`, więc typ `PagingSource<Int, ChannelEntity>`
  upstreamu się nie zmienia, a skoki i placeholdery działają. Personalizacje OwnTV (ukryte, przemianowane) dalej działają
  na `PagingData`, bo szew jest w fabryce źródła (S3), nie w ViewModelu.
- **Failover (S5):** 404 → natychmiast następna kopia; 502/zamrożenie → 1× ponowienie po 0,7 s, potem następna kopia;
  catch-up i „Od początku” → kopia z działającym archiwum. Ulubione i historia wskazują `ext_group_id`, nie URL.

### 3.7 EPG (P4, P7)

- Filtr przyjęcia (istniejący `neededEpgIds` + tylko aktywne grupy), odrzucanie pustych wpisów typu
  „No Program Guide Available” (Nuvio-ReSeq), opisy tylko z przewodnika priorytetowego, gzip, limity dekompresji.
- Przewodnik per źródło do stagingu i atomowa podmiana (wzorzec fijerena `EpgIndexDao`) — jeśli ochrona z OwnTV v5.2.x
  okaże się niewystarczająca (sprawdzenie w F0).
- `ext_epg_fts` przyrostowo: wyzwalacze na tabeli programów rdzenia **albo** delta per źródło (`ensureSearchIndex`
  z Nuvio-ReSeq) — wybór po pomiarze w F4; pełny rebuild zabroniony.
- UI: `GuideRangeCache` (kopia 1:1 z NuvioPlusIPTV) ≤ 8 MB, projekcja bez opisów (opis na żądanie), widoczne wiersze
  najpierw, prace EPG wstrzymane na ekranie głównym, pożyczanie EPG dla kopii i kanałów +1/+2.

### 3.8 Odtwarzanie i DVR (P8, P9)

- P9: `BitrateAwareLoadControl` (kopia z NuvioTV-Lite/forka) z sufitem 32–64 MB z regulatora; „ostatnie żądanie z pilota
  wygrywa” (token w `LiveTuneController.tune`, `:200`); zamknięcie poprzedniego strumienia przed zmianą silnika.
- P8 (F5): `StreamHub` (kopia z plasma, bufor kołowy 8 MiB, ponowienia 0/1/2/4 s) jako jedno połączenie dla podglądu,
  timeshiftu i nagrywania; `GrowingRecordingDataSource` (kopia z opentv) — oglądanie trwającego nagrania z dysku bez
  dodatkowego połączenia; nakładające się nagrania rozdzielane między loginy (limit 3 połączeń).

### 3.9 Pamięć (P6)

Regulator (kopie: `DeviceMemoryTier.kt`, `MemoryBudget.kt` z NuvioTV-Lite; `MemoryPressure.kt`,
`MemoryGovernor.kt`, `PreviewMemoryPressure.kt` z forka — PSI z fallbackiem) klasyfikuje urządzenie wyłącznie po
fizycznym RAM (`totalMem ≤ 2,5 GB` lub `isLowRamDevice`), ignorując `largeHeap`. Egzekwuje budżet z załącznika A:
Coil 24–32 MB (zrzut przy `TRIM_MEMORY_RUNNING_LOW`), LoadControl 32–64 MB, cache SQLite 8 MB, współbieżność syncu,
wyłączenie ciężkich miniatur < 3 GB, zwolnienie cache UI przed startem wideo.

### 3.10 Bezpieczeństwo (P12) — w zakresie D11

Sejf Keystore AES-GCM (kopia `SourceVault.kt` z ottplay) dla danych logowania w kopiach zapasowych, eksporcie
i synchronizacji Dysku; `LogSanitizer` (ultra-tv) na wszystkich logach i w `DebugLogServer` (kopia z forka);
maskowanie loginów w nazwach/URL w UI; kontrola, że `data_extraction_rules`/`backup_rules` OwnTV wykluczają bazę.

---

## 4. Rejestr szwów (S0–S8 + N1)

Każda zmieniona linia upstreamu ma znacznik `// [NUVIO-IPTV Sx]`. Numery linii wg OwnTV `61ef7d6` /
OwnTV_Core `3edf94b`; dokładne miejsca oznaczone „F0” potwierdzam w fazie F0.

| Szew | Plik upstreamu | Zmiana | Linie |
|---|---|---|---|
| S0 | `owntv/settings.gradle.kts` (po `:48`) | `apply(from = …nuvio-iptv.settings.gradle.kts)` | 1 |
| S0 | `owntv/app/build.gradle.kts` | `apply(from = …nuvio-iptv.app.gradle)` | 1 |
| S0 | `owntv-core/core/build.gradle.kts` | `apply(from = …nuvio-iptv.core.gradle)` (nakładka `ext-core`) | 1 |
| S0 | `owntv/app/.../OwnTVApp.kt:132` | `modules(…, extModule)` + `NuvioExt.install(this)` | 2 |
| S1 | `core/di/DatabaseModule.kt:47` (`onOpen`) | `NuvioExtHooks.onDbOpen?.invoke(connection)` | 1–2 |
| S2 | `core/parser/M3uParser.kt:132` | obsługa `#EXTGRP` (kopia linii z forka `reshaped/livetv/LiveTvPlaylistParser.kt:66`) | 3–4 |
| S2 | `core/sync/M3uSyncer.kt`, `core/parser/XtreamClient.kt` (F0) | warunkowe pobieranie (ETag/304) + strażnik HTTP (błąd ≠ pusty katalog) | 6–10 |
| S3 | `core/live/LiveQueries.kt:37`, `core/content/VodQueries.kt:27, 79` | `NuvioExtHooks.paging?.…(…)?.let { return it }` | 3 |
| S4 | `core/database/dao/EpgDao.kt:152` + `core/repository/EpgRepository.kt` (F0) + siatka przewodnika w `app` (F0) | szukanie przez `ext_epg_fts`, filtr pustych wpisów, `GuideRangeCache` | 10–15 |
| S5 | `player-core/.../LiveTuneController.kt:200` + `core/player/PlayerBudget.kt:52` (+ w F5 fabryka DataSource) | token „ostatnie żądanie wygrywa”, failover z grup, sufit bufora, StreamHub | 15–25 |
| S6 | `core/backup/*` (F0) | sejf/redakcja danych logowania w kopii zapasowej | 3–5 |
| S7 | ekran ustawień w `app` (F0) | jedno wejście „Nuvio IPTV” do ekranu ustawień `:ext` | 3–5 |
| S8 | `XtreamSyncer.kt:55, 241, 264, 302, 511`, `M3uSyncer.kt` (F0), `SyncManager.kt:30` (F0), `OwnTVApp.kt:205, 255` | współbieżność z regulatora, delta-staging zamiast `StoredRows`/`HashSet`, pauza przy odtwarzaniu, Coil z regulatora | 25–40 |
| **Razem** | | | **≈ 75–115 (limit audytu 180)** |
| N1 | fork: `app/src/main/java/com/nuvio/tv/ui/reshaped/livetv/LiveTvNavigation.kt:21–35` + przełącznik w ustawieniach Live TV (Reshaped) | przekierowanie do `com.nuvioreshaped.iptv`, gdy włączone; nowy plik `reshaped/iptvlink/NuvioIptvLink.kt` + teksty pl/en | 3 + 5 |

---

## 5. Audyt → komponent `:ext` → dawca

Tryb: **1:1** = kopia pliku bez zmian logiki; **1:1+A** = kopia + adapter obok; **K** = tylko koncepcja (kod piszę,
bo dawca ma inny stos albo licencję NC/brak). SHA = sklonowane i sprawdzone 6.12.2026.

| Poz. | Komponent | Dawca (repo@sha: ścieżka) | Licencja | Tryb | Szew | Faza |
|---|---|---|---|---|---|---|
| P1 | `KeysetPagingSource`, `ext_list_ord` | isnow-git/strix@a131b43: `core/data/src/main/kotlin/dev/strix/core/data/ChannelCatalogPagingSource.kt`; wzorzec kursorów OwnTV `ChannelDao.kt:254–270` | Apache-2.0 / GPL-3.0 | 1:1+A | S3 | F2, F3 |
| P2 | delta-staging, generacje, atomowa publikacja | mpilasy/fijerena@aa23bbd: `code/core/network/.../xtream/db/XtreamStreamDao.kt` (L246–264 wg audytu), `.../xmltv/epgindex/EpgIndexDao.kt` (L55–191), `EpgChannelStagingEntity.kt`, `EpgProgrammeStagingEntity.kt` | GPL-3.0+ | 1:1+A (SQL) | S8, S1 | F2–F4 |
| P3 | sekwencyjny sync bez map | OwnTV `XtreamSyncer`/`SyncSupport` (szew, nie kopia); joshcoburn/XtreamlyTV@a1f254f: `apps/android-tv/.../data/XtreamClient.kt` (import per kategoria); Nuvio-ReSeq PR #38 (Live przed VOD) | GPL-3.0 / MIT | szew + K | S8 | F2, F3 |
| P4 | `GuideRangeCache` | homelessbrian/NuvioPlusIPTV@65614bd: `app/src/main/java/com/nuvio/tv/livetv/data/GuideRangeCache.kt` (+ test) | GPL-3.0 | 1:1 | S4 | F4 |
| P5 | grupowanie VOD w SQL, tożsamość tytułu, Tidy View | OwnTV `ProviderCatalogMetadata` (titleSignature, parsedYear); clubanderson/clubTivi@ac69055: `lib/data/services/failover_engine.dart` (schemat); NuvioPlusIPTV `livetv/ondemand/TidyView.kt`, `TidyGenres.kt` (UX) | GPL-3.0 / Apache-2.0 | K (Dart → Kotlin) + 1:1 reguł | S3, S7 | F3 |
| #3 | scalanie Live | fork `aktualizacja-1205`: `fork/tv/dupes/ChannelDupes.kt`, `DupeMemory.kt`, `fork/tv/names/ChannelNames.kt` (+ testy); OwnTV `ChannelVersionRules`; NuvioPlusIPTV `livetv/player/AdaptiveLiveBackupWatchdog.kt`, `livetv/model/BackupOrder.kt` (regexy kopii — F0) | GPL-3.0 | 1:1 | S3, S5 | F2 |
| P6 | regulator pamięci | hackerslash/NuvioTV-Lite@1aeaf34: `app/src/main/java/com/nuvio/tv/core/device/DeviceMemoryTier.kt`, `ui/screens/settings/MemoryBudget.kt` (+ testy); fork: `ui/screens/player/seekpreview/engine/MemoryPressure.kt`, `MemoryGovernor.kt`, `PreviewMemoryPressure.kt` | GPL-3.0 | 1:1+A | S8 | F1 |
| P7 | FTS EPG, puste wpisy, minimalne zapisy, ETag | abbaskip/Nuvio-ReSeq@c34bf22: `app/src/main/java/com/nuvio/tv/livetv/data/EpgDatabase.kt` (`ensureSearchIndex`, pomijanie pustych); Amitk2108/tiviate@e775fff: `app/src/main/java/app/tiviate/data/db/Daos.kt` (L54–91); vantaflow/ultra-tv@5054f38: `android-native/.../data/m3u/EtagStore.kt` | GPL-3.0 / MIT | 1:1 fragmentów | S4, S2 | F2, F4 |
| P8 | StreamHub, rosnące nagranie | gureetk/plasma@78a333a: `stream/src/main/kotlin/ca/gureet/plasma/stream/StreamHub.kt` (+ test); opentvproject/opentv@e86454c: `app/src/main/java/app/opentv/player/GrowingRecordingDataSource.kt` | GPL-3.0 | 1:1+A | S5 | F5 |
| P9 | LoadControl, zapping | NuvioTV-Lite: `core/player/BitrateAwareLoadControl.kt` (+ test) = kopia już obecna w forku | GPL-3.0 | 1:1+A (API Media3 1.11) | S5 | F2 |
| P10 | serwer testowy, metodyka | Nuvio-ReSeq: `baselineprofile/fixtures/server.py`, `README.md`; strategie STREAM_ALL vs kategoria po kategorii | GPL-3.0 | 1:1 + generator | — | F0 |
| P11 | benchmarki, profile ART | OwnTV `baselineprofile/`; Nuvio-ReSeq PR #35 (weryfikacja profili w APK); NuvioTV-Lite `scripts/adb-optimize.sh`; M3UAndroid PR #393/#404 (metodyka) | GPL-3.0 | 1:1 skryptu + K | — | F0, F7 |
| P12 | sejf, logi, diagnostyka | open-ott-play/ottplay-android@0f4030c: `app/src/main/java/play/ott/nativeapp/data/SourceVault.kt`, `core/.../ProviderHttp.kt` (strażnik HTTP — F0); ultra-tv: `android-native/.../LogSanitizer.kt` (+ test); fork: `reshaped/debuglog/DebugLogServer.kt` | MIT / GPL-3.0 | 1:1 | S6, S8, S2 | F2, F6 |
| S6 | synchronizacja konfiguracji z Dyskiem | fork: `reshaped/sync/DriveAppFolder.kt`, `GoogleAccount.kt` | GPL-3.0 | 1:1 (opcjonalnie) | S6/S7 | F6 |
| EPG | pożyczanie +1/+2, 4-poziomowe dopasowanie | ultra-tv `android-native/.../data/xmltv/*` (F0); clubTivi (Dart) | MIT / Apache-2.0 | 1:1 / K | S4 | F4 |
| UI | higiena Compose | fork: `compose_stability_config.conf`; M3UAndroid PR #404 (zasady) | GPL-3.0 | 1:1 + K | — | F7 |

Szacunek kodu w `:ext` wg audytu: ~2 200 linii, z czego zdecydowana większość to kopie dawców.

---

## 6. Fazy

Każda faza: kod → testy → `seams-check.sh` → commit/push → wpis w `STAN.md` (co zrobione, wyniki, następny krok).

### F0 — przygotowanie i weryfikacja (bez kodu `:ext`)
- Środowisko: JDK (toolchain), Android SDK (platforma 37, build-tools), emulator + obraz Android TV x86_64 (API 28–31,
  wg dostępności), sprawdzenie KVM.
- `git subtree add --squash` obu repozytoriów; build **niezmienionego** OwnTV z rdzeniem ze źródeł (flavor `x86_64`),
  instalacja i uruchomienie na emulatorze.
- Serwer syntetyczny + generator pełnej skali; **pomiar bazowy niezmienionego OwnTV**: szczyt sterty przy imporcie
  794 605 filmów (oczekiwane potwierdzenie problemu P3), czas i wolumen zapisu, rozmiar DB+WAL, partie 128/256/500/1000,
  `EXPLAIN QUERY PLAN` zapytań list.
- Liniowy przegląd: `XtreamSyncer`, `SyncSupport`, `M3uSyncer`, `EpgAutoMatcher`, `ChannelVersions`, odczyt XMLTV
  (`TeeInputStream`), ochrona EPG v5.2.x, ekran ustawień, kopie zapasowe → dokładne linie szwów „F0” w `SZWY.md`.
- Parytet z `aktualizacja-1205` (Live TV forka vs OwnTV) → tabela w `STAN.md`.
- `DAWCY.md` + pliki NOTICE (Apache-2.0: strix; MIT: ultra-tv, ottplay, XtreamlyTV).
- **Wyjście:** czysty OwnTV działa na emulatorze; liczby bazowe w `WYNIKI.md`; lista szwów z dokładnymi liniami.

### F1 — fundament
- S0 (Gradle, Koin), nakładka `ext-core` z `NuvioExtHooks`, moduł `:ext`.
- S1: schemat `ext_*` z wersjonowaniem i kontrolą tożsamości rdzenia.
- P6: regulator (kopie z NuvioTV-Lite i forka) + S8: Coil, współbieżność syncu, sufit bufora, pauza przy odtwarzaniu.
- Testy: skopiowane testy dawców, JVM regulatora, instrumentacyjne „hooki wyłączone = upstream”, „tabele ext powstają,
  baza rdzenia bez zmian”.
- **Wyjście:** aplikacja „Nuvio IPTV” działa na emulatorze 2 GB; AVD sklasyfikowany jako LOW_RAM; szwy ≤ 40 linii.

### F2 — Live TV w pełnej skali
- Sync Live: sekwencyjny, delta-staging, zbiory prymitywne, publikacja atomowa, strażnik HTTP, M3U: `#EXTGRP` + ETag/304
  + hash.
- Scalanie Live (Union-Find) → `ext_group`/`ext_member`/`ext_failover_groups` → `ext_list_ord` → `KeysetPagingSource` (S3).
- Failover (S5) i P9 (LoadControl, „ostatnie żądanie wygrywa”).
- Testy JVM w pełnej skali (193 690 kanałów, 6 źródeł): szczyt sterty syncu, 0 zapisów przy niezmienionym ponownym
  syncu, przerwany import nie rusza katalogu, ~96 tys. grup, stały czas strony keyset na dowolnej głębokości.
  Emulator: zapping, failover na wstrzykniętych 404/502, brak OOM przy imporcie.
- **Wyjście:** kryteria P11 dla Live spełnione na hoście/emulatorze (bez progów czasowych boksa).

### F3 — VOD w pełnej skali
- Sync filmów i seriali tym samym mechanizmem (największe ryzyko P3: 794 605 filmów).
- Grupowanie SQL (~311 tys. filmów, ~107 tys. seriali), wybór kopii przy „Odtwórz”, ręczne rozłączenie, keyset dla list
  VOD, opcjonalny Tidy View z folderem dla dorosłych za PIN-em (S7).
- Testy: 100% kompletności (dostawca = staging = opublikowane), szczyt syncu ≤ 160 MB Dalvik / ≤ 260 MB PSS
  (cel audytu), 0 zapisów bez zmian.
- **Wyjście:** pełny katalog 1,18 mln pozycji bez OOM na AVD 2 GB.

### F4 — EPG
- Filtr przyjęcia + puste wpisy + opisy z przewodnika priorytetowego; staging przewodnika per źródło (jeśli potrzebny).
- `ext_epg_fts` przyrostowo (wyzwalacze vs delta — pomiar), S4: szukanie z polskimi znakami.
- `GuideRangeCache` ≤ 8 MB, widoczne wiersze najpierw, pauza EPG na ekranie głównym, pożyczanie EPG +1/+2 i z grup.
- Testy: 2,2 mln programów, przyrostowy FTS ≤ 10 s (szacunek z hosta, potwierdzenie na boksie), szukanie,
  pamięć cache.
- **Wyjście:** EPG w pełnej skali bez pełnego rebuildu FTS.

### F5 — DVR / timeshift (P8)
- `StreamHub` jako współdzielone połączenie, oglądanie trwającego nagrania z dysku, rozdział nagrań między loginy.
- Testy: serwer syntetyczny wymusza limit 3 połączeń — nagrywanie + podgląd + timeshift mieszczą się w limicie,
  trwające nagranie = 0 dodatkowych połączeń.

### F6 — bezpieczeństwo, kopie, diagnostyka, wpięcie do forka
- P12 w zakresie D11; ulubione/historia po `ext_group_id` (z przeniesieniem istniejących); S6 (kopia zapasowa, opcjonalnie
  Dysk); S7 (reguły scalania, wybór wersji, Tidy View, diagnostyka DB osobno od WAL, klasa pamięci).
- N1 w forku + `iptv/integration/n1-fork.patch`.
- Testy: 0 haseł w logach i plikach kopii, reguły backupu, ręczny test N1 na emulatorze z oboma APK.

### F7 — wydajność i odbiór (P11)
- Baseline Profiles (moduł OwnTV + ścieżki ekranów `:ext`) i ich weryfikacja w APK, `adb-optimize.sh`, start sync po
  pierwszej klatce, start fazowy (ulubione najpierw), stabilne klucze list i konfiguracja stabilności Compose.
- Pełne przebiegi P11: host + emulator (pamięć, kompletność, zapisy, rozmiar DB) i **skrypt dla boksa** (czasy p95,
  Perfetto, 30–50 powtórzeń, test 60 min).
- **Wyjście:** tabela P11 w `WYNIKI.md`; APK do instalacji; instrukcja dla właściciela.

---

## 7. Testy i odbiór

### 7.1 Progi P11 (z audytu) i miejsce pomiaru

| Kryterium | Próg | Host JVM | Emulator 2 GB | Boks |
|---|---|---|---|---|
| Otwarcie kategorii Live/VOD | p95 ≤ 250 ms | regresja | orientacyjnie | **zalicza** |
| Szukanie (kanały, filmy, EPG z polskimi znakami; debounce 200–300 ms) | p95 ≤ 300 ms | regresja | orientacyjnie | **zalicza** |
| Pierwszy widoczny program EPG | ≤ 1 000 ms | — | orientacyjnie | **zalicza** |
| Czas klatki (lista 96 tys. grup, siatka EPG) | p95 ≤ 16,6 ms | — | — | **zalicza** |
| Kompletność katalogu | 100%, bez ucinania | **zalicza** | **zalicza** | kontrola |
| Zapisy przy braku zmian u dostawcy | 0 | **zalicza** | **zalicza** | kontrola |
| Przyrostowy FTS (po filtrze) | ≤ 10 s | szacunek | orientacyjnie | **zalicza** |
| DB + WAL + SHM | ≤ ~700 MB, `wal_checkpoint(TRUNCATE)` poza odtwarzaniem | **zalicza** | **zalicza** | kontrola |
| Stabilność 60 min (zapping co 30 s + EPG + odświeżanie) | 0 LMK/OOM, Dalvik ≪ 200 MB | — | **zalicza (pamięć)** | **zalicza** |
| Szczyt syncu | ≤ 160 MB Dalvik / ≤ 260 MB PSS | model (`-Xmx192m`) | **zalicza** | kontrola |

Metodyka: 30–50 powtórzeń, p95, Perfetto, AOT `speed-profile` przed pomiarem (NuvioTV-Lite).

### 7.2 Emulator

AVD Android TV x86_64, `hw.ramSize=2048`, sterta 192 MB, bez okna (`-no-window -gpu swiftshader_indirect`).
Z KVM — normalnie; bez KVM — emulacja programowa (wolna): wtedy tylko testy funkcjonalne i pamięciowe, bez czasów.
Na emulatorze APK wariantu `x86_64` (flavor upstreamu); na boks — `standard` (ARM).

---

## 8. Synchronizacja z upstreamem

1. `iptv/tools/subtree-sync.sh owntv|owntv-core <tag|sha>` → `git subtree pull --squash`; konflikty mogą dotyczyć tylko
   linii `[NUVIO-IPTV Sx]`.
2. `seams-check.sh`: każdy szew obecny i oznaczony, suma ≤ 180 linii, zmiany upstreamu w plikach ze szwami i w plikach,
   z których kopiowałem logikę (lista w `SZWY.md`) → raport do przejrzenia.
3. Build + testy JVM + smoke na emulatorze; wpis w `STAN.md`.
4. Dawcy: `DAWCY.md` trzyma SHA każdej kopii; ten sam skrypt pokazuje, czy u dawcy zmienił się skopiowany plik.
5. Fork: aktualizacja bazy NuvioTV i łatki Reshaped nie dotyka `iptv/`; jeśli ponowne nałożenie łatki Reshaped nadpisze
   `LiveTvNavigation.kt`, wystarczy `git apply iptv/integration/n1-fork.patch`.

---

## 9. Ryzyka i ograniczenia

| Ryzyko | Skutek | Środek zaradczy |
|---|---|---|
| Brak KVM w nowym środowisku | emulator bardzo wolny | testy logiki na hoście w pełnej skali; na emulatorze tylko pamięć/funkcje; czasy na boksie |
| Brak prawdziwych danych | inne rozkłady nazw/EPG niż u dostawców | generator wg liczb z audytu; opcjonalnie paczka danych właściciela (poza repo); skrypt testu na boksie |
| Szybki rozwój OwnTV (wydania co kilka dni) | konflikty w szwach | szwy jednoliniowe przez hooki, `seams-check.sh`, pin wersji i świadome aktualizacje |
| Para `61ef7d6` + `3edf94b` się nie zbuduje | opóźnienie F0 | zapas `core-1.0.72` |
| Repozytorium Maven OwnTV (libmpv) niedostępne | brak buildu | lokalne repozytorium libmpv (mechanizm upstreamu) |
| Delta-staging zbyt wolny na eMMC | dłuższy sync | partie kalibrowane w F0; zapas z audytu (tablica prymitywna + kategoria po kategorii) |
| Wyzwalacze FTS spowalniają ingest EPG | dłuższy import | wariant delta per źródło (Nuvio-ReSeq), wybór po pomiarze |
| P12 niepełne (D11) | hasła w prywatnej bazie aplikacji | wykluczenie z backupu/transferu, redakcja logów; pełne szyfrowanie tylko przy zmianie w upstreamie |

---

## 10. Czego potrzebuję od właściciela

1. **Akceptacji planu** (= decyzji D1–D12), w szczególności **D6** (przełącznik w forku domyślnie wyłączony?) i **D11**
   (odstępstwo P12).
2. **Nowej sesji w środowisku „Nuvio Niunia”** na gałęzi `claude/iptv-app-audit-guidelines-pb63os` z poleceniem
   „kontynuuj wg `iptv/docs/PLAN_WDROZENIA.md`, zacznij od F0”. Ta sesja nie ma sieci do Google Maven, Gradle i Maven
   OwnTV ani KVM, więc nie zbuduje Androida.
3. Opcjonalnie: paczki danych testowych i serwera odtwarzającego (jeśli mają być użyte) — przesłane w sesji, nie
   do repozytorium.
4. Na końcu (F7): uruchomienia skryptu pomiarów P11 na boksie 2 GB i odesłania wyniku.

---

## Załącznik A — liczby wiążące z audytu

**Skala docelowa:** 193 690 kanałów Live, 794 605 filmów, 195 072 seriali (razem 1 183 367), ~2,2 mln programów EPG
(największe pojedyncze źródło ~1,53 mln), 6 źródeł (5 × Xtream + 1 × M3U), limit 3 połączeń u największego dostawcy.
Po scaleniu: ~96 tys. grup kanałów, ~311 tys. filmów, ~107 tys. seriali.

**Urządzenie:** Android TV 9–12, 2 GB RAM, 4 × Cortex-A53, eMMC (6–12 MB/s zapisu losowego); system zajmuje
900–1 100 MB; LMK zabija proces pierwszoplanowy przy 400–500 MB PSS; sterta bez `largeHeap` ~192 MB, z `largeHeap`
system raportuje ~512 MB niezależnie od RAM (pułapka).

**Budżet pamięci LOW_RAM (podczas odtwarzania z otwartym przewodnikiem):**

| Składnik | Limit |
|---|---|
| ART + Compose TV + Koin/OkHttp | ≤ 85 MB (Dalvik) |
| Room + cache stron SQLite | ≤ 12 MB (`cache_size=-8000`) |
| Paging 3 (Live 400 + VOD 300) | ≤ 1 MB |
| GuideRangeCache | ≤ 8 MB |
| Coil | ≤ 28 MB (24–32 MB), zrzut przy `TRIM_MEMORY_RUNNING_LOW` |
| Bufor Media3 | ≤ 48 MB (32–64 MB) |
| StreamHub (tylko przy nagrywaniu/timeshift) | ≤ 8 MB (native) |
| Bufory dekoderów/Surface | ~120 MB (native) |
| **Razem PSS** | **~310 MB (Dalvik ~134 MB)** — zapas ~140 MB do LMK |
| Szczyt syncu (bez odtwarzania) | ≤ 160 MB Dalvik / ≤ 260 MB PSS |

**Modele z audytu (do potwierdzenia pomiarem w F0):** mapy syncu dla 794 605 filmów 83,8–203,9 MB (do 295,9 MB przy
współbieżnym syncu całego katalogu); pełny rebuild FTS4 dla 2,2 mln programów ~554 MB zapisu i 46–92 s na eMMC,
przyrostowo ~25 MB i 1–5 s; mapa scalania filmów w RAM ~105 MB vs strumieniowo < 2 MB; Union-Find Live 1,48 MB.
