# 01. Algorytm AdSkip v2.1: specyfikacja do portu

Źródło prawdy to kod `adskip_detect.py` + `prototype/adprobe_v2.py` oraz fixtures (`04_FIXTURES_TESTY.md`). Ten
dokument mówi, **co** port ma robić i z jakimi stałymi, z odwołaniami do funkcji. Logikę bez I/O (planer, lądowanie,
histereza, profil, model maski) przenieś **linia po linii**. Fixtures sprawdzają ją dokładnie: te same fale
indeksów i te same lądowania co do bitu.

## 0. Pojęcia i skala czasu

- **S**: start programu z EPG (epoch, s, UTC).
- **Czasy** w algorytmie to sekundy względem S (ujemne = przed EPG).
- **P / R**: klatka „z logo” (program) albo „bez logo” (reklama, zapowiedź, plansza). Wynik klatki (score) to
  korelacja kształtu gradientu w masce logo, 0…1.
- **Fragment i**: i-ty fragment HLS listy. `grid[i] = wall_i − S`, gdzie `wall_i` to `#EXT-X-PROGRAM-DATE-TIME`
  fragmentu (epoch s). Planer liczy w **indeksach** fragmentów.
- **Luma**: obraz 384×216 (W×H), skala szarości 0…255 w pełnym zakresie (patrz 03, przeliczenie z zakresu TV),
  `float32`.

## 1. Lista fragmentów (wejście)

- Link: link kanału na żywo + `utc=<S−180>&lutc=<teraz>` (rodzaj catch-upu **Shift** w Nuvio:
  `LiveTvCatchupLinks.link(liveUrl, catchup, startMs=(S−180)·1000, stopMs, nowMs, null, false)`). Dostawca zwraca
  **listę mediów HLS** (bez listy wariantów), ~3 h fragmentów ~6,1–6,6 s od `S − 180`.
- Parsowanie jak `adprobe.media()`:
  - `#EXTINF:<dur>` to długość;
  - `#EXT-X-PROGRAM-DATE-TIME` to `wall`;
  - linia URI (względna → `urljoin` z adresem listy);
  - fragmenty bez PDT są pomijane.
- `seg_s` = mediana długości.
- Inne rodzaje catch-upu (Xtream `/timeshift/`, Flussonic, Default/Append) **nie były testowane**. Gdy odpowiedź nie
  jest listą HLS z PDT, detektor się wyłącza (brak przycisku, bez błędu dla widza).
- Program „od początku” (start-over, program jeszcze trwa): ta sama lista. Jest krótsza (kończy się na „teraz”) i
  algorytm działa na tym, co jest. Planer nie wyjdzie poza listę (`_ok`, `seg_of`).

## 2. Klatka próbna fragmentu

Pierwsza klatka kluczowa fragmentu, bez usuwania przeplotu:

- **Pobranie** strumieniowe do końca 2. PES wideo licząc od PES z klatką kluczową: `ts_cut.KeyframeCutter`,
  `n_pes = 2`, limit 700 000 B. Gdy na początku nie ma NAL IDR(5)/SPS(7), czytaj zwykłe 700 KB.
  - Mediana ~140 KB, p95 ~290 KB.
  - `n_pes = 1` dekoduje się tylko w 146/400 przypadków, więc musi być 2.
  - Dostawca nie obsługuje `Range`: czytaj początek odpowiedzi i zamknij połączenie.
- **Dekodowanie** pierwszej klatki kluczowej, skalowanie „area” prosto do 384×216, skala szarości (`luma_keyframe`).
- **Błąd** (sieć/dekodowanie) po jednym ponowieniu: wynik `None`. To **nie** jest „R”: planer pomija fragment i
  pyta sąsiadów (`StartPlanner.feed/_new`).

## 3. Model maski kanału: `ChannelModel(lumas)`

Stałe:

