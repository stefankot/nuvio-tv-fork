# Optymalizacja algorytmu pomijania reklam w catch-upie: przed i po (6.12.2026)

Podstawa: zewnętrzna analiza architektury (11 problemów P1–P11, diffy do `adskip_detect.py` i `replay.py`, plan 5 eksperymentów). Wdrożyłem P1–P10 i zmierzyłem efekt na tych samych 21 programach co 5.12: prawdziwy przebieg, odtwarzanie bez sieci i pomiar u dostawcy.

> **Korekta z 6.12 (później tego dnia), szczegóły w `SPRAWDZENIE_2026-12-06.md`:**
> - **Czasy w tym pliku są za optymistyczne.** Model liczył pełne fragmenty granicy jako jedną falę po 1,33 s. Zmierzona fala 6–8 pełnych fragmentów trwa 1,57 s, a granica bywa pobierana w dwóch etapach. Po poprawce na tych 21 programach:
>   - 6 naraz z cięciem TS: **4,8 s i 10/21 ≤ 5 s** (nie 4,4 s i 20/21);
>   - 8 naraz: **4,2 s i 16/21**.
> - **86% nie potwierdziło się na niezależnym zbiorze:** na 95 nowych programach jest **62%** (CI 52–71%).

## Wynik w skrócie

| Miara | Przed (kod z 5.12) | Po (6.12) |
|---|---|---|
| Skuteczność (błąd −5…+2 s albo brak przewijania bez reklam) | 18/21 = 86% | **18/21 = 86%**, te same lądowania co do 0,1 s |
| Czas do wyniku, średnio (4 naraz, próbka 700 KB) | 7,3 s | 6,5 s |
| Czas do wyniku, średnio (**6 naraz, cięcie TS**) | — | 4,4 s (3,3–7,0 s); po korekcie 4,8 s |
| Programy z wynikiem ≤ 5 s | 0/21 | 20/21 (6 naraz, cięcie TS); po korekcie 10/21, przy 8 naraz 16/21 |
| Dane na start programu | ~25 MB | ~21 MB (6 naraz, cięcie TS) |
| Poprawne przy 10% utraconych próbek (bez ponowienia / z ponowieniem) | 76,3% / 85,0% | 82,3% / 85,4% |
| `ChannelModel.score()` na klatkę | 1,7 ms | 0,04 ms (~40×), wynik identyczny |
| Testy bez sieci | 14 | 57, wszystkie OK |

Czasy liczone są z rund z prawdziwego przebiegu, pomnożonych przez czas rundy zmierzony u dostawcy 6.12. Pomiar był z serwera w chmurze, nie z Twojej sieci domowej ani z Android TV.

## 1. Co zmieniłem

| ID | Problem wskazany w analizie | Co zrobiłem | Zgodnie z analizą? |
|---|---|---|---|
| P1 | Nieudana próbka = 0,0 = reklama | `feed(i, None)` = nieznany; ponowienie raz w adapterze. **Dodatkowo:** zamiast nieudanego fragmentu planer pyta o obu sąsiadów; gdy nie da się zawęzić, granica z pełnych fragmentów a…b; gdy nie da się sprawdzić długości bloku, kandydat odrzucony | Rozszerzone: sam None z analizy był w symulacji gorszy niż stary kod (sekcja 4) |
| P2 | `logo_rise()` przy zdublowanym PTS bierze złą klatkę | Nowa funkcja `find_logo()` zwraca czas i indeks; `logo_rise(idx=)`; sortowanie klatek stabilnie po samym czasie | Tak |
| P3 | Histereza zaczyna od niejednoznacznej próbki | Stan początkowy z pierwszej próbki ≥ wejście albo ≤ zejście | Tak |
| P4 | `_fill()`: martwy kod, dzielenie przez 0 przy par=1 | Usunięte | Tak |
| P5 | Brak wczesnego odrzucenia; `rejected` po parze (a, b) | Dwa sąsiednie R w oknie potwierdzenia → odrzucenie od razu; `rejected` po b | Tak |
| P6 | Planer nie skaluje się z `par` | `max_probes = max(28, 5·par+8)`; skoki tylko do `hi` (`_jump`); „same P” do `par` próbek w obie strony; czas pełnych fragmentów / par | Tak |
| P7 | `score()` liczy pełnoekranowo nieużywane cechy | ROI-NCC tylko dla głównej + do 3 stabilnych składowych, wzorzec znormalizowany przy nauce; usunięte cechy `ori`/`edge`, łączenia `main`/`mean` i Otsu | Tak |
| P8 | Pełne fragmenty granicy dopiero po planerze | `speculative_boundary()`: pobieranie na zapas w wolnych slotach fali (adprobe i replay) | Tak |
| P9 | ffprobe + ffmpeg osobno; parser ciszy gubi ujemne czasy i rozjeżdża pary | Jedno wywołanie ffmpeg z `showinfo`; `-?` w wyrażeniach (też czerń); sekwencyjne `_pairs` | Tak |
| P10 | Wariant `fine_gap=3` bez zapasowego lądowania | Wariant usunięty w całości (planer ma jedną ścieżkę); zapasowe lądowanie b − 1,5 s wspólne | Tak (opcja „usunąć”) |
| P11 | Długa czerń za `t_logo` przycinana | **Nie wdrożone**: analiza nie dała poprawki, tylko eksperyment 3 (czerń z głośnym dźwiękiem). TV 6 dalej +1,2 s, w kryterium | — |
| Zmiana 4 | Cięcie TS ~200 KB (w analizie tylko model) | **Wdrożone i zmierzone**: `prototype/ts_cut.py`, `adprobe.py --ts-cut` | Ponad analizę |

