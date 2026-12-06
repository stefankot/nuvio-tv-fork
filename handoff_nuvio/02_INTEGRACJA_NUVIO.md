# 02. Integracja z Nuvio (fork `stefankot/nuvio-tv-fork`, `main` @ `7056307`)

Numery linii dotyczą `origin/main` z 16.11.2026. Po zmianach na `main` szukaj po nazwach funkcji.

## 1. Gdzie co leży w Nuvio (to, co dotyczy AdSkip)

| Plik | Co jest |
|---|---|
| `app/src/main/java/com/nuvio/tv/reshaped/livetv/LiveTvModels.kt` | `LiveTvChannel` (`streamUrl` z tokenem, `headers`, `catchup`, `guideKey`, `sourceId`), `LiveTvCatchup(kind, days, template)`, rodzaje `Xtream/Default/Append/Shift/Flussonic`, `LiveTvProgramme(title, startEpochMs, stopEpochMs, …)` |
| `…/reshaped/livetv/LiveTvCatchupLinks.kt` | `link(liveUrl, catchup, startMs, stopMs, nowMs, panelZone, xtreamPanel, hls)`; dla **Shift**: `"$liveUrl${sep}utc=$start&lutc=$now"` (to jest nasz dostawca) |
| `…/reshaped/livetv/LiveTvRepository.kt` | `catchupChannel(channel, programme)` (~726) → `replayChannel(channel, fromMs, programmeEndMs)` (~733–787): link, `LiveTvReplayWindow`, rejestracja; `schedule(guideKey)`; `preferHls()` |
| `…/reshaped/livetv/LiveTvPlaybackRegistry.kt` | `register(url, listUrl, catchup, window)`, `replayWindow(url)`, `isCatchup(url)`; `LiveTvReplayWindow(startMs, endMs, bounded)`: **pozycja 0 odtwarzacza = `startMs`** |
| `…/reshaped/livetv/LiveTvHttp.kt` | Własny `OkHttpClient` Live TV (connect 15 s, read 45 s), `stream(url, headers) { InputStream }` z przerywaniem przy anulowaniu |
| `…/reshaped/livetv/LiveTvPreferences.kt` | Ustawienia Live TV (`SharedPreferences` + `StateFlow`), np. `preferHls`; synchronizacja w `reshaped/sync/ReshapedSyncedSettings.kt` (~50) |
| `…/ui/reshaped/livetv/LiveTvScreenModel.kt` | `liveTvCatchupRoute(channel, programme, profileId)` (~175): **wejście 1**, catch-up z ekranu Live TV (przewodnik) otwiera odtwarzacz |
| `…/ui/reshaped/livetv/LiveTvPlayerOverlay.kt` | `LiveTvPlayerState`: `playCatchup` (~618, **wejście 2**: programy z panelu w odtwarzaczu; też długie OK = „od początku”, `startOverFromHold` ~601), `playReplay` (~637), `followReplay`/`continueReplay` (~668/687, kolejne części: **bez** AdSkip), `commitScrub` (~545, przewijanie do dowolnej godziny: **bez** AdSkip), `onPreviewKey` (~225, obsługa pilota; OK krótko = karta info, długo = od początku), `LiveTvPlayerOverlay` / `LiveTvPlayerOverlayContent` (~782), gdzie dokłada się elementy nad obrazem |
| `…/ui/reshaped/livetv/LiveTvReplayFollow.kt` | Wzorzec: `LaunchedEffect` zbiera `controller.playbackTimeline`, sprawdza `replayWindow(controller.currentStreamUrl)`, używa `controller._exoPlayer` (`seekTo`) |
| `…/ui/screens/player/PlayerRuntimeController.kt` | `currentStreamUrl`, `playbackTimeline` (`currentPosition`, `duration`), `_exoPlayer`, `context` |
| `…/ui/screens/player/SkipIntroButton.kt`, `SkipIntroVisibilityRules.kt` | **Wzorzec UI** przycisku „Pomiń” (dolny lewy róg, auto-ukrycie po 10 s `SKIP_INTRO_AUTO_HIDE_TIMEOUT_MS`, fokus D-pad) |
| `…/ui/reshaped/livetv/LiveTvScreen.kt` (~730) | Okno ustawień Live TV (`NuvioDialog`, przełączniki, m.in. „preferuj HLS”): tu dodać przełączniki AdSkip |
| `app/src/test/java/com/nuvio/tv/reshaped/livetv/*Test.kt` | Testy JVM (JUnit 4.13.2) dla Live TV: tu testy AdSkip na fixtures |