| Stała | Wartość |
|---|---|
| `LEARN_EDGE` | 24 |
| `pre_persist` | 0,45 |
| `keep_frac` | 0,6 |
| `persist` | 0,80 |
| `min_px` | 12 (narożna: 8) |
| `reach` | 2 |
| ramka | 4 px |
| próg letterboxu | średnia < 15 |
| stabilne | persist ≥ 0,9, najwyżej 3 |

1. **Gradient**: `gx[:,1:-1] = g[:,2:] − g[:,:-2]`, `gy[1:-1,:] = g[2:,:] − g[:-2,:]`, magnituda `|gx| + |gy|`.
   Krawędź uczenia: magnituda > 24.
2. **Maska wstępna**: piksele z krawędzią w ≥ 45 % klatek. Czyszczenie `_clean`:
   - wyzeruj ramkę 4 px;
   - wiersz lub kolumnę z > 50 % maski wyzeruj tylko wtedy, gdy obszar za nią (do brzegu) w medianie klatek ma
     średnią < 15 (letterbox / pillarbox).
3. **Odrzucenie reklam**: wynik wstępny klatki = udział jej krawędzi (po dylatacji 3×3) w masce wstępnej. Zostaw
   `max(4, ⌈0,6·N⌉)` klatek z najwyższym wynikiem (`kept`). Gdy maska wstępna < `min_px`, zostaw wszystkie.
4. **Maska końcowa**: piksele z krawędzią w ≥ 80 % zachowanych klatek, potem `_clean`.
5. **Składowe spójne** (`components`, sąsiedztwo 5×5 = reach 2). Odrzuć < `min_px`. Dla każdej składowej:
   - `box` = jej prostokąt + 2 px marginesu (przycięty do obrazu);
   - `near` = dylatacja 3×3 składowej w boxie;
   - wzorzec `t` = średnia magnitud zachowanych klatek na pikselach `near`, wyzerowana średnia (`t_zm`), `t_norm`;
   - `persist` = średnia stałości na pikselach składowej.
6. **Główna** = maksimum `persist · px`. **Stabilne** = do 3 innych z `persist ≥ 0,9`, w kolejności `persist·px`.
   **Aktywne** = główna + stabilne („mainbest”).
7. **`score(g)`**: dla każdej aktywnej składowej gradient tylko w jej boxie (piksele brzegowe obrazu jak wyżej:
   kolumna 0 i W−1 mają gx = 0), wektor `a` = magnituda na `near`. Gdy `‖a − ā‖ > 1e-3·√len` i `t_norm > 0`:
   `ncc = (a−ā)·t_zm / (‖a−ā‖·t_norm)`. Wynik = maksimum po składowych, ujemne → 0.

**Progi** (`model_thresholds`, `thresholds`):

- `median` = mediana wyników klatek uczących z `kept`;
- `enter = 0,5·median`, `exit = 0,3·median`.

**Strażnik** (`mask_usable`): są aktywne składowe i `median ≥ 0,15`.

**Histereza** (`hysteresis`):

- Etykiety P/R po kolei w czasie: P→R przy `s ≤ exit`, R→P przy `s ≥ enter`.
- Stan początkowy z pierwszej jednoznacznej próbki (≥ enter albo ≤ exit). Gdy żadnej nie ma:
  `s0 ≥ (enter+exit)/2`.

**Zestawy klatek uczących** (`adprobe_v2.main`):

- **Ciepła**: 30 klatek `idx = ⌊k·(n−1)/29⌋, k = 0…29` z całej listy 3 h. To kilka programów, więc napisy jednego
  programu odpadają.
- **Narożna**: 9 klatek programu w +10…+45 min. Środki `c0 + (c1−c0)·k/8`, `c0 = 600`,
  `c1 = min(2700, 0,9·długość_programu, grid[-1])`, najbliższe fragmenty.
  - Model narożny = `ChannelModel(..., region = 4 narożniki 0,20·W × 0,20·H, min_px = 8)` (`corner_region`,
    `round(W·0,2) = 77`, `round(H·0,2) = 43`).

W aplikacji maska ciepła ma być **pamięcią kanału**: liczona w tle i zapisana. Pomiar czasu (5,7 s) zakłada maskę
gotową. Zimny start (pierwszy raz na kanale) to dodatkowo ~5 fal po 6 klatek (~5,5 s). Patrz 02, §6.