Zgodnie z ostrzeżeniem analizy nie zmieniałem `strong` w `land()` (0,8 s naprawiłoby wPolsce, ale to dopasowanie do jednego kanału).

**Pliki:**
- `adskip_detect.py`: P1–P7, P9.
- `prototype/adprobe.py`: v4 (P1, P8, P10, `--par`, `--extra-par`, `--ts-cut`, `--no-spec`, czas `est_s`).
- `replay.py`: diff 2 z analizy, `--par`, `--probe-s`, Monte Carlo utraty.
- `prototype/test_adskip.py`: 57 testów.
- Nowe narzędzia: `prototype/ts_cut.py`, `par_bench.py`, `idr_size.py`, `fail_sim.py`, `compare_opt.py`, `ncc_check.py`.
- Kod sprzed optymalizacji do porównań: `prototype/before_opt/`.

## 2. Skuteczność przed i po (prawdziwy przebieg, 21 programów)

`prototype/out_opt/` to ten sam przebieg co `out_fix/` z 5.12 (`adprobe.py --quick`, klatki z pamięci podręcznej, pełne fragmenty granicy analizowane od nowa nowym kodem), na kodzie po optymalizacji, przy 4, 6 i 8 zapytaniach naraz:
- **Lądowania:** wszystkie 21 identyczne jak przed, przy każdej równoległości i przy zimnym starcie (16 klatek).
- **Klatki kluczowe granicy** z nowego `keyframes_all()` (P9): identyczne.