Biblioteki w projekcie:

- Media3 1.8.0 (lokalne AAR silnika Nuvio).
- OkHttp, korutyny 1.8.1, Kotlin 2.3.0.
- `minSdk 24`, `targetSdk 36`.
- Rozszerzenie dekodera FFmpeg (audio): `lib-decoder-ffmpeg` / `:ffmpeg-decoder-downmix`. Przydatne dla dźwięku
  **MP2**, patrz 03.

## 2. Nowe pliki (propozycja)

Pakiet `com.nuvio.tv.reshaped.livetv.adskip`.

Czysta logika, bez Androida, testowana na JVM:

| Klasa | Odpowiednik w Pythonie |
|---|---|
| `AdSkipModel.kt` | `ChannelModel` + `gradients/dilate/components/_clean`, `thresholds`, `modelThresholds`, `maskUsable`, `cornerModel`, `isNewsBar`, `alwaysOnFrac`, `flickerStatic`, serializacja modelu do pamięci kanału |
| `AdSkipPlanner.kt` | `StartPlanner` 1:1 + `hysteresis` |
| `AdSkipLanding.kt` | `findLogo`, `logoRise`, `land`, `landV2`, `hardCuts`, `hist32`, `chi2` |
| `AdSkipBumpers.kt` | `dhash`, `centreVec`, `BumperLibrary`, `bumperWord`, `bumperRole`, `boardEnds` |
| `AdSkipProfile.kt` | decyzja profilu i „samo P” bez planera (01, §4) |
| `AdSkipTiming.kt` | opcjonalnie model czasu do logów |

Wejście/wyjście (Android):

| Klasa | Zadanie |
|---|---|
| `CatchupSegmentList.kt` | Link `utc=S−180&lutc=now`, pobranie i parsowanie listy HLS (EXTINF, PDT, URI) |
| `TsKeyframeCutter.kt` | Port `ts_cut.KeyframeCutter` (n_pes = 2, limit 700 KB): czysta logika, test JVM na próbkach TS |
| `KeyframeDecoder.kt` | Pierwsza klatka kluczowa → luma 384×216 (MediaExtractor + MediaCodec) |
| `SegmentAnalyzer.kt` | Pełny fragment: wszystkie klatki kluczowe (czas, luma), cisza, czerń; ta sama skala czasu |
| `AdSkipDetector.kt` | Orkiestracja = `adprobe_v2.main` + `plan_v2` + `run_boundary`; korutyny, anulowanie, limity, logi |
| `AdSkipMemory.kt` | Pamięć kanału na dysku: model maski ciepłej, progi, `always_frac`, głosy PROMO, plansze; pamięć wyników (cache startów) |

UI w `com.nuvio.tv.ui.reshaped.livetv`:

- `LiveTvAdSkip.kt`: stan oferty, komponent przycisku „Pomiń reklamy →” i „Cofnij”;
- efekt `LiveTvAdSkipEffect(state)` dołożony obok `LiveTvReplayFollow(state)` w `LiveTvPlayerOverlayContent`.

Szkic interfejsu (propozycja, nie wymóg):

```kotlin
data class AdSkipResult(
    val state: String,            // "R→P", "P→R→P", "samo P", "samo R", "brak", "limit"
    val landingSec: Double?,      // względem startu z EPG; null/0.0 = nie przewijaj
    val confidence: Confidence,   // HIGH, LOW
    val profile: String, val why: String, val rounds: Int, val elapsedMs: Long,
)
class AdSkipDetector(private val http: OkHttpClient, private val memory: AdSkipMemory, private val par: Int = 6) {
    suspend fun detect(channel: LiveTvChannel, programmeStartMs: Long, programmeMinutes: Double): AdSkipResult?
}
```