## 4. Profil kanału i decyzje bez planera (`adprobe_v2.main`, w tej kolejności)

1. Model ciepły i progi. **Nieużywalny** → model narożny z 9 klatek (koszt `⌈9/par⌉` rund doliczany do czasu).
   - Narożny używalny → używaj go: `mask = "narożna (pusta maska ciepła)"`, pewność wyniku zawsze LOW.
   - Narożny też nieużywalny → wynik **„samo P”** (nie przewijaj), koniec.
2. Tylko przy masce ciepłej:
   - **NEWS_BAR**: `mask_px > 1800` albo szerokość boxu głównej składowej `> 0,5·W` (`is_news_bar`).
   - **ALWAYS_ON_LOGO**: mediana z [udział klatek uczących z wynikiem > 0,5·median (ten program)] + [te udziały
     z pamięci kanału, inne programy] `> 0,92`.
     - Gdy ALWAYS_ON i pamięć **nie** ma planszy roli AD_END → wynik **„samo P”**, koniec. Logo jest też na reklamach,
       więc nie ma czego szukać.
3. **PROMO_WITH_LOGO**: z pamięci kanału (`load_memory`). Jest spełnione, gdy zachodzi któryś warunek:
   - głosy „drugi blok R w +60…+150 s za pierwszym R→P” w ≥ 50 % programów z pamięci (i ≥ 1);
   - w pamięci jest plansza roli PROMO_END.
4. **Migotanie (statyczne)** `flicker_static`:
   - > 10 składowych;
   - `std/median` wyników klatek `kept` (std populacyjne) > 0,35.
5. Nazwa profilu: ALWAYS > NEWS > PROMO > STD (pierwsze spełnione).

## 5. Planer startu `StartPlanner`: przenieś 1:1

Konstrukcja w v2.1 (`plan_v2.make`):

```
StartPlanner(grid, enter, exit, par=P, lo=-120, hi=480, hi_ext=900, min_block_low=None,
             promo=<profil PROMO>, flicker=<migotanie statyczne>, flicker_n=3)
```

Domyślne z konstruktora:

| Parametr | Wartość |
|---|---|
| `M` | 0 |
| `step` | 20 s |
| `confirm` | 60 → `confirm_at = (30, 60)` |
| `overrun` | 180 |
| `min_block` | 15 |
| `max_probes` | `max(28, 5·par+8)` |
| `promo_range` | (60, 150) |
| `seg` | mediana różnic `grid` |
| `k` | `max(1, round(20/seg))` (u tego dostawcy 3) |

Interfejs:

- `next_wave()` → lista indeksów (≤ par) do pobrania. Pusta = koniec.
- `feed(i, score|None)`.
- `speculative_boundary(free, already)` → pełne fragmenty „na zapas”.
- `result = (b|None, stan, opis)`, `boundary = (a, b)`, `confidence` (`"HIGH"`/`"LOW"`/`None`), `conf_why`, `rounds`.

Zachowanie (szczegóły w docstringu i kodzie):

- **Fala 1**: `m−k, m, m+k, …` (par próbek; m = fragment S, bo M = 0).
- **Przejście R→P** (sąsiednie próbki R, P).
  - **Wczesne odrzucenie**: w oknie potwierdzenia (`g[b] … g[b] + 60 + 7`) są dwa sąsiednie fragmenty R.
  - **Punkty potwierdzenia** +30 i +60 s (tolerancja `min(7, d/3)`), do tego sąsiedzi każdej próbki R w oknie.
  - **Odrzucenie**: < 80 % P, dwa R z rzędu albo okno za krótkie.
- **Zawężanie** przedziału a…b do sąsiednich fragmentów (q = par − liczba żądanych punktów, punkty równomiernie).
- **Długość bloku R** (od pierwszego R do b) ≥ 15 s.
  - Krótszy: dobierz próbki przed blokiem.
  - Nadal krótszy: odrzuć. W v2.1 `min_block_low = None`, czyli bez LOW dla 10–15 s.