| Kanał | Zbiór | Prawdziwy start | Lądowanie przed | Lądowanie po (4/6/8 naraz, prawdziwy przebieg) | Błąd | OK | Rundy przed → po 4/6/8 | Czas przed → po (6 naraz, cięcie TS) |
|---|---|---|---|---|---|---|---|---|
| Polsat HD | strojący | +56.6 | 56.9 | 56.9 | +0.3 | tak | 4 → 4/3/3 | 8.3 → 5.0 s |
| Polsat News HD | strojący | +16.6 | 17.0 | 17.0 | +0.4 | tak | 3 → 3/3/3 | 5.6 → 3.6 s |
| TV4 HD | strojący | +17.7 | 18.1 | 18.1 | +0.4 | tak | 4 → 4/4/4 | 6.9 → 4.7 s |
| TVN | strojący | +99.4 | 98.5 | 98.5 | -0.9 | tak | 4 → 4/3/2 | 6.9 → 4.9 s |
| TVN 24 | strojący | +6.5 | 6.0 | 6.0 | -0.5 | tak | 3 → 3/3/3 | 5.5 → 3.6 s |
| TVP Info | strojący | +28.0 | nie przewija | nie przewija |  | tak | 5 → 4/3/2 | 6.6 → 3.3 s |
| Nowa TV HD | odłożony | +45.4 | 44.4 | 44.4 | -1.0 | tak | 4 → 4/3/2 | 8.3 → 5.0 s |
| Polsat 2 HD | odłożony | +84.3 | nie przewija | nie przewija | -84.3 | **NIE** | 5 → 4/3/2 | 6.6 → 3.3 s |
| Polsat Cafe HD | odłożony | +114.8 | 115.3 | 115.3 | +0.5 | tak | 5 → 5/3/3 | 9.6 → 5.0 s |
| Stopklatka TV | odłożony | brak reklam | nie przewija | nie przewija |  | tak | 5 → 4/3/2 | 6.6 → 3.3 s |
| TTV | odłożony | +236.7 | 236.3 | 236.3 | -0.4 | tak | 7 → 7/6/4 | 10.9 → 7.0 s |
| TV 6 | odłożony | +65.5 | 66.7 | 66.7 | +1.2 | tak | 3 → 3/2/2 | 5.6 → 3.9 s |
| TV Puls | odłożony | +34.2 | 34.4 | 34.4 | +0.2 | tak | 4 → 4/3/2 | 8.3 → 5.0 s |
| TV Republika | odłożony | brak reklam | nie przewija | nie przewija |  | tak | 5 → 4/3/2 | 6.6 → 3.3 s |
| TVN 24 BiS | odłożony | +134.0 | 133.4 | 133.4 | -0.6 | tak | 4 → 4/3/3 | 8.1 → 4.9 s |
| TVN 7 | odłożony | +64.6 | 63.6 | 63.6 | -1.0 | tak | 3 → 3/2/2 | 5.6 → 3.8 s |
| TVN Style | odłożony | +56.5 | 57.0 | 57.0 | +0.5 | tak | 4 → 4/3/3 | 8.2 → 5.0 s |
| TVN Turbo | odłożony | -14.6 | -14.1 | -14.1 | +0.5 | tak | 3 → 3/3/3 | 6.9 → 5.0 s |
| TVP 1 HD | odłożony | +43.8 | 23.8 | 23.8 | -20.0 | **NIE** | 4 → 4/3/2 | 8.4 → 5.0 s |
| TVP 2 HD | odłożony | +217.2 | 218.2 | 218.2 | +1.0 | tak | 5 → 5/4/3 | 8.3 → 4.7 s |
| wPolsce.pl HD | odłożony | -22.9 | -13.0 | -13.0 | +9.9 | **NIE** | 2 → 2/2/2 | 5.7 → 3.9 s |

Trzy porażki są te same co 5.12 i wynikają z redakcji nadawcy, nie z kodu, którego dotyczyła optymalizacja:
- **wPolsce.pl:** czołówka bez logo, ucina 9,9 s.
- **TVP 1:** autopromocja z logo, lądowanie 20 s za wcześnie (strona bezpieczna).
- **Polsat 2:** blok ~10 s krótszy niż minimum 15 s, nie przewija.

## 3. Czas do wyniku przed i po

### 3.1 Pomiar u dostawcy (`prototype/par_bench.py`, 6.12, z serwera w chmurze)

8 kanałów, 24 rundy na wariant, 1056 zapytań, 0 błędów. Runda = `par` próbek naraz, od wysłania do zdekodowania ostatniej klatki.

| Naraz | Próbka | Runda: mediana / p90 / maks | TTFB mediana | Średnio na próbkę |
|---|---|---|---|---|
| 4 | 700 KB | 1,32 / 1,42 / 1,83 s | 0,60 s | 700 KB |
| 4 | cięcie TS | 1,07 / 1,20 / 1,48 s | 0,60 s | 118 KB |
| 6 | 700 KB | 1,36 / 1,44 / 1,53 s | 0,61 s | 700 KB |
| 6 | cięcie TS | 1,11 / 1,29 / 1,99 s | 0,60 s | 132 KB |
| 8 | 700 KB | 1,41 / 1,54 / 1,68 s | 0,61 s | 700 KB |
| 8 | cięcie TS | 1,17 / 1,26 / 1,41 s | 0,61 s | 132 KB |

Wnioski:
- **8 naraz:** TTFB nie rośnie, runda jest dłuższa o 3% przy 6 naraz i o 7% przy 8, bez błędów. Kryterium analizy (wzrost TTFB < 15% przy zerze błędów) jest spełnione dla 6 i 8, ale tylko z chmury.
- **Cięcie TS** skraca rundę o ~0,25 s, a nie o 0,41 s, jak w modelu analizy (próbka 0,94 s). Przy ~130 KB czas zjada TTFB i rozruch TCP.

