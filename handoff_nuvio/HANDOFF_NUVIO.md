# Handoff: AdSkip (pomijanie reklam na początku programu w catch-upie) → fork Nuvio

Stan na 6.12.2026 (wieczór). Paczka dla modelu AI, który wbuduje detektor do aplikacji **Nuvio** (fork
`stefankot/nuvio-tv-fork`, gałąź `main`, commit `7056307` z 16.11.2026; Kotlin, Jetpack Compose for TV, Media3 ExoPlayer).

## 1. Co trzeba zbudować

Widz włącza w Nuvio program z archiwum (catch-up) albo „od początku”. Odtwarzacz startuje o godzinie z EPG,
a prawdziwy start programu bywa od −3 min do +5 min od niej: wcześniej leci koniec poprzedniego programu,
reklamy, zapowiedzi i plansze.

**Cel:** w ciągu kilku sekund od startu odtwarzania znaleźć prawdziwy początek programu i przewinąć do niego
(albo pokazać przycisk „Pomiń reklamy →”). Zawsze z możliwością „Cofnij”.

Detektor działa po stronie klienta, bez serwera. Wykorzystuje oprawę kanału: logo (albo belkę informacyjną) widać
w programie, a nie widać w reklamach. Algorytm:

1. Uczy się maski logo z 30 klatek z 3 h archiwum.
2. Pobiera pierwsze klatki kluczowe wybranych fragmentów HLS, falami po 6 naraz.
3. Szuka przejścia „reklama → program”.
4. Ustala dokładny punkt na pełnych fragmentach granicznych: cisza, czerń, plansze, cięcia.

## 2. Wyniki: przeczytaj, zanim zaczniesz

Wyniki dla 6 pobrań naraz, z czasem do wyniku liczonym modelem pomiarowym na łączu bez limitu. Szczegóły:
`ADSKIP_V2_2026-12-06.md` i `results/v2_2026-12-06/porownanie_v1_v2_v21.md`.

| Zbiór | Wersja | Ściśle dobrze (−5…+2 s) | Szkodliwe (ucina początek) | Czas śr. |
|---|---|---|---|---|
| holdout 2 (zbiór roboczy, 95 programów) | v2.1 | 65,3 % | 3,2 % | 5,77 s |
| **holdout 3 (ślepy, 120 programów, 40 kanałów)** | v1 | 55,8 % | 8,3 % | 5,49 s |
| holdout 3 | v2 (zamrożone przed holdoutem) | 53,3 % | 14,2 % | 4,94 s |
| holdout 3 | **v2.1 (wersja do wdrożenia)** | **54,2 %** | **5,8 %** | 5,74 s |

Trzy zastrzeżenia do tych liczb:

- v2.1 wybrano po obejrzeniu holdoutu 3, więc jej wynik na holdoucie 3 nie jest w pełni ślepy.
- Realnie: około połowa programów trafiona dokładnie, ~6 % szkodliwych.
  - Tryb „automatycznie tylko przy pewności HIGH”: 48 % trafień, 5 % szkodliwych.
  - LOW pokazuje przycisk: 7 z 11 trafnych.
- Kanały zagraniczne (AXN, Discovery, Eurosport, Comedy Central): ~20 % trafień. Kanały KRRiT: 60 z 93.

**Wniosek produktowy (rekomendacja):**

- Domyślnie **przycisk** „Pomiń reklamy →”.
- Automatyczne przewijanie (tylko HIGH) jako opcja w ustawieniach, domyślnie wyłączona.
- Zawsze „Cofnij”.

Cel z analizy zewnętrznej (< 2 % szkodliwych) **nie jest osiągnięty**.

Polecenie użytkownika (właściciela projektu): „Nie komplikuj dalej algorytmu”. Port ma wiernie przenieść v2.1, a
nie go ulepszać. Zmiany algorytmu wolno robić dopiero po wdrożeniu, na podstawie danych z urządzeń.

## 3. Kolejność czytania

1. Ten plik.
2. [`01_SPEC_ALGORYTM.md`](01_SPEC_ALGORYTM.md): dokładny algorytm v2.1 ze wszystkimi stałymi i mapą na kod referencyjny.
3. [`02_INTEGRACJA_NUVIO.md`](02_INTEGRACJA_NUVIO.md): gdzie i jak wpiąć w Nuvio (klasy, punkty zaczepienia, wątki, UI,
   ustawienia, pamięć kanału) oraz kolejność prac (etapy z kryteriami ukończenia).
4. [`03_ANDROID_DEKODOWANIE.md`](03_ANDROID_DEKODOWANIE.md): pobieranie i dekodowanie na Androidzie.
   - Cięcie TS po pierwszej klatce kluczowej.
   - MediaCodec, luma 384×216 z przeliczeniem zakresu.
   - Dźwięk MP2 i cisza, czerń.
   - Budżet czasu.
5. [`04_FIXTURES_TESTY.md`](04_FIXTURES_TESTY.md): złote dane testowe (120 programów + 5 próbek obrazowych + próbki TS)
   i jak z nich zrobić testy JUnit; kryteria akceptacji.