## 3. Przepływ w odtwarzaczu

1. **Zgłoszenie.** W obu wejściach, po zarejestrowaniu adresu odtwarzacza, wywołaj
   `LiveTvAdSkip.request(playerUrl, channel, programme)`:
   - `liveTvCatchupRoute` po `LiveTvPlaybackRegistry.register(...)`;
   - `LiveTvPlayerState.playReplay` wywołane z `playCatchup`.

   Nie zgłaszaj dla `commitScrub` (dowolna godzina) ani dla `continueReplay` (kolejne części). Warunek wstępny:
   - AdSkip włączony;
   - `channel.catchup?.kind == Shift` (jedyny przetestowany);
   - program trwał ≥ 5 min.
2. **Start detekcji.** `LiveTvAdSkipEffect` (jak `LiveTvReplayFollow`) widzi, że `controller.currentStreamUrl` ==
   zgłoszony adres. Uruchamia `detector.detect(...)` w `scope` (`Dispatchers.IO`; obliczenia na
   `Dispatchers.Default`). Anuluj przy:
   - zmianie `currentStreamUrl`;
   - zapie;
   - zamknięciu odtwarzacza;
   - ręcznym przewinięciu przez widza przed wynikiem. Wynik można wtedy pokazać tylko jako przycisk, jeśli wciąż ma
     sens.
3. **Odtwarzanie trwa od EPG** (jak dziś). Detekcja niczego nie blokuje, bez wskaźnika ładowania.
4. **Wynik.**
   - Przelicz pozycję: `targetMs = S_ms + landing·1000 − window.startMs`, gdzie `window =
     LiveTvPlaybackRegistry.replayWindow(currentStreamUrl)`. Dla Shift `window.startMs` = start programu. Dla
     linków panelu start jest zaokrąglony do minuty, więc to przeliczenie jest konieczne.
   - Nie rób nic, gdy zachodzi któryś warunek:
     - wynik bez lądowania („samo P/R”, „brak”, „limit”);
     - `|landing| < 1 s`;
     - widz jest już za punktem (`position > targetMs + 2000`).
   - `targetMs ≥ 0` → `controller._exoPlayer?.seekTo(targetMs)`.
   - `targetMs < 0`: program zaczął się **przed** EPG, częste −30…−60 s. Odtwarzacz zaczął za późno. Oferta
     „Od początku programu ←” uruchamia `LiveTvRepository.replayChannel(channel, S_ms + landing·1000,
     programme.stopEpochMs)` i `playReplay` (jak `commitScrub`), po sprawdzeniu `isPlayableFrom`.
5. **Tryb (ustawienie).**
   - **Domyślnie przycisk** dla HIGH i LOW: dolny lewy róg, wzór `SkipIntroButton`. Widoczny do 10 s albo do
     minięcia punktu.
   - **Auto** (opcja): przewiń sam tylko przy **HIGH**, potem pokaż „Pominięto reklamy · Cofnij” przez 8 s. Cofnij
     wraca do pozycji sprzed skoku. LOW zawsze jako przycisk.
   - **Klawisz OK.** W Live TV OK jest zajęte: krótko = karta info, długo = od początku (`onPreviewKey` ~345).
     Najprościej: gdy oferta jest widoczna (i nie ma panelu, kontrolek ani karty info), **krótkie OK** wykonuje
     ofertę. Obsłuż to na początku gałęzi `DPAD_CENTER` w `onPreviewKey`, przed `showInfo()`. Długie OK zostaje
     „od początku”. Ewentualnie fokus na przycisku jak w `SkipIntroButton`, ale nakładka Live TV sama obsługuje
     klawisze, więc pierwsza droga jest pewniejsza.
6. **Log diagnostyczny** (logcat + plik w `cacheDir`, ostatnie 200 wpisów), **bez adresów i tokenów**. Pola:
   - kanał, start EPG;
   - profil, stan, lądowanie, pewność;
   - rundy, liczba próbek, pełne fragmenty;
   - czasy etapów;
   - decyzja widza (Pomiń / Cofnij / zignorował).

   To jedyne źródło danych do dalszego strojenia. Przydaje się eksport do pliku z ustawień.