- **Blok startujący po EPG+180 s** przy P na początku → „samo P” (to przerwa w programie).
- **PROMO**: po zaakceptowanym R→P sprawdź +60…+150 s co k fragmentów i sąsiadów R.
  - Jest tam blok R (≥ 2 sąsiednie fragmenty) → granica odrzucona jako „zapowiedzi z logo”, szukaj dalej
    (`promo_skipped`, `promo_pairs`).
  - Pojedyncze R → zaakceptuj z LOW.
  - **Fallback v2.1**: gdy dalszej granicy brak (wynik bez b), weź pierwszą odrzuconą jako LOW (`_promo_fallback`,
    wywoływane w `next_wave`).
- **Migotanie dynamiczne**: ≥ 3 osobne P→R→P w etykietach → `_set_flicker()`: punkty +15/+30/+60 s, blok ≥ 30 s,
  bez LOW.
- **Same R** → skoki do przodu `k·2^q` do `hi`, wolne sloty równo do `hi`. **#5 przedłużenie**: ostatnia próbka
  przy `hi` to wciąż R, a blok zaczął się przed EPG+180 (albo wszystko R) → `hi = 900`, `max_probes += 2·par`.
- **Same P** → wstecz (do `lo`) i do przodu (do EPG+180), na zmianę, do par próbek. Gdy nie ma już nic do zapytania
  → „samo P”.
- **P…R bez powrotu logo**, gdy R zaczyna się po EPG+180 → „samo P”.
- **Wyniki bez b**:
  - „samo P” (program już trwa: nie przewijaj);
  - „samo R”, „brak” (nie znaleziono);
  - „limit” (limit próbek).

  Wszystkie oznaczają: nie przewijaj, lądowanie 0,0.

**Pętla fal** (`plan_v2`): przenieś dokładnie, łącznie z kolejnością.

```
pl = make(thr)
spec = {}
extra = 0
switched = False
loop:
  wave = pl.next_wave(); if empty → koniec
  if len(wave) < par: new = pl.speculative_boundary(par − len(wave), set(spec)); spec[i] = pl.rounds dla i w new
  pobierz równolegle klatki fali → score (None przy błędzie); pl.feed(i, v) w kolejności fali
  if pl.rounds == 1 and maska ciepła and not switched:
     ok = wyniki ≠ None; if ok i wszystkie ≤ pl.exit (fala 1 „same R”):
        policz model narożny (leniwie, raz); używalny →
        cv = jego wyniki na klatkach fali 1 (bez None)
        if cv and liczba(cv ≥ enter_narożny) ≥ len(cv)/2:
            switched = True; extra = 1 + ⌈9/par⌉; pl = make(progi narożne); score = model narożny; spec = {}
```

`rounds` wyniku = `pl.rounds + extra (+ ⌈9/par⌉, gdy maska narożna od początku)`.

## 6. Granica: pełne fragmenty (`run_boundary`)

Dla wyniku z b:

1. **Etap 1**: pełne fragmenty a…b. Dla każdego: wszystkie klatki kluczowe (czas od pierwszej klatki kluczowej
   fragmentu, luma) → `score`; cisza; czerń. Wszystkie czasy przesunięte o `grid[i]`.
2. `find_logo` / `logo_rise` na klatkach kluczowych (posortowanych **stabilnie** po czasie: zdublowane PTS zostają
   w kolejności dekodowania).
3. **Etap 2 (v2.1)**, gdy jest `t_logo`: cofaj się o kolejne fragmenty (`i = min(used) − 1 …`), dopóki
   `grid[i] > t_rise − back`, gdzie `back` = 25 s (NEWS_BAR) albo 15 s (pozostałe). Przy migotaniu planera i
   `t_logo > grid[b] + seg_s − 1,5` dobierz też b+1.
4. **Cięcia sceny** `hard_cuts`: histogram luminancji 32 przedziały (0…256), normalizacja do 1, χ² sąsiednich klatek
   kluczowych `Σ (h1−h2)²/(h1+h2)` po niezerowych; cięcie przy χ² ≥ 0,25 (czas = klatka po cięciu).