6. [`05_RYZYKA_DECYZJE.md`](05_RYZYKA_DECYZJE.md): ryzyka, czego nie robić, znane błędy detektora, otwarte pytania.
7. [`PROMPT_DLA_MODELU.md`](PROMPT_DLA_MODELU.md): gotowy prompt startowy.

## 4. Kod referencyjny (Python): źródło prawdy

| Plik | Rola |
|---|---|
| `adskip_detect.py` | **Rdzeń** (bez I/O, poza funkcjami ffmpeg na górze pliku). Zawiera: `ChannelModel` (maska, `score`), `thresholds`, `hysteresis`, `StartPlanner`, `find_logo` / `logo_rise` / `land` / `land_v2`, profile, maska narożna, `BumperLibrary`, `dhash`, `centre_vec`, `hard_cuts` |
| `prototype/adprobe_v2.py` | **Orkiestracja v2.1** (odpowiednik klasy „AdSkipDetector” w aplikacji): `main()` (kolejność kroków, profil, warunki „samo P”), `plan_v2()` (pętla fal, pobieranie na zapas, przełączenie na maskę narożną), `run_boundary()` (pełne fragmenty, cofanie, lądowanie), `load_memory()`, `board_ends()` |
| `prototype/adprobe.py` | Pobieranie: `media()` (parsowanie listy HLS), `Frames` (pamięć klatek), `get()`, `seg_analysis()` |
| `prototype/ts_cut.py` | Cięcie TS po pierwszej klatce kluczowej (`n_pes = 2`) |
| `replay.py` | Model czasu (`est_time`, `FULL_ROUND`) |
| `prototype/bumper_memory.py`, `prototype/bumper_ocr.py` | Budowa pamięci kanału (plansze z OCR, głosy PROMO); w aplikacji nauka w tle |
| `prototype/eval_v2.py` (+ `eval_holdout2.py`) | Metryki: ścisła −5…+2 s, szkodliwe, HIGH/LOW |
| `prototype/test_adskip.py` | 60 testów jednostkowych rdzenia (Python), przydatne jako przypadki brzegowe |

Rozbieżność między opisem a kodem rozstrzyga **kod + fixtures**. Zachowanie v2.1 to `adprobe_v2.py` bez
przełączników (`LOOK_BACK_ALWAYS = True`, `SHORT_LOW = False`).

## 5. Zawartość paczki `handoff_nuvio/`

```
handoff_nuvio/
  HANDOFF_NUVIO.md, 01…05_*.md, PROMPT_DLA_MODELU.md
  fixtures/
    programmes/<program>.json   120 programów holdoutu 3: siatka fragmentów, wyniki klatek, decyzja profilu, fale planera
                                par 4/6/8, granica i dokładne wejścia land_v2, wynik oczekiwany, prawda (ground truth)
    model_samples/<program>/    5 próbek obrazowych (PNG luma 384×216 bez strat) + oczekiwana maska, składowe, progi,
                                wyniki klatek, cięcia, dHash, końce plansz   [tylko gałąź adskip-catchup-klatki i ZIP]
    export_report.json          raport eksportu: 120/120 bez różnic względem zapisanego przebiegu v2.1, 0 prób sieci
  tools/
    check_fixtures.py           referencyjna kontrola fixtures (wzorzec testów JUnit): 120/120 zgodnych
    check_model_samples.py      kontrola próbek obrazowych: 5/5 zgodnych
  skrypty_robocze/              skrypty pomocnicze z sesji (przebiegi, etykietowanie prawdy, symulacje), kopie
                                wcześniejszych wersji detektora; README.md opisuje każdy plik
```

Generatory fixtures: `prototype/export_fixtures.py` i `prototype/export_model_samples.py`. Do działania potrzebują
pamięci klatek holdoutu 3 (`prototype/out_holdout3/*_frames`, 4,5 GB, nie w repozytorium).

Pozostałe pliki repozytorium:

- Pamięć kanałów: `prototype/pamiec_kanalow.json` (plansze + flagi z holdoutu 2).
- Wybór i prawda holdoutów 2 i 3.
- Wyniki programów: `prototype/out_v21_h3/*/wyniki_v2.json` i inne.
- Raporty i paczki Gemini.

Tylko w ZIP (nie w publicznym repozytorium, bo to fragmenty audycji TV):
`nuvio_decode_samples/`, czyli 5 pełnych fragmentów TS (1,4–6,7 MB) i ich wycięte początki z oczekiwanym wynikiem
ffmpeg. Służą do testu dekodowania na urządzeniu.

## 6. Bezpieczeństwo (twarde zasady)

- Playlisty i linki kanałów zawierają **token** użytkownika. Nigdy nie zapisuj ich w kodzie, testach, logach, commitach
  ani raportach. W logach pisz `<UKRYTE>`. Fixtures nie zawierają adresów, tylko czasy, długości i klucze klatek.
- Nie dotykaj gałęzi `main` ani wydań aplikacji w repozytorium bez zgody właściciela. Pracuj na osobnej gałęzi
  (np. `adskip-integration`) i otwórz PR dopiero na prośbę właściciela.
- Bez identyfikatorów modeli AI w commitach i plikach.
- Dane osobowe właściciela (e-mail itp.) nie trafiają do plików ani do zapytań do usług zewnętrznych.