## 4. Sieć

- Klient: `LiveTvHttp.client`, nagłówki kanału (`channel.headers`, `User-Agent`). Dostawca odrzuca część klientów:
  prototyp używał `VLC/3.0.0 LibVLC/3.0.0`, gdy kanał nie ma własnego.
- **Nie** rejestruj adresów detektora w `LiveTvPlaybackRegistry` (to rejestr odtwarzacza).
- Równoległość `par = 6` (ustawienie 4/6/8). Semafor / `Dispatchers.IO.limitedParallelism(par)`. Fala =
  `awaitAll` na `par` zapytaniach.
- Limit czasu zapytania: klatka próbna 4 s, pełny fragment 8 s, jedno ponowienie. Nieudane = `None` (planer
  dobiera sąsiadów). Domyślne 45 s z `LiveTvHttp` jest za długie: użyj `client.newBuilder().callTimeout(...)`.
- Transfer na program: ~10–20 klatek próbnych × ~150 KB + ~3 pełne fragmenty × ~4 MB ≈ **12–15 MB**. Do tego
  maska ciepła przy zimnym starcie: 30 × 150 KB ≈ 4,5 MB.
  - Konkuruje z buforowaniem ExoPlayera na starcie.
  - Pomiar czasu był bez odtwarzania równolegle. Na łączu 50 Mb/s model daje 6,4 s zamiast 5,7 s (par 6).
- Anulowanie: `LiveTvHttp.stream` przerywa odczyt przy anulowaniu korutyny. Cięcie TS kończy odczyt wcześniej, czyli
  zamyka odpowiedź.

## 5. Ustawienia (`LiveTvPreferences` + okno w `LiveTvScreen.kt`)

| Klucz | Domyślnie | Opis (PL / EN) |
|---|---|---|
| `live_tv_adskip_enabled` | `true` (do decyzji właściciela) | „Pomijanie reklam w archiwum” / “Skip ads in catch-up” |
| `live_tv_adskip_auto` | `false` | „Przewijaj automatycznie, gdy wynik pewny” / “Skip automatically when sure” |
| `live_tv_adskip_parallel` | `6` | „Równoległe pobieranie: 4 / 6 / 8” (opcjonalnie, ukryte) |

Dopisz synchronizację jak `live_tv_prefer_hls` w `ReshapedSyncedSettings.kt`.

Teksty UI:

| Klucz | Tekst |
|---|---|
| `live_tv_adskip_skip` | „Pomiń reklamy →” |
| `live_tv_adskip_from_start` | „Od początku programu ←” |
| `live_tv_adskip_skipped` | „Pominięto reklamy” |
| `live_tv_adskip_undo` | „Cofnij” |

Dodaj je w `app/src/main/res/values/live_tv_strings.xml`, w wersji angielskiej:

- “Skip ads →”;
- “From the start ←”;
- “Ads skipped”;
- “Undo”.

Teksty Live TV są dziś tylko tam, po angielsku. Polskie wersje w `values-pl` są opcjonalne.

## 6. Pamięć kanału i zimny start

- Klucz kanału: `channel.guideKey` (z `tvgId` albo nazwy), plus `sourceId`, gdy różne źródła mają ten sam kanał.
- **Model maski ciepłej** (najważniejsze dla czasu):
  - po pierwszej detekcji na kanale zapisz składowe: `box`, `near` (bity), `t_zm` (float), `t_norm`, `persist`,
    `main`, `stable`;
  - zapisz progi i wyniki klatek uczących, potrzebne do `always_frac` i migotania.
  - Odświeżaj w tle co ~7 dni albo gdy pewność zacznie spadać.
  - Próg odświeżenia: mediana wyników P w planerze < 0,6·`median`. To propozycja, niesprawdzona.