### 3.2 Czas do wyniku na 21 programach

Rundy i pełne fragmenty pochodzą z planera; czas rundy z tabeli 3.1; pełny fragment pobiera się w czasie długość / 4,8 (pomiar 5.12) + 0,3 s na dekodowanie granicy. Polecenie: `python3 -I prototype/compare_opt.py`.

| Konfiguracja | strojące | odłożone | razem | próbki śr. | rundy śr. | czas min–maks [s] | czas śr. [s] | ≤ 5 s |
|---|---|---|---|---|---|---|---|---|
| Przed (5.12): par=4, 700 KB — model 1,35 s | 6/6 | 12/15 | 18/21 | 14.3 | 4.1 | 5.6–11.1 | 7.46 | 0/21 |
| Przed (5.12): par=4, 700 KB — zmierzone 1,32 s | 6/6 | 12/15 | 18/21 | 14.3 | 4.1 | 5.5–10.9 | 7.31 | 0/21 |
| Po: par=4, 700 KB, bez zapasu — zmierzone 1,32 s | 6/6 | 12/15 | 18/21 | 14.0 | 3.9 | 5.3–10.9 | 7.06 | 0/21 |
| Po: par=4, 700 KB, z zapasem — zmierzone 1,32 s | 6/6 | 12/15 | 18/21 | 14.0 | 3.9 | 5.3–9.5 | 6.55 | 0/21 |
| Po: par=4, cięcie TS, z zapasem — zmierzone 1,07 s | 6/6 | 12/15 | 18/21 | 14.0 | 3.9 | 4.3–7.8 | 5.57 | 10/21 |
| Po: par=6, 700 KB, z zapasem — zmierzone 1,36 s | 6/6 | 12/15 | 18/21 | 13.7 | 3.1 | 4.1–8.5 | 5.22 | 9/21 |
| Po: par=6, cięcie TS, z zapasem — zmierzone 1,11 s | 6/6 | 12/15 | 18/21 | 13.7 | 3.1 | 3.3–7.0 | 4.44 | 20/21 |
| Po: par=8, 700 KB, z zapasem — zmierzone 1,41 s | 6/6 | 12/15 | 18/21 | 14.9 | 2.6 | 2.8–7.3 | 4.50 | 15/21 |
| Po: par=8, cięcie TS, z zapasem — zmierzone 1,17 s | 6/6 | 12/15 | 18/21 | 14.9 | 2.6 | 2.3–6.3 | 3.88 | 16/21 |

- **Rekomendacja: 6 naraz + cięcie TS + pobieranie na zapas.** Daje 4,4 s średnio i 20/21 ≤ 5 s. Jedyny wyjątek to TTV (7,0 s): blok reklam 4 minuty, start programu +237 s.
- **8 naraz** jest średnio szybsze (3,9 s), ale ma mniej programów ≤ 5 s (16/21). Cztery programy, które przy 6 naraz mają 4,7–5,0 s, wypadają na 5,1–5,2 s: runda jest o 0,06 s dłuższa, a liczba rund ta sama. To efekt progu, nie gorszy algorytm.
- **Zgodność z modelem analizy.** Na jej modelu czasu (1,35 s na rundę) odtwarzam jej liczby dokładnie: 7,2 / 6,7 / 5,2 / 4,4 s. Przy zmierzonym cięciu TS wychodzi wolniej, niż przewidywała:
  - 6 naraz: 4,4 s zamiast 3,9 s;
  - 8 naraz: 3,9 s zamiast 3,3 s.

### 3.3 Dane na start programu

| Wariant | Próbki | Pełne fragmenty (z zapasem) | Razem |
|---|---|---|---|
| przed: 4 naraz, 700 KB | 14,3 × 700 KB = 10,0 MB | 3,7 × 4,1 MB = 15,2 MB | ~25 MB |
| po: 6 naraz, cięcie TS | 13,7 × 148 KB = 2,0 MB | (3,7 + 1,0 zbędnego) × 4,1 MB = 19,3 MB | ~21 MB |

