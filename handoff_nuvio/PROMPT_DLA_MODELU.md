# Prompt startowy dla modelu wdrażającego (do wklejenia)

---

Jesteś programistą Android/Kotlin. Wbudujesz gotowy, zmierzony detektor „AdSkip v2.1” (pomijanie reklam na początku
programu w catch-upie IPTV) do aplikacji Nuvio.

Repozytorium: `stefankot/nuvio-tv-fork`.

- Aplikacja: gałąź `main` (Kotlin, Compose for TV, Media3).
- Detektor i dokumentacja: gałąź `adskip-catchup-klatki` (ta sama zawartość co `adskip-catchup` + klatki PNG/JPG),
  katalog `handoff_nuvio/`.

Zasady:

1. Zacznij od `handoff_nuvio/HANDOFF_NUVIO.md`, potem pliki 01–05 po kolei. Kod referencyjny w Pythonie
   (`adskip_detect.py`, `prototype/adprobe_v2.py`, `prototype/ts_cut.py`) jest źródłem prawdy.
2. Przenieś algorytm **wiernie, bez ulepszeń** (polecenie właściciela: „Nie komplikuj dalej algorytmu”). Logikę
   bez I/O (planer, lądowanie, histereza, profil, model maski, dHash, cięcia, cięcie TS) przenieś linia po linii.
3. Najpierw testy JVM na fixtures:
   - `handoff_nuvio/fixtures/programmes/*.json`: 120 programów;
   - `fixtures/model_samples/*`: 5 próbek obrazowych.

   Wzorce testów to `handoff_nuvio/tools/check_fixtures.py` i `check_model_samples.py` (oba dają 100 % zgodności na
   kodzie Pythona). Dopiero przy 120/120 i 5/5 przejdź do dekodowania i UI.
4. Integracja według `02_INTEGRACJA_NUVIO.md`:
   - zgłoszenie z `liveTvCatchupRoute` i `LiveTvPlayerState.playCatchup`;
   - efekt obok `LiveTvReplayFollow`;
   - domyślnie przycisk „Pomiń reklamy →”, auto tylko HIGH jako opcja;
   - zawsze „Cofnij”.
5. Dekodowanie według `03_ANDROID_DEKODOWANIE.md`:
   - dekoder programowy;
   - luma 384×216, przeliczenie zakresu `(Y−16)·255/219`;
   - dźwięk MP2;
   - cisza/czerń w oknie wokół logo.

   Próbki TS do testów są w ZIP od właściciela (`nuvio_decode_samples/`).
6. Bezpieczeństwo:
   - linki kanałów i list HLS zawierają token: nigdy w logach, testach, commitach (pisz `<UKRYTE>`);
   - nie zmieniaj gałęzi `main` ani wydań bez zgody właściciela; pracuj na nowej gałęzi, np. `adskip-integration`;
   - PR tylko na prośbę;
   - bez identyfikatorów modeli AI w commitach.
7. Oczekiwana skuteczność jak w Pythonie: ~54 % ściśle trafnych i ~6 % szkodliwych na ślepym zbiorze. Gorsza o
   > 5 pkt proc. oznacza błąd portu. Lepszej nie obiecuj.
8. Po każdym etapie (02, §7) raportuj: co zrobione, wyniki testów (liczby), czasy zmierzone na urządzeniu, otwarte
   pytania (05, §5).

---