5. **Końce plansz AD_END** `board_ends`:
   - klatki kluczowe po kolei; klatka „pasuje”, gdy `BumperLibrary.match(g, roles={AD_END})`;
   - koniec ciągu pasujących = czas pierwszej niepasującej;
   - ciąg trwający do końca → ostatnia + 0,5 s.
6. `land_v2(klatki[(t, score)], enter, exit, cisza, czerń, news, cięcia, końce_plansz)`.
7. **Lądowanie** = wynik `land_v2` zaokrąglony do 0,1 s. Gdy `None` (brak stabilnego logo): `grid[b] − 2,0`.

Analiza pełnego fragmentu (stałe ffmpeg, odpowiedniki na Androidzie w 03):

- **Klatki kluczowe**: `-skip_frame nokey`, `select='eq(pict_type,I)'`, `scale=384:216:flags=area`, `format=gray`.
  Czasy z `pts_time` minus pierwsza.
- **Cisza**: `silencedetect=n=-45dB:d=0.2`, pierwsza ścieżka audio. Parowanie start/koniec sekwencyjne
  (osierocony koniec pomijany, start bez końca dostaje +1 s, `_pairs`).
- **Czerń**: `scale=192:108,blackdetect=d=0.04:pic_th=0.92:pix_th=0.10`.
- Czasy ciszy i czerni minus `_start_time` = (PTS pierwszej klatki kluczowej − `format.start_time`, ≥ 0). Dzięki temu
  wszystko jest liczone od pierwszej klatki kluczowej fragmentu.

## 7. Lądowanie `land_v2` (stałe)

Stałe:

| Stała | Wartość | Opis |
|---|---|---|
| `before` | 15 | |
| `after` | 0,5 | |
| `default_back` | 2,0 | |
| `near` | 3 | |
| `strong` | 1,0 | |
| `max_dip` | 6 | |
| `news_before` | 25 | |
| P2 | | cisza ≥ 0,25 s w [t_rise−22, t_rise−2], cięcie ±2 s |

- **t_logo** (`find_logo`): pierwsza klatka kluczowa ≥ enter, po której logo znika najwyżej na 6 s naraz.
  - Zniknięcie = ciąg klatek ≤ exit, liczony od pierwszej takiej klatki do następnej z logo.
  - Ciąg na końcu liczy się do ostatniej klatki + 1 s.
- **t_rise** (`logo_rise`): najwcześniejsza klatka przed t_logo, od której wszystkie do t_logo są > exit.
- **NEWS_BAR**:
  - P1: koniec planszy AD_END w [t_rise−25, t_rise+0,5] → HIGH;
  - P2: najpóźniejszy koniec ciszy ≥ 0,25 s w [t_rise−22, t_rise−2] z cięciem w ±2 s → LOW;
  - P3: t_rise − 8 → LOW.
- **Pozostałe profile**:
  - koniec planszy AD_END w [t_rise−15, t_logo+0,5] → HIGH;
  - inaczej `land` (v1): kandydaci to końce ciszy/czerni:
    - pomiń zdarzenie, gdy `s > t_logo + 0,5` albo `e < t_rise − 15`;
    - przyjmij, gdy `e ≥ t_logo − 3` (dowolna długość) albo trwa ≥ 1 s;
  - lądowanie = `max(min(e, t_logo+0,5))` po kandydatach, nie wcześniej niż `t_rise − 15`;
  - bez kandydatów: `t_logo − 2,0`;
  - pewność z lądowania `None` (nie obniża).

## 8. Pewność i wynik końcowy

`confidence = LOW`, gdy zachodzi którykolwiek z warunków:

- planer dał LOW: PROMO z pojedynczym R, pojedyncze R w oknie potwierdzenia, fallback PROMO;
- lądowanie dało LOW (NEWS_BAR P2/P3);
- maska narożna (od początku albo po przełączeniu).

W pozostałych przypadkach `HIGH`.