Pobieranie na zapas kosztuje średnio 1 zbędny pełny fragment na program przy 6–8 naraz (0,1 przy 4 naraz). Cięcie TS oszczędza więcej, niż ten zapas kosztuje.

### 3.4 Cięcie TS po pierwszej klatce kluczowej (`prototype/ts_cut.py`, `idr_size.py`)

Reguła: licz początki PES ścieżki wideo i przerwij na początku trzeciego, czyli klatka kluczowa plus jeden PES. Bezpiecznik: 700 KB.

Sprawdzone offline na 190 zapisanych pełnych fragmentach 21 kanałów:
- **Dekodowanie:** 190/190 daje klatkę.
- **Rozmiar:** średnio 148 KB, mediana 139 KB, p90 252 KB, p95 293 KB, maks 393 KB.
- **Do 280 KB** (próg z eksperymentu 1 analizy) mieści się 92,6%. Bezpiecznik 700 KB ma zapas.
- **Wpływ na wynik klatki** względem dekodowania z 700 KB: mediana 0,000, p95 0,008, maks 0,045. Progi to: wejście 0,37–0,50, zejście 0,22–0,30.

Cięcie przerwane na pierwszym PES po klatce kluczowej dekodowało tylko 107/190, stąd jeden PES zapasu.

Uwaga przy okazji: `yadif` (usuwanie przeplotu) bierze sąsiednią klatkę. W 700 KB bywa już druga klatka kluczowa, więc obraz z 700 KB lekko zależy od tego, ile się zmieściło. To argument za eksperymentem 2 analizy (bez `yadif`, sama średnia 5×5), także dla zgodności z Kotlinem.

## 4. Odporność na utracone próbki (P1)

`prototype/fail_sim.py`: Monte Carlo, 200 losowań × 21 programów, każda próbka okna ginie niezależnie. Te same losowania dla każdego kodu; ponowienie oznacza utratę z prawdopodobieństwem p². Kolumna „ocenialne” pomija przebiegi, w których planer wskazał fragment bez zapisanych pełnych danych (tych nie da się ocenić bez sieci).

| Utrata 10% | Poprawne (ocenialne) | Ucięte > 2 s | Z reklamami, a nie przewija | Fałszywe przewinięcie bez reklam |
|---|---|---|---|---|
| przed: 0,0 = reklama | 76,3% | 4,74% | 14,7% | 0% |
| przed + 1 ponowienie | 85,0% | 4,71% | 6,2% | 0% |
| P1 dokładnie z analizy (sam None) | 65,2% | 6,79% | 32,4% | 0% |
| P1 z analizy + 1 ponowienie | 83,5% | 5,12% | 8,6% | 0% |
| **po: None + sąsiedzi** | **82,3%** | 4,90% | 10,3% | 0% |
| **po: None + sąsiedzi + 1 ponowienie** | **85,4%** | 4,83% | 5,9% | 0% |
| bez utraty (odniesienie) | 85,7% | 4,76% | — | 0% |

Przy 5% utraty: przed 81,7% / 85,6% (bez / z ponowieniem), po 84,2% / 85,7%. Pełne wyniki: `results/opt_2026-12-06/fail_sim*.txt`.

Wnioski:
- **Najwięcej daje ponowienie próbki.** Z nim wszystkie wersje są blisko wyniku bez utraty.
- **Sam None z analizy pogarszał wynik:** gubił bloki, bo nieudana próbka zostawiała dziurę 2k fragmentów. Dlatego planer pyta o sąsiadów. To jedyne miejsce, gdzie świadomie odszedłem od analizy, z liczbami.
- **Analiza podawała 4,2% fałszywych przewinięć** programów bez reklam przy 5% utraty w starym kodzie. W mojej symulacji nie było ani jednego, w żadnej wersji, bo pojedyncze zera nie tworzą bloku ≥ 15 s. Test jednostkowy pokazuje jednak taki przypadek przy 7 kolejnych utraconych próbkach: stary kod przewinąłby program bez reklam do +41 s, nowy nie przewija.

## 5. CPU i pamięć (P7)

`prototype/ncc_check.py`: wszystkie 3167 zapisanych klatek 21 kanałów, maska z 30 klatek.

