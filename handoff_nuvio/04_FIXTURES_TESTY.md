# 04. Złote dane testowe (fixtures) i akceptacja

Wszystkie fixtures pochodzą z **offline powtórki v2.1** na ślepym holdoucie 3 (120 programów, 40 kanałów, 1/2/6.12.2026):

- skrypt `prototype/export_fixtures.py`;
- wejście: lista fragmentów z `segments.json` (bez adresów), klatki `.npy` i pełne fragmenty z pamięci;
- **bez sieci**: 0 prób.

Powtórka dała **identyczne** wyniki jak zapisany przebieg v2.1 (`prototype/out_v21_h3`) we wszystkich 120 programach
i dla par 4/6/8. Szczegóły: `fixtures/export_report.json`.

Kontrole referencyjne (Python, bez ffmpeg):

```
python3 handoff_nuvio/tools/check_fixtures.py        # programów 120, zgodnych 120
python3 handoff_nuvio/tools/check_model_samples.py   # próbek 5, zgodnych 5   (wymaga Pillow i numpy)
```

Testy JUnit w Kotlinie mają robić **to samo**, co te dwa skrypty. Czytaj je jako specyfikację testów.

## 1. `fixtures/programmes/<program>.json` (120 plików, ~3,8 MB)

| Pole | Treść |
|---|---|
| `id`, `channel`, `epg_start_utc`, `duration_min`, `licence`, `title` | Opis programu (start EPG w UTC) |
| `segment_s` | Mediana długości fragmentu |
| `grid` | Początki **wszystkich** fragmentów listy względem startu z EPG [s], ~1650 liczb (3 miejsca po przecinku) |
| `window_idx`, `warm_idx`, `corner_idx` | Indeksy: okno −180…+900 s, klatki ciepłe (30), narożne (9) |
| `frame_keys` | Indeks → klucz klatki (czas ścienny w ms). Tylko informacyjnie |
| `missing_frames` | Indeksy bez klatki (błąd pobrania/dekodowania), czyli `None` |
| `profile` | Decyzja profilu: `name`, `news`, `always`, `promo`, `flicker`, `mask`, `bumper_roles`, `always_frac_memory`, … |
| `models.warm` / `models.corner` | `learn_idx`, `summary` (składowe: `px`, `persist`, `box_y0y1x0x1`; `main`, `stable`), `kept`, `pre_scores`, `learn_scores`, `thresholds` (`median`, `enter`, `exit`), `usable`, `mask_px`, `main_width`, `active`, **`scores`**. `scores` to wynik klatki dla każdego indeksu z okna i zestawów uczących oraz o który pytał planer; `null` = brak klatki. `corner` jest tylko wtedy, gdy model narożny był liczony |
| `planners.par4/par6/par8` | Lista planerów (1 albo 2 przy przełączeniu na maskę narożną), każdy z polami opisanymi niżej |
| `land_calls` | Każde wywołanie `land_v2`: `boundary` [a, b], `inputs` (patrz niżej), `expected` (`landing`, `t_logo`, `why`, `conf`), `expected_no_black` (wariant bez czerni, 03 §5) |
| `expected.par4/par6/par8` | Wynik końcowy jak w `wyniki_v2.json` (patrz niżej) |
| `truth` | Prawda: `start` [s względem EPG], `kind`, `note`, opcjonalnie `ok_from`, `expect: "samo P"` |

Pola planera (`planners.parN[]`):

- `enter`, `exit`;
- `kwargs` (`lo`, `hi`, `hi_ext`, `min_block_low`, `promo`, `flicker`, `flicker_n`);
- **`waves`**: kolejne wyniki `next_wave()`, ostatnia pusta;
- **`spec`**: wywołania `speculative_boundary`: `after_wave`, `free_slots`, `already`, `picked`;
- `result` [b, stan, opis], `boundary` [a, b], `confidence`, `conf_why`, `rounds`;
- `asked`, `failed`, `extended`, `flicker`, `promo_skipped`, `rejected`, `k`, `seg`, `max_probes`.

Wejścia `land_v2` (`land_calls[].inputs`):

- `keyframes` [[t, score]…] posortowane stabilnie;
- `enter`, `exit`;
- `silence`, `black` [[s, e]…];
- `news`;
- `cuts` [[t, χ²]…];
- `ad_end` [t…].

Wszystkie liczby to pełne `double`. Porównuj **dokładnie** (|Δ| < 1e-9).