- **Zimny start** (brak modelu): 30 klatek próbnych z całej listy (`⌊k·(n−1)/29⌋`) **przed** planerem, czyli 5 fal
  po 6 ≈ +5,5 s. Odtwarzanie trwa od EPG, a oferta pojawi się później. Planer i lądowanie bez zmian.
  - Opcjonalnie wcześniejsze uczenie w tle dla kanałów ulubionych, gdy widz otwiera przewodnik / listę programów
    kanału.
  - To zmienia tylko „kiedy”, nie „co”.
- **Głosy PROMO i `always_frac`** (01, §4 i §9): po każdej detekcji zapisz:
  - `r2p`: pierwsze R→P w oknie próbek;
  - `second_r`;
  - `always_frac` programu (ostatnie ~10 programów).
- **Plansze (OCR)**: etap 2.
  - ML Kit Text Recognition (Latin, na urządzeniu) na klatkach kluczowych bez logo ±1 wokół granicy (już
    zdekodowanych).
  - Słownik `BUMPER_WORDS` (regexy), rola z otoczenia (`bumper_role`), wpis = dHash + wektor środka.
  - W prototypie OCR robił tesseract (pol) offline. Na urządzeniu działa w tle po wyniku, nigdy w ścieżce krytycznej.
- **Pamięć wyników (cache startów)**: (kanał, start EPG) → lądowanie, pewność, decyzja widza. Ponowne otwarcie tego
  samego programu (częste: przerwa, powrót) daje ofertę natychmiast, bez sieci.

## 7. Etapy prac i kryteria ukończenia

**Etap 1: czysta logika + testy JVM** (bez urządzenia).

- Port `AdSkipPlanner`, `AdSkipLanding`, `AdSkipProfile`, `AdSkipModel`, `AdSkipBumpers`, `TsKeyframeCutter`.
- Testy na fixtures (04):
  - 120/120 programów: identyczne fale, wynik, granica, pewność, rundy, lądowanie dla par 4/6/8;
  - 5/5 próbek obrazowych: maska co do piksela, wyniki |Δ| ≤ 1e-4, dHash, cięcia, końce plansz.
  - Cięcie TS na próbkach TS: długość jak `cut_bytes`.

**Etap 2: dekodowanie na urządzeniu.**

- `KeyframeDecoder` i `SegmentAnalyzer` na próbkach TS (ZIP, `nuvio_decode_samples/`) jako test instrumentalny
  albo ekran diagnostyczny.
- Luma vs PNG z ffmpeg: średnia |Δ| ≤ 1,5 poziomu, wynik klatki (score) |Δ| ≤ 0,02.
- Czasy klatek kluczowych ±0,02 s; cisza i czerń: początek i koniec ±0,05 s.
- Zmierz czasy na docelowym urządzeniu (03, §6).

**Etap 3: detektor end-to-end + log.**

- `AdSkipDetector` na żywych danych, przełącznik w ustawieniach deweloperskich.
- Porównanie z Pythonem na tych samych programach. Prototyp uruchamia się na Macu: `prototype/adprobe_v2.py`,
  patrz `HANDOFF.md`, „Jak zacząć”.
- Zgodność stanu i lądowania (±0,5 s) w ≥ 90 % programów. Różnice tylko z dekodowania (luma ±1).

**Etap 4: UI i ustawienia.**

- Przycisk, „Od początku programu ←”, auto (HIGH) + „Cofnij”, teksty, synchronizacja ustawień.

**Etap 5 (opcjonalny): pamięć kanału.**

- Głosy PROMO, `always_frac`, potem plansze z ML Kit.
- Cache startów.

## 8. Czego nie robić

- Nie zmieniaj logiki planera ani lądowania „przy okazji”, nawet gdy coś wygląda na błąd. Najpierw test na fixtures,
  potem pytanie do właściciela. Każda „poprawka” v2 na zbiorze roboczym pogorszyła ślepy holdout.
- Nie włączaj leniwej granicy ani bloków LOW 10–15 s (01, §11).
- Nie zapisuj linków kanałów ani list HLS (tokeny) w logach, plikach ani crash-reportach.
- Nie dekoduj klatek na dekoderze sprzętowym odtwarzacza w sposób, który może go zabrać ExoPlayerowi (03, §3).