| | Przed | Po |
|---|---|---|
| `score()` na klatkę | 1,68 ms | 0,04 ms (41×) |
| Nauka maski na kanał | 0,10 s | 0,06 s |
| Tablice składowych na kanał | 1676 KB | 350 KB (4,8×) |
| Największa różnica wyniku | — | 3,2·10⁻⁷ |

Analiza podawała 23× i 14× na syntetycznym kanale z 11 składowymi. Na prawdziwych kanałach składowych jest zwykle 2–4, stąd inne proporcje.

## 6. Testy (`prototype/test_adskip.py`, 57 testów, wszystkie OK)

Dotychczasowe przypadki z 4–5.12 (TV4, Polsat, TVP Info, TVN, blok przed EPG − 120 s, przerwa po EPG + 180 s) są teraz sprawdzane przy par = 1, 4, 6 i 8 (par=1 dawniej rzucał ZeroDivisionError). Doszły testy regresji:
- **P1:** utracone próbki w programie bez reklam → samo P; utracona próbka w bloku albo za blokiem → blok znaleziony; nieudany fragment przy granicy → przedział a…b do pełnego pobrania; niesprawdzalna długość bloku → bez przewijania.
- **P2:** zdublowany PTS (wzór TVP 1) → właściwe `t_rise`, czerń 16 s przed logo poza oknem.
- **P3:** niejednoznaczna próbka na lewym brzegu.
- **P6:** limit próbek; skoki „same R” nie wychodzą poza `hi`.
- **P7:** ROI-NCC = pełnoekranowa korelacja Pearsona.
- **P8:** pełne fragmenty na zapas trafiają w granicę.
- **P9:** parser ciszy (ujemny start, osierocony koniec, start bez końca).

## 7. Czego nie sprawdziłem

- **Sieć domowa i Android TV.** Wszystkie czasy są z serwera w chmurze. 6–8 zapytań naraz i cięcie TS trzeba zmierzyć u Ciebie, obok grającego ExoPlayera (eksperyment 1 analizy).
- ~~Pełne fragmenty granicy przy 6–8 naraz~~: **zmierzone** później 6.12. Fala 6–8 fragmentów trwa 1,57 s, czasy w sekcji 3 są przez to za niskie (korekta na górze, `SPRAWDZENIE_2026-12-06.md`, sekcja 1).
- ~~Nowy zbiór odłożony~~: **zrobiony** 6.12. 95 nowych programów (eksperyment 5), wynik **62%** (CI 52–71%), nie 86% (`SPRAWDZENIE_2026-12-06.md`, sekcje 2–4).
- **Eksperyment 2 (bez `yadif`): zrobiony.** Ten sam wynik na 24/24 programach, dekodowanie o ~1/3 szybsze, wdrożone.
- **Eksperymenty 3–4** (czerń z głośnością, przerwy w środku programu): nie zrobione, powód w `SPRAWDZENIE_2026-12-06.md`, sekcja 7.

## 8. Jak powtórzyć

```bash
python3 -I prototype/test_adskip.py                                   # 57 testów, bez sieci
python3 -I replay.py data/adskip_data_21.json --par 4,6,8             # planer + lądowanie, bez sieci
python3 -I replay.py data/adskip_data_21.json --par 6 --probe-s 1.11  # 6 naraz, zmierzone cięcie TS
python3 -I prototype/compare_opt.py                                   # tabela 3.2
python3 -I prototype/fail_sim.py                                      # tabela 4
python3 -I prototype/evaluate.py prototype/out_opt prototype/ground_truth_all.json   # prawdziwy przebieg po
python3 -I prototype/evaluate.py prototype/out_fix prototype/ground_truth_all.json   # prawdziwy przebieg przed
# z siecią (playlista z tokenem tylko w pliku lokalnym):
python3 -I prototype/adprobe.py pl.m3u8 --channel "PL: TVN" --epg-start "2026-12-04 16:55" --tz UTC \
    --duration 65 --quick --par 6 --ts-cut --out prototype/out_nowy --gt prototype/ground_truth_all.json
python3 -I prototype/par_bench.py pl.m3u8 --programs prototype/holdout_selection.json   # pomiar 4/6/8 naraz
```

Programy z 4.12 znikną z catch-upu około 11.12, a z 5.12 około 12.12. Odtwarzanie bez sieci (`replay.py`, `compare_opt.py`, `fail_sim.py`, testy) działa zawsze.