Pola wyniku końcowego (`expected.parN`):

- `state`, `landing` (0,1 s), `confidence`, `conf_why`, `rounds`, `probes`;
- `corner_switch`, `seg_b`, `start_seg_off`, `full_segments`, `stages`, `t` (model czasu), `spec`, `thr`;
- `boundary`: `landing`, `t_logo`, `why`, `land_conf`, `stage1`, `stage2`, `used`, `board_ends`.

**Test planera** (wzorzec: `replay()` w `check_fixtures.py`):

1. `planner = AdSkipPlanner(grid, planners[0].enter, planners[0].exit, par, kwargs…)`.
2. Pętla jak `plan_v2` (01, §5). Wyniki klatek z `models.<warm|corner>.scores`. Maska narożna od początku, gdy
   `profile.mask ≠ "ciepła 30"`.
3. Po każdej fali porównaj z `waves[k]`; zamówienia „na zapas” z `spec[*].picked`.
4. Na końcu porównaj `result`, `boundary`, `confidence`, `rounds` (+ dodatki rund), `spec` z `expected`.
5. Planer pytający o indeks bez wyniku w `scores` oznacza błąd portu.

**Test lądowania**: `landV2(inputs)` == `expected` i `landV2(inputs z black = [])` == `expected_no_black`.

**Test profilu** (wzorzec: `profile_decision()`): z `models.warm` i `profile.always_frac_memory`, `profile.promo`,
`profile.bumper_roles` wyznacz `name`, `news`, `always`, `flicker`, `mask` i „samo P bez planera”.

**Test złożenia wyniku**:

- lądowanie: wynik `land_v2` (granica = `boundary` planera) zaokrąglony do 0,1 s, a gdy `null`: `grid[b] − 2,0`;
- pewność: LOW przy planerze LOW, lądowaniu LOW albo masce narożnej;
- porównaj z `expected` (`landing` ±0,05, `confidence`, `state`, `rounds`).

Zalecane umieszczenie w Nuvio:

- dane: `app/src/test/resources/adskip/programmes/*.json`;
- test: `app/src/test/java/com/nuvio/tv/reshaped/livetv/adskip/AdSkipFixturesTest.kt`;
- jeden test na plik (parametryzowany JUnit4 `@RunWith(Parameterized::class)`) albo jeden test z listą różnic;
- JSON: `org.json` jest w Androidzie, ale w testach JVM to atrapy. Użyj kotlinx.serialization / Gson / Moshi, czyli
  tego, co już jest w projekcie.

## 2. `fixtures/model_samples/<program>/` (5 próbek, ~15 MB PNG; gałąź `adskip-catchup-klatki` i ZIP)

| Próbka | Co sprawdza |
|---|---|
| `PL_TVN_20261201_1030Z` | STD, lądowanie na końcu ciszy (+24,3 s, prawda +24,4) |
| `PL_TVN_Turbo_20261201_0725Z` | koniec planszy AD_END z pamięci kanału (dHash + wektor środka), czerń |
| `PL_wPolsce_pl_HD_20261202_1000Z` | NEWS_BAR, maska belki > 1800 px, plansza AD_END (P1) |
| `PL_Polsat_News_HD_20261202_1700Z` | NEWS_BAR P2: cięcie sceny (χ²) + koniec ciszy, LOW |
| `PL_TV_Puls_20261201_1800Z` | przełączenie na maskę narożną po fali 1 „same R”, model narożny, LOW |

Zawartość katalogu:

- `frames/<indeks>.png`: luma 384×216 (8 bit, bez strat): ciepłe 30, narożne 9 (gdy liczone), próbki planera par 6.
- `kf/<fragment>_<k>.png`: wszystkie klatki kluczowe pełnych fragmentów granicy.
- `mask_warm.png`, `mask_corner.png`: maska (255 = maska).
- `expected.json`:
  - `warm` / `corner`: `summary`, `kept`, `pre_scores`, `learn_scores`, `thresholds`, `mask_px`, `active`, `usable`,
    `news_bar`, `flicker_static`, `learn_idx`;
  - `frame_scores_warm` / `frame_scores_corner`: wynik każdej klatki z `frames/`;
  - `boundary.keyframes[]`: `file`, `t`, `score`, `dhash` (hex, 64 bit), `centre_vec_head` (8 pierwszych wartości),
    `centre_vec_l1`, `ad_end_match`;
  - `boundary.hard_cuts`, `boundary.board_ends`;
  - `boundary.segments`: czasy klatek kluczowych, cisza, czerń, przesunięcie startu na fragment.