Wynik bez b („samo P”, „samo R”, „brak”, „limit”): lądowanie 0,0, HIGH, czyli **nie przewijaj**.

Ocena (`eval_v2.py`, do akceptacji):

- **ściśle dobrze**: lądowanie − start ∈ [−5, +2] s;
- **szkodliwe**: lądowanie > 0,5 s i > start + 2 s, przy stanie innym niż „samo P”.
- Programy z prawdą „samo P” są dobrze, gdy nie przewinięto.

## 9. Pamięć kanału (`load_memory`, `bumper_memory.py`, `BumperLibrary`)

Na kanał trzymaj:

- **Programy** z polami:
  - `S`;
  - `r2p`: offset pierwszego R→P z okna;
  - `second_r`: drugi blok R w +60…+150 s;
  - `always_frac`;
  - **plansze**: dHash 64 bit + wektor środka 27×48 = 1296 float + rola + słowo.
- W ocenie pamięć brała tylko **inne** programy (|ΔS| ≥ 3 h). W aplikacji to naturalne: pamięć pochodzi z wcześniej
  obejrzanych lub przeanalizowanych programów.
- **`dhash`**: obraz uśredniony w blokach 8×9 (`_box`: granice `linspace(0, H, 9)` i `linspace(0, W, 10)` rzutowane
  na int). Bit k = blok[r][c] > blok[r][c+1], kolejno wierszami; bit 0 = najmłodszy.
- **`centre_vec`**: środek kadru [H/4 : 3H/4, W/4 : 3W/4], uśredniony do 27×48, wyzerowana średnia, norma 1.
- **`match`**: Hamming ≤ 10 i iloczyn skalarny wektorów ≥ 0,80, najlepszy po NCC. Dodawanie bez duplikatów:
  Hamming ≤ 6, NCC ≥ 0,9, ta sama rola.
- **Rola planszy** z OCR (`BUMPER_WORDS`, regexy w `adskip_detect.py`) i otoczenia (`bumper_role`):
  - ZA_CHWILĘ / PROMOCJA → PROMO_END;
  - po planszy logo stabilne (≥ 80 % P w następnych ≥ 5 próbkach) → AD_END;
  - po planszy ≥ 2 z 3 następnych R → AD_START.
- Bez pamięci (ablacja v2 na holdoucie 2, `results/v2_2026-12-06/ablacja_bez_pamieci_dev_holdout2.md`): 70,5 %
  zamiast 72,6 % ściśle, szkodliwe bez zmian (5/95). Pamięć jest więc
  **drugorzędna**: można ją dodać w drugim etapie (patrz 02).

## 10. Czas do wyniku (model `replay.est_time`)

```
t = rounds · ROUND[par]                          ROUND = {4: 1,07, 6: 1,11, 8: 1,17} s  (runda klatek próbnych)
dla etapu 1 i 2 pełnych fragmentów (bez tych pobranych na zapas):
    fale po ≤ par fragmentów: t += FULL_ROUND[n]  FULL_ROUND = {1: 1,38, 2: 1,38, 3: 1,43, 4: 1,50, 5: 1,55, 6–8: 1,57} s
    t = max(t, (runda_zamówienia − 1)·ROUND + FULL_ROUND[ile zamówiono w tej rundzie]) dla użytych „na zapas”
t += 0,3 s                                       (analiza granicy na serwerze: ffmpeg ~1 s / fragment na 4 rdzeniach)
```

Na urządzeniu analiza granicy będzie wolniejsza (patrz 03, §6: budżet i optymalizacja zachowująca wynik).

## 11. Co celowo jest wyłączone w v2.1

- `--lazy-boundary` (leniwa granica #4): na ślepym holdoucie 3 dała 9 z 13 pogorszeń.
- `--short-low` (bloki 10–15 s jako LOW): 1 trafny i 3 szkodliwe na 6.
- Mediana przesunięcia M per kanał (M = 0).
- `yadif` (usuwanie przeplotu): bez zmian w wynikach, −1/3 czasu dekodowania.