Tolerancje:

- maska, składowe, `kept`, dHash: **dokładnie**;
- wyniki, progi: |Δ| ≤ 1e-4 (float32 w numpy);
- wektor środka: |Δ| ≤ 1e-5;
- czasy: ±1e-3 s.

Klatki granicy i wyniki zgadzają się z `inputs` wywołania `land_v2` w `fixtures/programmes/<program>.json`, więc
model, lądowanie i planer tworzą jeden spójny łańcuch.

Plansze AD_END wymagają pamięci kanału: `prototype/pamiec_kanalow.json`, bez programów z |ΔS| < 3 h, jak
`load_memory`.

## 3. Próbki TS do dekodowania: `nuvio_decode_samples/` (tylko ZIP, ~16 MB)

5 katalogów jak wyżej. W każdym:

- `segment_<i>_full.ts`: pełny fragment, ten z największą liczbą zdarzeń ciszy/czerni wśród fragmentów granicy;
- `segment_<i>_cut.ts`: wycięty początek (ts_cut, `cut_bytes`);
- `segment_<i>_cut_luma.png`: luma z ffmpeg;
- `expected.json`: `analysis.keyframe_times`, `silence`, `black`, `start_shift`, `offset`.

Testy instrumentalne (urządzenie):

| Element | Kryterium |
|---|---|
| Cięcie | długość = `cut_bytes` |
| Luma | średnia \|Δ\| ≤ 1,5 poziomu względem PNG |
| Klatki kluczowe | liczba równa, czasy ±0,02 s |
| Cisza / czerń | ±0,05 s |

Kodeki w próbkach: H.264 1080i + MP2. AC-3 i AAC występują na 3 kanałach (03, §1), więc próbek z nimi tu nie ma.
Sprawdź je na żywo.

## 4. Akceptacja całości

1. **JVM**: 120/120 programów i 5/5 próbek zgodnych, jak w skryptach Pythona. Warunek konieczny.
2. **Urządzenie, dekodowanie**: kryteria z §3.
3. **Urządzenie, end-to-end** na żywych programach z archiwum (7 dni wstecz u dostawcy, programy z holdoutu 3
   są już za stare):
   - **zgodność z Pythonem**: na tych samych ≥ 30 programach uruchom też `prototype/adprobe_v2.py`. Stan i lądowanie
     ±0,5 s zgodne w ≥ 90 %. Różnice tylko z dekodowania;
   - **czas** (par 6, Wi-Fi/Ethernet): mediana ≤ 7 s od startu odtwarzania do oferty przy masce w pamięci kanału,
     p90 ≤ 10 s. Zimny start +~5,5 s;
   - **skuteczność**: oczekiwanie jak v2.1 (holdout 3: ~54 % ściśle, ~6 % szkodliwych). Nie oczekuj lepszej.
     Gorsza o > 5 pkt proc. oznacza błąd portu.
4. **UX**: przycisk nie zasłania karty info i banera. „Cofnij” działa. Brak oferty, gdy widz już przewinął.
   Zap / Back anuluje detekcję. Brak tokenów w logach (grep po nazwie hosta dostawcy).

## 5. Inne dane w repozytorium

| Plik | Treść |
|---|---|
| `prototype/ground_truth_holdout3.json`, `holdout3_selection.json` (+ `.sha256`) | Prawda i wybór holdoutu 3 |
| `prototype/ground_truth_holdout2.json`, `holdout2_selection.json` | Zbiór roboczy (95) |
| `prototype/out_v21_h3/*/wyniki_v2.json` | Zapisane przebiegi v2.1 (okna z wynikami, granice) |
| `prototype/out_v21_h2/*/wyniki_v2.json` | j.w., holdout 2 |
| `prototype/out_v2_h3`, `out_v2_h2` | j.w., zamrożone v2 |
| `prototype/out_holdout3/*/wyniki.json` | j.w., v1 |
| `results/v2_2026-12-06/*.md` | Tabele: porównanie v1 → v2 → v2.1, mechanizmy, oceny programów |
| `prototype/test_adskip.py` | 60 testów jednostkowych rdzenia: przypadki brzegowe planera i lądowania, warte przeniesienia |
