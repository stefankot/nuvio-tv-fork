# Pomijanie reklam przed programem w catch-upie IPTV (polskie kanały): pakiet do przeglądu i optymalizacji algorytmu

Stan na 5.12.2026. Ten jeden plik zawiera wszystko, co potrzebne do analizy bez dostępu do sieci i wideo:
- cel i miary,
- architekturę,
- pomiary u dostawcy,
- opis algorytmu z uzasadnieniem reguł,
- wyniki na 21 programach z 21 kanałów,
- dane do odtworzenia planera i lądowania,
- cały kod.

**Spis treści**
- Część I. Zadanie dla recenzenta
- Część II. Cel, miary i skuteczność
- Część III. Architektura
- Część IV. Parametry
- Część V. Słabe miejsca i kierunki optymalizacji
- Część VI. Pomiary, wyniki i szczegółowy opis algorytmu (z dokumentu projektu)
- Część VII. Jak odtworzyć wyniki bez sieci
- Część VIII. Dane 21 programów (JSON)
- Część IX. Kod
- Część X. Zmiany po sprawdzianie na 15 kanałach (diff)

## Część I. Zadanie dla recenzenta

Przejrzyj algorytm i zaproponuj optymalizacje. Priorytety, w tej kolejności:
1. **Nie ucinać programu.** Lepiej nie przewinąć albo wylądować kilka sekund za wcześnie, niż pominąć początek programu. Dopuszczalny błąd: −5…+2 s.
2. **Czas do wyniku.** Cel: ≤ 5 s od kliknięcia. Obecny szacunek: 5,6–11 s.
3. **Skuteczność ≥ 90% programów.** Obecnie 86% ściśle i 90% w mierze „reklamy pominięte w całości” (Część II).
4. **Prostota.** Kod trafi do Kotlina na Android TV, bez modeli ML i przy małym CPU. Decyzja właściciela: jeśli algorytm działa na ≥ 90% programów, nie komplikuj go dalej. Zmiana, która upraszcza albo przyspiesza przy tej samej skuteczności, jest lepsza niż nowa reguła.

**Zasady oceny:**
- **Sprawdzaj każdą zmianę.** Każdą zmianę planera albo lądowania odtwórz na danych z Części VIII (polecenie w Części VII). Podaj wynik przed i po, osobno dla zbioru strojącego (6 programów) i odłożonego (15).
- **Odtwarzanie bez zmian jest wiarygodne.** Na wszystkich 42 przebiegach (21 programów × 2 warianty planera) daje dokładnie te same lądowania, liczby próbek i rund co prawdziwe przebiegi (pole `recorded`).
- **Nie dopasowuj do pojedynczych kanałów.** 21 programów to mało: niepewność wyniku to około ±15 punktów procentowych. Nie dodawaj reguły, która naprawia jeden kanał, chyba że wynika z ogólnej zasady i nie psuje pozostałych. Zaznacz, które zmiany wymagają nowego zbioru odłożonego.
- **Maska i wynik klatki wymagają obrazów.** Dane pozwalają odtworzyć planer i lądowanie, ale nie uczenie maski ani wynik klatki. Takie zmiany opisz jako eksperyment do wykonania na prawdziwych danych.

**Czego oczekuję w odpowiedzi:**
1. Lista znalezionych problemów (błędy, przypadki brzegowe, ryzyka), każdy z miejscem w kodzie.
2. Proponowane zmiany jako diff do `adskip_detect.py` (albo `replay.py`). Przy każdej wynik odtwarzania przed i po oraz ocena ryzyka.
3. Co można usunąć albo uprościć bez utraty skuteczności.
4. Eksperymenty, które wymagają prawdziwych danych: maska, wynik klatki, przerwy w środku programu, pomiar 8 zapytań naraz.

## Część II. Cel, miary i skuteczność

**Problem.** Catch-up (oglądanie programu po emisji) zaczyna się od godziny z EPG, ale przed programem są reklamy, zapowiedzi i plansze.
- **Przesunięcie prawdziwego startu:** na 18 programach z reklamami od −23 do +237 s względem EPG, mediana ok. +57 s. Dwa programy zaczęły się przed godziną z EPG.
- **Zadanie aplikacji:** sama przeskakuje do prawdziwego początku.
- **Dostawca nie oznacza reklam w strumieniu.** Polskie stacje chowają oprawę (logo, belkę) w czasie reklam, więc główny sygnał to obecność oprawy kanału. Na granicy uzupełniają go cisza i czerń.

**Miary.** Błąd = lądowanie − prawdziwy start, w sekundach.
- Poprawnie: błąd −5…+2 s, albo brak przewijania, gdy przed programem nie ma reklam.
- Najgorszy błąd: fałszywe pominięcie programu (błąd > +2 s).

**Skuteczność** (wariant domyślny; zimny start z 16 klatek i wariant szybszy dają to samo):

| Miara | Wynik |
|---|---|
| Ściśle: błąd −5…+2 s albo brak przewijania tam, gdzie nie ma reklam (21 programów, kod po poprawkach) | 18/21 = **86%** |
| Reklamy pominięte w całości i program nieucięty (TVP 1 się liczy: ląduje zaraz po planszy „Reklama”, przed autopromocją TVP) | 19/21 = **90%** |
| Nie ucina początku programu | 20/21 = **95%** |
| 15 odłożonych, kod zamrożony przed testem (jedyny niezależny wynik) | 11/15 = **73%** |
| 15 odłożonych po poprawkach | 12/15 = **80%** |
| 6 strojących | 6/6 = **100%** |

**Porażki po poprawkach:**
- **wPolsce.pl, +9,9 s.** Po planszy „REKLAMA” jest 13 s czołówki programu bez logo kanału, więc algorytm ucina jej część.
- **TVP 1, −20 s.** Ląduje po planszy „Reklama”, a przed czołówką Wiadomości jest 20 s studia i spotu TVP z logo.
- **Polsat 2, nie przewija.** Blok reklam trwa ~10 s, czyli mniej niż wymagane minimum 15 s.

Szczegóły i tabele per program: Część VI, sekcje 3a i 3b.

**Cele z dokumentu projektu:**
- start w ±3 s w ≥ 90% programów;
- zero fałszywych pominięć dłuższych niż 10 s;
- ≥ 90% przerw w środku programu znalezionych (jeszcze niezaimplementowane);
- wynik ≤ 5 s od kliknięcia.

## Część III. Architektura

### Przepływ

```
Klik „oglądaj od początku” (catch-up)
 │
 ├─ Lista HLS catch-upu: cała od razu (~3 h od START), #EXT-X-PROGRAM-DATE-TIME przy każdym fragmencie
 │    → siatka: początek każdego fragmentu w sekundach względem godziny z EPG (fragmenty 6,2–6,6 s)
 │
 ├─ Maska oprawy kanału (ChannelModel)
 │    ciepły start: z pamięci per kanał
 │    zimny start: 16 klatek z całej listy (4 rundy po 4 próbki), pełna maska (30 klatek) douczana w tle
 │
 ├─ StartPlanner: czysta maszyna stanów, bez I/O
 │    next_wave() → indeksy fragmentów (do 4 naraz)
 │      adapter: pobierz ~700 KB początku fragmentu → zdekoduj pierwszą klatkę I
 │               → luma 384×216 (średnia z bloków) → ChannelModel.score() → feed(i, wynik)
 │    wynik: (fragment, stan)
 │      R→P albo P→R→P → przewiń
 │      samo P, samo R, brak, limit → nie przewijaj
 │
 ├─ Granica: pełne pobranie 2–7 fragmentów wokół przejścia
 │    wszystkie klatki kluczowe (co ~1 s), cisza (silencedetect), czerń (blackdetect)
 │    land() → punkt lądowania w sekundach względem EPG
 │
 └─ Odtwarzacz: start od EPG (+M) od razu, przeskok do przodu, gdy wynik jest gotowy
```

### Moduły

| Plik | Rola |
|---|---|
| `adskip_detect.py` | **Rdzeń do przeniesienia do Kotlina.** Dekodowanie klatki, ciszy i czerni (w prototypie przez ffmpeg, na Androidzie przez MediaCodec). Maska i składowe oprawy oraz wynik klatki (`ChannelModel`). Progi i histereza (`thresholds`, `hysteresis`). Planer (`StartPlanner`). Lądowanie (`land`, `_only_dips`, `logo_rise`). |
| `prototype/adprobe.py` | Uprząż testowa dla jednego programu: <br>- pobiera pierwsze klatki wszystkich fragmentów okna −180…+480 s; <br>- uczy maski; <br>- puszcza planer na tych wynikach, symulując kolejność zapytań; <br>- pobiera fragmenty graniczne i liczy lądowanie; <br>- zapisuje `wyniki.json`. <br>Wymaga dostępu do playlisty. |
| `prototype/evaluate.py` | Metryki z plików `wyniki.json`. |
| `prototype/test_adskip.py` | Testy syntetyczne planera i lądowania (bez sieci i bez ffmpeg). |
| `prototype/cold_test.py` | Ile klatek uczących wystarcza na zimny start. |
| `replay.py` | Odtwarzanie planera i lądowania na danych z Części VIII (bez sieci). |
| `catchup_probe.py` | Pomiar dostawcy (~1300 linii). Nie jest dołączony, bo nie należy do algorytmu; wyniki pomiaru są w Części VI, sekcja 2. |

### Interfejs planera

```python
pl = StartPlanner(grid, enter, exit_, M=0.0, par=4, fine_gap=1, lo=-120, hi=480)   # grid: początki fragmentów (s od EPG)
while (wave := pl.next_wave()):          # indeksy fragmentów do pobrania równolegle (≤ par)
    for i in wave:
        pl.feed(i, score_i)              # wynik pierwszej klatki kluczowej fragmentu i
b, state, why = pl.result                # b: indeks pierwszego fragmentu programu albo None
pl.rounds, pl.asked, pl.boundary         # liczba fal, pobrane indeksy, (a, b) ostatni przedział R→P
```

Granica w wariancie domyślnym (`fine_gap=1`): fragmenty `b−1` i `b`, potem wcześniejsze, aż obejmą `t_rise − 15 s`. W wariancie szybszym (`fine_gap=3`) wszystkie fragmenty `a…b` i tak samo wstecz. Jeśli `land()` nie znajdzie stabilnego logo, wariant domyślny ląduje na początku fragmentu `b` − 1,5 s.

### Model kosztu (czas do wyniku)

- **Jedna próbka:** 1,2 s (TTFB 0,64 s + ~700 KB) i 0,15 s dekodowania. 4 naraz bez spowolnienia (zmierzone). 8 naraz nie mierzone.
- **Pełny fragment:** 6,4 s / 4,8 ≈ 1,35 s, 4 naraz.
- **Szacunek:** rundy × 1,35 s + ⌈pełne fragmenty / 4⌉ × 1,35 s + 0,3 s analizy.
- Pomiary pochodzą z serwera w chmurze, nie z sieci domowej.

### Platforma docelowa

- Aplikacja: OwnTV Core (Android TV, ExoPlayer, playlista ~55 000 kanałów).
- Rdzeń `adskip-core` w Kotlinie/JVM, bez I/O.
- Adapter po stronie Androida: pobieranie fragmentów, MediaCodec (sama płaszczyzna Y), cisza z PCM.
- Skalowanie klatki musi być identyczne w Pythonie i Kotlinie: średnia z bloków, przy 1920×1080 bloki 5×5.

## Część IV. Parametry

| Etap | Parametr | Wartość | Skąd (przypadek z danych, Część VI) |
|---|---|---|---|
| Klatka | rozmiar, metoda | luma 384×216, średnia z bloków (area), pierwsza klatka I fragmentu | 4.1; pierwsza wyświetlana klatka bywa klatką B z poprzedniej GOP (TVP Info) |
| Maska | krawędź | \|dx\|+\|dy\| > 24 | 4.1 |
| Maska | uczenie dwuetapowe | stałość wstępna ≥ 0,45 → górne 60% klatek → stałość końcowa ≥ 0,80 (0,85 przy 16 klatkach) | reklamy to do 25–30% czasu i zaniżają stałość logo |
| Maska | klatki uczące | 30 z całej 3-godzinnej listy (zimny start: 16) | maska z jednego programu łapie jego napisy (TVN, Polsat: błąd 50–160 s) |
| Maska | składowe | osobne wyspy; główna = max(stałość × powierzchnia); stabilne: stałość ≥ 0,9, do 3 | belka „PILNE”, piktogram wieku |
| Wynik | cecha, łączenie | `ncc` (korelacja mapy gradientu z wzorcem składowej); max(główna, najlepsza stabilna) | porównanie `ncc`/`ori`/`edge` i `main`/`mean`: 3a |
| Progi | wejście, zejście | 0,50 × med, 0,30 × med (med = mediana wyniku klatek uczących uznanych za program); histereza | TVP Info: Otsu cięło program na pół |
| Planer | krok | k = round(20 s / długość fragmentu) = 3 fragmenty | krok 30 s przeskoczył 17-sekundowy blok TV4 |
| Planer | fala 1 | m−k, m, m+k, m+2k (`par`=4; przy 8: m−k…m+6k) | — |
| Planer | okno | od EPG − 120 s; blok R musi zaczynać się przed EPG + 180 s (`overrun`); prototyp: `hi` = +480 s | TVP Info: okno od −180 s znalazło koniec poprzedniego programu |
| Planer | potwierdzenie | 60 s za przejściem (próbki przy +30 i +60 s ±7 s, ostatnia ≥ +53 s), ≥ 80% P, bez dwóch sąsiednich fragmentów R; sąsiedzi każdej próbki R; zagęszczanie (`_fill`) przed odrzuceniem | Polsat: ciemna scena +102 s; TV4 w wariancie szybszym |
| Planer | minimalny blok | 15 s od pierwszego fragmentu R do pierwszego P; bez próbki przed blokiem pobierz fragment, który musiałby być jeszcze w bloku | TVP Info −167 s, Polsat +102 s, TV4 −26 s (pojedyncze R) |
| Planer | same R / same P | skoki k·2^q do przodu / 2 próbki wstecz i 2 do przodu (do `overrun`) | — |
| Planer | limity | `max_probes` 28; `fine_gap` 1 (domyślny) albo 3 (szybszy) | — |
| Granica | `t_logo` | pierwsza klatka ≥ wejście, po której każde zniknięcie logo (≤ zejście) trwa ≤ 6 s (`max_dip`) | Nowa TV, Polsat Cafe, TVP 2: błyski w czołówce |
| Granica | `t_rise` | początek ciągu klatek > zejście, który kończy się na `t_logo` | TVN 24 przy zimnej masce: belka wjeżdża 3 s |
| Granica | kandydaci | koniec ciszy lub czerni w [t_logo − 3, t_logo + 0,5] dowolnej długości; w [t_rise − 15, t_logo − 3) tylko ≥ 1 s; ląduj na ostatnim | TVN 24: czołówka 12 s bez belki; TV4: cisza między spotami |
| Granica | bez kandydatów | t_logo − 1,5 s | lepiej pokazać 2 s planszy niż uciąć dialog |
| Granica | cisza, czerń | silencedetect −45 dB, ≥ 0,2 s; blackdetect d=0,04 s, pic_th 0,92, pix_th 0,10 (na 192×108) | — |
| Pobieranie | próbka | ~700 KB początku fragmentu (brak Range), 4 naraz | 2 |

## Część V. Słabe miejsca i kierunki optymalizacji

Poniżej moje obserwacje i hipotezy. Te oznaczone „odtwarzanie” sprawdziłem `replay.py`; pozostałe są niesprawdzone.

**A. Czas do wyniku**
1. **8 zapytań naraz** (odtwarzanie, `--planner par=8`):
   - średnio 3,1 rundy zamiast 4,2 na odłożonych i szacunek 4,3–9,8 s;
   - TTV przekracza wtedy limit 28 próbek i nie przewija (11/15 zamiast 12/15), więc `max_probes` trzeba skalować z `par`;
   - koszt 8 zapytań naraz u dostawcy nie jest zmierzony.
2. **Przesunięcie M per kanał.** Pierwsza fala wokół typowego startu kanału zamiast wokół EPG. Starty w danych: od −23 do +237 s, mediana +57 s. Danych per kanał brak (po 1 programie na kanał).
3. **Wynik „samo P” trwa najdłużej:** 17 próbek i 5 rund (TVP Info, Stopklatka, TV Republika). Odtwarzanie i tak rusza od EPG, więc tu czas mniej boli. Do rozważenia: wcześniejsze zakończenie.
4. **Długi blok:** TTV (4 min reklam) potrzebuje 25 próbek i 7 rund przez skoki przy samych R.
5. **Pełne fragmenty granicy** (4–7) pobierane są dopiero po planerze. Można je pobierać spekulatywnie w tej samej rundzie co próbki potwierdzenia.
6. **Rozmiar próbki.** 700 KB to zapas; dominuje TTFB 0,64 s. Do zmierzenia: minimalna liczba bajtów do pierwszej klatki I (zależy od kanału).
7. **Wariant szybszy** (`fine_gap=3`) ma te same lądowania przy mniejszej liczbie próbek (6–21 zamiast 8–25), ale potrzebuje więcej pełnych fragmentów; szacowany czas jest podobny.

**B. Skuteczność**
1. **wPolsce (+9,9 s), czołówka bez logo kanału.** W symulacji pomaga koniec planszy „reklama” (OCR) jako kandydat na punkt lądowania (Część VI, 3b), ale to nowy sygnał i więcej złożoności.
2. **Polsat 2, blok ~10 s krótszy niż minimum 15 s.** Statystyka z danych: w oknie po prawdziwym starcie (do +480 s) jest 1406 fragmentów programu. Ciągi fragmentów R wśród nich:

   | Długość ciągu R | Ile razy | Gdzie |
   |---|---|---|
   | 1 fragment | 18 (1,3% fragmentów) | ciemne i jasne sceny |
   | 2 fragmenty | 1 | wPolsce −18,8…−12,0 s, czołówka bez logo zaraz po starcie |
   | 3 fragmenty | 2 | TVN Style +388…+426 s, niesprawdzone, może przerwa |
   | 14 fragmentów | 1 | Polsat +392…+477 s, prawdopodobnie przerwa w programie |

   - **W danych Polsatu 2 blok to tylko jeden fragment R** (+79,1 s, wynik 0,00) i jeden pośredni (+85,8 s, wynik 0,46). Planer z krokiem 3 próbkuje +72,0 i +92,7 s, więc go nie trafia (odtwarzanie: `--planner min_block=10` nic nie zmienia).
   - Nawet trafiony wyglądałby jak pojedyncza ciemna scena, a takich jest w programach 18.
   - Odróżni go dopiero sygnał spoza logo, np. plansza „ogłoszenie nadawcy” (Część VI, 3b). Ewentualna zmiana kroku albo minimalnego bloku musi to uwzględnić.
3. **TVP 1 (−20 s), autopromocja kanału z logo.** Przyjęte jako strona bezpieczna.
4. **TVP Info, słabość maski** (Część VI, 4.1): wymaga obrazów.

**C. Prostota**
1. **Próg Otsu** (`single`, `otsu_ok`) jest tylko diagnostyczny i nie wpływa na decyzje. Kandydat do usunięcia.
2. **Dwa mechanizmy dogęszczania** w potwierdzeniu: sąsiedzi próbek R i `_fill`. Może wystarczy jeden.
3. **`land()` ma 6 parametrów** (`before`, `after`, `near`, `strong`, `default_back`, `max_dip`), dobranych na pojedynczych przypadkach.
4. **Dwa warianty planera** (`fine_gap` 1 i 3): wybrać jeden.

**D. Odporność (przypadki niesprawdzone)**
1. **Nieudana próbka liczy się jako reklama.** W prototypie nieudane pobranie albo dekodowanie dostaje wynik 0,0, czyli R (`adprobe.py`: `... if i in pcs else 0.0`). `StartPlanner.feed()` nie przyjmie braku wyniku: `None` wywróci histerezę. W produkcji błąd sieci może więc udawać blok reklam. Potrzebne ponowienie albo stan „nieznany”.
2. **Lista bez `#EXT-X-PROGRAM-DATE-TIME` albo z lukami.** Siatka czasu powstaje z PDT.
3. **Przerwy w środku programu:** niezaimplementowane i nietestowane.
4. **Maska uczona przy nietypowej oprawie** (święta, „pilne”, wybory).
5. **Inna długość fragmentów** niż 6,2–6,6 s: krok k liczony jest z mediany.

**E. Ograniczenia danych**
- 21 programów, po jednym na kanał, z 2 dni (4.12 wieczór, 5.12 wczesne popołudnie).
- Jeden dostawca; czasy zmierzone z serwera w chmurze.
- Prawdziwe starty ustalone ręcznie z klatek kluczowych, z dokładnością ok. 1 s (TV 6: ±0,7 s).
- Okno danych: −180…+480 s względem EPG.

## Część VI. Pomiary, wyniki i szczegółowy opis algorytmu (z dokumentu projektu)

Ta część to sekcje 2–4 dokumentu projektu (`PROMPT.md`), z zachowaną numeracją: odwołania „sekcja 3a”, „4.3” dotyczą tej części.
- Pliki wyników, o których tam mowa (`prototype/out*`, arkusze klatek), nie są dołączone. Dane potrzebne do odtworzenia są w Części VIII.
- Ścieżki do kodu odpowiadają Części IX.

### 2. Dostawca i pomiary

#### Co już wiadomo o tej playliście (sprawdzone 5.12.2026)

- Playlista działa też pod `https://hls.gd/...` (ta sama ścieżka). Ma **349 kanałów**: 180 w grupie „2. Poland”, 11 informacyjnych, reszta to inne grupy.
- **Catch-up** jest opisany wyłącznie atrybutem `timeshift="N"`, bez `catchup` i `catchup-source`: 7 dni na 210 kanałach, 3 dni na 14, 0 na 124. Aplikacje IPTV traktują to jako rodzaj **shift**, czyli dopisują `&utc=START&lutc=TERAZ` do linku na żywo.
- **Linki kanałów:** `http://8.hls.gd/chNNN/mono.m3u8?token=…`. Każdy kanał ma własny podpisany token, który może wygasać albo być związany z IP, więc nie zapisuj starych linków na długo. Działają też przez `https://`.

#### Zmierzone 5.12.2026 (z serwera w chmurze, nie z mojej sieci; 6 kanałów: TVN, Polsat, TVN 24, Polsat News, TVP Info, TV4)

- **Lista catch-upu jest od razu cała:** `&utc=START&lutc=TERAZ` zwraca `#EXT-X-ENDLIST` i zawsze ok. 3 h (10 800 s) od START, niezależnie od długości programu. Każdy fragment ma `#EXT-X-PROGRAM-DATE-TIME` (czas ścienny), pierwszy fragment = dokładnie START. Fragmenty 6,2–6,6 s.
- **Jedna jakość:** brak listy wariantów; H.264 1080i (25 lub 50 pól), 3,9–5,7 Mb/s, dźwięk MP2. „Najniższej jakości” nie ma.
- **Brak znaczników reklam** (CUE-OUT/IN, DATERANGE, SCTE-35) na wszystkich 6 kanałach.
- **Szybkość:** jedno połączenie 4,7–4,9× czasu rzeczywistego (19–25 Mb/s), TTFB ok. 0,5 s; 2 zapytania naraz 8–9,5×, 4 naraz 16–18× (73–100 Mb/s), zero błędów.
- **Kilka sesji naraz:** odtwarzanie + drugi catch-up tego samego kanału + kanał na żywo, bez błędów i bez wyrzucania na żadnym kanale.
- **Range nie działa** (HTTP 200, całe ciało). Zamiast tego czytaj tylko początek fragmentu i zamykaj połączenie: ~700 KB wystarcza na pierwszą klatkę kluczową. Zmierzony koszt takiej próbki: średnio 684 KB, 1,2 s (TTFB 0,64 s), dekodowanie 0,28 s (4 próbki naraz).
- **Klatki kluczowe co 0,8–1,2 s**, fragment zaczyna się od klatki kluczowej. Ale pierwsza *wyświetlana* klatka bywa klatką B z poprzedniej GOP (TVP Info: kaszana z bloków). Dekoduj samą klatkę I (`-vf select='eq(pict_type,I)'`, na Androidzie: pierwsza klatka z flagą klucza).
- **Wniosek: tryb A** (sekcja 4.5) dla całego dostawcy. Poprzednie przypuszczenie o trybie C było błędne.
- **EPG:** nagłówek playlisty wskazuje `https://epg.team/3.1.xml.gz`. Użyj go, jeśli `1.1.xml.tar.gz` nie pokrywa tych `tvg-id` (format `chNNN`).
- Nazwy kanałów mają prefiks `PL: `, np. „PL: Polsat HD”, „PL: Polsat News HD”.

### 3. Co już ustalono (nie powtarzaj tej analizy)

- **Fork homelessbriana (NuvioPlusIPTV)** wykrywa reklamy tylko w **nagraniach**. Robi to na trzy sposoby:
  - uruchamia Comskip na telewizorze po zakończeniu nagrania, z domyślną metodą: czarne klatki, logo, cisza, zmiany proporcji i rozdzielczości, napisy zamknięte;
  - czyta tagi HLS `#EXT-X-CUE-OUT/IN` od dostawcy;
  - przyjmuje gotowy plik `.edl` obok `.ts`.
- **Comskip nie pasuje do catch-upu.** Potrzebuje całego pliku (lub całego okna) i dekoduje każdą klatkę. Przy reklamach na początku wynik przyszedłby po ich obejrzeniu.
- **Na polskim IPTV dodatkowe sygnały Comskipa niewiele dają:**
  - CC nie ma (polska TV ma napisy w telegazecie, a IPTV zwykle je wycina),
  - czarne klatki i cisza między spotami nie są pewne,
  - zmiany proporcji obrazu są rzadkie.

  Decyduje głównie logo.
- **Sprawdzone przeze mnie:** polskie stacje **chowają logo w czasie przerwy reklamowej**.
- **Stacje informacyjne** (TVN24, Polsat News, TVP Info itd.) mają oprawę **nie tylko w rogu**: logo w pasku, pasek z wiadomościami, zegar. Wykrywanie nie może zakładać logo w rogu.
- **Niepewne, do sprawdzenia na danych:**
  - czy plansze sponsorów i zapowiedzi mają logo,
  - czy są programy bez logo,
  - czy kanał pokazuje planszę „REKLAMA” na początku lub końcu bloku.
- **Szybkość:** próbkowanie pojedynczych klatek kluczowych to dziesiątki do setek razy mniej pracy niż pełny Comskip (około 100–700 klatek zamiast około 90 000 na godzinę programu). Działa też, zanim program zostanie pobrany w całości.

### 3a. Wyniki testów z 5.12.2026 (prototyp, 6 programów z 4.12)

**Uwaga:** wszystkie 6 programów posłużyło do strojenia, więc to wynik na zbiorze strojącym, nie odłożonym. Sprawdzian na 15 nowych kanałach jest w sekcji 3b.

**Prawdziwe starty** (ustalone z klatek kluczowych, `prototype/ground_truth.json`; godziny EPG czasu polskiego):

| Kanał | Program | Prawdziwy start | Co jest wokół startu |
|---|---|---|---|
| TVN | Detektywi 17:55 | +99,4 s | napisy poprzedniego serialu z logo do +44 s, reklamy +50…+98,9 s, plansza tytułowa bez logo |
| Polsat | Pierwsza miłość 18:00 | +56,6 s | zapowiedzi z logo do +35 s, plansza „ogłoszenie nadawcy” +36 s, reklamy do +56,1 s; logo dopiero od +58,4 s |
| TVN 24 | Tak jest 18:00 | +6,5 s | reklamy do +1,4 s, czarna plansza „reklama” do +5,8 s; czołówka 12 s bez belki, belka od +18,5 s |
| Polsat News | Punkt widzenia Szubartowicza 18:00 | +16,6 s | reklamy do +12,9 s, plansze „reklama” i ident kanału do +16,3 s; oprawa od +19,3 s |
| TV4 | Policjantki i Policjanci 18:00 | +17,7 s | jeden spot przy −26 s między zapowiedziami z logo; reklamy +1…+7,3 s, „ogłoszenie nadawcy”, zwiastun kinowy do +16,9 s; logo od +19,6 s |
| TVP Info | Forum 18:30 | ok. +28 s | **brak reklam**; poprzedni program z tą samą belką do ok. +24 s. Poprawny wynik: nie przewijać |

**Wariant domyślny** (maska z 30 klatek z całej 3-godzinnej listy, cecha `ncc`, wynik `mainbest`, 4 zapytania naraz):

| Kanał | Lądowanie | Błąd | Próbki | Rundy | Pełne fragmenty | Czas do wyniku ≈ |
|---|---|---|---|---|---|---|
| TVN | +98,5 s | −0,9 s | 16 | 4 | 4 | 7,0 s |
| Polsat | +56,9 s | +0,3 s | 16 | 4 | 5 | 8,4 s |
| TVN 24 | +6,0 s | −0,5 s | 10 | 3 | 4 | 5,6 s |
| Polsat News | +17,0 s | +0,4 s | 10 | 3 | 4 | 5,7 s |
| TV4 | +18,1 s | +0,4 s | 11 | 4 | 4 | 7,1 s |
| TVP Info | nie przewija | poprawnie | 17 | 5 | 0 | 6,7 s |

- **6/6 poprawnie**, |błąd| ≤ 0,9 s, zero fałszywych pominięć.
- **Cel ≤ 5 s nie jest spełniony.** Czas w tabeli to szacunek, nie pomiar od kliknięcia: rundy × 1,35 s (zmierzona próbka 1,2 s + dekodowanie 0,15 s w prototypie) + rundy pełnych fragmentów granicy (6,4 s / 4,8× ≈ 1,35 s, do 4 naraz) + 0,3 s analizy.
- **Wariant szybszy** (`fine_gap=3`, 4.5): te same lądowania, 6–17 próbek, 2–5 rund. Na TVN 24 i Polsat News o rundę mniej, ale granica wymaga wtedy więcej pełnych fragmentów, więc łączny szacunek prawie się nie zmienia (5,5–8,4 s).
- **Symulacja 8 zapytań naraz** (fala 1 = m − k … m + 6k; u dostawcy nie mierzyłem 8 naraz): TVN, TVN 24, Polsat News po 2 rundy, Polsat 3, TV4 i TVP Info po 4. Zmierz, czy 8 naraz nie wydłuża pojedynczej próbki.
- Co jeszcze może skrócić czas (do sprawdzenia): mediana przesunięcia M per kanał (fala 1 wokół typowego startu), pobieranie pełnych fragmentów granicy w tej samej rundzie co próbki potwierdzające, start odtwarzania przed wynikiem (4.5).

**Porównanie wariantów** (błąd lądowania w s; „brak” = nie znalazł przejścia i nie przewija; duży dodatni błąd = fałszywe pominięcie programu):

| Wariant | TVN | Polsat | TVN 24 | Polsat News | TV4 | TVP Info |
|---|---|---|---|---|---|---|
| `ncc`/`mainbest` (domyślny) | −0,9 | +0,3 | −0,5 | +0,4 | +0,4 | ok |
| `ncc`/`main` | −0,9 | +0,3 | −0,5 | +0,4 | +0,4 | ok |
| `ncc`/`mean` | −1,0 | +0,3 | −0,5 | +7,7 | +0,4 | ok |
| `ori`/`mainbest` | −6,8 | +0,3 | −58,0 | brak | brak | ok |
| `edge`/`mainbest` | −9,2 | +0,3 | brak | brak | brak | ok |
| zimny: 8 klatek z programu, `ncc`/`mainbest` | brak | +0,3 | **+14,5** | +2,0 | +0,4 | ok |
| zimny: 8 klatek z listy, `ncc`/`mainbest` | brak | +0,3 | **+20,2** | +2,0 | +0,4 | ok |

Pełne wyniki 27 wariantów na kanał: `prototype/out/<kanał>_<data>/wyniki.json`.

**Zimny start** (`prototype/cold_test.py`, sam planer, wynik na poziomie fragmentu):
- 16 klatek z całej listy, próg stałości 0,85 lub 0,90: ten sam fragment co 30 klatek na wszystkich 6 kanałach.
- 8 klatek: zawodzi na TVN (limit próbek), TVN 24 (fragment o 27 s za późno) i TV4 (o 10 s za późno).
- 12 klatek przy stałości 0,90: na TVN pusta maska.

**Błędy znalezione w testach i poprawione** (każdy dał zły wynik na co najmniej jednym kanale):
1. Krok fali 30 s w sekundach przeskoczył 17-sekundowy blok TV4. Teraz krok to 3 fragmenty (4.5).
2. Jedna ciemna klatka przy −167 s została uznana za blok i TVP Info wylądowało 157 s przed EPG. Teraz planer sprawdza długość bloku, a okno zaczyna się od −120 s (4.2).
3. Reguła „≥ 80% P” przy 4 próbkach odrzuciła prawdziwy start Polsatu w wariancie szybszym. Teraz planer najpierw zagęszcza okno (4.2).
4. „Dwa R z rzędu” liczone po próbkach, a nie po fragmentach: TV4 w wariancie szybszym o 25 s za wcześnie. Teraz planer pobiera sąsiadów próbki R (4.2).
5. Cisza 15 s wstecz bez warunku długości: TV4 o 10 s za wcześnie. Teraz dalej niż 3 s liczy się tylko cisza lub czerń ≥ 1 s (4.3).
6. Skala czasu ciszy i czerni różniła się od skali klatek kluczowych: na Polsat News zgubiona cisza (4.3).
7. W wariancie szybszym granica liczona inną cechą (błąd prototypu).

Testy tych przypadków bez sieci: `python3 -I prototype/test_adskip.py`. Metryki: `python3 -I prototype/evaluate.py prototype/out prototype/ground_truth.json`.

**Notatki o przerwach (4.12):**
- TVN: napisy końcowe serialu z logo, ~50 s reklam, plansza tytułowa programu bez logo.
- Polsat: zapowiedzi z logo; blok zaczyna plansza „ogłoszenie nadawcy”; logo programu pojawia się 1,8 s po początku pierwszej sceny.
- TVN 24: blok kończy czarna plansza „reklama” (4 s czerni i ciszy); czołówka „Tak jest” 12 s bez belki.
- Polsat News: blok kończą plansze „reklama” i ident kanału; czołówka bez oprawy ~2,5 s.
- TV4: logo półprzezroczyste, razem z oznaczeniem wieku „12”. Zapowiedzi TV4 mają logo; „ogłoszenie nadawcy” i zwiastun kinowy nie mają. Cisza była między spotami, ale nie między reklamą a programem. W środku programu pojedyncze ciemne sceny mają wynik 0,1–0,4 (stąd minimalny blok). Przerwa w środku: zapowiedź „Po przerwie” ok. +8:57, reklamy od ok. +9:38.
- TVP Info: przed „Forum” brak reklam. Inne programy z tą samą belką mają wynik 0,5–0,6 mediany (4.1, znana słabość).

### 3b. Sprawdzian na 15 nowych kanałach (5.12.2026, programy z 4–5.12)

**Metoda:**
- 15 kanałów spoza strojenia. Programy wybrane regułą ustaloną z góry: start najbliższy 4.12 20:00 albo 5.12 13:00 (na zmianę, z przesunięciem 10 min na parę), długość 20–150 min. Lista: `prototype/holdout_selection.json`.
- Kod zamrożony przed przebiegiem (sumy sha256 w `prototype/holdout_frozen.sha256`). Prawdziwe starty ustalone z klatek po przebiegu, z opisem tego, co jest wokół startu: `prototype/ground_truth_holdout.json`.
- Kryterium jak w 3a: błąd −5…+2 s albo brak przewijania tam, gdzie przed programem nie ma reklam.

**Wynik na zamrożonym kodzie (to jest właściwy wynik na odłożonych danych): 11/15.** Wariant szybszy: 8/13 z lądowaniem, w 2 programach bez lądowania. Próbki 8–25, rundy 2–7, szacunek 4,2–10,7 s.

**Po poprawkach: 12/15** we wszystkich trzech wariantach (domyślny, szybszy, zimny start z 16 klatek). Poprawki dobrałem, patrząc na te błędy, więc to **już nie jest wynik odłożony**. Zbiór strojący z 3a dalej 6/6 we wszystkich trzech wariantach. Razem 18/21.

**Skuteczność w procentach** (wariant domyślny; zimny start i szybszy dają to samo):

| Miara | Wynik |
|---|---|
| Ściśle: błąd −5…+2 s albo brak przewijania tam, gdzie nie ma reklam (21 programów po poprawkach) | 18/21 = **86%** |
| Reklamy pominięte w całości i program nieucięty (TVP 1 się liczy: ląduje zaraz po planszy „Reklama”, przed autopromocją TVP) | 19/21 = **90%** |
| Nie ucina początku programu | 20/21 = **95%** |
| Odłożone, kod zamrożony (jedyny niezależny wynik) | 11/15 = **73%** |
| Odłożone po poprawkach | 12/15 = **80%** |
| Strojące | 6/6 = **100%** |

Przy 21 programach niepewność wyniku to około ±15 punktów procentowych. Próg 90% trzeba więc potwierdzić na nowym zbiorze odłożonym (sekcje 6 i 7).

| Kanał | Program (EPG, czas polski) | Prawdziwy start | Zamrożony kod | Po poprawkach | Próbki / rundy |
|---|---|---|---|---|---|
| TVP 1 | Program informacyjny 19.30 (4.12 19:30) | +43,8 s | −2,0 | **−20,0** | 12 / 4 |
| TVP 2 | Panna młoda (5.12 13:05) | +217,2 s | +0,1 | +1,0 | 17 / 5 |
| TVN 7 | Ukryta prawda (4.12 19:00) | +64,6 s | −1,0 | −1,0 | 12 / 3 |
| Polsat 2 | Dlaczego ja? (5.12 13:00) | +84,3 s | **nie przewija** | **nie przewija** | 17 / 5 |
| TV Puls | Demaskator (4.12 20:00) | +34,2 s | +0,2 | +0,2 | 12 / 4 |
| TV 6 | Cobra Kai (5.12 13:10) | +65,5 s (±0,7) | +1,2 | +1,2 | 12 / 3 |
| TTV | Życie na kredycie (4.12 20:35) | +236,7 s | −0,4 | −0,4 | 25 / 7 |
| Polsat Cafe | Shopping Queens (5.12 13:00) | +114,8 s | **+2,4** | +0,5 | 19 / 5 |
| TVN Style | Love the Look (4.12 20:50) | +56,5 s | +0,5 | +0,5 | 14 / 4 |
| TVN Turbo | Wojny samochodowe (5.12 13:45) | −14,6 s | +0,5 | +0,5 | 9 / 3 |
| Stopklatka TV | Aukcja w ciemno (4.12 19:40) | brak reklam | nie przewija (ok) | nie przewija (ok) | 17 / 5 |
| Nowa TV | Kabaret na dobry wieczór (5.12 14:00) | +45,4 s | **+10,2** | −1,0 | 13 / 4 |
| TV Republika | Agora Klarenbacha (4.12 20:45) | brak reklam | nie przewija (ok) | nie przewija (ok) | 17 / 5 |
| wPolsce.pl | Cogito... u Raczyńskiej (5.12 13:55) | −22,9 s | **+14,0** | **+9,9** | 8 / 2 |
| TVN 24 BiS | Kijek w kosmosie (4.12 21:00) | +134,0 s | −0,6 | −0,6 | 16 / 4 |

Błąd w sekundach: lądowanie − prawdziwy start. Pogrubione = poza kryterium. Próbki i rundy po poprawkach, wariant domyślny; szacunek czasu 5,7–11,1 s (wzór z 3a). W wariancie szybszym zamrożony kod dawał dodatkowo TVP 2 +8,4 s oraz brak lądowania na TTV i TVN Style; po poprawkach szybszy ma te same lądowania co domyślny, przy 6–21 próbkach.

**Błędy i co z nimi zrobiłem:**
1. **Logo znika na chwilę w czołówce:**
   - Nowa TV +10,2 s: jasne błyski bez logo trwające 0,5 i 0,9 s;
   - Polsat Cafe +2,4 s: jedna klatka z wynikiem 0,14;
   - TVP 2 w wariancie szybszym +8,4 s: jasna czołówka, logo niewidoczne przez 3 s;
   - TTV i TVN Style w wariancie szybszym: brak lądowania.

   Reguła „po `t_logo` logo już nie znika” była za ostra. Teraz `t_logo` to pierwsza klatka z logo, po której każde zniknięcie trwa ≤ 6 s (4.3). Naprawia wszystkie 5 przypadków.
2. **TVP 1: autopromocja z logo między reklamami a programem.**
   - Kolejność: plansza „Reklama” do +22,6 s, studio TVP1 z logo, spot wizerunkowy TVP ze słabym logo, czołówka Wiadomości od +43,8 s.
   - Zamrożony kod dał −2,0 s trochę przypadkiem (zniknięcie logo w spocie przesunęło `t_logo`). Po poprawce 1 ląduje na +23,8 s, zaraz po planszy „Reklama” (−20 s). To strona bezpieczna: widz ogląda 20 s autopromocji kanału.
   - Odrzucone alternatywy:
     - `t_logo` szukane tylko od ostatniego fragmentu R planera: psuło Polsat Cafe (+5,2 s) i nie naprawiało Nowej TV;
     - wymóg pokrycia logo ≥ 85% przez 15 s: TVP 1 −8,1 s, ale TVP 2 tracił lądowanie (3 s jasnej czołówki bez logo zaraz po starcie).
3. **wPolsce.pl: czołówka bez logo kanału.**
   - Zaraz po planszy „REKLAMA” jest 13 s czołówki (maszyna do pisania, plansza tytułowa), a logo pojawia się dopiero w studiu. Program ląduje +9,9 s za późno (zamrożony kod: +14,0 s).
   - Cisza 0,9 s zaraz po planszy jest za krótka na mocnego kandydata (≥ 1 s). Obniżenie progu wpuściłoby ciszę między spotami (TV4, 3a).
   - Naprawi to wykrywanie planszy (niżej). **To jedyne ucięcie początku programu na 21 programach.**
4. **Polsat 2: blok ~10 s.**
   - Między zapowiedziami z logo a czołówką jest „ogłoszenie nadawcy” (+74,4 s) i jeden spot do +84,0 s.
   - Blok jest krótszy niż minimum 15 s, więc planer go odrzuca i nie przewija (strona bezpieczna: 84 s zapowiedzi).
   - To jedyny blok < 15 s wśród 13 programów z reklamami przed startem.
5. **Zimny start (16 klatek): TVN 24 +13,5 s** (zbiór strojący; wcześniej liczyłem ten wariant tylko na poziomie fragmentu).
   - Przy słabszej masce belka wjeżdża z wynikiem 0,30 → 0,40, więc `t_logo` wypada 2 s później. Koniec czarnej planszy jest wtedy 15,5 s przed `t_logo`, tuż za oknem 15 s.
   - Teraz okno liczy się od początku narastania logo (`logo_rise`, 4.3). Nie zmienia żadnego innego wyniku.
- **Planer** znalazł właściwy blok we wszystkich programach z reklamami oprócz Polsat 2. Na Nowej TV ostatni fragment R planera był błyskiem w czołówce, ale pełne fragmenty granicy 15 s wstecz i tak objęły prawdziwy start.
- **Programy przed godziną EPG:** TVN Turbo (−14,6 s) i wPolsce (−22,9 s). Okno od −120 s (4.2) to obejmuje.
- **Przesunięcie prawdziwego startu** względem EPG na 18 programach z reklamami (3a i 3b): od −23 do +237 s, mediana ≈ +57 s.

**Czas.** Najdłużej trwa TTV (25 próbek, 7 rund): 4-minutowy blok przed programem, a przed nim zapowiedzi z logo, więc planer kilka fal z rzędu trafia na same R. Cel ≤ 5 s dalej nie jest spełniony (3a).

**Plansze reklamowe (OCR, eksperyment, poza prototypem).** tesseract `-l pol --psm 11` na klatkach 960×540 w skali szarości, z zapisanych pełnych fragmentów granicznych:
- **Odczyt przy 1 klatce/s:** plansza odczytana na 10 z 12 kanałów, które ją mają:
  - TVP 1, TVP 2, TVN 24, TVN 24 BiS, TVN Turbo („/REKLAMA”), Polsat News („reklama”);
  - Polsat, Polsat 2, TV4 („ogłoszenie nadawcy”);
  - TTV (napis „Reklama” na samej reklamie).

  Nieodczytane: wPolsce i TV 6, bo plansza jest widoczna 0,5–1 s. Przy 4 klatkach/s odczytał obie.
- **Dwa rodzaje plansz:**
  - „reklama” **kończy** blok: TVN 24, TVN 24 BiS, Polsat News, TVP 1, TVN Turbo, TV 6, wPolsce. Na TVP 2 była też na początku bloku (−25 s, 4 min przed programem).
  - „ogłoszenie nadawcy” / „ogłoszenie społeczne” **otwiera** blok: Polsat, Polsat 2, TV4, TTV.
- **Symulacja** (końce plansz wpisane ręcznie, lądowanie liczone z zapisanych klatek):
  - koniec planszy „reklama” jako mocny kandydat w 4.3 (jak czerń ≥ 1 s) daje wPolsce −1,0 s (było +9,9) i nie zmienia 10 pozostałych kanałów z planszą;
  - ta sama reguła dla „ogłoszenia nadawcy” psuje TV4 (−7,7 s: ląduje w środku bloku), więc tej planszy nie używaj jako kandydata;
  - plansza nie naprawia TVP 1 (koniec planszy +22,6 s, prawdziwy start +43,8 s).
- **„Ogłoszenie nadawcy” w oknie startu potwierdza blok**, więc wtedy można przyjąć blok krótszy niż 15 s (Polsat 2). Niesprawdzone: plansza trwa ~2 s, a próbki planera to pierwsze klatki fragmentów co 6,4 s, więc trafią w nią tylko czasem.
- **Na Androidzie:**
  - ML Kit Text Recognition (alfabet łaciński, na urządzeniu), albo
  - wzorzec planszy per kanał, nauczony z pierwszych odczytów OCR (NCC jak dla logo, dużo tańsze).

  OCR rób tylko na ~15 s przed `t_rise`, przy 4 klatkach/s (≈ 60 klatek), najlepiej na zmniejszonym środku kadru.

**Notatki o przerwach (nowe kanały):**
- TVP 1 i TVP 2: plansza „Reklama” (z prezenterką albo osobna), po bloku studio lub spot TVP z logo.
- TVN 7: przerywnik „7” bez logo między zapowiedziami a reklamami; program od planszy tytułowej z logo.
- TV Puls: czerń między ostatnią reklamą a filmem; plansze producentów filmu z logo kanału.
- TV 6: plansze „reklama” z „6”, czerń, karta dystrybutora z logo.
- TTV: blok 4 min, na początku „Ogłoszenie nadawcy” i „Ogłoszenie społeczne”, reklamy z napisem „Reklama”.
- Polsat 2: jak Polsat; zapowiedzi z logo, „ogłoszenie nadawcy”.
- TVN Turbo: plansza „/REKLAMA”, potem jeszcze jeden spot przed czołówką.
- TVN 24 BiS: czarna plansza „reklama” 3 s; przez pierwsze 4 s studia logo słabe (wynik 0,4–0,6).
- Stopklatka TV (maraton odcinków) i TV Republika (rozmowa na żywo przez całe okno): bez reklam; planer poprawnie nie przewija.

Wyniki: `prototype/out_holdout/` (zamrożony kod, log `out_holdout_run.log`) i `prototype/out_fix/` (po poprawkach, wszystkie 21 programów, tryb `--quick`). Metryki: `python3 -I prototype/evaluate.py prototype/out_fix prototype/ground_truth_holdout.json` (dla zimnego startu dodaj `--variant list16/ncc/mainbest`).

### 4. Algorytm (sprawdzony na 21 programach z 21 kanałów 5.12.2026; zweryfikuj na nowym zbiorze i popraw)

Wspólny kod detektora jest w `adskip_detect.py`, prototyp i symulacja planera w `prototype/adprobe.py` (sekcja 3a). Zacznij od nich zamiast pisać od zera.

#### 4.1 Klatka i maska oprawy kanału

- **Klatka:** pierwsza klatka kluczowa fragmentu (`-skip_frame nokey` i `select=eq(pict_type,I)`), usunięcie przeplotu, skalowanie **raz**, metodą area (średnia z bloków), prosto do 384×216 w skali szarości, bez pośredniego JPEG. Przy 1920×1080 to dokładnie średnia z bloków 5×5. Python i Kotlin muszą skalować identycznie. Sprawdź, czy bez `yadif` (sama średnia 5×5, która i tak łączy oba pola) wyniki się nie zmieniają; jeśli tak, usuń `yadif` w obu dla zgodności.
- **Maska z wielu programów:** klatki uczące rozłóż na całej liście catch-upu (u tego dostawcy 3 h, czyli kilka programów). Maska z jednego programu łapie jego napisy (TVN: „DETEKTYWI”, Polsat: plakietka „premiera”) i na zmierzonych danych dawała błąd startu 50–160 s.
- **Uczenie dwuetapowe** (reklamy zajmują do 25–30% czasu i zaniżają stałość prawdziwego logo):
  1. maska wstępna: stałość krawędzi (`|dx|+|dy| > 24`) ≥ 0,45,
  2. wynik każdej klatki uczącej na masce wstępnej; zostaw górne 60% klatek (odrzuć dolny klaster = reklamy),
  3. maska końcowa: stałość ≥ 0,80 tylko na klatkach programu.
- **Pasy letterbox:** wiersz/kolumnę, gdzie maska zajmuje > 50%, usuwaj tylko wtedy, gdy obszar za linią jest naprawdę czarny (średnia jasność < 15). Ślepe cięcie wycinało belkę informacyjną TVN 24 / Polsat News / TVP Info.
- **Składowe spójne** (osobne wyspy: logo, zegar, belka, piktogram wieku 7/12/16/18), oceniane **osobno**. Główna składowa = największa stałość × powierzchnia; stabilne = stałość ≥ 0,9 (do 3). Wynik klatki = max(główna, najlepsza ze stabilnych), nie średnia z całości: zniknięcie belki („PILNE”, inny układ) albo innego piktogramu wieku nie zbija wtedy wyniku.
- **Cecha składowej** (porównane na danych, sekcja 3a):
  - `ncc`: korelacja kształtu mapy gradientu w ramce składowej z jej wzorcem (średni gradient z klatek programu). Nie zależy od kontrastu, więc łapie półprzezroczyste logo na jasnym tle i odrzuca reklamy z własnym logo w tym samym rogu (Polsat: „agata” – odsetek krawędzi 0,48, `ncc` 0,01). **Domyślna.**
  - `ori`: zgodność orientacji gradientu (kąt mod 180°, tolerancja ±22,5°, z dylatacją 3×3).
  - `edge`: odsetek pikseli maski, które są krawędzią, z dylatacją 3×3 (tolerancja przeplotu i przesunięć kodera o 1 px).
- **Progi** względem mediany wyniku klatek programu (med):
  - histereza: wejście w program ≥ 0,50 × med, zejście do reklamy ≤ 0,30 × med (bez migotania na jasnych klatkach);
  - próg Otsu tylko jako pojedynczy próg diagnostyczny i tylko gdy dolna klasa jest naprawdę niska (średnia < 0,25 i < 0,35 × średnia górnej, co najmniej 3 próbki), z punktem podziału między próbkami; inaczej 0,45 × med. Na kanale bez reklam w oknie (TVP Info) Otsu cięło program na pół.
- Maskę uczysz od nowa, gdy mediana wyniku w programie wyraźnie spada (świąteczne logo, oprawa „pilne”, wybory).
- **Znana słabość (otwarta):** na TVP Info poprzedni program (serwis z tą samą belką i logo) miał wynik 0,5–0,6, a „Forum” 0,99. Główna składowa maski objęła stały w „Forum” obszar tytułu na belce. Próg wejścia 0,50 × med leży wtedy tuż pod wynikiem zwykłego programu. Sprawdź na większym zbiorze medianę wyniku osobno dla każdego programu na liście. Jeśli któryś ma < 0,7 × mediany ogólnej, licz progi od dolnego kwantyla (np. 20%) wyników klatek programu albo dziel składowe drobniej (logo i zegar osobno od belki).

#### 4.2 Reguły czasowe

- **Potwierdzenie programu:** pełne 60 s danych za przejściem R→P (nie akceptuj na brzegu okna z mniejszą ilością danych); co najmniej 80% próbek P i nigdy dwa R z rzędu.
  - „Dwa R z rzędu” dotyczy **sąsiednich fragmentów**, nie sąsiednich próbek. Każdą próbkę R w oknie potwierdzenia sprawdź pobraniem fragmentów obok. Na TV4 przy rzadkich próbkach blok 3 fragmentów (+1…+14 s) wyglądał jak jedno R i planer przyjął start 25 s za wcześnie.
  - Gdy próbek jest mało i jedna to R (3 z 4 = 75%), najpierw zagęść okno, potem oceniaj. Na Polsacie jedna ciemna scena programu (+102 s) odrzucała prawdziwy start.
- **Blok bez oprawy przed programem ≥ 15 s**, liczone od pierwszego fragmentu R do pierwszego fragmentu P (przy fragmentach 6,2–6,6 s to ≥ 3 fragmenty R z rzędu). Jeśli przed blokiem nie ma jeszcze próbki, pobierz fragment, który musiałby jeszcze należeć do bloku. Pojedynczy fragment R to ciemna scena programu (TVP Info −167 s, Polsat +102 s) albo jeden spot między zapowiedziami z logo (TV4 −26 s). Zmierzone bloki przed programem: TV4 ~17 s (+1…+17,7), Polsat ~20 s, TVN ~50 s, TVN 24 i Polsat News kończą się na +1,4 i +16,3 s. W 3b jeden z 13 bloków był krótszy: Polsat 2, ~10 s (plansza „ogłoszenie nadawcy” i jeden spot). Planer go pominął, czyli nie przewinął 84 s zapowiedzi; to strona bezpieczna. Plansza „ogłoszenie nadawcy” może tu pozwolić przyjąć krótszy blok (3b).
- **Okno szukania startu: od EPG − 120 s do EPG + 180 s.** Na TVP Info planer z oknem od −180 s znalazł przejście 2,5 min przed EPG, czyli koniec poprzedniego programu.
- **Trzy stany okna startu:**
  - `R→P` (blok bez oprawy, potem program): przewiń;
  - `P→R→P` (poprzedni program, napisy końcowe lub zapowiedzi **z logo**, potem reklamy, potem program): przewiń, jeśli blok bez oprawy zaczyna się przed EPG+180 s. Później to już przerwa w programie;
  - `samo P` (program już trwa albo kanał bez reklam) i `samo R` (błąd maski albo duże opóźnienie): **nie przewijaj**.
- **Przerwa w środku programu:** najwyżej 20 min (Polska łączy dwa bloki na przełomie godziny), pod warunkiem pewnego powrotu oprawy po bloku. Dłuższa oznacza błąd, więc nie pomijasz.

#### 4.3 Dokładna granica (asymetryczny margines)

- Pełne pobranie tylko 1–2 fragmentów granicznych: wszystkie klatki kluczowe (co ~1 s), dźwięk (cisza: `silencedetect` −45 dB, ≥ 0,2 s) i czerń.
- `t_logo` = pierwsza klatka kluczowa z logo (≥ próg wejścia), po której każde zniknięcie logo (ciąg klatek ≤ próg zejścia) trwa **≤ 6 s**. Logo często pojawia się 1–3 s po starcie sceny (Polsat: scena od +56,6 s, logo od +58,4 s), a jasne błyski w czołówce chowają je na 0,5–3 s (Nowa TV, Polsat Cafe, TVP 2; sekcja 3b). Wcześniejsza reguła „logo już nie znika” przesuwała start o 2–10 s w głąb czołówki.
- `t_rise` = początek narastania logo: najwcześniejsza klatka przed `t_logo`, od której wszystkie klatki mają wynik powyżej progu zejścia (`logo_rise` w `adskip_detect.py`). Belka TVN 24 wjeżdża ~3 s, a przy słabszej masce `t_logo` wypada później.
- Kandydaci na punkt lądowania to końce ciszy lub czerni:
  - w [t_logo − 3 s, t_logo + 0,5 s]: dowolnej długości;
  - w [t_rise − 15 s, t_logo − 3 s): tylko trwające ≥ 1 s (plansza „reklama”, czerń kończąca blok). Pełne fragmenty pobieraj tak, żeby objąć `t_rise` − 15 s.
- Ląduj na końcu ostatniego kandydata. Bez kandydatów ląduj 1,5 s przed `t_logo`. Błąd −2 s (końcówka planszy) jest do przyjęcia, +2 s ucina początek dialogu.
- Dlaczego tak (dane z 5.12):
  - Samo okno 3 s nie wystarcza. Czołówka TVN 24 „Tak jest” trwa 12 s bez belki, a czarna plansza „reklama” (4,3 s) kończy się 13,5 s przed `t_logo`. Przy 3 s wylądowałoby 11 s za późno.
  - Okno 15 s bez warunku długości łapie ciszę **między spotami**. Na TV4 cisza 0,4 s, 12 s przed logo, dała lądowanie w środku reklam (−10 s).
- **Opcjonalnie, tylko gdy nowy zbiór odłożony da < 90% (sekcja 7): plansza „reklama”** (OCR albo wzorzec planszy per kanał, sekcja 3b). Koniec planszy „reklama” dodaj jako mocnego kandydata, tak jak czerń ≥ 1 s. Końca „ogłoszenia nadawcy” nie dodawaj: ta plansza otwiera blok. W symulacji naprawia to wPolsce (+9,9 → −1,0 s) i nie zmienia innych kanałów.
- **Znany koszt:** autopromocja kanału z logo między planszą a programem (TVP 1: studio i spot TVP) liczy się jako program. Lądowanie jest wtedy po planszy, do 20 s przed czołówką. To strona bezpieczna.
- **Wspólna skala czasu:** `silencedetect` i `blackdetect` w ffmpeg podają czas od `format.start_time` pliku (ffmpeg odejmuje go na wejściu), a czasy klatek kluczowych z ffprobe są bezwzględne. Przelicz wszystko względem pierwszej klatki kluczowej fragmentu. Ten błąd zgubił ciszę na Polsat News, a tam akurat dawała dokładny start.

#### 4.4 Pamięć per kanał, start zimny i ciepły

- Zapamiętuj per kanał:
  - maskę i wzorce składowych, zbudowane jako część wspólna z kilku programów: piktogramy wieku i chwilowe belki odpadną albo trafią do maski pomocniczej;
  - progi;
  - medianę przesunięcia prawdziwego startu względem EPG (M), osobno dla pory dnia.
- **Ciepły start** (maska w pamięci): tylko planer startu. Cel ≤ 5 s jest osiągalny tylko tak.
- **Zimny start** (nowy kanał): 16 klatek uczących rozłożonych na całej liście catch-upu (kilka programów), próg stałości 0,85–0,90. To 4 rundy po 4 próbki (≈ 5,4 s) albo 2 rundy po 8. Pełną maskę (30 klatek) douczaj w tle podczas oglądania. Recenzja proponowała 6–8 klatek, ale na danych z 5.12 (sekcja 3a):
  - 8 klatek z jednego programu łapało jego napisy (TVN: „DETEKTYWI”, start nieznaleziony), a na TVN 24 pomijało 14,5 s programu;
  - 8 klatek z całej listy zawodziło na TVN, TVN 24 i TV4;
  - 16 klatek dawało ten sam fragment startu co 30 klatek na wszystkich 6 kanałach;
  - na 15 kanałach z 3b 16 klatek dało to samo lądowanie co 30 klatek wszędzie poza wPolsce (+14,0 zamiast +9,9 s, oba błędne), czyli też 12/15.
- Na zimno odtwarzaj od razu od EPG i przeskakuj do przodu, gdy wynik będzie gotowy (4.5).
- **Start-over** (program trwa na żywo od kilkunastu minut): fragmentów z dalszej części programu jeszcze nie ma. Użyj maski z pamięci albo ucz z dostępnego zakresu listy (u tego dostawcy lista sięga 3 h wstecz, więc obejmuje poprzednie programy).

#### 4.5 Planer próbek i tryb pobierania

| Wynik pomiaru | Tryb |
|---|---|
| Lista fragmentów catch-upu od razu cała (ENDLIST albo pełna długość), co najmniej 2 zapytania naraz bez wyrzucania sesji, pobieranie ≥ 2× szybciej niż odtwarzanie | **A** |
| Lista cała, ale równoległe zapytania albo druga sesja psują odtwarzanie | **B** |
| Lista rośnie w czasie rzeczywistym (`?utc=`) albo catch-up to jeden strumień TS (brak listy fragmentów: każda próbka to nowy link od danej sekundy; bufor do przodu w trakcie odtwarzania można pożyczyć z B) | **C** |

**Planer startu = czysta maszyna stanów** (`StartPlanner` w `adskip_detect.py`). Zwraca listę fragmentów do pobrania i przyjmuje wyniki. Nie robi I/O, więc ten sam kod działa w trybach A, B i C.

- Planer liczy w **indeksach fragmentów**, nie w sekundach. Krok k = round(20 s / długość fragmentu), u tego dostawcy 3 fragmenty (~19,5 s). Blok ≥ 20 s zawiera ≥ 3 początki fragmentów, więc próbka co 3. fragment zawsze go trafi. Blok 13–19 s (TV4: ~17 s) trafi tylko wtedy, gdy obejmuje 3 początki. Na większym zbiorze policz, ile bloków jest krótszych niż 19,5 s; jeśli dużo, użyj k = 2 kosztem jednej rundy więcej. Na 18 programach z reklamami (3a, 3b) krótsze były dwa: TV4 (~17 s, trafiony) i Polsat 2 (~10 s, pominięty przez minimum 15 s, nie przez krok).
- Fala 1, równolegle: m − k, m, m + k, m + 2k (m = fragment z czasem EPG + M).
  - Recenzja proponowała M i M + 90 s, a pierwsza wersja M − 30, M, M + 30, M + 60 s. Krok 30 s w sekundach, przyciągany do fragmentów, przeskoczył 17-sekundowy blok na TV4 (próbki −6 s i +28 s, obie z logo). Krok 90 s przeskakiwałby go jeszcze częściej, bo poprzedni program, napisy i zapowiedzi też mają logo (TVN, Polsat, TV4).
  - Przy dostawcy z limitem 2 zapytań wyślij falę w dwóch połowach.
- Jest przejście R→P: wyszukiwanie wielosekcyjne (do 4 punktów naraz) aż do sąsiednich fragmentów, a w tej samej fali próbki potwierdzające +30 i +60 s oraz sąsiedzi każdej próbki R w oknie potwierdzenia (4.2).
- Same R: skoki do przodu o k, 2k, 4k, 8k fragmentów. Same P: po 2 próbki wstecz (do EPG − 120 s) i do przodu (do EPG + 180 s).
- **Wariant szybszy** (`fine_gap=3`): przy przedziale ≤ 3 fragmentów planer kończy zawężanie i od razu pobiera te fragmenty w całości (i tak potrzebne do granicy 4.3). Wyniki obu wariantów są w sekcji 3a.
- **Odtwarzanie w czasie szukania:** przy wyniku `samo P` niczego nie przewijasz, a ustalenie tego trwa najdłużej (TVP Info: 5 rund). Dlatego nie blokuj odtwarzania na cały czas szukania. Pokaż ładowanie najwyżej przez ~3 s. Jeśli wyniku nie ma, zacznij od EPG + M i przeskocz **do przodu**, gdy przyjdzie R→P. Nigdy nie cofaj automatycznie o więcej niż kilka sekund.
- Próbki siatki i zawężania czytają tylko początek fragmentu. Z Range: zakres bajtów. Bez Range (ten dostawca): ~700 KB, potem zamknięcie połączenia. Pełny fragment pobierasz tylko dla 1–2 fragmentów granicznych (4.3).
- Jeśli HLS ma osobny wariant audio (`#EXT-X-MEDIA:TYPE=AUDIO`), fragment wideo nie zawiera dźwięku. Do ciszy pobierz wtedy odpowiadający fragment audio.
- Środek programu (tryb A): rzadki skan w tle co 30–60 s, do 10 min przed bieżącą pozycją, i te same reguły. B i C jak wcześniej:
  - B: duży bufor do przodu tylko dla catch-upu i analiza klatek kluczowych z danych, które odtwarzacz i tak pobiera;
  - C: wykrycie zniknięcia oprawy na bieżąco, potem próbki nowymi linkami.

**Krok 0 we wszystkich trybach:** jeśli lista catch-upu zawiera `#EXT-X-CUE-OUT/IN`, `#EXT-X-DATERANGE` ze SCTE35 lub `#EXT-OATCLS-SCTE35`, użyj tych znaczników. U tego dostawcy ich nie ma.

## Część VII. Jak odtworzyć wyniki bez sieci

1. Wypakuj pliki z Części IX (Python ≥ 3.8). Każdy blok kodu zaczyna się od linii `# === FILE: ścieżka ===`.

```bash
python3 - adskip_review_2026-12-05.md <<'EOF'
import os, re, sys
t = open(sys.argv[1], encoding="utf-8").read()
for path, body in re.findall(r"```python\n# === FILE: (\S+) ===\n(.*?)\n```", t, re.S):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    open(path, "w", encoding="utf-8").write(body + "\n")
    print(path)
EOF
```

2. Zainstaluj zależność: `pip3 install numpy`. Odtwarzanie i testy nie potrzebują ffmpeg ani sieci; `prototype/adprobe.py` potrzebuje ffmpeg, Pillow i playlisty.
3. Uruchom testy: `python3 prototype/test_adskip.py`. Oczekiwany wynik: 14 testów i `WSZYSTKO OK`.
4. Odtwórz wyniki: `python3 replay.py adskip_review_2026-12-05.md`. Kolumna „zgodne z zapisem” porównuje lądowanie, liczbę próbek i rund z prawdziwym przebiegiem. Oczekiwane podsumowanie:

```
odłożony dom   12/15 =  80%   średnio 14.7 próbki, 4.2 rundy, czas≈ 5.7–11.1 s (średnio 7.7)
odłożony szyb  12/15 =  80%   średnio 12.6 próbki, 3.8 rundy, czas≈ 5.6–12.4 s (średnio 7.4)
strojący dom    6/ 6 = 100%   średnio 13.3 próbki, 3.8 rundy, czas≈ 5.6–8.4 s (średnio 6.8)
strojący szyb   6/ 6 = 100%   średnio 10.7 próbki, 3.5 rundy, czas≈ 5.5–8.4 s (średnio 7.0)
razem    dom   18/21 =  86%
razem    szyb  18/21 =  86%
```

5. Sprawdzaj zmiany:
   - **Parametry:** `--planner KLUCZ=WART` (argumenty `StartPlanner`) i `--land KLUCZ=WART` (argumenty `land()`), np. `python3 replay.py adskip_review_2026-12-05.md --planner par=8 --planner max_probes=40`.
   - **Logika:** edytuj `adskip_detect.py` i uruchom ponownie.
   - Pomocne: `--only NAZWA` pokazuje jeden kanał, `--verbose` dodaje stan i powód decyzji.
6. **Ograniczenie odtwarzania.** Granica ma tylko te pełne fragmenty, które pobrał prawdziwy przebieg (oba warianty planera razem). Jeśli zmieniony planer wskaże inny fragment, odtwarzanie wypisze „brak danych”. Wtedy wynik trzeba sprawdzić prawdziwym przebiegiem (`prototype/adprobe.py`, wymaga playlisty z tokenem właściciela).

## Część VIII. Dane 21 programów

Jeden obiekt JSON z listą `programs` (6 strojących z 4.12 i 15 odłożonych z 4–5.12). Wszystkie czasy są w sekundach względem startu z EPG.

| Pole | Treść |
|---|---|
| `channel`, `title`, `epg_start_utc`, `duration_min`, `segment_s` | kanał, program, start z EPG (UTC), długość z EPG, mediana długości fragmentu |
| `set` | `strojący` albo `odłożony` |
| `gt` | prawdziwy start (`start`; `null`, gdy przed programem nie ma reklam i `expect` = `samo P`), rodzaj okna (`kind`) i opis tego, co jest wokół startu (`note`) |
| `thr` | progi maski „warm” (30 klatek): `enter` = 0,5 × `median`, `exit` = 0,3 × `median` |
| `mask` | wielkość maski, liczba klatek uczących i zostawionych, składowe (piksele, stałość, ramka y0 y1 x0 x1), główna i stabilne |
| `window` | [początek fragmentu, wynik pierwszej klatki kluczowej] dla każdego fragmentu w oknie −180…+480 s. To wejście planera. |
| `boundary_fragments` | indeks fragmentu w `window` → `kf` (wszystkie klatki kluczowe [czas, wynik]), `sil` (cisza [od, do]), `blk` (czerń [od, do]). Tylko fragmenty pobrane w całości przez prawdziwy przebieg. |
| `recorded` | wynik prawdziwego przebiegu po poprawkach: `default` (fine_gap=1), `fast` (fine_gap=3), `cold16` (maska z 16 klatek; tego wariantu odtwarzanie nie obejmuje) |
| `recorded_frozen_code` | to samo dla kodu zamrożonego przed sprawdzianem (tylko odłożone) |

<!-- DATA-BEGIN -->
```json
{"opis":"21 programów z 4–5.12.2026. Czasy w sekundach względem startu z EPG. window: [czas początku fragmentu, wynik pierwszej klatki kluczowej] dla maski 'warm' (30 klatek, ncc, mainbest). boundary_fragments: indeks fragmentu w window → klatki kluczowe [czas, wynik], cisza [od, do], czerń [od, do] z pełnego fragmentu. recorded: wynik prawdziwego przebiegu po poprawkach; recorded_frozen_code: kod zamrożony przed sprawdzianem.",
"programs":[
{"channel":"PL: Polsat HD","set":"strojący","title":"Pierwsza miłość","epg_start_utc":"2026-12-04 17:00","duration_min":50,"segment_s":6.48,"gt":{"start":56.6,"kind":"P→R→P","note":"Pierwsza miłość 4.12 18:00; zapowiedzi z logo do +35 s, plansza 'ogłoszenie nadawcy' +36 s, reklamy +39…+56,1 s, scena na moście od +57,1 s, logo od +58,4 s"},"thr":{"enter":0.448,"exit":0.269,"median":0.897,"single":0.384,"otsu_ok":true},"mask":{"px":415,"learn_frames":30,"kept_frames":18,"components":[{"px":415,"persist":0.96,"box_y0y1x0x1":[12,48,331,360]}],"main":0,"stable":[]},"recorded":{"default":{"state":"R→P","landing":56.9,"probes":16,"rounds":4,"frag":63.9},"fast":{"state":"R→P","landing":56.9,"probes":12,"rounds":4,"frag":76.3},"cold16":{"state":"R→P","landing":56.9,"probes":14,"rounds":4,"frag":63.9}},"recorded_frozen_code":null,"window":[[-178.0,0.686],[-171.8,0.342],[-165.3,0.512],[-158.9,0.694],[-151.3,0.712],[-144.2,0.711],[-137.7,0.712],[-131.5,0.71],[-125.1,0.712],[-118.8,0.714],[-111.6,0.712],[-104.3,0.71],[-97.5,0.686],[-91.1,0.689],[-84.9,0.695],[-78.1,0.711],[-71.0,0.694],[-64.7,0.708],[-57.6,0.712],[-51.3,0.709],[-44.5,0.612],[-38.2,0.691],[-31.9,0.711],[-25.9,0.0],[-19.3,0.252],[-13.2,0.284],[-6.8,0.27],[-0.0,0.3],[6.2,0.0],[13.1,0.271],[19.2,0.274],[26.0,0.281],[32.7,0.281],[39.1,0.0],[45.1,0.041],[51.1,0.0],[57.1,0.0],[63.9,0.728],[70.1,0.957],[76.3,0.979],[83.1,0.966],[89.5,0.97],[95.7,0.464],[102.2,0.108],[108.6,0.977],[114.7,0.916],[121.7,0.92],[128.7,0.832],[135.1,0.895],[141.5,0.754],[147.7,0.975],[154.3,0.946],[161.7,0.759],[168.5,0.289],[174.5,0.411],[180.8,0.534],[187.6,0.977],[194.0,0.963],[201.0,0.976],[208.1,0.977],[214.3,0.952],[220.7,0.949],[226.9,0.94],[233.3,0.94],[239.7,0.941],[246.1,0.941],[252.5,0.941],[258.6,0.941],[265.0,0.941],[271.4,0.941],[277.8,0.941],[284.2,0.941],[290.8,0.978],[297.5,0.562],[304.2,0.852],[310.7,0.118],[317.2,0.654],[324.1,0.641],[331.4,0.964],[338.0,0.894],[345.1,0.894],[352.5,0.895],[358.9,0.963],[365.1,0.897],[371.7,0.808],[378.1,0.641],[385.3,0.82],[392.0,0.0],[398.6,0.155],[405.2,0.189],[411.4,0.161],[418.1,0.171],[424.3,0.158],[431.0,0.0],[437.9,0.0],[445.3,0.0],[451.4,0.0],[458.0,0.0],[464.0,0.073],[470.8,0.036],[477.3,0.048]],"boundary_fragments":{"33":{"kf":[[39.1,0.0],[40.4,0.03],[41.5,0.126],[42.6,0.0],[43.5,0.0]],"sil":[],"blk":[]},"34":{"kf":[[45.1,0.041],[46.4,0.041],[47.7,0.039],[49.0,0.04],[50.3,0.008]],"sil":[],"blk":[]},"35":{"kf":[[51.1,0.0],[52.3,0.0],[53.5,0.0],[54.8,0.061],[56.1,0.093]],"sil":[],"blk":[]},"36":{"kf":[[57.1,0.0],[58.4,0.729],[59.7,0.727],[60.9,0.719],[62.2,0.723],[62.9,0.728]],"sil":[],"blk":[]},"37":{"kf":[[63.9,0.728],[65.2,0.727],[66.3,0.732],[67.8,0.709],[68.9,0.718]],"sil":[],"blk":[]},"38":{"kf":[[70.1,0.957],[71.4,0.979],[72.7,0.979],[73.3,0.979],[74.5,0.979],[75.7,0.979]],"sil":[],"blk":[]},"39":{"kf":[[76.3,0.979],[77.5,0.979],[78.8,0.979],[79.8,0.967],[80.9,0.958],[82.1,0.966]],"sil":[],"blk":[]}}},
{"channel":"PL: Polsat News HD","set":"strojący","title":"Punkt widzenia Szubartowicza","epg_start_utc":"2026-12-04 17:00","duration_min":75,"segment_s":6.4,"gt":{"start":16.6,"kind":"R→P","note":"Punkt widzenia Szubartowicza 4.12 18:00; reklamy (ostatnia Lindt) do +12,9 s, plansze 'reklama' i ident Polsat News +13,7…+16,3 s, czołówka (gramofon) od +16,9 s, oprawa kanału od +19,3 s"},"thr":{"enter":0.404,"exit":0.242,"median":0.807,"single":0.339,"otsu_ok":true},"mask":{"px":6619,"learn_frames":30,"kept_frames":18,"components":[{"px":3728,"persist":0.96,"box_y0y1x0x1":[151,214,2,382]},{"px":670,"persist":0.88,"box_y0y1x0x1":[151,166,52,150]},{"px":117,"persist":0.92,"box_y0y1x0x1":[161,190,317,335]},{"px":926,"persist":0.9,"box_y0y1x0x1":[167,180,52,233]},{"px":89,"persist":0.86,"box_y0y1x0x1":[169,185,335,359]},{"px":1015,"persist":0.91,"box_y0y1x0x1":[179,192,52,219]},{"px":74,"persist":0.86,"box_y0y1x0x1":[183,193,331,360]}],"main":0,"stable":[5,3,2]},"recorded":{"default":{"state":"R→P","landing":17.0,"probes":10,"rounds":3,"frag":21.3},"fast":{"state":"R→P","landing":17.0,"probes":6,"rounds":2,"frag":35.2},"cold16":{"state":"R→P","landing":17.0,"probes":10,"rounds":3,"frag":21.3}},"recorded_frozen_code":null,"window":[[-180.0,0.077],[-173.4,0.0],[-166.0,0.017],[-160.0,0.033],[-153.5,0.094],[-147.3,0.091],[-141.3,0.042],[-135.0,0.051],[-128.9,0.131],[-122.4,0.138],[-115.5,0.084],[-108.8,0.026],[-102.4,0.055],[-96.1,0.0],[-90.0,0.102],[-83.1,0.099],[-76.4,0.06],[-69.9,0.064],[-63.6,0.004],[-57.6,0.027],[-50.5,0.0],[-43.9,0.093],[-37.0,0.17],[-30.3,0.114],[-23.5,0.102],[-16.9,0.171],[-10.4,0.019],[-4.4,0.098],[2.3,0.032],[8.7,0.157],[15.0,0.04],[21.3,0.507],[28.4,0.676],[35.2,0.652],[41.5,0.671],[47.9,0.746],[54.1,0.789],[60.4,0.744],[66.6,0.771],[73.0,0.794],[79.4,0.791],[85.8,0.757],[92.2,0.76],[98.6,0.793],[105.0,0.776],[111.4,0.787],[117.8,0.795],[124.2,0.798],[130.6,0.785],[137.4,0.778],[143.8,0.792],[149.9,0.759],[157.0,0.715],[163.2,0.703],[169.6,0.738],[175.7,0.697],[181.8,0.728],[188.2,0.732],[194.2,0.732],[200.5,0.723],[206.9,0.724],[213.1,0.705],[219.4,0.711],[225.8,0.719],[232.2,0.726],[238.8,0.72],[244.8,0.396],[251.6,0.655],[258.8,0.781],[265.2,0.685],[271.2,0.786],[278.0,0.72],[284.2,0.699],[290.4,0.713],[296.6,0.614],[303.3,0.707],[310.4,0.651],[316.8,0.653],[322.8,0.757],[329.2,0.764],[335.5,0.754],[341.9,0.743],[348.1,0.783],[354.4,0.788],[360.6,0.782],[366.8,0.774],[373.8,0.778],[380.0,0.784],[386.4,0.77],[392.8,0.773],[399.1,0.767],[405.5,0.745],[411.9,0.759],[418.3,0.771],[424.7,0.77],[430.9,0.78],[437.3,0.764],[444.4,0.783],[450.7,0.786],[457.7,0.739],[465.4,0.765],[471.6,0.799],[478.6,0.776]],"boundary_fragments":{"28":{"kf":[[2.3,0.071],[3.6,0.285],[4.8,0.021],[6.2,0.149],[7.4,0.119]],"sil":[],"blk":[]},"29":{"kf":[[8.7,0.154],[10.0,0.185],[11.6,0.175],[12.9,0.111],[13.7,0.0]],"sil":[],"blk":[]},"30":{"kf":[[15.0,0.04],[16.3,0.034],[16.9,0.053],[18.2,0.0],[19.3,0.525],[20.1,0.528]],"sil":[[16.8,17.0]],"blk":[]},"31":{"kf":[[21.3,0.506],[22.4,0.546],[23.6,0.558],[24.7,0.567],[25.8,0.601],[27.1,0.635]],"sil":[],"blk":[]},"32":{"kf":[[28.4,0.68],[29.5,0.577],[30.6,0.613],[31.7,0.624],[32.8,0.628],[34.1,0.64]],"sil":[],"blk":[]},"33":{"kf":[[35.2,0.654],[36.5,0.657],[37.8,0.658],[38.9,0.65],[40.2,0.655]],"sil":[],"blk":[]}}},
{"channel":"PL: TV4 HD","set":"strojący","title":"Policjantki i Policjanci","epg_start_utc":"2026-12-04 17:00","duration_min":60,"segment_s":6.52,"gt":{"start":17.7,"kind":"P→R→P","note":"Policjantki i Policjanci 4.12 18:00; napisy poprzedniego programu i zapowiedzi TV4 z logo do −6 s (pojedynczy spot bez logo przy −26 s), reklamy +1…+7,3 s (President), plansza 'ogłoszenie nadawcy' +7,8…+10,1 s, zwiastun 'Hokus' +10,8…+16,9 s, scena z samochodem (cold open) od +18,5 s, logo i '12' od +19,6 s; cisza tylko między spotami (+7,2…+7,6 s)"},"thr":{"enter":0.495,"exit":0.297,"median":0.989,"single":0.466,"otsu_ok":true},"mask":{"px":281,"learn_frames":30,"kept_frames":18,"components":[{"px":135,"persist":0.97,"box_y0y1x0x1":[10,27,21,38]},{"px":146,"persist":0.96,"box_y0y1x0x1":[10,33,335,356]}],"main":1,"stable":[0]},"recorded":{"default":{"state":"R→P","landing":18.1,"probes":11,"rounds":4,"frag":20.7},"fast":{"state":"R→P","landing":18.1,"probes":9,"rounds":4,"frag":20.7},"cold16":{"state":"R→P","landing":18.1,"probes":11,"rounds":4,"frag":20.7}},"recorded_frozen_code":null,"window":[[-178.7,0.993],[-172.7,0.843],[-166.1,0.994],[-159.6,0.993],[-152.4,0.618],[-146.3,0.66],[-139.5,0.854],[-132.8,0.995],[-125.6,0.763],[-119.5,0.762],[-113.4,0.569],[-107.0,0.845],[-100.8,0.982],[-94.4,0.977],[-87.8,0.976],[-80.9,0.992],[-74.5,0.992],[-68.1,0.993],[-61.2,0.992],[-54.2,0.993],[-46.9,0.993],[-39.7,0.994],[-32.8,0.935],[-26.2,0.0],[-19.4,0.99],[-12.6,0.575],[-6.2,0.991],[1.3,0.0],[7.8,0.0],[14.3,0.08],[20.7,0.925],[27.6,0.993],[34.3,0.994],[40.5,0.989],[47.3,0.994],[53.9,0.987],[60.4,0.977],[66.4,0.989],[72.5,0.484],[78.8,0.994],[85.2,0.411],[91.2,0.676],[97.2,0.973],[104.5,0.993],[111.1,0.994],[117.9,0.992],[125.4,0.937],[132.3,0.986],[138.5,0.986],[145.3,0.992],[151.4,0.993],[157.6,0.978],[163.7,0.993],[170.4,0.994],[177.6,0.992],[184.0,0.993],[190.7,0.994],[197.7,0.993],[204.4,0.993],[211.0,0.993],[217.2,0.994],[224.3,0.993],[231.0,0.994],[237.3,0.993],[244.2,0.994],[250.4,0.994],[256.5,0.994],[262.5,0.599],[268.6,0.994],[275.6,0.994],[281.8,0.959],[288.0,0.993],[294.1,0.991],[301.0,0.963],[308.2,0.994],[314.4,0.993],[320.6,0.993],[327.0,0.991],[333.2,0.991],[339.6,0.99],[346.4,0.989],[353.0,0.989],[359.8,0.99],[366.5,0.947],[373.2,0.532],[380.0,0.993],[386.3,0.935],[393.0,0.946],[399.9,0.911],[405.9,0.981],[412.6,0.395],[418.6,0.96],[425.0,0.312],[431.1,0.994],[438.1,0.103],[444.7,0.983],[451.8,0.881],[458.5,0.962],[465.3,0.749],[472.2,0.486],[478.7,0.994]],"boundary_fragments":{"27":{"kf":[[1.3,0.0],[2.6,0.0],[3.3,0.0],[4.6,0.0],[5.0,0.0],[6.2,0.0],[7.3,0.0]],"sil":[[7.2,7.6]],"blk":[]},"28":{"kf":[[7.8,0.0],[8.4,0.0],[8.6,0.073],[9.9,0.0],[10.1,0.056],[10.8,0.078],[12.0,0.071],[13.3,0.085]],"sil":[],"blk":[]},"29":{"kf":[[14.3,0.08],[15.6,0.006],[16.9,0.035],[18.5,0.109],[19.6,0.917]],"sil":[],"blk":[]},"30":{"kf":[[20.7,0.929],[21.8,0.993],[23.0,0.994],[24.1,0.993],[25.2,0.994],[26.3,0.994]],"sil":[],"blk":[]}}},
{"channel":"PL: TVN","set":"strojący","title":"Detektywi","epg_start_utc":"2026-12-04 16:55","duration_min":65,"segment_s":6.32,"gt":{"start":99.4,"kind":"P→R→P","note":"Detektywi 4.12 17:55; napisy końcowe poprzedniego serialu z logo do +44 s, reklamy +50…+98,9 s (ostatnia Apart), plansza DETEKTYWI od +99,9 s"},"thr":{"enter":0.48,"exit":0.288,"median":0.961,"single":0.378,"otsu_ok":true},"mask":{"px":308,"learn_frames":30,"kept_frames":18,"components":[{"px":227,"persist":0.94,"box_y0y1x0x1":[11,37,330,357]},{"px":81,"persist":0.86,"box_y0y1x0x1":[14,31,23,40]}],"main":0,"stable":[]},"recorded":{"default":{"state":"P→R→P","landing":98.5,"probes":16,"rounds":4,"frag":101.0},"fast":{"state":"P→R→P","landing":98.5,"probes":14,"rounds":4,"frag":107.2},"cold16":{"state":"P→R→P","landing":98.5,"probes":16,"rounds":4,"frag":101.0}},"recorded_frozen_code":null,"window":[[-174.9,0.96],[-168.5,0.961],[-162.4,0.98],[-155.7,0.928],[-149.0,0.981],[-142.8,0.875],[-136.2,0.982],[-130.1,0.973],[-124.1,0.977],[-118.0,0.973],[-111.9,0.96],[-105.5,0.982],[-98.5,0.978],[-92.2,0.973],[-85.8,0.98],[-79.4,0.754],[-72.6,0.966],[-66.0,0.858],[-59.7,0.987],[-53.2,0.963],[-47.1,0.948],[-40.8,0.699],[-34.2,0.893],[-28.0,0.977],[-21.9,0.921],[-15.6,0.949],[-13.7,0.969],[-6.8,0.967],[0.1,0.978],[7.0,0.98],[13.4,0.975],[19.4,0.983],[25.6,0.974],[31.6,0.983],[37.6,0.917],[43.7,0.978],[50.2,0.004],[56.7,0.0],[62.7,0.0],[69.2,0.0],[75.7,0.0],[81.8,0.0],[88.0,0.0],[94.1,0.0],[101.0,0.924],[107.2,0.84],[113.8,0.726],[120.4,0.574],[126.6,0.187],[133.5,0.84],[139.6,0.705],[146.4,0.973],[152.5,0.973],[158.8,0.981],[165.0,0.977],[171.1,0.976],[177.1,0.596],[183.8,0.982],[189.8,0.981],[196.3,0.696],[202.4,0.939],[208.5,0.857],[215.0,0.98],[221.8,0.459],[228.0,0.981],[234.2,0.981],[240.8,0.982],[247.3,0.962],[253.9,0.983],[259.9,0.959],[266.4,0.945],[272.9,0.965],[279.9,0.984],[286.3,0.979],[293.3,0.982],[299.3,0.976],[306.2,0.913],[312.2,0.986],[318.5,0.985],[324.6,0.832],[330.9,0.976],[337.8,0.888],[344.4,0.871],[351.0,0.95],[358.0,0.357],[364.9,0.719],[371.2,0.819],[377.6,0.415],[384.5,0.932],[390.8,0.969],[396.9,0.982],[403.2,0.888],[409.6,0.982],[416.2,0.962],[422.8,0.918],[428.8,0.985],[435.2,0.983],[441.3,0.895],[447.4,0.976],[453.9,0.983],[460.4,0.964],[466.6,0.979],[473.4,0.537]],"boundary_fragments":{"41":{"kf":[[81.8,0.0],[82.8,0.0],[83.7,0.0],[84.4,0.028],[85.4,0.0],[86.1,0.0],[87.0,0.0],[87.2,0.0]],"sil":[],"blk":[]},"42":{"kf":[[88.0,0.0],[89.0,0.024],[89.1,0.0],[90.1,0.0],[90.8,0.0],[91.7,0.0],[92.7,0.0],[92.9,0.0],[93.9,0.0]],"sil":[],"blk":[]},"43":{"kf":[[94.1,0.0],[95.1,0.0],[96.0,0.0],[96.8,0.0],[97.8,0.0],[97.9,0.0],[98.9,0.071],[99.9,0.294],[100.0,0.582]],"sil":[],"blk":[]},"44":{"kf":[[101.0,0.923],[101.7,0.945],[102.7,0.942],[103.7,0.937],[104.7,0.94],[105.2,0.822],[106.2,0.803]],"sil":[],"blk":[]},"45":{"kf":[[107.2,0.843],[108.2,0.873],[108.3,0.872],[109.3,0.839],[110.2,0.861],[111.2,0.851],[112.2,0.683],[113.2,0.768]],"sil":[],"blk":[]}}},
{"channel":"PL: TVN 24","set":"strojący","title":"Tak jest","epg_start_utc":"2026-12-04 17:00","duration_min":75,"segment_s":6.0,"gt":{"start":6.5,"kind":"R→P","note":"Tak jest 4.12 18:00; reklamy do +1,4 s, czarna plansza 'reklama' +1,8…+5,8 s, czołówka bez oprawy od +6,8 s, belka od +18,5 s"},"thr":{"enter":0.372,"exit":0.223,"median":0.744,"single":0.355,"otsu_ok":true},"mask":{"px":8607,"learn_frames":30,"kept_frames":18,"components":[{"px":6997,"persist":0.95,"box_y0y1x0x1":[160,213,16,375]},{"px":24,"persist":0.9,"box_y0y1x0x1":[160,167,317,344]},{"px":189,"persist":0.9,"box_y0y1x0x1":[166,178,50,90]},{"px":144,"persist":0.88,"box_y0y1x0x1":[166,178,88,120]},{"px":123,"persist":0.88,"box_y0y1x0x1":[166,180,124,155]},{"px":766,"persist":0.88,"box_y0y1x0x1":[166,187,153,292]},{"px":15,"persist":0.87,"box_y0y1x0x1":[168,178,118,126]},{"px":48,"persist":0.86,"box_y0y1x0x1":[176,186,50,67]},{"px":156,"persist":0.87,"box_y0y1x0x1":[176,187,91,147]},{"px":46,"persist":0.85,"box_y0y1x0x1":[176,187,204,227]},{"px":78,"persist":0.87,"box_y0y1x0x1":[177,187,68,93]},{"px":21,"persist":0.88,"box_y0y1x0x1":[178,187,156,166]}],"main":0,"stable":[2]},"recorded":{"default":{"state":"R→P","landing":6.0,"probes":10,"rounds":3,"frag":20.5},"fast":{"state":"R→P","landing":6.0,"probes":6,"rounds":2,"frag":33.2},"cold16":{"state":"R→P","landing":6.0,"probes":10,"rounds":3,"frag":20.5}},"recorded_frozen_code":null,"window":[[-178.7,0.052],[-172.5,0.072],[-166.5,0.065],[-159.6,0.022],[-153.5,0.0],[-146.9,0.0],[-140.7,0.0],[-134.2,0.112],[-128.2,0.0],[-121.6,0.18],[-115.1,0.379],[-108.8,0.0],[-101.9,0.061],[-95.1,0.0],[-88.2,0.106],[-81.6,0.076],[-74.7,0.0],[-68.3,0.024],[-62.2,0.018],[-56.1,0.018],[-50.0,0.0],[-43.7,0.007],[-37.2,0.0],[-30.3,0.213],[-23.9,0.0],[-17.4,0.075],[-11.4,0.183],[-5.2,0.105],[1.4,0.073],[8.0,0.0],[14.5,0.012],[20.5,0.406],[27.2,0.493],[33.2,0.607],[40.2,0.617],[46.2,0.636],[52.2,0.736],[58.2,0.753],[64.2,0.748],[71.1,0.619],[77.1,0.643],[83.1,0.644],[89.1,0.64],[95.1,0.615],[101.1,0.627],[108.0,0.607],[114.6,0.615],[120.6,0.605],[126.6,0.591],[132.6,0.609],[138.6,0.591],[144.6,0.609],[150.6,0.61],[156.6,0.614],[162.6,0.607],[168.6,0.589],[174.6,0.707],[180.6,0.694],[186.6,0.691],[192.6,0.697],[198.6,0.687],[204.6,0.68],[210.6,0.715],[216.6,0.697],[222.6,0.685],[228.6,0.653],[234.6,0.667],[240.6,0.706],[246.6,0.688],[252.6,0.684],[258.6,0.656],[264.6,0.682],[270.6,0.682],[276.6,0.73],[282.6,0.676],[288.6,0.651],[294.6,0.576],[300.6,0.685],[307.4,0.691],[314.4,0.64],[320.4,0.663],[326.4,0.693],[332.4,0.712],[339.4,0.707],[346.4,0.696],[352.4,0.669],[358.4,0.672],[364.4,0.694],[370.4,0.703],[376.4,0.677],[382.4,0.713],[388.4,0.691],[394.4,0.686],[400.4,0.69],[406.4,0.717],[412.4,0.71],[418.4,0.726],[424.4,0.612],[430.8,0.565],[436.8,0.563],[442.8,0.666],[448.8,0.675],[454.8,0.694],[460.8,0.681],[466.8,0.686],[472.8,0.666],[478.8,0.686]],"boundary_fragments":{"28":{"kf":[[1.4,0.073],[1.8,0.0],[2.8,0.0],[3.8,0.0],[4.8,0.0],[5.8,0.0],[6.8,0.002],[7.3,0.0]],"sil":[[1.4,5.6]],"blk":[[1.7,6.0]]},"29":{"kf":[[8.0,0.0],[9.0,0.0],[9.7,0.101],[10.1,0.137],[11.1,0.037],[12.1,0.0],[12.6,0.007],[13.6,0.046]],"sil":[],"blk":[]},"30":{"kf":[[14.5,0.01],[15.5,0.057],[16.5,0.0],[17.5,0.0],[18.5,0.302],[19.5,0.374]],"sil":[],"blk":[]},"31":{"kf":[[20.5,0.406],[21.5,0.42],[22.5,0.44],[23.5,0.447],[24.2,0.427],[25.2,0.455],[26.2,0.48]],"sil":[],"blk":[]},"32":{"kf":[[27.2,0.493],[28.2,0.507],[29.2,0.533],[30.2,0.549],[31.2,0.571],[32.2,0.59]],"sil":[],"blk":[]},"33":{"kf":[[33.2,0.608],[34.2,0.607],[35.2,0.604],[36.2,0.615],[37.2,0.612],[38.2,0.605],[39.2,0.622]],"sil":[],"blk":[]}}},
{"channel":"PL: TVP Info","set":"strojący","title":"Forum","epg_start_utc":"2026-12-04 17:30","duration_min":40,"segment_s":6.72,"gt":{"start":28.0,"kind":"brak reklam","expect":"samo P","note":"Forum 4.12 18:30; poprzedni program (serwis z belką TVP Info, wynik 0,5–0,6) do ~+20 s, napisy końcowe Panoramy +24 s, czołówka Forum od ~+28–31 s, studio od +44 s; przed EPG brak bloku reklam w oknie −120…0 s. Poprawny wynik: nie przewijać (lądowanie 0)"},"thr":{"enter":0.497,"exit":0.298,"median":0.995,"single":0.448,"otsu_ok":false},"mask":{"px":4409,"learn_frames":30,"kept_frames":18,"components":[{"px":128,"persist":0.91,"box_y0y1x0x1":[13,25,14,42]},{"px":22,"persist":0.87,"box_y0y1x0x1":[170,176,67,89]},{"px":22,"persist":0.86,"box_y0y1x0x1":[171,176,22,49]},{"px":2916,"persist":0.95,"box_y0y1x0x1":[174,213,2,382]},{"px":461,"persist":0.9,"box_y0y1x0x1":[179,197,10,71]},{"px":59,"persist":0.87,"box_y0y1x0x1":[179,196,178,193]},{"px":54,"persist":0.86,"box_y0y1x0x1":[180,196,70,88]},{"px":32,"persist":0.85,"box_y0y1x0x1":[180,196,88,99]},{"px":49,"persist":0.84,"box_y0y1x0x1":[180,197,100,124]},{"px":35,"persist":0.85,"box_y0y1x0x1":[180,196,119,132]},{"px":20,"persist":0.84,"box_y0y1x0x1":[180,197,166,176]},{"px":15,"persist":0.84,"box_y0y1x0x1":[180,194,190,199]},{"px":94,"persist":0.86,"box_y0y1x0x1":[180,197,198,225]},{"px":14,"persist":0.86,"box_y0y1x0x1":[181,195,131,138]},{"px":34,"persist":0.85,"box_y0y1x0x1":[181,196,257,271]},{"px":12,"persist":0.85,"box_y0y1x0x1":[184,196,147,156]},{"px":21,"persist":0.86,"box_y0y1x0x1":[185,196,197,207]},{"px":17,"persist":0.85,"box_y0y1x0x1":[187,196,243,259]},{"px":404,"persist":0.97,"box_y0y1x0x1":[190,206,319,373]}],"main":3,"stable":[18,0]},"recorded":{"default":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"fast":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"cold16":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null}},"recorded_frozen_code":null,"window":[[-173.6,0.571],[-167.0,0.291],[-160.2,0.603],[-153.9,0.533],[-147.2,0.527],[-141.2,0.599],[-134.4,0.58],[-127.6,0.656],[-120.8,0.629],[-114.1,0.604],[-107.4,0.623],[-101.3,0.626],[-94.7,0.511],[-88.0,0.445],[-81.0,0.578],[-74.4,0.545],[-68.1,0.588],[-61.6,0.633],[-55.4,0.57],[-49.4,0.566],[-42.7,0.565],[-36.0,0.563],[-29.1,0.466],[-23.0,0.623],[-16.3,0.608],[-9.0,0.559],[-2.8,0.639],[3.8,0.597],[10.6,0.502],[17.3,0.493],[24.0,0.614],[30.8,0.995],[37.2,0.996],[43.9,0.995],[50.3,0.994],[57.0,0.995],[63.1,0.996],[69.3,0.994],[75.8,0.994],[82.5,0.995],[89.2,0.996],[96.0,0.997],[103.5,0.994],[110.1,0.996],[116.2,0.995],[122.9,0.995],[129.1,0.994],[135.7,0.995],[141.7,0.994],[148.4,0.994],[154.6,0.994],[161.5,0.996],[168.2,0.996],[175.0,0.996],[181.2,0.995],[188.6,0.994],[195.2,0.995],[201.9,0.996],[208.8,0.996],[215.1,0.995],[222.5,0.996],[229.4,0.994],[235.7,0.995],[241.8,0.995],[248.0,0.995],[254.2,0.995],[260.2,0.996],[267.0,0.995],[273.7,0.996],[280.6,0.995],[287.0,0.995],[293.5,0.995],[300.2,0.995],[307.0,0.995],[313.4,0.995],[319.8,0.996],[326.5,0.996],[333.9,0.994],[340.6,0.994],[347.3,0.994],[353.9,0.995],[360.8,0.996],[367.3,0.996],[373.8,0.995],[380.6,0.995],[387.0,0.996],[393.7,0.996],[400.2,0.995],[406.9,0.995],[413.6,0.995],[420.4,0.995],[427.2,0.996],[433.6,0.995],[440.4,0.995],[447.0,0.995],[453.1,0.995],[459.6,0.996],[466.3,0.996],[473.0,0.994],[479.8,0.995]],"boundary_fragments":{}},
{"channel":"PL: Nowa TV HD","set":"odłożony","title":"Kabaret na dobry wieczór. Paranienormalni Show (1)","epg_start_utc":"2026-12-05 13:00","duration_min":60,"segment_s":6.6,"gt":{"start":45.4,"kind":"P→R→P","note":"Kabaret na dobry wieczór, 5.12 14:00; reklamy do +44,8 s (zwiastun 'Hokus'), czołówka z logo od +45,9 s; w czołówce jasne błyski bez logo +53,6 s (0,26) i +56,2 s (0,00)"},"thr":{"enter":0.493,"exit":0.296,"median":0.986,"single":0.496,"otsu_ok":true},"mask":{"px":516,"learn_frames":30,"kept_frames":18,"components":[{"px":131,"persist":0.96,"box_y0y1x0x1":[13,30,21,38]},{"px":385,"persist":0.99,"box_y0y1x0x1":[14,32,316,365]}],"main":1,"stable":[0]},"recorded":{"default":{"state":"P→R→P","landing":44.4,"probes":13,"rounds":4,"frag":62.5},"fast":{"state":"P→R→P","landing":44.4,"probes":10,"rounds":3,"frag":75.8},"cold16":{"state":"P→R→P","landing":44.4,"probes":13,"rounds":4,"frag":62.5}},"recorded_frozen_code":{"default":{"state":"P→R→P","landing":55.6,"probes":13,"rounds":4,"frag":62.5},"fast":{"state":"P→R→P","landing":55.6,"probes":10,"rounds":3,"frag":75.8},"cold16":{"state":"P→R→P","landing":55.6,"probes":13,"rounds":4,"frag":62.5}},"window":[[-174.3,0.762],[-167.6,0.908],[-161.2,0.823],[-154.9,0.893],[-148.9,0.929],[-142.2,0.966],[-136.0,0.976],[-129.8,0.958],[-123.2,0.956],[-116.5,0.977],[-109.5,0.966],[-103.3,0.977],[-96.6,0.957],[-89.7,0.881],[-83.3,0.95],[-76.3,0.98],[-69.6,0.956],[-63.6,0.989],[-57.4,0.98],[-51.3,0.822],[-44.6,0.98],[-37.9,0.976],[-31.5,0.923],[-25.0,0.784],[-17.9,0.075],[-10.5,0.047],[-4.1,0.026],[2.8,0.041],[10.1,0.15],[16.1,0.029],[23.0,0.0],[30.1,0.347],[36.9,0.0],[43.8,0.049],[49.9,0.747],[56.2,0.0],[62.5,0.882],[69.1,0.969],[75.8,0.929],[81.9,0.994],[89.6,0.976],[96.1,0.976],[102.8,0.981],[109.5,0.981],[116.2,0.979],[122.9,0.944],[129.8,0.818],[137.4,0.976],[143.5,0.957],[150.1,0.976],[156.2,0.975],[162.4,0.769],[169.0,0.96],[175.9,0.977],[182.5,0.885],[188.6,0.94],[194.6,0.977],[201.6,0.92],[208.3,0.883],[215.6,0.953],[222.3,0.96],[228.9,0.981],[234.9,0.959],[241.2,0.942],[248.7,0.981],[254.7,0.929],[261.2,0.965],[267.4,0.966],[273.8,0.977],[280.9,0.912],[287.7,0.907],[294.2,0.869],[301.2,0.969],[307.7,0.879],[314.8,0.976],[321.2,0.976],[327.6,0.912],[334.5,0.96],[340.5,0.976],[346.7,0.976],[352.8,0.976],[359.4,0.837],[366.0,0.961],[372.6,0.991],[379.4,0.847],[385.8,0.901],[392.4,0.975],[398.7,0.91],[405.3,0.951],[412.5,0.874],[419.3,0.983],[425.7,0.924],[432.5,0.909],[438.7,0.981],[445.6,0.976],[452.1,0.98],[458.7,0.98],[465.6,0.947],[472.1,0.843],[478.9,0.805]],"boundary_fragments":{"32":{"kf":[[36.9,0.0],[37.9,0.0],[39.0,0.021],[40.0,0.151],[40.9,0.0],[41.9,0.0],[42.9,0.21]],"sil":[[37.6,37.9]],"blk":[]},"33":{"kf":[[43.8,0.049],[44.8,0.007],[45.9,0.811],[46.0,0.826],[47.1,0.881],[48.0,0.969],[49.0,0.503]],"sil":[],"blk":[]},"34":{"kf":[[49.9,0.75],[50.9,0.97],[51.9,0.968],[53.6,0.249],[54.1,0.732],[55.2,0.6]],"sil":[],"blk":[]},"35":{"kf":[[56.2,0.0],[57.1,0.969],[58.1,0.964],[59.1,0.974],[60.5,0.905],[61.6,0.891]],"sil":[],"blk":[]},"36":{"kf":[[62.5,0.883],[63.5,0.875],[64.5,0.874],[65.4,0.874],[67.1,0.98],[68.1,0.978]],"sil":[],"blk":[[67.0,67.5]]},"37":{"kf":[[69.1,0.969],[70.1,0.976],[71.0,0.875],[72.0,0.86],[72.9,0.868],[73.9,0.858],[74.9,0.881]],"sil":[],"blk":[]},"38":{"kf":[[75.8,0.931],[77.0,0.962],[78.1,0.945],[79.1,0.953],[80.0,0.975],[81.0,0.972]],"sil":[],"blk":[]}}},
{"channel":"PL: Polsat 2 HD","set":"odłożony","title":"Dlaczego ja?: Rodzinne gniazdo (1502)","epg_start_utc":"2026-12-05 12:00","duration_min":60,"segment_s":6.52,"gt":{"start":84.3,"kind":"P→R→P (krótki blok)","note":"Dlaczego ja? (1502), 5.12 13:00; poprzedni odcinek do +8 s, napisy z logo do +27 s, zapowiedzi Polsatu z logo +27…+73 s, plansza 'ogłoszenie nadawcy' +74,4 s, jeden spot Orange +76,5…+84,0 s (blok ~10 s), czołówka 'Dlaczego ja?' od +84,5 s (wynik 0,46, logo od +86 s)"},"thr":{"enter":0.498,"exit":0.299,"median":0.996,"single":0.664,"otsu_ok":true},"mask":{"px":419,"learn_frames":30,"kept_frames":18,"components":[{"px":282,"persist":0.97,"box_y0y1x0x1":[12,40,330,361]},{"px":137,"persist":0.99,"box_y0y1x0x1":[13,30,21,38]}],"main":0,"stable":[1]},"recorded":{"default":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"fast":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"cold16":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null}},"recorded_frozen_code":{"default":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"fast":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"cold16":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null}},"window":[[-179.4,0.994],[-173.0,0.987],[-166.0,0.993],[-159.7,0.997],[-153.6,0.996],[-147.5,0.997],[-141.1,0.993],[-134.0,0.991],[-127.6,0.966],[-121.2,0.949],[-114.7,0.998],[-107.9,0.854],[-101.3,0.991],[-95.0,0.982],[-88.3,0.981],[-81.7,0.997],[-75.5,0.922],[-69.1,0.983],[-62.8,0.445],[-56.6,0.382],[-50.4,0.397],[-44.0,0.997],[-37.4,0.129],[-31.2,0.475],[-24.1,0.996],[-17.7,0.994],[-10.9,0.998],[-4.8,0.998],[1.6,0.996],[7.6,0.997],[13.7,0.995],[20.5,0.997],[26.8,0.988],[33.9,0.999],[40.9,0.888],[47.4,0.999],[53.8,0.959],[59.8,0.783],[66.0,0.997],[72.0,0.892],[79.1,0.0],[85.8,0.459],[92.7,0.715],[98.9,0.996],[105.6,0.996],[112.4,0.998],[118.8,0.998],[125.8,0.997],[132.6,0.998],[138.7,0.998],[145.1,0.998],[152.0,0.998],[158.9,0.991],[165.9,0.999],[172.6,0.998],[178.7,0.998],[185.1,0.998],[192.0,0.999],[198.6,0.997],[204.7,0.998],[211.4,0.999],[218.3,0.997],[224.3,0.988],[230.9,0.997],[237.3,0.997],[244.0,0.99],[250.9,0.996],[257.6,0.997],[265.0,0.997],[272.1,0.998],[278.2,0.997],[284.7,0.997],[291.6,0.996],[297.8,0.997],[304.6,0.996],[310.7,0.977],[317.9,0.997],[324.6,0.998],[330.7,0.997],[337.3,0.998],[344.2,0.999],[351.0,0.999],[357.1,0.995],[363.9,0.995],[370.1,0.998],[376.5,0.998],[382.8,0.999],[389.2,0.999],[395.9,0.856],[402.4,0.102],[408.5,0.994],[414.9,0.994],[422.2,0.98],[428.6,0.956],[435.6,0.589],[442.0,0.928],[448.3,0.998],[455.5,0.6],[461.6,0.999],[467.9,0.965],[474.3,0.998]],"boundary_fragments":{}},
{"channel":"PL: Polsat Cafe HD","set":"odłożony","title":"Shopping Queens. Królowe Zakupów (102)","epg_start_utc":"2026-12-05 12:00","duration_min":65,"segment_s":6.44,"gt":{"start":114.8,"kind":"P→R→P","note":"Shopping Queens (102), 5.12 13:00; reklamy do +114,4 s (President), czołówka od +115,2 s, logo od +115,8 s; w czołówce pojedyncze klatki bez logo (+118,3 s: 0,14)"},"thr":{"enter":0.452,"exit":0.271,"median":0.905,"single":0.554,"otsu_ok":true},"mask":{"px":267,"learn_frames":30,"kept_frames":18,"components":[{"px":131,"persist":0.93,"box_y0y1x0x1":[12,31,336,354]},{"px":136,"persist":0.94,"box_y0y1x0x1":[28,44,332,358]}],"main":1,"stable":[0]},"recorded":{"default":{"state":"P→R→P","landing":115.3,"probes":19,"rounds":5,"frag":127.4},"fast":{"state":"P→R→P","landing":115.3,"probes":17,"rounds":5,"frag":127.4},"cold16":{"state":"P→R→P","landing":115.3,"probes":19,"rounds":5,"frag":127.4}},"recorded_frozen_code":{"default":{"state":"P→R→P","landing":117.2,"probes":19,"rounds":5,"frag":127.4},"fast":{"state":"P→R→P","landing":117.2,"probes":17,"rounds":5,"frag":127.4},"cold16":{"state":"P→R→P","landing":117.2,"probes":19,"rounds":5,"frag":127.4}},"window":[[-176.0,0.978],[-169.9,0.958],[-163.6,0.976],[-157.6,0.527],[-151.2,0.878],[-144.5,0.789],[-138.2,0.785],[-131.4,0.976],[-125.1,0.983],[-119.1,0.985],[-112.6,0.94],[-106.1,0.784],[-99.8,0.982],[-93.8,0.978],[-87.6,0.508],[-80.7,0.36],[-74.6,0.752],[-68.0,0.742],[-61.9,0.457],[-55.9,0.703],[-49.3,0.972],[-42.8,0.973],[-36.6,0.276],[-30.6,0.978],[-24.1,0.964],[-18.0,0.979],[-12.0,0.98],[-5.9,0.984],[0.3,0.971],[6.7,0.834],[13.0,0.506],[19.6,0.969],[26.1,0.984],[32.7,0.983],[39.1,0.984],[45.8,0.984],[52.3,0.983],[59.1,0.308],[65.3,0.381],[71.4,0.37],[77.5,0.025],[84.0,0.177],[90.0,0.048],[96.0,0.052],[102.0,0.022],[108.1,0.0],[114.4,0.0],[120.8,0.353],[127.4,0.721],[133.4,0.889],[140.0,0.98],[146.0,0.764],[152.2,0.741],[158.3,0.982],[165.0,0.973],[171.6,0.875],[178.4,0.563],[184.6,0.609],[191.4,0.933],[197.7,0.957],[204.4,0.618],[210.6,0.856],[217.4,0.95],[223.8,0.924],[230.0,0.73],[236.4,0.838],[242.9,0.984],[249.0,0.982],[255.8,0.966],[261.8,0.768],[268.3,0.704],[274.6,0.684],[280.6,0.753],[287.2,0.828],[293.2,0.828],[299.8,0.867],[306.2,0.969],[312.8,0.816],[319.5,0.873],[326.3,0.983],[332.8,0.895],[339.0,0.981],[345.5,0.89],[351.6,0.369],[358.0,0.926],[364.2,0.972],[370.8,0.968],[376.9,0.914],[383.2,0.977],[390.0,0.379],[396.4,0.878],[402.6,0.96],[408.7,0.964],[415.0,0.971],[421.5,0.98],[428.0,0.858],[434.7,0.935],[441.4,0.939],[447.7,0.974],[453.7,0.08],[459.9,0.973],[466.0,0.978],[472.6,0.871],[478.6,0.966]],"boundary_fragments":{"43":{"kf":[[96.0,0.052],[96.9,0.0],[97.6,0.0],[98.6,0.0],[99.3,0.023],[100.2,0.025],[101.2,0.023]],"sil":[],"blk":[]},"44":{"kf":[[102.0,0.022],[103.0,0.023],[103.2,0.0],[104.1,0.033],[105.1,0.095],[106.0,0.048],[107.0,0.034],[107.2,0.0]],"sil":[[106.9,107.2]],"blk":[]},"45":{"kf":[[108.1,0.0],[108.5,0.013],[109.5,0.029],[110.0,0.0],[111.0,0.003],[111.3,0.0],[112.2,0.0],[112.5,0.0],[113.5,0.0]],"sil":[],"blk":[]},"46":{"kf":[[114.4,0.0],[115.2,0.0],[115.8,0.526],[116.3,0.774],[117.1,0.509],[117.8,0.957],[118.0,0.961],[118.3,0.143],[118.7,0.973],[119.2,0.983],[119.7,0.779],[120.2,0.95]],"sil":[[114.9,115.3]],"blk":[]},"47":{"kf":[[120.8,0.349],[121.5,0.982],[122.2,0.949],[123.0,0.904],[123.7,0.651],[124.7,0.498],[125.2,0.812],[125.9,0.323],[126.6,0.886]],"sil":[],"blk":[]},"48":{"kf":[[127.4,0.721],[128.1,0.982],[128.6,0.976],[129.4,0.975],[130.1,0.756],[131.0,0.847],[131.4,0.98],[132.4,0.592],[132.4,0.976]],"sil":[],"blk":[]}}},
{"channel":"PL: Stopklatka TV","set":"odłożony","title":"Aukcja w ciemno 3 (8)","epg_start_utc":"2026-12-04 18:40","duration_min":20,"segment_s":6.68,"gt":{"start":null,"kind":"brak reklam","expect":"samo P","note":"Aukcja w ciemno 3 (8), 4.12 19:40; maraton odcinków bez reklam w całym oknie −177…+477 s, logo cały czas. Poprawny wynik: nie przewijać"},"thr":{"enter":0.488,"exit":0.293,"median":0.976,"single":0.634,"otsu_ok":true},"mask":{"px":449,"learn_frames":30,"kept_frames":18,"components":[{"px":160,"persist":0.97,"box_y0y1x0x1":[8,27,16,34]},{"px":289,"persist":0.96,"box_y0y1x0x1":[8,19,310,367]}],"main":1,"stable":[0]},"recorded":{"default":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"fast":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"cold16":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null}},"recorded_frozen_code":{"default":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"fast":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"cold16":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null}},"window":[[-176.8,0.981],[-169.8,0.971],[-163.8,0.885],[-156.9,0.875],[-150.5,0.822],[-144.4,0.987],[-137.7,0.98],[-130.8,0.952],[-124.2,0.981],[-117.2,0.651],[-110.0,0.683],[-103.8,0.986],[-97.6,0.795],[-90.5,0.864],[-84.4,0.879],[-77.8,0.987],[-71.2,0.986],[-65.0,0.893],[-58.9,0.872],[-52.6,0.881],[-46.0,0.866],[-38.6,0.941],[-32.2,0.851],[-25.8,0.981],[-18.0,0.88],[-12.0,0.981],[-5.2,0.838],[1.4,0.856],[7.4,0.984],[14.2,0.776],[20.9,0.899],[27.5,0.526],[34.0,0.963],[40.6,0.981],[46.9,0.832],[53.5,0.895],[60.2,0.829],[66.4,0.99],[72.4,0.982],[78.6,0.851],[85.7,0.991],[92.0,0.895],[99.0,0.981],[105.7,0.876],[113.2,0.857],[119.4,0.957],[126.4,0.874],[133.3,0.823],[139.7,0.869],[147.3,0.878],[154.1,0.811],[160.5,0.882],[167.2,0.773],[174.4,0.937],[181.2,0.885],[187.4,0.926],[194.0,0.943],[201.5,0.863],[208.7,0.703],[215.3,0.833],[221.4,0.89],[228.1,0.946],[234.3,0.887],[240.6,0.827],[247.2,0.885],[253.3,0.983],[259.9,0.902],[267.6,0.988],[274.6,0.497],[281.0,0.981],[287.6,0.91],[294.6,0.431],[300.6,0.792],[306.8,0.908],[313.6,0.976],[320.6,0.884],[327.4,0.866],[334.0,0.791],[340.0,0.614],[346.4,0.986],[352.9,0.837],[359.0,0.979],[365.1,0.908],[371.4,0.981],[378.4,0.949],[385.5,0.887],[392.2,0.963],[398.8,0.9],[405.0,0.969],[411.1,0.884],[417.9,0.827],[423.9,0.976],[431.6,0.98],[437.8,0.869],[444.1,0.991],[450.4,0.893],[457.7,0.983],[464.0,0.966],[470.9,0.988],[476.9,0.889]],"boundary_fragments":{}},
{"channel":"PL: TTV","set":"odłożony","title":"Życie na kredycie 9 (28)","epg_start_utc":"2026-12-04 19:35","duration_min":30,"segment_s":6.36,"gt":{"start":236.7,"kind":"R→P","note":"Życie na kredycie 9 (28), 4.12 20:35; reklamy −178…−9 s, ident i zapowiedzi TTV z logo −3…+23 s, plansza 'Ogłoszenie nadawcy' +29 s, 'Ogłoszenie społeczne' +49 s, reklamy do +236,2 s (ostatnia z napisem 'Reklama'), czołówka (banknoty) od +237,2 s, logo od +237,8 s"},"thr":{"enter":0.445,"exit":0.267,"median":0.889,"single":0.619,"otsu_ok":true},"mask":{"px":227,"learn_frames":30,"kept_frames":18,"components":[{"px":89,"persist":0.87,"box_y0y1x0x1":[13,36,27,50]},{"px":138,"persist":0.92,"box_y0y1x0x1":[14,31,343,361]}],"main":1,"stable":[]},"recorded":{"default":{"state":"R→P","landing":236.3,"probes":25,"rounds":7,"frag":237.8},"fast":{"state":"R→P","landing":236.3,"probes":21,"rounds":7,"frag":244.3},"cold16":{"state":"R→P","landing":236.3,"probes":25,"rounds":7,"frag":237.8}},"recorded_frozen_code":{"default":{"state":"R→P","landing":236.3,"probes":25,"rounds":7,"frag":237.8},"fast":{"state":"R→P","landing":null,"probes":21,"rounds":7,"frag":244.3},"cold16":{"state":"R→P","landing":236.3,"probes":25,"rounds":7,"frag":237.8}},"window":[[-177.7,0.0],[-171.6,0.072],[-165.6,0.045],[-159.6,0.0],[-153.2,0.101],[-147.1,0.144],[-141.1,0.139],[-135.1,0.139],[-129.1,0.137],[-122.6,0.166],[-116.0,0.046],[-110.0,0.002],[-103.4,0.0],[-97.0,0.0],[-90.3,0.0],[-84.3,0.0],[-77.7,0.0],[-71.4,0.081],[-65.4,0.05],[-59.4,0.038],[-52.8,0.018],[-46.7,0.0],[-40.6,0.011],[-34.4,0.067],[-28.3,0.046],[-21.8,0.0],[-15.3,0.049],[-9.3,0.109],[-2.8,0.977],[3.4,0.357],[10.3,0.961],[16.5,0.952],[23.0,0.45],[29.2,0.0],[35.6,0.0],[42.4,0.01],[49.2,0.0],[55.8,0.0],[61.9,0.0],[68.7,0.06],[75.6,0.0],[82.1,0.0],[88.7,0.0],[95.6,0.0],[102.5,0.11],[109.2,0.165],[116.1,0.0],[123.0,0.061],[129.2,0.033],[135.7,0.0],[141.7,0.0],[148.0,0.049],[155.0,0.066],[161.8,0.058],[168.4,0.059],[175.0,0.055],[181.5,0.054],[188.1,0.04],[194.2,0.105],[200.3,0.071],[206.6,0.0],[212.9,0.0],[218.9,0.085],[225.2,0.0],[231.8,0.0],[237.8,0.635],[244.3,0.875],[250.5,0.445],[256.5,0.933],[263.2,0.043],[269.7,0.958],[275.9,0.809],[282.4,0.942],[288.5,0.974],[295.0,0.928],[302.0,0.979],[308.0,0.647],[314.0,0.599],[320.2,0.971],[326.3,0.972],[332.3,0.7],[339.0,0.978],[345.2,0.667],[352.0,0.976],[358.6,0.687],[365.4,0.979],[372.0,0.979],[378.4,0.979],[385.1,0.977],[392.0,0.976],[398.4,0.972],[404.5,0.968],[411.2,0.976],[417.2,0.974],[423.4,0.979],[429.7,0.976],[436.4,0.941],[443.0,0.913],[449.2,0.825],[456.0,0.978],[462.6,0.942],[469.5,0.447],[476.2,0.855]],"boundary_fragments":{"62":{"kf":[[218.9,0.085],[219.2,0.0],[220.2,0.0],[221.2,0.0],[222.2,0.0],[223.2,0.0],[224.2,0.0]],"sil":[],"blk":[]},"63":{"kf":[[225.2,0.0],[226.2,0.0],[226.2,0.02],[227.2,0.0],[228.2,0.039],[229.2,0.0],[229.3,0.0],[230.3,0.0],[230.8,0.0]],"sil":[],"blk":[]},"64":{"kf":[[231.8,0.0],[232.8,0.0],[233.8,0.0],[234.2,0.0],[235.2,0.0],[236.2,0.0],[237.2,0.0]],"sil":[],"blk":[]},"65":{"kf":[[237.8,0.635],[238.2,0.623],[238.5,0.975],[239.5,0.978],[239.8,0.901],[240.8,0.933],[240.9,0.961],[241.9,0.962],[242.6,0.738],[243.4,0.386]],"sil":[],"blk":[]},"66":{"kf":[[244.3,0.869],[245.3,0.966],[245.4,0.798],[246.2,0.882],[247.2,0.901],[248.2,0.934],[248.4,0.663],[249.1,0.969],[249.5,0.0]],"sil":[],"blk":[]}}},
{"channel":"PL: TV 6","set":"odłożony","title":"Cobra Kai (7)","epg_start_utc":"2026-12-05 12:10","duration_min":35,"segment_s":6.52,"gt":{"start":65.5,"kind":"R→P","note":"Cobra Kai (7), 5.12 13:10; reklamy do +60,7 s (Media Expert), plansze 'reklama' z '6' +61,9…+63,6 s, czerń +64,9 s, ciemna karta 'Sony Pictures Television' z logo od ≤ +66,2 s (start ±0,7 s), scena od +69,6 s"},"thr":{"enter":0.498,"exit":0.299,"median":0.997,"single":0.521,"otsu_ok":true},"mask":{"px":348,"learn_frames":30,"kept_frames":18,"components":[{"px":154,"persist":0.99,"box_y0y1x0x1":[10,27,21,38]},{"px":194,"persist":0.98,"box_y0y1x0x1":[14,37,336,355]}],"main":1,"stable":[0]},"recorded":{"default":{"state":"R→P","landing":66.7,"probes":12,"rounds":3,"frag":69.6},"fast":{"state":"R→P","landing":66.7,"probes":10,"rounds":3,"frag":76.2},"cold16":{"state":"R→P","landing":66.7,"probes":12,"rounds":3,"frag":69.6}},"recorded_frozen_code":{"default":{"state":"R→P","landing":66.7,"probes":12,"rounds":3,"frag":69.6},"fast":{"state":"R→P","landing":66.7,"probes":10,"rounds":3,"frag":76.2},"cold16":{"state":"R→P","landing":66.7,"probes":12,"rounds":3,"frag":69.6}},"window":[[-179.6,0.0],[-173.6,0.043],[-166.6,0.0],[-159.9,0.07],[-153.6,0.0],[-147.1,0.0],[-140.4,0.0],[-134.0,0.043],[-127.7,0.063],[-121.4,0.018],[-115.4,0.032],[-109.0,0.066],[-102.5,0.033],[-96.4,0.041],[-89.6,0.0],[-83.1,0.089],[-77.0,0.0],[-70.2,0.0],[-63.4,0.008],[-55.8,0.002],[-49.5,0.012],[-43.2,0.16],[-37.1,0.018],[-30.7,0.0],[-23.8,0.0],[-17.6,0.019],[-10.8,0.0],[-3.9,0.0],[3.0,0.026],[9.8,0.02],[16.4,0.0],[23.1,0.0],[30.1,0.0],[36.5,0.041],[43.0,0.131],[49.3,0.07],[56.4,0.006],[63.2,0.194],[69.6,0.995],[76.2,0.995],[82.5,0.995],[89.2,0.937],[95.5,0.973],[102.4,0.998],[108.4,0.998],[114.7,0.996],[121.7,0.996],[127.7,0.991],[134.3,0.859],[140.3,0.822],[146.4,0.953],[153.3,0.727],[160.1,0.945],[166.6,0.935],[173.3,0.99],[180.3,0.997],[187.2,0.991],[193.4,0.997],[200.5,0.997],[206.5,0.997],[212.6,0.996],[219.2,0.994],[225.2,0.471],[232.0,0.925],[239.1,0.575],[246.1,0.989],[252.6,0.936],[259.5,0.998],[266.6,0.997],[273.1,0.996],[279.2,0.997],[285.8,0.973],[292.2,0.995],[298.3,0.997],[305.1,0.997],[312.3,0.998],[319.6,0.997],[326.0,0.997],[332.7,0.997],[338.8,0.998],[345.8,0.997],[352.3,0.997],[359.0,0.965],[365.7,0.995],[372.2,0.998],[379.3,0.998],[386.2,0.997],[393.0,0.995],[399.0,0.992],[406.8,0.996],[413.6,0.998],[420.0,0.983],[426.7,0.997],[433.4,0.997],[439.9,0.996],[446.3,0.989],[453.0,0.996],[459.9,0.977],[466.2,0.995],[472.2,0.998],[478.8,0.998]],"boundary_fragments":{"35":{"kf":[[49.3,0.071],[50.4,0.074],[51.7,0.068],[52.8,0.012],[54.0,0.019],[55.3,0.014]],"sil":[],"blk":[]},"36":{"kf":[[56.4,0.006],[57.7,0.008],[58.4,0.0],[59.6,0.077],[60.7,0.024],[61.9,0.0]],"sil":[],"blk":[]},"37":{"kf":[[63.2,0.194],[63.6,0.033],[64.9,0.0],[66.2,0.995],[67.4,0.998],[68.7,0.998]],"sil":[[64.6,64.9],[68.6,69.2]],"blk":[[64.5,68.8]]},"38":{"kf":[[69.6,0.995],[70.7,0.968],[71.8,0.737],[73.0,0.988],[74.1,0.995],[75.2,0.995]],"sil":[],"blk":[]},"39":{"kf":[[76.2,0.995],[77.4,0.993],[78.2,0.993],[79.5,0.994],[80.8,0.994],[81.2,0.996]],"sil":[],"blk":[]}}},
{"channel":"PL: TV Puls","set":"odłożony","title":"Demaskator","epg_start_utc":"2026-12-04 19:00","duration_min":120,"segment_s":6.56,"gt":{"start":34.2,"kind":"R→P","note":"Demaskator (film), 4.12 20:00; reklamy do +32,1 s (ostatnia Militaria.pl), czerń +33,7 s, plansze producentów filmu z logo kanału od +34,8 s"},"thr":{"enter":0.498,"exit":0.299,"median":0.995,"single":0.367,"otsu_ok":true},"mask":{"px":422,"learn_frames":30,"kept_frames":18,"components":[{"px":114,"persist":0.89,"box_y0y1x0x1":[32,48,21,37]},{"px":308,"persist":0.92,"box_y0y1x0x1":[32,55,328,360]}],"main":1,"stable":[]},"recorded":{"default":{"state":"R→P","landing":34.4,"probes":12,"rounds":4,"frag":40.4},"fast":{"state":"R→P","landing":34.4,"probes":9,"rounds":3,"frag":53.9},"cold16":{"state":"R→P","landing":34.4,"probes":12,"rounds":4,"frag":40.4}},"recorded_frozen_code":{"default":{"state":"R→P","landing":34.4,"probes":12,"rounds":4,"frag":40.4},"fast":{"state":"R→P","landing":34.4,"probes":9,"rounds":3,"frag":53.9},"cold16":{"state":"R→P","landing":34.4,"probes":12,"rounds":4,"frag":40.4}},"window":[[-179.4,0.036],[-172.9,0.0],[-166.2,0.036],[-160.1,0.0],[-152.9,0.0],[-146.4,0.0],[-139.7,0.0],[-133.5,0.0],[-127.1,0.022],[-120.9,0.02],[-113.7,0.0],[-107.1,0.001],[-100.4,0.082],[-92.9,0.0],[-86.6,0.0],[-80.6,0.0],[-73.7,0.0],[-67.0,0.061],[-59.4,0.0],[-52.6,0.0],[-45.9,0.0],[-39.7,0.0],[-33.7,0.0],[-27.7,0.033],[-20.3,0.0],[-12.9,0.0],[-6.0,0.0],[0.9,0.0],[7.6,0.0],[14.2,0.0],[20.3,0.0],[27.2,0.018],[33.7,0.0],[40.4,0.993],[47.1,0.993],[53.9,0.993],[60.8,0.754],[67.5,0.517],[74.2,0.693],[81.5,0.922],[88.5,0.671],[95.2,0.747],[101.5,0.856],[108.3,0.646],[114.5,0.988],[120.9,0.912],[127.7,0.96],[134.0,0.857],[140.7,0.995],[147.6,0.91],[154.1,0.995],[161.8,0.976],[168.9,0.284],[175.1,0.996],[182.0,0.995],[188.7,0.995],[195.6,0.996],[202.3,0.996],[208.7,0.988],[215.1,0.991],[222.5,0.989],[229.2,0.988],[235.6,0.966],[242.3,0.995],[248.4,0.821],[255.1,0.973],[262.2,0.996],[268.9,0.991],[275.0,0.988],[281.1,0.893],[288.5,0.995],[295.0,0.502],[301.7,0.424],[308.1,0.996],[314.1,0.988],[320.4,0.977],[326.5,0.881],[332.7,0.932],[339.2,0.996],[345.3,0.997],[351.7,0.831],[358.7,0.993],[365.5,0.992],[371.5,0.993],[377.9,0.983],[383.9,0.936],[391.0,0.866],[397.3,0.989],[404.1,0.994],[410.5,0.991],[417.7,0.992],[423.7,0.931],[431.2,0.991],[437.3,0.944],[444.2,0.833],[450.3,0.971],[457.1,0.974],[463.7,0.97],[470.2,0.978],[477.1,0.981]],"boundary_fragments":{"29":{"kf":[[14.2,0.0],[15.1,0.0],[16.1,0.05],[17.6,0.0],[17.6,0.056],[18.7,0.0]],"sil":[],"blk":[]},"30":{"kf":[[20.3,0.0],[21.4,0.0],[22.4,0.0],[23.5,0.03],[24.4,0.06],[25.7,0.0]],"sil":[],"blk":[]},"31":{"kf":[[27.2,0.017],[28.7,0.0],[30.3,0.082],[31.1,0.0],[32.1,0.016]],"sil":[[33.1,33.6]],"blk":[[33.6,34.4]]},"32":{"kf":[[33.7,0.0],[34.8,0.49],[35.7,0.989],[36.7,0.993],[37.7,0.993],[38.6,0.993],[39.5,0.993]],"sil":[],"blk":[[39.5,40.3],[40.2,40.4]]},"33":{"kf":[[40.4,0.993],[41.4,0.993],[42.3,0.996],[43.3,0.997],[44.3,0.993],[45.2,0.993],[46.2,0.993]],"sil":[],"blk":[[43.8,46.8]]},"34":{"kf":[[47.1,0.993],[48.1,0.993],[49.1,0.993],[50.0,0.993],[51.0,0.993],[51.9,0.993],[52.9,0.992]],"sil":[],"blk":[[50.6,53.1]]},"35":{"kf":[[53.9,0.991],[54.9,0.703],[56.0,0.688],[56.9,0.731],[57.9,0.747],[58.9,0.742],[59.8,0.743]],"sil":[],"blk":[[59.7,60.4]]}}},
{"channel":"PL: TV Republika","set":"odłożony","title":"Agora Klarenbacha","epg_start_utc":"2026-12-04 19:45","duration_min":75,"segment_s":6.72,"gt":{"start":null,"kind":"brak reklam","expect":"samo P","note":"Agora Klarenbacha, 4.12 20:45; w całym oknie −179…+478 s ta sama rozmowa w studiu na żywo z belką, bez reklam i bez widocznej granicy programu. Poprawny wynik: nie przewijać"},"thr":{"enter":0.47,"exit":0.282,"median":0.94,"single":0.339,"otsu_ok":true},"mask":{"px":9185,"learn_frames":30,"kept_frames":18,"components":[{"px":129,"persist":0.98,"box_y0y1x0x1":[8,25,16,32]},{"px":249,"persist":0.96,"box_y0y1x0x1":[8,25,334,368]},{"px":2300,"persist":0.99,"box_y0y1x0x1":[118,192,277,368]},{"px":4785,"persist":0.95,"box_y0y1x0x1":[131,209,14,368]},{"px":12,"persist":0.84,"box_y0y1x0x1":[166,173,170,186]},{"px":1048,"persist":0.94,"box_y0y1x0x1":[172,186,51,212]},{"px":16,"persist":0.9,"box_y0y1x0x1":[172,181,226,240]},{"px":20,"persist":0.89,"box_y0y1x0x1":[172,186,284,291]},{"px":34,"persist":0.92,"box_y0y1x0x1":[172,186,297,313]},{"px":16,"persist":0.92,"box_y0y1x0x1":[176,186,258,274]},{"px":65,"persist":0.96,"box_y0y1x0x1":[184,193,50,73]},{"px":295,"persist":0.94,"box_y0y1x0x1":[184,193,72,156]},{"px":24,"persist":0.9,"box_y0y1x0x1":[184,193,156,166]},{"px":45,"persist":0.95,"box_y0y1x0x1":[184,193,164,180]},{"px":64,"persist":0.96,"box_y0y1x0x1":[184,193,178,201]},{"px":28,"persist":0.98,"box_y0y1x0x1":[184,193,199,209]},{"px":18,"persist":0.94,"box_y0y1x0x1":[184,193,264,279]},{"px":19,"persist":0.93,"box_y0y1x0x1":[184,192,294,308]},{"px":18,"persist":0.87,"box_y0y1x0x1":[184,193,309,319]}],"main":3,"stable":[2,5,11]},"recorded":{"default":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"fast":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"cold16":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null}},"recorded_frozen_code":{"default":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"fast":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null},"cold16":{"state":"samo P","landing":0.0,"probes":17,"rounds":5,"frag":null}},"window":[[-179.3,0.732],[-172.6,0.72],[-165.8,0.741],[-159.1,0.729],[-152.4,0.731],[-145.7,0.742],[-139.0,0.73],[-132.8,0.714],[-126.0,0.709],[-119.3,0.727],[-112.6,0.724],[-105.9,0.713],[-99.5,0.768],[-92.8,0.768],[-86.0,0.756],[-79.3,0.755],[-72.6,0.767],[-65.9,0.742],[-59.2,0.755],[-52.4,0.76],[-46.1,0.729],[-39.4,0.767],[-32.7,0.763],[-26.0,0.747],[-19.3,0.741],[-12.6,0.78],[-5.8,0.77],[0.9,0.765],[7.6,0.753],[14.4,0.732],[21.1,0.75],[28.0,0.776],[34.7,0.762],[41.4,0.769],[48.2,0.754],[54.9,0.751],[61.6,0.742],[68.3,0.771],[75.0,0.746],[81.6,0.728],[88.1,0.745],[94.8,0.752],[101.6,0.757],[108.3,0.774],[115.0,0.763],[121.8,0.734],[128.5,0.773],[135.2,0.774],[141.9,0.755],[148.4,0.736],[154.9,0.725],[161.3,0.734],[167.7,0.767],[174.4,0.771],[181.2,0.742],[187.9,0.762],[194.6,0.779],[201.3,0.761],[208.0,0.73],[214.3,0.735],[220.7,0.759],[227.4,0.762],[234.1,0.765],[240.9,0.71],[247.4,0.754],[254.1,0.772],[261.6,0.742],[268.4,0.721],[274.4,0.74],[281.2,0.756],[287.9,0.752],[294.6,0.76],[301.3,0.769],[307.5,0.719],[314.2,0.74],[320.9,0.736],[327.0,0.724],[333.7,0.725],[340.4,0.743],[347.2,0.731],[353.5,0.742],[360.2,0.735],[366.7,0.755],[373.4,0.763],[379.8,0.758],[386.4,0.725],[392.6,0.714],[398.7,0.75],[405.0,0.744],[411.2,0.748],[417.9,0.761],[424.6,0.739],[431.3,0.734],[438.0,0.773],[444.8,0.772],[451.5,0.756],[458.2,0.765],[464.9,0.747],[471.6,0.758],[478.4,0.767]],"boundary_fragments":{}},
{"channel":"PL: TVN 24 BiS","set":"odłożony","title":"Kijek w kosmosie","epg_start_utc":"2026-12-04 20:00","duration_min":40,"segment_s":6.16,"gt":{"start":134.0,"kind":"R→P","note":"Kijek w kosmosie, 4.12 21:00; reklamy do +130,0 s, czarna plansza 'reklama' +130,4…+133,4 s, studio od +134,4 s (logo słabe od +138,4 s, wynik 0,4–0,6)"},"thr":{"enter":0.385,"exit":0.231,"median":0.77,"single":0.344,"otsu_ok":true},"mask":{"px":6876,"learn_frames":30,"kept_frames":18,"components":[{"px":6876,"persist":0.95,"box_y0y1x0x1":[152,211,17,375]}],"main":0,"stable":[]},"recorded":{"default":{"state":"R→P","landing":133.4,"probes":16,"rounds":4,"frag":145.4},"fast":{"state":"R→P","landing":133.4,"probes":16,"rounds":4,"frag":145.4},"cold16":{"state":"R→P","landing":133.4,"probes":16,"rounds":4,"frag":145.4}},"recorded_frozen_code":{"default":{"state":"R→P","landing":133.4,"probes":16,"rounds":4,"frag":145.4},"fast":{"state":"R→P","landing":133.4,"probes":16,"rounds":4,"frag":145.4},"cold16":{"state":"R→P","landing":133.4,"probes":16,"rounds":4,"frag":145.4}},"window":[[-178.6,0.007],[-172.0,0.0],[-166.0,0.0],[-159.6,0.008],[-152.9,0.03],[-146.0,0.0],[-139.6,0.086],[-133.4,0.016],[-127.0,0.0],[-120.3,0.059],[-113.6,0.0],[-107.4,0.05],[-101.4,0.0],[-95.3,0.056],[-88.8,0.0],[-82.1,0.0],[-76.0,0.043],[-69.6,0.0],[-63.6,0.103],[-56.7,0.047],[-49.9,0.0],[-43.0,0.0],[-36.9,0.057],[-30.1,0.065],[-24.0,0.042],[-17.6,0.045],[-11.5,0.016],[-5.2,0.005],[0.8,0.095],[6.8,0.0],[12.8,0.0],[19.4,0.0],[26.0,0.068],[32.0,0.067],[38.4,0.0],[44.4,0.0],[50.8,0.0],[57.4,0.0],[63.4,0.052],[69.4,0.0],[76.2,0.0],[83.1,0.0],[89.4,0.0],[96.0,0.138],[102.4,0.0],[108.8,0.0],[115.0,0.0],[121.0,0.0],[127.0,0.0],[133.4,0.0],[139.4,0.379],[145.4,0.477],[151.4,0.608],[157.4,0.613],[163.9,0.6],[169.9,0.578],[175.9,0.579],[181.9,0.625],[187.9,0.619],[194.3,0.564],[200.8,0.598],[206.8,0.591],[212.8,0.55],[218.8,0.551],[224.8,0.547],[230.9,0.611],[236.9,0.622],[243.8,0.586],[249.8,0.609],[255.8,0.581],[262.5,0.593],[268.6,0.606],[275.3,0.6],[281.3,0.6],[287.3,0.588],[293.3,0.612],[299.5,0.571],[306.2,0.52],[312.8,0.586],[319.7,0.603],[325.7,0.614],[331.8,0.58],[337.9,0.609],[344.3,0.5],[350.5,0.584],[356.5,0.56],[362.9,0.628],[369.4,0.577],[375.4,0.599],[381.4,0.516],[387.4,0.517],[393.4,0.548],[399.4,0.516],[405.5,0.55],[411.6,0.514],[417.9,0.585],[423.9,0.621],[430.4,0.609],[436.4,0.587],[442.4,0.597],[448.4,0.59],[454.4,0.598],[460.7,0.571],[467.1,0.569],[473.7,0.603],[479.7,0.585]],"boundary_fragments":{"47":{"kf":[[121.0,0.0],[122.0,0.0],[123.0,0.0],[124.0,0.0],[125.0,0.0],[126.0,0.006]],"sil":[],"blk":[]},"48":{"kf":[[127.0,0.002],[128.0,0.0],[129.0,0.004],[130.0,0.0],[130.4,0.0],[131.4,0.0],[132.4,0.0]],"sil":[[130.4,133.4]],"blk":[[130.4,133.3]]},"49":{"kf":[[133.4,0.0],[134.4,0.0],[135.4,0.0],[136.4,0.0],[137.4,0.0],[138.4,0.048]],"sil":[[133.4,133.8]],"blk":[[133.4,133.9]]},"50":{"kf":[[139.4,0.38],[140.4,0.428],[141.4,0.428],[142.4,0.427],[143.4,0.443],[144.4,0.46]],"sil":[],"blk":[]},"51":{"kf":[[145.4,0.477],[146.4,0.5],[147.4,0.541],[148.4,0.569],[149.4,0.583],[150.4,0.613]],"sil":[],"blk":[]}}},
{"channel":"PL: TVN 7","set":"odłożony","title":"Ukryta prawda (1487)","epg_start_utc":"2026-12-04 18:00","duration_min":60,"segment_s":6.32,"gt":{"start":64.6,"kind":"R→P","note":"Ukryta prawda (1487), 4.12 19:00; napisy poprzedniego programu z logo do −142 s, reklamy −122…−64 s, zapowiedzi TVN 7 z logo −58…−32 s, przerywnik '7' bez logo −25 s, reklamy −19…+64,1 s (ostatnia Carnilove), plansza 'UKRYTA PRAWDA' z logo od +65,1 s"},"thr":{"enter":0.485,"exit":0.291,"median":0.969,"single":0.642,"otsu_ok":true},"mask":{"px":301,"learn_frames":30,"kept_frames":18,"components":[{"px":170,"persist":0.95,"box_y0y1x0x1":[12,36,326,355]},{"px":131,"persist":0.91,"box_y0y1x0x1":[13,31,23,41]}],"main":0,"stable":[1]},"recorded":{"default":{"state":"R→P","landing":63.6,"probes":12,"rounds":3,"frag":68.7},"fast":{"state":"R→P","landing":63.6,"probes":10,"rounds":3,"frag":68.7},"cold16":{"state":"R→P","landing":63.6,"probes":12,"rounds":3,"frag":68.7}},"recorded_frozen_code":{"default":{"state":"R→P","landing":63.6,"probes":12,"rounds":3,"frag":68.7},"fast":{"state":"R→P","landing":63.6,"probes":10,"rounds":3,"frag":68.7},"cold16":{"state":"R→P","landing":63.6,"probes":12,"rounds":3,"frag":68.7}},"window":[[-174.5,0.933],[-167.7,0.993],[-161.5,0.993],[-155.1,0.933],[-148.6,0.931],[-141.9,0.931],[-135.1,0.666],[-128.9,0.991],[-121.9,0.0],[-115.4,0.045],[-109.3,0.148],[-102.9,0.01],[-96.7,0.0],[-89.9,0.214],[-83.4,0.202],[-76.8,0.084],[-70.4,0.007],[-63.9,0.0],[-57.9,0.921],[-51.8,0.92],[-45.0,0.926],[-38.3,0.753],[-31.8,0.932],[-24.9,0.006],[-18.9,0.0],[-12.4,0.0],[-6.3,0.0],[0.1,0.095],[6.3,0.0],[12.9,0.049],[19.2,0.0],[26.1,0.044],[32.1,0.037],[38.1,0.0],[44.1,0.021],[50.1,0.039],[56.1,0.0],[62.1,0.118],[68.7,0.983],[75.5,0.991],[82.4,0.856],[88.5,0.984],[94.9,0.983],[101.5,0.973],[107.6,0.984],[113.6,0.952],[119.6,0.964],[126.2,0.927],[132.5,0.965],[138.5,0.926],[144.9,0.89],[150.9,0.892],[157.1,0.983],[163.1,0.981],[169.2,0.886],[175.3,0.992],[182.0,0.991],[188.3,0.992],[194.6,0.992],[200.8,0.987],[207.0,0.987],[213.4,0.981],[219.5,0.923],[225.5,0.93],[231.5,0.929],[237.5,0.929],[243.5,0.931],[249.5,0.93],[250.8,0.929],[257.3,0.929],[263.3,0.93],[269.3,0.903],[275.3,0.841],[281.4,0.982],[287.4,0.981],[294.3,0.952],[300.3,0.95],[306.8,0.993],[313.3,0.993],[319.3,0.993],[325.3,0.993],[331.3,0.993],[338.2,0.993],[344.9,0.985],[350.9,0.99],[357.7,0.993],[363.7,0.992],[369.7,0.96],[375.7,0.993],[381.7,0.993],[387.7,0.992],[394.2,0.989],[400.2,0.989],[406.2,0.989],[412.2,0.989],[419.0,0.629],[425.9,0.824],[431.9,0.743],[437.9,0.93],[443.9,0.903],[450.5,0.944],[457.0,0.874],[463.0,0.856],[469.0,0.958],[475.0,0.974]],"boundary_fragments":{"35":{"kf":[[50.1,0.037],[51.1,0.029],[52.1,0.021],[53.1,0.03],[54.1,0.025],[55.1,0.016]],"sil":[],"blk":[]},"36":{"kf":[[56.1,0.0],[57.1,0.039],[58.1,0.011],[58.2,0.0],[59.0,0.0],[60.0,0.0],[60.1,0.0],[61.1,0.119]],"sil":[[56.5,57.1]],"blk":[]},"37":{"kf":[[62.1,0.118],[63.1,0.0],[64.1,0.0],[65.1,0.929],[66.1,0.929],[66.7,0.926],[67.7,0.962]],"sil":[],"blk":[]},"38":{"kf":[[68.7,0.984],[69.7,0.98],[69.8,0.344],[70.8,0.363],[71.7,0.987],[72.7,0.986],[73.5,0.979],[74.5,0.974]],"sil":[],"blk":[]}}},
{"channel":"PL: TVN Style","set":"odłożony","title":"Love the Look (10-ost.)","epg_start_utc":"2026-12-04 19:50","duration_min":60,"segment_s":6.36,"gt":{"start":56.5,"kind":"R→P","note":"Love the Look (10), 4.12 20:50; reklamy do +56,0 s (Ascorvita), program od +57,0 s, logo od +57,8 s (słabe), pewne od +58,8 s"},"thr":{"enter":0.416,"exit":0.25,"median":0.832,"single":0.478,"otsu_ok":true},"mask":{"px":358,"learn_frames":30,"kept_frames":18,"components":[{"px":76,"persist":0.88,"box_y0y1x0x1":[13,31,23,40]},{"px":282,"persist":0.93,"box_y0y1x0x1":[13,44,336,365]}],"main":1,"stable":[]},"recorded":{"default":{"state":"R→P","landing":57.0,"probes":14,"rounds":4,"frag":62.2},"fast":{"state":"R→P","landing":57.0,"probes":10,"rounds":3,"frag":75.1},"cold16":{"state":"R→P","landing":57.0,"probes":14,"rounds":4,"frag":62.2}},"recorded_frozen_code":{"default":{"state":"R→P","landing":57.0,"probes":14,"rounds":4,"frag":62.2},"fast":{"state":"R→P","landing":null,"probes":10,"rounds":3,"frag":75.1},"cold16":{"state":"R→P","landing":57.0,"probes":14,"rounds":4,"frag":62.2}},"window":[[-174.3,0.16],[-167.6,0.014],[-160.8,0.164],[-154.2,0.0],[-148.2,0.0],[-141.6,0.0],[-135.0,0.0],[-129.0,0.067],[-122.5,0.0],[-115.9,0.012],[-109.9,0.0],[-103.4,0.043],[-96.5,0.051],[-90.0,0.06],[-84.0,0.713],[-77.2,0.553],[-70.3,0.946],[-63.4,0.861],[-56.7,0.941],[-50.5,0.924],[-44.5,0.953],[-38.0,0.051],[-32.0,0.0],[-25.5,0.015],[-19.2,0.0],[-13.0,0.0],[-6.4,0.038],[-0.2,0.213],[5.8,0.027],[12.7,0.074],[19.2,0.036],[25.4,0.0],[32.0,0.0],[38.0,0.063],[44.0,0.041],[50.0,0.0],[56.0,0.0],[62.2,0.767],[68.8,0.902],[75.1,0.874],[81.7,0.94],[87.9,0.572],[94.7,0.946],[100.8,0.917],[107.0,0.957],[113.5,0.944],[119.9,0.962],[126.3,0.836],[132.4,0.953],[138.5,0.465],[145.1,0.962],[152.0,0.931],[158.9,0.954],[164.9,0.952],[171.5,0.932],[177.5,0.537],[183.5,0.936],[189.5,0.933],[196.4,0.764],[203.3,0.868],[209.3,0.96],[216.0,0.9],[222.4,0.866],[229.0,0.286],[235.3,0.954],[241.7,0.96],[248.3,0.904],[254.9,0.916],[261.1,0.956],[267.5,0.937],[273.7,0.924],[280.2,0.868],[286.8,0.908],[293.4,0.918],[299.5,0.869],[306.3,0.26],[312.6,0.947],[318.6,0.906],[325.4,0.893],[331.7,0.929],[338.1,0.843],[344.7,0.949],[350.7,0.869],[357.5,0.932],[363.7,0.646],[369.9,0.695],[376.3,0.903],[382.6,0.733],[388.6,0.133],[395.5,0.137],[401.5,0.115],[407.5,0.894],[414.3,0.116],[420.3,0.227],[426.3,0.247],[432.3,0.502],[438.3,0.621],[444.3,0.46],[450.7,0.69],[456.7,0.583],[462.7,0.527],[468.7,0.526],[474.7,0.519]],"boundary_fragments":{"33":{"kf":[[38.0,0.063],[39.0,0.0],[40.0,0.016],[41.0,0.041],[42.0,0.037],[43.0,0.036]],"sil":[],"blk":[]},"34":{"kf":[[44.0,0.041],[45.0,0.0],[46.0,0.0],[47.0,0.005],[48.0,0.013],[49.0,0.004]],"sil":[],"blk":[]},"35":{"kf":[[50.0,0.0],[51.0,0.03],[52.0,0.0],[53.0,0.156],[54.0,0.093],[55.0,0.149]],"sil":[],"blk":[]},"36":{"kf":[[56.0,0.0],[57.0,0.055],[57.8,0.264],[58.8,0.566],[59.1,0.918],[60.1,0.941],[61.1,0.837],[61.2,0.9]],"sil":[[56.7,57.0]],"blk":[]},"37":{"kf":[[62.2,0.767],[62.6,0.565],[63.3,0.945],[64.3,0.956],[65.0,0.8],[65.9,0.905],[66.7,0.957],[67.5,0.358],[68.0,0.884]],"sil":[],"blk":[]},"38":{"kf":[[68.8,0.902],[69.2,0.837],[70.0,0.954],[71.0,0.943],[71.9,0.945],[72.5,0.861],[73.5,0.954],[73.7,0.953],[74.4,0.962]],"sil":[],"blk":[]},"39":{"kf":[[75.1,0.874],[75.7,0.858],[76.3,0.88],[77.0,0.822],[77.5,0.93],[78.5,0.926],[79.1,0.708],[79.9,0.851],[80.9,0.009]],"sil":[],"blk":[]}}},
{"channel":"PL: TVN Turbo","set":"odłożony","title":"Wojny samochodowe (4/15)","epg_start_utc":"2026-12-05 12:45","duration_min":60,"segment_s":6.36,"gt":{"start":-14.6,"kind":"R→P","note":"Wojny samochodowe (4/15), 5.12 13:45; reklamy do −25,9 s, plansza TVN Turbo '/REKLAMA' −25,1…−22,1 s, spot Ascorvita −22,1…−15,1 s, czołówka (rysunki) od −14,1 s, logo od −12,1 s; program zaczyna się PRZED godziną z EPG"},"thr":{"enter":0.457,"exit":0.274,"median":0.913,"single":0.579,"otsu_ok":true},"mask":{"px":259,"learn_frames":30,"kept_frames":18,"components":[{"px":20,"persist":0.84,"box_y0y1x0x1":[14,26,344,358]},{"px":239,"persist":0.91,"box_y0y1x0x1":[18,33,36,76]}],"main":1,"stable":[]},"recorded":{"default":{"state":"R→P","landing":-14.1,"probes":9,"rounds":3,"frag":-6.9},"fast":{"state":"R→P","landing":-14.1,"probes":6,"rounds":2,"frag":-0.6},"cold16":{"state":"R→P","landing":-14.1,"probes":10,"rounds":4,"frag":-13.1}},"recorded_frozen_code":{"default":{"state":"R→P","landing":-14.1,"probes":9,"rounds":3,"frag":-6.9},"fast":{"state":"R→P","landing":-14.1,"probes":6,"rounds":2,"frag":-0.6},"cold16":{"state":"R→P","landing":-14.1,"probes":10,"rounds":4,"frag":-13.1}},"window":[[-179.1,0.939],[-172.1,0.934],[-165.7,0.862],[-158.9,0.93],[-152.1,0.947],[-146.1,0.949],[-139.3,0.95],[-133.3,0.022],[-126.4,0.061],[-119.4,0.0],[-113.2,0.0],[-106.9,0.011],[-100.7,0.0],[-94.7,0.0],[-88.5,0.0],[-81.8,0.01],[-75.8,0.0],[-69.1,0.0],[-62.6,0.0],[-56.6,0.0],[-50.1,0.16],[-44.1,0.155],[-37.3,0.061],[-31.3,0.137],[-25.1,0.0],[-19.1,0.064],[-13.1,0.0],[-6.9,0.922],[-0.6,0.913],[6.3,0.79],[12.7,0.528],[18.8,0.89],[24.8,0.793],[31.4,0.814],[37.8,0.814],[43.9,0.948],[49.9,0.927],[55.9,0.943],[62.1,0.901],[68.1,0.868],[74.2,0.954],[81.0,0.811],[87.1,0.94],[93.9,0.91],[100.4,0.89],[106.5,0.953],[112.9,0.955],[119.5,0.914],[125.7,0.938],[132.1,0.912],[138.6,0.935],[145.5,0.937],[151.9,0.938],[158.0,0.951],[164.4,0.954],[170.9,0.953],[177.2,0.951],[183.5,0.954],[190.3,0.952],[196.9,0.807],[203.5,0.903],[209.6,0.845],[216.3,0.302],[222.9,0.737],[229.3,0.954],[236.0,0.947],[242.8,0.835],[249.3,0.864],[255.6,0.697],[262.1,0.824],[268.8,0.784],[275.7,0.918],[281.7,0.832],[288.2,0.872],[295.1,0.832],[301.8,0.894],[307.8,0.838],[314.4,0.94],[320.6,0.516],[327.5,0.878],[334.4,0.528],[340.7,0.932],[347.4,0.953],[350.1,0.777],[356.2,0.613],[362.2,0.867],[368.2,0.834],[374.3,0.702],[380.5,0.944],[387.3,0.732],[393.5,0.93],[400.4,0.896],[406.4,0.866],[412.8,0.763],[419.5,0.868],[425.8,0.941],[432.7,0.761],[439.1,0.729],[445.5,0.915],[452.4,0.905],[459.3,0.935],[466.3,0.942],[473.2,0.623],[479.5,0.861]],"boundary_fragments":{"23":{"kf":[[-31.3,0.137],[-30.6,0.1],[-29.6,0.14],[-28.6,0.112],[-27.6,0.068],[-26.9,0.022],[-25.9,0.0]],"sil":[],"blk":[]},"24":{"kf":[[-25.1,0.0],[-24.1,0.0],[-23.1,0.0],[-22.1,0.0],[-22.1,0.097],[-21.1,0.078],[-20.1,0.061]],"sil":[],"blk":[[-25.1,-23.5]]},"25":{"kf":[[-19.1,0.064],[-18.1,0.093],[-17.1,0.132],[-16.1,0.126],[-15.1,0.112],[-14.1,0.0]],"sil":[[-14.4,-14.1]],"blk":[]},"26":{"kf":[[-13.1,0.0],[-12.1,0.23],[-11.1,0.873],[-10.9,0.942],[-9.9,0.937],[-9.7,0.93],[-9.1,0.799],[-8.4,0.905],[-7.4,0.943]],"sil":[],"blk":[]},"27":{"kf":[[-6.9,0.924],[-5.9,0.917],[-5.5,0.898],[-4.5,0.928],[-4.1,0.931],[-3.1,0.94],[-2.9,0.94],[-2.5,0.642],[-1.5,0.937]],"sil":[],"blk":[]},"28":{"kf":[[-0.6,0.917],[0.4,0.419],[1.3,0.565],[2.3,0.83],[3.3,0.853],[4.3,0.669],[5.3,0.7]],"sil":[],"blk":[]}}},
{"channel":"PL: TVP 1 HD","set":"odłożony","title":"Program informacyjny 19.30","epg_start_utc":"2026-12-04 18:30","duration_min":25,"segment_s":6.72,"gt":{"start":43.8,"kind":"R→P","note":"Program informacyjny 19.30, 4.12 19:30; reklamy −98…+12 s, plansza 'Reklama' +20 s, studio TVP1 z logo +26 s, spot wizerunkowy TVP z logo +28,6…+43,3 s, czołówka '19.30' (oko) od +44,0 s"},"thr":{"enter":0.492,"exit":0.295,"median":0.983,"single":0.447,"otsu_ok":true},"mask":{"px":1005,"learn_frames":30,"kept_frames":18,"components":[{"px":59,"persist":0.83,"box_y0y1x0x1":[16,30,21,36]},{"px":308,"persist":0.92,"box_y0y1x0x1":[16,36,318,360]},{"px":624,"persist":0.89,"box_y0y1x0x1":[167,197,25,74]},{"px":14,"persist":0.83,"box_y0y1x0x1":[184,191,25,37]}],"main":2,"stable":[1]},"recorded":{"default":{"state":"R→P","landing":23.8,"probes":12,"rounds":4,"frag":47.0},"fast":{"state":"R→P","landing":23.8,"probes":9,"rounds":3,"frag":60.4},"cold16":{"state":"R→P","landing":23.8,"probes":12,"rounds":4,"frag":47.0}},"recorded_frozen_code":{"default":{"state":"R→P","landing":41.8,"probes":12,"rounds":4,"frag":47.0},"fast":{"state":"R→P","landing":41.8,"probes":9,"rounds":3,"frag":60.4},"cold16":{"state":"R→P","landing":40.5,"probes":12,"rounds":4,"frag":47.0}},"window":[[-176.8,0.717],[-170.3,0.774],[-163.1,0.184],[-156.9,0.449],[-150.8,0.766],[-144.7,0.042],[-138.0,0.772],[-132.0,0.771],[-124.8,0.828],[-118.5,0.782],[-112.0,0.799],[-104.4,0.11],[-97.6,0.05],[-90.8,0.0],[-84.5,0.027],[-77.6,0.039],[-71.4,0.058],[-65.4,0.045],[-59.3,0.046],[-52.8,0.025],[-46.5,0.0],[-40.1,0.034],[-33.8,0.0],[-27.2,0.073],[-20.6,0.065],[-13.8,0.035],[-7.6,0.049],[-0.9,0.0],[5.6,0.045],[12.2,0.068],[19.6,0.107],[26.4,0.755],[33.4,0.471],[40.2,0.407],[47.0,0.746],[53.7,0.783],[60.4,0.795],[67.1,0.801],[74.3,0.802],[82.1,0.771],[88.2,0.731],[94.8,0.666],[101.5,0.669],[108.2,0.494],[114.9,0.494],[121.8,0.45],[128.6,0.424],[134.9,0.36],[141.6,0.358],[147.6,0.722],[154.3,0.506],[160.7,0.107],[167.5,0.65],[174.2,0.545],[181.1,0.168],[188.1,0.314],[194.7,0.591],[201.0,0.31],[207.2,0.697],[213.3,0.103],[220.2,0.757],[226.2,0.759],[233.0,0.759],[239.2,0.515],[246.0,0.101],[252.4,0.427],[258.7,0.379],[265.1,0.78],[272.1,0.487],[278.2,0.813],[284.9,0.814],[291.6,0.787],[298.3,0.807],[305.2,0.784],[311.3,0.785],[318.0,0.785],[324.5,0.714],[331.2,0.402],[338.0,0.654],[344.7,0.771],[351.8,0.772],[359.3,0.732],[365.7,0.148],[372.4,0.782],[379.2,0.579],[385.8,0.783],[392.3,0.175],[399.8,0.767],[406.5,0.747],[413.2,0.733],[419.9,0.753],[426.0,0.262],[432.7,0.436],[439.4,0.428],[446.1,0.419],[453.0,0.735],[459.6,0.751],[466.4,0.813],[473.1,0.792],[479.8,0.814]],"boundary_fragments":{"30":{"kf":[[19.6,0.107],[20.6,0.0],[21.6,0.008],[22.6,0.092],[23.6,0.754],[24.6,0.754],[25.6,0.753]],"sil":[[23.6,23.8]],"blk":[]},"31":{"kf":[[26.4,0.755],[27.6,0.762],[28.6,0.778],[29.6,0.788],[30.2,0.768],[31.2,0.428],[31.6,0.155],[32.2,0.082]],"sil":[],"blk":[]},"32":{"kf":[[33.4,0.482],[34.5,0.48],[35.4,0.154],[37.1,0.159],[37.1,0.403],[37.2,0.558],[38.2,0.652],[39.2,0.161],[39.2,0.721],[39.3,0.309],[39.4,0.448]],"sil":[],"blk":[]},"33":{"kf":[[40.2,0.407],[41.2,0.779],[41.6,0.17],[42.0,0.487],[43.2,0.417],[43.3,0.603],[44.0,0.696],[45.0,0.494],[46.1,0.647]],"sil":[],"blk":[]},"34":{"kf":[[47.0,0.745],[47.9,0.325],[48.9,0.791],[49.8,0.769],[50.8,0.786],[51.8,0.784],[52.7,0.784]],"sil":[],"blk":[]},"35":{"kf":[[53.7,0.783],[54.6,0.784],[55.6,0.783],[56.6,0.786],[57.5,0.784],[58.5,0.787],[59.4,0.792]],"sil":[],"blk":[]},"36":{"kf":[[60.4,0.795],[61.4,0.795],[62.3,0.793],[63.3,0.796],[64.2,0.8],[65.2,0.803],[66.2,0.798]],"sil":[],"blk":[]}}},
{"channel":"PL: TVP 2 HD","set":"odłożony","title":"Panna młoda (266)","epg_start_utc":"2026-12-05 12:05","duration_min":55,"segment_s":6.72,"gt":{"start":217.2,"kind":"P→R→P","note":"Panna młoda (266), 5.12 13:05; zapowiedzi TVP2 z logo do −32 s, plansza 'Reklama' −25 s, reklamy −18…+216,6 s (3 min 55 s), czarna plansza z logo TVP2 +217,7 s, logo dystrybutora +219,8 s, czołówka (jasna, logo niewidoczne) +222,3…+226 s"},"thr":{"enter":0.472,"exit":0.283,"median":0.944,"single":0.236,"otsu_ok":true},"mask":{"px":171,"learn_frames":30,"kept_frames":18,"components":[{"px":171,"persist":0.92,"box_y0y1x0x1":[16,30,318,361]}],"main":0,"stable":[]},"recorded":{"default":{"state":"R→P","landing":218.2,"probes":17,"rounds":5,"frag":218.8},"fast":{"state":"R→P","landing":218.2,"probes":14,"rounds":4,"frag":231.9},"cold16":{"state":"R→P","landing":218.2,"probes":17,"rounds":5,"frag":218.8}},"recorded_frozen_code":{"default":{"state":"R→P","landing":217.3,"probes":17,"rounds":5,"frag":218.8},"fast":{"state":"R→P","landing":225.6,"probes":14,"rounds":4,"frag":231.9},"cold16":{"state":"R→P","landing":217.3,"probes":17,"rounds":5,"frag":218.8}},"window":[[-176.2,0.985],[-169.2,0.783],[-162.6,0.572],[-156.0,0.0],[-149.2,0.0],[-142.1,0.953],[-135.6,0.919],[-129.4,0.621],[-122.9,0.898],[-116.8,0.721],[-109.9,0.345],[-103.5,0.823],[-97.4,0.982],[-91.2,0.984],[-85.1,0.845],[-78.8,0.768],[-72.3,0.958],[-65.5,0.395],[-59.1,0.957],[-52.3,0.985],[-45.5,0.981],[-38.9,0.985],[-32.1,0.986],[-25.3,0.0],[-18.5,0.0],[-12.2,0.0],[-5.0,0.138],[2.5,0.088],[8.6,0.077],[14.9,0.0],[21.1,0.019],[28.3,0.0],[35.9,0.083],[42.6,0.0],[49.2,0.097],[55.6,0.0],[62.5,0.0],[68.9,0.0],[75.4,0.189],[81.9,0.0],[88.6,0.0],[94.7,0.06],[100.9,0.126],[107.5,0.028],[114.4,0.129],[121.1,0.128],[127.9,0.127],[135.1,0.005],[141.3,0.0],[147.6,0.0],[153.8,0.145],[160.3,0.145],[166.8,0.0],[173.1,0.0],[179.5,0.0],[186.3,0.0],[192.4,0.0],[198.4,0.0],[205.9,0.0],[212.7,0.014],[218.8,0.984],[225.2,0.069],[231.9,0.848],[238.0,0.716],[245.5,0.84],[252.2,0.811],[258.9,0.752],[265.6,0.33],[272.3,0.863],[279.1,0.612],[285.6,0.926],[292.3,0.683],[299.8,0.982],[306.1,0.98],[313.1,0.976],[319.2,0.981],[325.7,0.967],[332.2,0.975],[338.3,0.969],[344.7,0.956],[351.4,0.966],[358.7,0.961],[364.9,0.965],[370.9,0.973],[377.9,0.976],[384.7,0.91],[391.3,0.968],[398.2,0.982],[404.9,0.978],[411.7,0.772],[417.7,0.916],[424.5,0.747],[431.1,0.981],[437.4,0.954],[444.1,0.96],[450.6,0.977],[456.7,0.979],[463.5,0.97],[470.2,0.979],[476.2,0.984]],"boundary_fragments":{"57":{"kf":[[198.4,0.0],[199.3,0.0],[200.3,0.0],[202.0,0.122],[203.1,0.0],[204.0,0.0]],"sil":[],"blk":[]},"58":{"kf":[[205.9,0.0],[206.9,0.059],[207.9,0.055],[208.9,0.0],[209.9,0.0],[210.9,0.282],[211.9,0.244]],"sil":[],"blk":[]},"59":{"kf":[[212.7,0.014],[213.7,0.0],[214.7,0.0],[215.6,0.0],[216.6,0.0],[217.7,0.978]],"sil":[],"blk":[[217.5,218.5]]},"60":{"kf":[[218.8,0.984],[219.8,0.985],[221.3,0.982],[222.3,0.096],[223.3,0.081],[224.3,0.044]],"sil":[],"blk":[]},"61":{"kf":[[225.2,0.069],[226.2,0.223],[227.1,0.661],[228.1,0.701],[229.1,0.772],[230.0,0.532],[231.0,0.319]],"sil":[],"blk":[]},"62":{"kf":[[231.9,0.848],[232.9,0.688],[233.9,0.799],[234.8,0.762],[235.8,0.751],[236.7,0.654]],"sil":[],"blk":[]}}},
{"channel":"PL: wPolsce.pl HD","set":"odłożony","title":"Cogito... u Raczyńskiej","epg_start_utc":"2026-12-05 12:55","duration_min":65,"segment_s":6.72,"gt":{"start":-22.9,"kind":"R→P","note":"Cogito... u Raczyńskiej, 5.12 13:55; plansza 'REKLAMA' wPolsce24 −25,0…−23,9 s (koniec bloku), czołówka programu BEZ logo kanału −22,4…−10,5 s (maszyna do pisania, 'Trzeba dać świadectwo', plansza tytułowa), studio od −9,3 s, logo od −8,2 s; brak ciszy i czerni ≥ 1 s w czołówce"},"thr":{"enter":0.429,"exit":0.258,"median":0.858,"single":0.415,"otsu_ok":true},"mask":{"px":12144,"learn_frames":30,"kept_frames":18,"components":[{"px":303,"persist":0.94,"box_y0y1x0x1":[7,35,343,372]},{"px":44,"persist":0.93,"box_y0y1x0x1":[10,23,11,26]},{"px":11753,"persist":0.96,"box_y0y1x0x1":[149,214,7,377]},{"px":44,"persist":0.83,"box_y0y1x0x1":[197,214,354,377]}],"main":2,"stable":[0,1]},"recorded":{"default":{"state":"R→P","landing":-13.0,"probes":8,"rounds":2,"frag":-5.4},"fast":{"state":"R→P","landing":-13.0,"probes":6,"rounds":2,"frag":-5.4},"cold16":{"state":"R→P","landing":-8.9,"probes":8,"rounds":2,"frag":-5.4}},"recorded_frozen_code":{"default":{"state":"R→P","landing":-8.9,"probes":8,"rounds":2,"frag":-5.4},"fast":{"state":"R→P","landing":-8.9,"probes":6,"rounds":2,"frag":-5.4},"cold16":{"state":"R→P","landing":-8.9,"probes":8,"rounds":2,"frag":-5.4}},"window":[[-175.0,0.0],[-168.3,0.003],[-161.8,0.103],[-155.7,0.074],[-149.1,0.053],[-143.1,0.096],[-136.9,0.088],[-130.2,0.224],[-123.8,0.037],[-117.1,0.144],[-110.4,0.142],[-104.0,0.071],[-97.3,0.163],[-91.0,0.136],[-84.3,0.157],[-78.0,0.155],[-72.0,0.109],[-65.9,0.216],[-59.0,0.008],[-52.2,0.018],[-45.0,0.089],[-37.8,0.094],[-31.5,0.073],[-25.0,0.132],[-18.8,0.128],[-12.0,0.204],[-5.4,0.792],[1.3,0.793],[8.0,0.784],[14.7,0.796],[21.5,0.523],[28.2,0.789],[34.9,0.797],[41.6,0.791],[49.0,0.802],[55.7,0.792],[61.9,0.897],[68.0,0.793],[75.1,0.804],[82.1,0.798],[88.8,0.794],[95.5,0.794],[102.2,0.793],[108.7,0.806],[114.7,0.55],[121.4,0.893],[128.1,0.875],[134.1,0.897],[140.9,0.894],[148.3,0.905],[155.0,0.897],[161.7,0.895],[168.4,0.897],[175.1,0.898],[182.8,0.807],[188.9,0.895],[195.6,0.898],[202.3,0.788],[209.1,0.895],[215.8,0.906],[222.5,0.896],[228.5,0.787],[235.3,0.794],[241.9,0.808],[248.7,0.789],[254.7,0.911],[261.4,0.909],[267.9,0.776],[274.3,0.801],[281.1,0.898],[287.8,0.889],[294.5,0.741],[301.3,0.892],[308.1,0.899],[314.9,0.898],[321.6,0.894],[328.3,0.904],[335.9,0.803],[342.6,0.8],[348.9,0.797],[355.6,0.809],[362.3,0.802],[369.5,0.798],[376.2,0.818],[382.9,0.668],[389.7,0.803],[396.0,0.804],[402.2,0.809],[408.2,0.811],[414.6,0.783],[421.3,0.784],[427.4,0.867],[434.1,0.865],[440.3,0.803],[446.4,0.784],[453.2,0.896],[459.3,0.871],[465.8,0.905],[472.5,0.86],[478.9,0.895]],"boundary_fragments":{"22":{"kf":[[-31.5,0.073],[-30.5,0.041],[-29.5,0.043],[-28.6,0.041],[-27.6,0.041],[-26.7,0.038]],"sil":[],"blk":[]},"23":{"kf":[[-25.0,0.132],[-23.9,0.125],[-22.4,0.132],[-21.3,0.247],[-20.3,0.015]],"sil":[[-24.9,-24.6],[-22.8,-21.9]],"blk":[]},"24":{"kf":[[-18.8,0.128],[-18.1,0.021],[-17.5,0.088],[-16.7,0.115],[-16.1,0.0],[-15.9,0.058],[-15.2,0.098],[-14.1,0.0],[-13.2,0.243]],"sil":[],"blk":[]},"25":{"kf":[[-12.0,0.204],[-11.5,0.431],[-10.5,0.227],[-9.3,0.108],[-8.2,0.777],[-7.2,0.795],[-6.3,0.788]],"sil":[[-10.0,-8.9]],"blk":[]},"26":{"kf":[[-5.4,0.792],[-4.5,0.789],[-3.5,0.78],[-2.5,0.771],[-1.6,0.787],[-0.6,0.794],[0.3,0.792]],"sil":[],"blk":[]}}}
]}
```
<!-- DATA-END -->

## Część IX. Kod

Wypakuj poleceniem z Części VII.

### adskip_detect.py (538 linii)

```python
# === FILE: adskip_detect.py ===
"""
Wspólny detektor oprawy kanału (prototyp silnika adskip-core). Używają go catchup_probe.py
i prototype/adprobe.py. Logika (uczenie maski, wynik, progi, reguły, planer) nie robi I/O;
osobno są pomocnicze funkcje dekodowania przez ffmpeg.

Najważniejsze decyzje (uzasadnienie w PROMPT.md, sekcja 4):
  * klatka: pierwsza klatka kluczowa fragmentu, przeplot usuwany yadif, skalowanie RAZ (area)
    prosto do 384×216 w skali szarości, bez pośredniego JPEG;
  * maska uczona dwuetapowo: wstępna (stałość ≥ 0,45) → odrzucenie klatek z dolnego klastra
    (reklamy) → końcowa (stałość ≥ 0,80) tylko z klatek programu;
  * pasy letterbox wycinane tylko, gdy obszar za linią jest naprawdę czarny;
  * maska dzielona na składowe spójne (logo, zegar, belka, piktogram wieku) oceniane osobno;
  * trzy cechy na składową: odsetek krawędzi z tolerancją 1 px, korelacja kształtu gradientu
    (niezależna od kontrastu) i zgodność orientacji gradientu (mod 180°);
  * progi względem mediany programu, z histerezą; Otsu tylko gdy dolna klasa jest naprawdę niska;
  * planer: wyszukiwanie od mediany przesunięcia M falami równoległych próbek, potwierdzenie
    60 s, minimalna długość bloku, trzy stany okna (samo P / R→P / samo R).
"""
import math
import json
import re
import subprocess

import numpy as np

W, H = 384, 216
EDGE = 36.0          # próg krawędzi przy ocenie
LEARN_EDGE = 24.0    # niższy próg przy nauce (półprzezroczyste logo, np. TV4)
WEAK = 8.0           # minimalny gradient, przy którym porównuje się orientację
VF_KEY = "select='eq(pict_type,I)',yadif=mode=0:parity=-1:deint=1"


# ───────────────────────────── dekodowanie (ffmpeg) ─────────────────────────────
def luma_keyframe(ts_path, preview_jpg=None, timeout=60):
    """Pierwsza klatka kluczowa fragmentu → luma H×W (float32) albo None."""
    cmd = ["ffmpeg", "-v", "error", "-y", "-skip_frame", "nokey", "-i", ts_path, "-map", "0:v:0",
           "-frames:v", "1", "-vf", VF_KEY + ",scale=%d:%d:flags=area,format=gray" % (W, H),
           "-f", "rawvideo", "pipe:1"]
    if preview_jpg:
        cmd += ["-map", "0:v:0", "-frames:v", "1", "-vf", VF_KEY + ",scale=480:-2", preview_jpg]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    except Exception:
        return None
    if len(r.stdout) < W * H:
        return None
    return np.frombuffer(r.stdout[:W * H], np.uint8).reshape(H, W).astype(np.float32)


def keyframes_all(ts_path, timeout=120):
    """Wszystkie klatki kluczowe pliku → [(czas_od_początku_pliku_s, luma)]."""
    pr = subprocess.run(["ffprobe", "-v", "error", "-skip_frame", "nokey", "-select_streams", "v:0",
                         "-show_entries", "frame=pts_time,pict_type", "-of", "csv=p=0", ts_path],
                        capture_output=True, text=True, timeout=timeout)
    times = []
    for line in pr.stdout.splitlines():
        parts = line.strip().split(",")
        if len(parts) >= 2 and parts[1].startswith("I"):
            try:
                times.append(float(parts[0]))
            except ValueError:
                pass
    r = subprocess.run(["ffmpeg", "-v", "error", "-skip_frame", "nokey", "-i", ts_path, "-map", "0:v:0",
                        "-vf", VF_KEY + ",scale=%d:%d:flags=area,format=gray" % (W, H), "-vsync", "0",
                        "-f", "rawvideo", "pipe:1"], capture_output=True, timeout=timeout)
    n = len(r.stdout) // (W * H)
    out = []
    t0 = times[0] if times else 0.0
    for k in range(min(n, len(times))):
        g = np.frombuffer(r.stdout[k * W * H:(k + 1) * W * H], np.uint8).reshape(H, W).astype(np.float32)
        out.append((times[k] - t0, g))
    return out


def silences(ts_path, noise_db=-45, min_s=0.2, timeout=120):
    """Cisza w dźwięku → [(start_s, koniec_s)] względem początku pliku."""
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", ts_path, "-map", "0:a:0?", "-af",
                        "silencedetect=n=%ddB:d=%s" % (noise_db, min_s), "-f", "null", "-"],
                       capture_output=True, text=True, timeout=timeout)
    return _pairs(r.stderr, r"silence_start: ([\d.]+)", r"silence_end: ([\d.]+)", _start_time(ts_path))


def blacks(ts_path, timeout=120):
    """Czarne klatki → [(start_s, koniec_s)] względem początku pliku."""
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", ts_path, "-map", "0:v:0", "-vf",
                        "scale=192:108,blackdetect=d=0.04:pic_th=0.92:pix_th=0.10", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=timeout)
    out = []
    t0 = _start_time(ts_path)
    for m in re.finditer(r"black_start:([\d.]+) black_end:([\d.]+)", r.stderr):
        out.append((float(m.group(1)) - t0, float(m.group(2)) - t0))
    return out


def _start_time(ts_path):
    """Przesunięcie (s) między początkiem pliku według ffmpeg a pierwszą klatką kluczową wideo.
    Filtry ffmpeg (silencedetect, blackdetect) podają czas od format.start_time (ffmpeg odejmuje je
    na wejściu), a keyframes_all liczy od pierwszej klatki kluczowej, więc od czasów z filtrów
    trzeba odjąć (pierwsza_klatka_kluczowa − format.start_time)."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey",
                            "-show_entries", "format=start_time:frame=pts_time", "-read_intervals", "%+5",
                            "-of", "json", ts_path], capture_output=True, text=True, timeout=30)
        j = json.loads(r.stdout)
        kf0 = float(j["frames"][0]["pts_time"])
        return max(0.0, kf0 - float(j["format"]["start_time"]))
    except Exception:
        return 0.0


def _pairs(text, a_re, b_re, t0):
    starts = [float(x) - t0 for x in re.findall(a_re, text)]
    ends = [float(x) - t0 for x in re.findall(b_re, text)]
    return [(s, ends[i] if i < len(ends) else s + 1.0) for i, s in enumerate(starts)]


# ───────────────────────────────── cechy obrazu ─────────────────────────────────
def gradients(g):
    gx = np.zeros_like(g)
    gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]
    gy[1:-1, :] = g[2:, :] - g[:-2, :]
    return gx, gy, np.abs(gx) + np.abs(gy)


def dilate(b):
    """Dylatacja 3×3 mapy logicznej (tolerancja przeplotu i przesunięć kodera o 1 px)."""
    d = b.copy()
    d[1:, :] |= b[:-1, :]
    d[:-1, :] |= b[1:, :]
    e = d.copy()
    e[:, 1:] |= d[:, :-1]
    e[:, :-1] |= d[:, 1:]
    return e


def components(mask, reach=2):
    """Składowe spójne; sąsiedztwo (2·reach+1)² skleja litery jednego logo."""
    lab = np.zeros(mask.shape, np.int32)
    n = 0
    hh, ww = mask.shape
    for y0, x0 in zip(*np.nonzero(mask)):
        if lab[y0, x0]:
            continue
        n += 1
        stack = [(y0, x0)]
        lab[y0, x0] = n
        while stack:
            y, x = stack.pop()
            for yy in range(max(0, y - reach), min(hh, y + reach + 1)):
                for xx in range(max(0, x - reach), min(ww, x + reach + 1)):
                    if mask[yy, xx] and not lab[yy, xx]:
                        lab[yy, xx] = n
                        stack.append((yy, xx))
    return lab, n


def otsu_split(values):
    """→ (próg, średnia dolnej klasy, średnia górnej klasy, liczność dolnej klasy)."""
    v = np.sort(np.asarray(values, float))
    best = (-1.0, float(np.median(v)) if len(v) else 0.0, 0.0, 0.0, 0)
    for i in range(1, len(v)):
        a, b = v[:i], v[i:]
        s = len(a) * len(b) * (a.mean() - b.mean()) ** 2
        if s > best[0]:
            best = (s, float((v[i - 1] + v[i]) / 2), float(a.mean()), float(b.mean()), i)
    return best[1:]


# ───────────────────────────────── maska kanału ─────────────────────────────────
class ChannelModel:
    """Maska oprawy kanału: składowe spójne trwałych krawędzi + wzorce gradientu.

    lumas: klatki uczące (luma H×W). Najlepiej z kilku różnych programów (pamięć kanału),
    wtedy napisy programu, plakietki „premiera” i piktogramy wieku odpadają same."""

    def __init__(self, lumas, pre_persist=0.45, keep_frac=0.6, persist=0.80, min_px=12):
        feats = [gradients(g) for g in lumas]
        E = np.stack([f[2] > LEARN_EDGE for f in feats])
        self.n_learn = len(lumas)
        # etap 1: maska wstępna i odrzucenie klatek z reklam
        m0 = self._clean(E.mean(0) >= pre_persist, lumas)
        if m0.sum() >= min_px:
            s0 = np.array([dilate(e)[m0].mean() for e in E])
            k = max(4, int(math.ceil(len(lumas) * keep_frac)))
            keep = np.argsort(-s0)[:k]
        else:
            s0 = np.zeros(len(lumas))
            keep = np.arange(len(lumas))
        self.pre_scores = [round(float(x), 3) for x in s0]
        self.kept = sorted(int(i) for i in keep)
        # etap 2: maska końcowa tylko z klatek programu
        Ek = E[keep]
        p = Ek.mean(0)
        self.persist_map = p
        m = self._clean(p >= persist, [lumas[i] for i in keep])
        lab, n = components(m)
        self.comps = []
        for i in range(1, n + 1):
            c = lab == i
            if c.sum() < min_px:
                continue
            ys, xs = np.nonzero(c)
            box = (max(0, ys.min() - 2), min(H, ys.max() + 3), max(0, xs.min() - 2), min(W, xs.max() + 3))
            y0, y1, x0, x1 = box
            mags = np.mean([feats[j][2][y0:y1, x0:x1] for j in keep], axis=0)
            c2 = np.sum([feats[j][2] * np.cos(2 * np.arctan2(feats[j][1], feats[j][0])) for j in keep], axis=0)
            s2 = np.sum([feats[j][2] * np.sin(2 * np.arctan2(feats[j][1], feats[j][0])) for j in keep], axis=0)
            # korelacja tylko na pikselach maski z marginesem 1 px: zmieniający się tekst belki
            # informacyjnej (TVN 24) nie wchodzi do porównania
            near = dilate(c)[y0:y1, x0:x1]
            self.comps.append({"mask": c, "box": box, "tmpl": mags, "px": int(c.sum()), "near": near,
                               "persist": float(p[c].mean()), "ori2": np.arctan2(s2, c2)})
        self.mask = np.zeros((H, W), bool)
        for c in self.comps:
            self.mask |= c["mask"]
        order = sorted(range(len(self.comps)), key=lambda i: -self.comps[i]["persist"] * self.comps[i]["px"])
        self.main = order[0] if order else None
        stable = [i for i in order if self.comps[i]["persist"] >= 0.9 and i != self.main]
        self.stable = stable[:3]

    @staticmethod
    def _clean(m, lumas):
        m = m.copy()
        m[:4, :] = m[-4:, :] = False
        m[:, :4] = m[:, -4:] = False
        med = np.median(np.stack(lumas), axis=0) if len(lumas) else np.zeros((H, W))
        for y in np.nonzero(m.mean(1) > 0.5)[0]:          # letterbox: tylko gdy za linią jest czarno
            beyond = med[:y, :] if y < H // 2 else med[y + 1:, :]
            if beyond.size and beyond.mean() < 15:
                m[y, :] = False
        for x in np.nonzero(m.mean(0) > 0.5)[0]:          # pillarbox
            beyond = med[:, :x] if x < W // 2 else med[:, x + 1:]
            if beyond.size and beyond.mean() < 15:
                m[:, x] = False
        return m

    def per_comp(self, g):
        """Cechy każdej składowej: edge (odsetek krawędzi, tolerancja 1 px), ncc (korelacja kształtu),
        ori (zgodność orientacji gradientu mod 180°, tolerancja 1 px)."""
        gx, gy, G = gradients(g)
        De = dilate(G > EDGE)
        cosd = np.cos(2 * np.arctan2(gy, gx))
        sind = np.sin(2 * np.arctan2(gy, gx))
        out = []
        for c in self.comps:
            m = c["mask"]
            y0, y1, x0, x1 = c["box"]
            mb = c["near"]
            a = G[y0:y1, x0:x1][mb]
            ncc = 0.0 if a.std() < 1e-3 else max(0.0, float(np.corrcoef(a, c["tmpl"][mb])[0, 1]))
            match = (G > WEAK) & ((cosd * np.cos(c["ori2"]) + sind * np.sin(c["ori2"])) > 0.707)
            out.append({"edge": float(De[m].mean()), "ncc": ncc, "ori": float(dilate(match)[m].mean())})
        return out

    def score(self, g, feature="ncc", combo="mainbest", pc=None):
        pc = pc if pc is not None else self.per_comp(g)
        if not pc:
            return 0.0
        v = np.array([x[feature] for x in pc])
        if combo == "mean":
            px = np.array([c["px"] for c in self.comps], float)
            return float((v * px).sum() / px.sum())
        if combo == "main":
            return float(v[self.main])
        return float(max([v[self.main]] + [v[i] for i in self.stable]))

    def summary(self):
        return {"mask_px": int(self.mask.sum()), "learn_frames": self.n_learn, "kept_frames": len(self.kept),
                "components": [{"px": c["px"], "persist": round(c["persist"], 2),
                                "box_y0y1x0x1": [int(v) for v in c["box"]]} for c in self.comps],
                "main": self.main, "stable": self.stable}


# ───────────────────────────────── progi i etykiety ─────────────────────────────────
def thresholds(learn_scores, programme_scores):
    """Progi z wyników klatek uczących. programme_scores = wyniki klatek uznanych za program."""
    med = float(np.median(programme_scores)) if len(programme_scores) else 0.0
    thr, ma, mb, na = otsu_split(learn_scores) if len(learn_scores) >= 2 else (0.45 * med, 0, 0, 0)
    otsu_ok = na >= 3 and ma < 0.25 and ma < 0.35 * mb
    return {"median": med, "single": thr if otsu_ok else 0.45 * med, "otsu_ok": bool(otsu_ok),
            "enter": 0.50 * med, "exit": 0.30 * med}


def hysteresis(scores, enter, exit_):
    """Etykiety P/R w kolejności czasu, z histerezą (wejście ≥ enter, zejście ≤ exit)."""
    out, state = [], None
    for s in scores:
        if state is None:
            state = s >= (enter + exit_) / 2
        elif state and s <= exit_:
            state = False
        elif not state and s >= enter:
            state = True
        out.append(state)
    return out


# ───────────────────────────────── planer startu ─────────────────────────────────
class StartPlanner:
    """Czysta maszyna stanów planera startu (bez I/O), liczona w indeksach fragmentów HLS.

    grid: czasy początków fragmentów względem startu z EPG (aplikacja zna je z listy).
    next_wave() → indeksy fragmentów do pobrania (do `par` naraz); feed(i, wynik) ← wynik pierwszej
    klatki kluczowej fragmentu i. result = (indeks pierwszego fragmentu programu albo None, stan, opis).

    Krok próbkowania k = round(step / długość_fragmentu) fragmentów (step = 20 s → co 3. fragment przy
    6,2–6,6 s). Blok reklam ≥ 20 s zawiera ≥ 3 początki fragmentów, więc próbka co 3. fragment zawsze go
    trafia. Krok 30 s (i tym bardziej 90 s) przeskoczył 5.12 blok +1…+20 s na TV4.
    Fala 1 = m−k, m, m+k, m+2k (m = fragment z medianą przesunięcia kanału M; na zimno M = 0).
    Przejście R→P → zawężanie do sąsiednich fragmentów, potwierdzenie pełnych `confirm` s za przejściem
    (≥ 80% P, bez dwóch R z rzędu; przy jednym R na kilka próbek planer najpierw zagęszcza okno, bo
    pojedyncza ciemna scena programu przy 4 próbkach daje 75%) i sprawdzenie, że blok R ma ≥ min_block s (liczone od pierwszego
    fragmentu R do pierwszego fragmentu P, czyli ≥ 3 fragmenty R z rzędu). Pojedyncza ciemna klatka
    programu nie jest blokiem: jeśli przed blokiem nie ma jeszcze próbki, planer ją dobiera.
    Bez przejścia: same R → skoki do przodu; same P → wstecz (najwyżej do `lo`) i do przodu (najwyżej
    do EPG+overrun). Trzy stany wyniku: „R→P”/„P→R→P” (przewiń), „samo P”, „samo R” (nie przewijaj).
    lo = −120 s: przejście 2,5 min przed EPG (TVP Info 5.12) to koniec poprzedniego programu."""

    def __init__(self, grid, enter, exit_, M=0.0, par=4, step=20.0, confirm=60.0, lo=-120.0, hi=600.0,
                 overrun=180.0, min_block=15.0, max_probes=28, fine_gap=1):
        self.grid = list(grid)
        diffs = sorted(y - x for x, y in zip(self.grid, self.grid[1:]))
        self.seg = diffs[len(diffs) // 2] if diffs else 6.4
        self.k = max(1, int(round(step / self.seg)))
        self.fine_gap = fine_gap      # przy przedziale ≤ fine_gap fragmentów koniec szukania: te fragmenty pobiera się w całości
        self.enter, self.exit, self.M, self.par = enter, exit_, M, par
        self.confirm, self.lo, self.hi, self.overrun = confirm, lo, hi, overrun
        self.min_block, self.max_probes = min_block, max_probes
        self.known = {}
        self.asked = set()
        self.rounds = 0
        self.result = None
        self.boundary = None
        self.rejected = set()

    def seg_of(self, t):
        """Fragment zawierający czas t (None poza [lo, hi] i poza listą)."""
        if t < self.lo or t > self.hi or not self.grid or t < self.grid[0]:
            return None
        lo, hi = 0, len(self.grid) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.grid[mid] <= t:
                lo = mid
            else:
                hi = mid - 1
        return lo

    def _ok(self, i):
        return i is not None and 0 <= i < len(self.grid) and self.grid[i] + self.seg > self.lo and self.grid[i] <= self.hi

    def feed(self, i, score):
        self.known[i] = score

    def _new(self, idx):
        out = []
        for i in idx:
            if self._ok(i) and i not in self.known and i not in self.asked and i not in out:
                out.append(i)
        return out

    def next_wave(self):
        if self.result:
            return []
        if len(self.asked) >= self.max_probes:
            self.result = (None, "limit", "limit próbek – nie przewijam")
            return []
        wave = self._new(self._plan())[: self.par]
        if not wave and not self.result:
            labs = self._labels()[1]
            self.result = (None, "samo R" if labs and not any(labs) else "brak",
                           "nie znalazłem przejścia reklamy → program – nie przewijam")
        for i in wave:
            self.asked.add(i)
        if wave:
            self.rounds += 1
        return wave

    def _fill(self, b, t_end, ix):
        """Fragmenty w (b, t_end] bez znanej próbki w odległości ≤ 1 fragmentu, rozłożone równo (do `par`)."""
        e = self.seg_of(t_end)
        if e is None:
            e = len(self.grid) - 1
        known = set(ix)
        free = [i for i in range(b + 1, e + 1) if not ({i - 1, i, i + 1} & known)]
        if len(free) <= self.par:
            return free
        return [free[round(j * (len(free) - 1) / (self.par - 1))] for j in range(self.par)]

    def _labels(self):
        ix = sorted(self.known)
        return ix, hysteresis([self.known[i] for i in ix], self.enter, self.exit)

    def _plan(self):
        g, k, so = self.grid, self.k, self.seg_of
        if not self.known:
            m = so(self.M)
            if m is None:
                m = so(0.0) or 0
            return [m + j * k for j in range(-1, max(4, self.par) - 1)]   # par=4: m−k…m+2k; par=8: m−k…m+6k
        ix, L = self._labels()
        for n in range(len(ix) - 1):
            a, b = ix[n], ix[n + 1]
            if L[n] or not L[n + 1] or (a, b) in self.rejected:
                continue
            req = []
            for d in (self.confirm / 2, self.confirm):           # pełne `confirm` s za przejściem
                if not any(g[b] + d - 7 <= g[i] <= g[b] + d + 7 for i in ix):
                    req.append(so(g[b] + d))
            # każda próbka R w oknie potwierdzenia: sprawdź sąsiednie fragmenty („dwa R z rzędu” = sąsiednie
            # fragmenty, nie sąsiednie próbki; przy rzadkich próbkach 3-fragmentowy blok wyglądał jak 1 R)
            rs = [i for i, l in zip(ix, L) if g[b] < g[i] <= g[b] + self.confirm + 7 and not l]
            req = self._new(req + [j for i in rs for j in (i - 1, i + 1) if j > b])
            if not req:
                after = [(g[i], l) for i, l in zip(ix, L) if g[b] < g[i] <= g[b] + self.confirm + 7]
                labs = [True] + [l for _, l in after]
                two_r = any(not labs[j] and not labs[j + 1] for j in range(len(labs) - 1))
                short = not after or after[-1][0] < g[b] + self.confirm - 7
                if sum(labs) < 0.8 * len(labs) and not two_r and not short:
                    fill = self._new(self._fill(b, g[b] + self.confirm, ix))
                    if fill:                           # mało próbek (np. 1 R na 4): zagęść okno, zanim odrzucisz
                        return fill
                if sum(labs) < 0.8 * len(labs) or two_r or short:
                    self.rejected.add((a, b))
                    continue
            if b - a > self.fine_gap:                  # zawężanie (do sąsiednich fragmentów przy fine_gap=1)
                q = max(1, self.par - len(req))
                pts = sorted({a + max(1, round((b - a) * (j + 1) / (q + 1))) for j in range(q)})
                return req + [p for p in pts if a < p < b]
            if req:
                return req
            j = n                                      # długość bloku R przed przejściem
            while j > 0 and not L[j - 1]:
                j -= 1
            r_first = ix[j]
            p_prev = ix[j - 1] if j > 0 else None
            if g[b] - g[r_first] < self.min_block:
                if p_prev is None:                     # brak próbki przed blokiem: sprawdź fragment,
                    chk = self._new([so(g[b] - self.min_block - 0.5)])   # który musiałby być jeszcze w bloku
                    if chk:
                        return chk
                    self.rejected.add((a, b))          # krawędź okna – nie da się potwierdzić bloku
                    continue
                if r_first - p_prev > 1:
                    q = self.par
                    return sorted({p_prev + max(1, round((r_first - p_prev) * (u + 1) / (q + 1))) for u in range(q)})
                self.rejected.add((a, b))              # krótki spadek (ciemna/jasna scena), nie blok reklam
                continue
            starts_p = bool(L[0])
            if starts_p and g[r_first] > self.overrun:
                self.result = (None, "samo P", "blok bez logo zaczyna się po EPG+%d s – to przerwa w programie" % self.overrun)
                return []
            self.result = (b, "P→R→P" if starts_p else "R→P", "przejście reklamy → program")
            self.boundary = (a, b)
            return []
        if not any(L):                                 # same R: skoki do przodu
            return [ix[-1] + k * 2 ** q for q in range(self.par)]
        if all(L):                                     # same P: wstecz i do przodu
            i0, i1 = ix[0], ix[-1]
            req = self._new([i0 - k, i0 - 2 * k] + ([i1 + k, i1 + 2 * k] if g[i1] < self.overrun else []))
            if not req:
                self.result = (None, "samo P", "logo przez całe okno – program już trwa, nie przewijam")
            return req
        fr = next(i for i, l in zip(ix, L) if not l)   # P…R bez powrotu logo
        if L[0] and g[fr] > self.overrun:
            self.result = (None, "samo P", "logo znika dopiero po EPG+%d s – przerwa w programie" % self.overrun)
            return []
        return [ix[-1] + k * 2 ** q for q in range(self.par)]


def _only_dips(kf, exit_, max_dip):
    """Czy po pojawieniu się logo każde jego zniknięcie (ciąg klatek ≤ exit) trwa ≤ max_dip s.
    Długość = od pierwszej klatki bez logo do następnej z logo; ciąg na końcu okna liczy się do
    ostatniej klatki + 1 s (dłuższe przerwy za granicą wyklucza potwierdzenie planera)."""
    j = 0
    while j < len(kf):
        if kf[j][1] > exit_:
            j += 1
            continue
        k = j
        while k < len(kf) and kf[k][1] <= exit_:
            k += 1
        end = kf[k][0] if k < len(kf) else kf[-1][0] + 1.0
        if end - kf[j][0] > max_dip:
            return False
        j = k
    return True


def logo_rise(keyframes, t_logo, exit_):
    """Początek narastania logo: najwcześniejsza klatka przed t_logo, od której do t_logo wszystkie
    klatki są > exit. Belka TVN 24 wjeżdża ~3 s (wyniki 0,30 → 0,40), a przy masce z 16 klatek t_logo
    wypada 2 s później niż przy pełnej; okno `before` liczone od t_logo gubiło wtedy czarną planszę."""
    ts = [t for t, _ in keyframes]
    i = ts.index(t_logo)
    while i > 0 and keyframes[i - 1][1] > exit_:
        i -= 1
    return keyframes[i][0]


def land(keyframes, enter, exit_, silence=(), black=(), before=15.0, after=0.5, default_back=1.5,
         near=3.0, strong=1.0, max_dip=6.0):
    """Dokładny punkt startu w granicznym fragmencie.

    keyframes: [(czas, wynik)] rosnąco; silence/black: [(start, koniec)] w tej samej skali.
    t_logo = pierwsza klatka kluczowa z logo (≥ enter), po której logo znika najwyżej na max_dip s
    naraz. Sprawdzian 5.12 (Nowa TV, Polsat Cafe, TVP 2): jasne błyski i jasna czołówka chowają logo
    na 1–5 s; reguła „logo już nigdy nie znika” przesuwała start o 2–10 s w głąb czołówki.
    Koszt: TVP 1 4.12 ląduje zaraz po planszy „Reklama”, 20 s przed czołówką Wiadomości, bo studio
    i spot wizerunkowy TVP mają logo (strona bezpieczna: widz ogląda autopromocję kanału).
    Kandydaci: koniec ciszy/czerni
      - w [t_logo − near, t_logo + after] dowolnej długości,
      - w [t_rise − before, t_logo − near) tylko trwającej ≥ strong s, t_rise = logo_rise()
        (plansza „reklama”, czerń kończąca blok), bo krótka cisza 0,2–0,5 s to zwykle przerwa MIĘDZY spotami (TV4 5.12: cisza
        0,4 s 12 s przed logo, wylądowałoby w środku reklam).
    Ląduje na końcu OSTATNIEGO kandydata; bez kandydatów 1,5 s przed t_logo (lepiej pokazać 2 s
    końcówki planszy niż uciąć początek dialogu).
    before = 15 s, a nie 3 s: czołówka programu bywa bez oprawy kanału (TVN 24 „Tak jest”: plansza
    „reklama” i czerń do +6,0 s (4,3 s), czołówka 12 s bez belki, belka od +18,5 s)."""
    t_logo = None
    for i, (t, s) in enumerate(keyframes):
        if s >= enter and _only_dips(keyframes[i:], exit_, max_dip):
            t_logo = t
            break
    if t_logo is None:
        return None, None, "brak stabilnego logo w granicznym fragmencie"
    t_rise = logo_rise(keyframes, t_logo, exit_)
    cands = []
    for s, e in list(silence) + list(black):
        if s > t_logo + after or e < t_rise - before:
            continue
        if e >= t_logo - near or e - s >= strong:
            cands.append(e)
    if cands:
        x = max(min(e, t_logo + after) for e in cands)
        return max(x, t_rise - before), t_logo, "koniec ciszy/czerni"
    return t_logo - default_back, t_logo, "brak ciszy/czerni: %.1f s przed logo" % default_back
```

### replay.py (161 linii)

```python
# === FILE: replay.py ===
"""Odtwarza planer startu i lądowanie bez sieci, na danych zapisanych w adskip_review_2026-12-05.md (Część VIII).

Użycie:  python3 replay.py adskip_review_2026-12-05.md [--only NAZWA] [--verbose] [--planner KLUCZ=WART ...] [--land KLUCZ=WART ...]
Przykład: python3 replay.py adskip_review_2026-12-05.md --planner min_block=10 --planner par=8 --land max_dip=4
Wymaga adskip_detect.py obok i numpy (wypakuj pliki z adskip_review_2026-12-05.md poleceniem z Części VII).

Co odtwarza: wariant domyślny (fine_gap=1) i szybszy (fine_gap=3) z pełną maską („warm”, 30 klatek).
- Planer dostaje wynik pierwszej klatki kluczowej każdego fragmentu z okna −180…+480 s (pole `window`).
- Granica dostaje wszystkie klatki kluczowe, ciszę i czerń z fragmentów, które pobrał prawdziwy przebieg
  (pole `boundary_fragments`). Jeśli zmieniony planer wskaże fragment, którego nie ma w danych,
  wynik to „brak danych” i trzeba prawdziwego przebiegu (prototype/adprobe.py z dostępem do playlisty).
Czego nie odtwarza: uczenia maski i wyników klatek (to wymaga obrazów), zimnego startu (16 klatek).
"""
import argparse, json, math, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adskip_detect as ad  # noqa: E402

LOOK_BACK = 15.0
PLANNER_KW, LAND_KW = {}, {}   # nadpisania parametrów StartPlanner i land() z wiersza poleceń
PROBE_S = 1.2 + 0.15        # zmierzona próbka: ~700 KB w 1,2 s (TTFB 0,64 s) + dekodowanie klatki I
SPEED = 4.8                 # pełny fragment pobiera się 4,8× szybciej niż trwa (1 połączenie)


def load(md_path):
    txt = open(md_path, encoding="utf-8").read()
    m = re.search(r"<!-- DATA-BEGIN -->\s*```json\n(.*?)\n```\s*<!-- DATA-END -->", txt, re.S)
    return json.loads(m.group(1))


def frag_of(grid, seg, t):
    """Indeks fragmentu zawierającego czas t (s względem EPG)."""
    for i, g in enumerate(grid):
        nxt = grid[i + 1] if i + 1 < len(grid) else g + seg
        if g - 0.05 <= t < nxt - 0.05:
            return i
    return None


def boundary(p, grid, ia, ib, thr, extra=()):
    """Jak boundary() w prototype/adprobe.py, ale na zapisanych klatkach."""
    have = {int(k): v for k, v in p["boundary_fragments"].items()}   # indeks okna → {kf, sil, blk}
    used = set()

    def collect():
        kf, sil, blk = [], [], []
        for i in sorted(used):
            if i not in have:
                return None
            kf += [tuple(x) for x in have[i]["kf"]]
            sil += [tuple(x) for x in have[i]["sil"]]
            blk += [tuple(x) for x in have[i]["blk"]]
        kf.sort()
        return kf, sil, blk

    used.update({ia, ib, *extra})
    c = collect()
    if c is None:
        return None, "brak danych", len(used)
    _, t_logo, _ = ad.land(c[0], thr["enter"], thr["exit"], **LAND_KW)
    if t_logo is not None:
        t_rise = ad.logo_rise(c[0], t_logo, thr["exit"])
        i = ia
        while i > 0 and grid[i] > t_rise - LOOK_BACK:
            i -= 1
            if i not in have and grid[i + 1] - (t_rise - LOOK_BACK) < 0.15:
                break   # czasy w danych są zaokrąglone do 0,1 s; prawdziwy przebieg tego fragmentu nie pobrał
            used.add(i)
        c = collect()
        if c is None:
            return None, "brak danych", len(used)
    landing, t_logo, why = ad.land(c[0], thr["enter"], thr["exit"], c[1], c[2], **{"before": LOOK_BACK, **LAND_KW})
    return (None if landing is None else round(landing, 1)), why, len(used)


def run(p, fine_gap, par=4):
    """Planer + granica dla jednego programu. Zwraca stan, lądowanie, próbki, rundy i szacowany czas."""
    grid = [w[0] for w in p["window"]]
    score = [w[1] for w in p["window"]]
    thr = p["thr"]
    kw = {"M": 0.0, "lo": -120.0, "hi": 480.0, "fine_gap": fine_gap, "par": par, **PLANNER_KW}
    pl = ad.StartPlanner(grid, thr["enter"], thr["exit"], **kw)
    while True:
        wave = pl.next_wave()
        if not wave:
            break
        for i in wave:
            pl.feed(i, score[i])
    b, state, why = pl.result
    out = {"state": state, "probes": len(pl.asked), "rounds": pl.rounds, "frag": None if b is None else grid[b]}
    if b is None:
        out["landing"], out["why"], out["est_s"] = 0.0, why, round(pl.rounds * PROBE_S, 1)
        return out
    if fine_gap == 1:
        land, why, nfull = boundary(p, grid, b - 1, b, thr)
        if land is None and why != "brak danych":
            land = round(grid[b] - 1.5, 1)
    else:
        ia = pl.boundary[0] if pl.boundary else b - 1
        land, why, nfull = boundary(p, grid, ia, b, thr, extra=range(ia, b + 1))
    out["landing"], out["why"] = land, why
    out["est_s"] = round(pl.rounds * PROBE_S + math.ceil(nfull / 4) * p["segment_s"] / SPEED + 0.3, 1)
    return out


def verdict(p, land, state):
    gt = p["gt"]
    if gt.get("expect") == "samo P":
        return state.startswith("samo P") or (land is not None and land <= 0.5), None
    if land is None or gt.get("start") is None:
        return False, None
    err = round(land - gt["start"], 1)
    return -5.0 <= err <= 2.0, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("md")
    ap.add_argument("--only")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--planner", action="append", default=[], help="parametr StartPlanner, np. min_block=10")
    ap.add_argument("--land", action="append", default=[], help="parametr land(), np. max_dip=4")
    a = ap.parse_args()
    for src, dst in ((a.planner, PLANNER_KW), (a.land, LAND_KW)):
        for kv in src:
            k, v = kv.split("=", 1)
            dst[k] = float(v) if "." in v or k not in ("par", "fine_gap", "max_probes") else int(v)
    data = load(a.md)
    tot = {}
    print("%-16s %-8s %-5s %7s %7s %6s %4s %3s %3s %6s  %s" % ("kanał", "zbiór", "war.", "ląd", "prawda", "błąd", "ok",
                                                          "pr", "rd", "czas≈", "zgodne z zapisem"))
    for p in data["programs"]:
        if a.only and a.only not in p["channel"]:
            continue
        for name, fg in (("dom", 1), ("szyb", 3)):
            r = run(p, fg)
            ok, err = verdict(p, r["landing"], r["state"])
            rec = p["recorded"]["default" if fg == 1 else "fast"]
            same = (r["landing"] == rec["landing"] and r["probes"] == rec["probes"] and r["rounds"] == rec["rounds"])
            # czas≈ (tryb A, 4 zapytania naraz): rundy × 1,35 s + ⌈pełne fragmenty / 4⌉ × seg / 4,8 + 0,3 s
            print("%-16s %-8s %-5s %7s %7s %6s %4s %3d %3d %6s  %s" % (
                p["channel"][4:20], p["set"], name, r["landing"], p["gt"].get("start"), err, "tak" if ok else "NIE",
                r["probes"], r["rounds"], r["est_s"], "tak" if same else "NIE (zapis: %s)" % rec))
            if a.verbose:
                print("      ", r["state"], r["frag"], r["why"])
            t = tot.setdefault((p["set"], name), [0, 0, 0, 0, []])
            t[0] += ok; t[1] += 1; t[2] += r["probes"]; t[3] += r["rounds"]; t[4].append(r["est_s"])
    print()
    for (s, name), (ok, n, pr, rd, est) in sorted(tot.items()):
        print("%-8s %-5s %2d/%2d = %3.0f%%   średnio %.1f próbki, %.1f rundy, czas≈ %.1f–%.1f s (średnio %.1f)" % (
            s, name, ok, n, 100.0 * ok / n, pr / n, rd / n, min(est), max(est), sum(est) / n))
    allk = {}
    for (s, name), v in sorted(tot.items()):
        a2 = allk.setdefault(name, [0, 0])
        a2[0] += v[0]; a2[1] += v[1]
    for name, (ok, n) in allk.items():
        print("razem    %-5s %2d/%2d = %3.0f%%" % (name, ok, n, 100.0 * ok / n))


if __name__ == "__main__":
    main()
```

### prototype/adprobe.py (348 linii)

```python
# === FILE: prototype/adprobe.py ===
#!/usr/bin/env python3
"""
Prototyp v3: wykrywanie startu programu w catch-upie (tryb A) na prawdziwych danych.

Używa wspólnego detektora ../adskip_detect.py. Jedno uruchomienie na kanał/program:
  1. pobiera listę catch-upu (3 h od EPG−180 s) i klatki: gęsto (każdy fragment) od −180 do +480 s,
     30 klatek z całej listy (maska „z pamięci”, ciepły start) i 8 klatek z programu (zimny start).
     Z fragmentu czyta tylko początek (domyślnie 700 KB) – serwer nie obsługuje Range;
  2. dla każdego wariantu (cecha × łączenie składowych × ciepły/zimny) symuluje planer fal próbek
     na gęstych klatkach i liczy: wynik, liczbę próbek, liczbę rund;
  3. dla wyniku dociąga dwa pełne fragmenty graniczne: wszystkie klatki kluczowe, cisza, czerń
     → dokładny punkt lądowania;
  4. porównuje z prawdą (--gt), zapisuje wyniki.json, arkusz.jpg (okno startu) i granica.jpg.

Użycie:
  adprobe.py PLAYLIST.m3u8 --channel "PL: TVN" --epg-start "2026-12-04 16:55" --tz UTC --duration 65 \\
      [--gt ground_truth.json] [--out DIR] [--dump-keyframes 60:120]
Link kanału z tokenem jest czytany z lokalnego pliku M3U; tokeny nie trafiają do wyników.
"""
import argparse, concurrent.futures as cf, datetime as dt, json, os, re, sys, time
import urllib.parse, urllib.request
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import adskip_detect as ad  # noqa: E402

UA = "VLC/3.0.0 LibVLC/3.0.0"
FEATURES = ("ncc", "ori", "edge")
COMBOS = ("mainbest", "main", "mean")
DEFAULT = ("warm", "ncc", "mainbest")


def channels(m3u):
    out, cur = {}, None
    for line in open(m3u, encoding="utf-8", errors="replace"):
        line = line.strip()
        if line.startswith("#EXTINF"):
            cur = line.rsplit(",", 1)[-1].strip()
        elif line and not line.startswith("#") and cur:
            out[cur] = line.replace("http://", "https://", 1)
            cur = None
    return out


def get(url, max_bytes=None, timeout=30, tries=3):
    for i in range(tries):
        try:
            t0 = time.monotonic()
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
                ttfb = time.monotonic() - t0
                data = r.read(max_bytes) if max_bytes else r.read()
            return data, ttfb, time.monotonic() - t0
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(1 + i)


def media(url):
    body, _, _ = get(url, timeout=40)
    segs, dur, pdt = [], None, None
    for line in body.decode("utf-8", "replace").splitlines():
        line = line.strip()
        if line.startswith("#EXTINF:"):
            dur = float(line[8:].split(",")[0])
        elif line.startswith("#EXT-X-PROGRAM-DATE-TIME:"):
            pdt = dt.datetime.fromisoformat(line.split(":", 1)[1].strip().replace("Z", "+00:00")).timestamp()
        elif line and not line.startswith("#"):
            segs.append({"url": urllib.parse.urljoin(url, line), "dur": dur, "wall": pdt})
            dur = pdt = None
    return [s for s in segs if s["wall"]]


class Frames:
    """Pamięć podręczna klatek: luma 384×216 (.npy) + podgląd (.jpg), klucz = czas ścienny w ms."""

    def __init__(self, cache, max_bytes):
        self.cache, self.max_bytes, self.costs = cache, max_bytes, []
        os.makedirs(cache, exist_ok=True)

    def key(self, seg):
        return "%d" % round(seg["wall"] * 1000)

    def get(self, seg):
        base = os.path.join(self.cache, self.key(seg))
        if os.path.exists(base + ".npy"):
            return np.load(base + ".npy").astype(np.float32)
        try:
            data, ttfb, tt = get(seg["url"], max_bytes=self.max_bytes)
        except Exception as e:
            self.costs.append({"error": str(e)[:60]})
            return None
        ts = base + ".ts"
        open(ts, "wb").write(data)
        t0 = time.monotonic()
        g = ad.luma_keyframe(ts, base + ".jpg")
        dec = time.monotonic() - t0
        os.remove(ts)
        self.costs.append({"bytes": len(data), "ttfb": ttfb, "time": tt, "decode": dec, "ok": g is not None})
        if g is None:
            return None
        np.save(base + ".npy", g.astype(np.uint8))
        return g

    def full(self, seg):
        path = os.path.join(self.cache, self.key(seg) + "_full.ts")
        if not os.path.exists(path):
            data, _, _ = get(seg["url"], timeout=60)
            open(path, "wb").write(data)
        return path


_SEG = {}


def seg_analysis(path):
    """Klatki kluczowe, cisza i czerń pełnego fragmentu (liczone raz na fragment)."""
    if path not in _SEG:
        _SEG[path] = (ad.keyframes_all(path), ad.silences(path), ad.blacks(path))
    return _SEG[path]


def boundary(frames, segs, ia, ib, model, feat, combo, thr, S, out_jpg=None, look_back=15.0, extra=()):
    """Pełne fragmenty graniczne: klatki kluczowe, cisza, czerń → punkt lądowania (s względem EPG).
    Najpierw ia i ib (pojawienie się logo), potem tyle wcześniejszych, żeby objąć t_logo − look_back."""
    rows, sil, blk, used = [], [], [], []

    def add(i):
        kf, si, bl = seg_analysis(frames.full(segs[i]))
        base = segs[i]["wall"] - S
        for t, g in kf:
            rows.append((base + t, model.score(g, feat, combo), g))
        sil.extend((base + x, base + y) for x, y in si)
        blk.extend((base + x, base + y) for x, y in bl)
        used.append(i)
    for i in sorted({ia, ib, *extra}):
        add(i)
    rows.sort(key=lambda r: r[0])
    kf0 = [(t, s) for t, s, _ in rows]
    _, t_logo, _ = ad.land(kf0, thr["enter"], thr["exit"])
    if t_logo is not None:
        t_rise = ad.logo_rise(kf0, t_logo, thr["exit"])
        i = ia
        while i > 0 and segs[i]["wall"] - S > t_rise - look_back:
            i -= 1
            add(i)
        rows.sort(key=lambda r: r[0])
    landing, t_logo, why = ad.land([(t, s) for t, s, _ in rows], thr["enter"], thr["exit"], sil, blk, before=look_back)
    if out_jpg and rows:
        w, h = 240, 135
        sh = Image.new("RGB", (min(len(rows), 7) * w, ((len(rows) + 6) // 7) * (h + 16)), "black")
        d = ImageDraw.Draw(sh)
        for k, (t, s, g) in enumerate(rows):
            x, y = (k % 7) * w, (k // 7) * (h + 16)
            sh.paste(Image.fromarray(g.astype(np.uint8)).resize((w, h)), (x, y + 16))
            d.text((x + 3, y + 2), "%+.1f s  %.2f" % (t, s), fill="lime" if s >= thr["enter"] else "red")
        sh.save(out_jpg, quality=80)
    return {"landing": None if landing is None else round(landing, 1),
            "t_logo": None if t_logo is None else round(t_logo, 1), "why": why, "full_segments": len(used),
            "silence": [[round(x, 1), round(y, 1)] for x, y in sil],
            "black": [[round(x, 1), round(y, 1)] for x, y in blk],
            "keyframes": [[round(t, 1), round(s, 3)] for t, s, _ in rows]}


def sheet(rows, cache, out, thr, cols=10, w=240):
    h = 135
    sh = Image.new("RGB", (cols * w, ((len(rows) + cols - 1) // cols) * (h + 16)), "black")
    d = ImageDraw.Draw(sh)
    for k, r in enumerate(rows):
        x, y = (k % cols) * w, (k // cols) * (h + 16)
        jpg = os.path.join(cache, r["key"] + ".jpg")
        if os.path.exists(jpg):
            sh.paste(Image.open(jpg).resize((w, h)), (x, y + 16))
        d.text((x + 3, y + 2), "%+.0f s  %.2f" % (r["off"], r["score"]),
               fill="lime" if r["score"] >= thr["enter"] else ("red" if r["score"] <= thr["exit"] else "yellow"))
    sh.save(out, quality=78)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("m3u")
    ap.add_argument("--channel", required=True)
    ap.add_argument("--epg-start", required=True, help="start programu z EPG 'RRRR-MM-DD GG:MM' w strefie --tz")
    ap.add_argument("--tz", default="Europe/Warsaw")
    ap.add_argument("--duration", type=float, default=60, help="długość programu z EPG w minutach")
    ap.add_argument("--before", type=int, default=180)
    ap.add_argument("--after", type=int, default=480)
    ap.add_argument("--plan-before", type=int, default=120, help="planer nie szuka startu wcześniej niż EPG − tyle s")
    ap.add_argument("--bytes", type=int, default=700_000)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--M", type=float, default=0.0, help="mediana przesunięcia startu kanału (na zimno 0)")
    ap.add_argument("--gt", help="ground_truth.json")
    ap.add_argument("--dump-keyframes", help="OD:DO (s względem EPG): zapisz klatki kluczowe pełnych fragmentów")
    ap.add_argument("--out", default="adprobe_out")
    ap.add_argument("--quick", action="store_true",
                    help="tylko wariant domyślny, szybszy i zimny z 16 klatek listy (stałość 0,85)")
    a = ap.parse_args()
    from zoneinfo import ZoneInfo
    S = dt.datetime.strptime(a.epg_start, "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(a.tz)).timestamp()
    live = channels(a.m3u)[a.channel]
    segs = media("%s&utc=%d&lutc=%d" % (live, int(S) - a.before, int(time.time())))
    slug = re.sub(r"[^\w-]+", "_", a.channel).strip("_")
    out = os.path.join(a.out, slug + "_" + dt.datetime.fromtimestamp(S, ZoneInfo("UTC")).strftime("%Y%m%d_%H%MZ"))
    os.makedirs(out, exist_ok=True)
    fr = Frames(os.path.join(a.out, slug + "_frames"), a.bytes)
    grid = [s["wall"] - S for s in segs]

    if a.dump_keyframes:
        lo, hi = (float(x) for x in a.dump_keyframes.split(":"))
        idx = [i for i, t in enumerate(grid) if lo - 7 <= t <= hi]
        rows = []
        for i in idx:
            for t, g in ad.keyframes_all(fr.full(segs[i])):
                rows.append((grid[i] + t, g))
        w, h = 320, 180
        sh = Image.new("RGB", (6 * w, ((len(rows) + 5) // 6) * (h + 16)), "black")
        d = ImageDraw.Draw(sh)
        for k, (t, g) in enumerate(rows):
            x, y = (k % 6) * w, (k // 6) * (h + 16)
            sh.paste(Image.fromarray(g.astype(np.uint8)).resize((w, h)), (x, y + 16))
            d.text((x + 3, y + 2), "%+.1f s" % t, fill="yellow")
        path = os.path.join(out, "klatki_kluczowe_%d_%d.jpg" % (lo, hi))
        sh.save(path, quality=82)
        print(path)
        return 0

    win = [i for i, t in enumerate(grid) if -a.before <= t <= a.after]
    n = len(segs)
    warm_idx = [int(k * (n - 1) / 29) for k in range(30)]
    d0, d1 = 0.25 * a.duration * 60, 0.9 * min(a.duration * 60, grid[-1])
    cold_idx = sorted({min(range(n), key=lambda i: abs(grid[i] - (d0 + (d1 - d0) * k / 7))) for k in range(8)})
    list8_idx = [int(k * (n - 1) / 7) for k in range(8)]
    list16_idx = [int(k * (n - 1) / 15) for k in range(16)]
    if a.quick:
        need = sorted(set(win) | set(warm_idx) | set(list16_idx))
    else:
        need = sorted(set(win) | set(warm_idx) | set(cold_idx) | set(list8_idx))
    t0 = time.monotonic()
    with cf.ThreadPoolExecutor(a.workers) as ex:
        got = dict(zip(need, ex.map(lambda i: fr.get(segs[i]), need)))
    wall = time.monotonic() - t0
    if a.quick:
        learn_sets = {"warm": warm_idx, "list16": list16_idx}
    else:
        learn_sets = {"warm": warm_idx, "cold": cold_idx, "list8": list8_idx}
    persist = {"list16": 0.85}
    models = {k: ad.ChannelModel([got[i] for i in v if got[i] is not None], persist=persist.get(k, 0.80))
              for k, v in learn_sets.items()}
    win = [i for i in win if got[i] is not None]
    gt = (json.load(open(a.gt)).get(a.channel) if a.gt and os.path.exists(a.gt) else None)

    results, cache_pc = {}, {}
    for lname, model in models.items():
        lidx = [i for i in learn_sets[lname] if got[i] is not None]
        pcs = {i: model.per_comp(got[i]) for i in set(win) | set(lidx)}
        cache_pc[lname] = pcs
        for feat in (("ncc",) if a.quick else FEATURES):
            for combo in (("mainbest",) if a.quick else COMBOS):
                ls = [model.score(None, feat, combo, pcs[i]) for i in lidx]
                prog = [ls[k] for k in model.kept]
                thr = ad.thresholds(ls, prog)
                pl = ad.StartPlanner(grid, thr["enter"], thr["exit"], M=a.M, lo=-a.plan_before, hi=a.after)
                while True:
                    wave = pl.next_wave()
                    if not wave:
                        break
                    for i in wave:
                        pl.feed(i, model.score(None, feat, combo, pcs[i]) if i in pcs else 0.0)
                b, state, why = pl.result
                results["%s/%s/%s" % (lname, feat, combo)] = {
                    "start_seg_off": None if b is None else round(grid[b], 1), "seg_b": b, "state": state,
                    "why": why, "probes": len(pl.asked), "rounds": pl.rounds,
                    "thr": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in thr.items()}}

    # wariant szybszy: przy przedziale ≤ 3 fragmentów bez dalszego zawężania, pełne pobranie tych fragmentów
    lname, feat, combo = DEFAULT
    m0 = models[lname]
    pcs = cache_pc[lname]
    thr0 = results["/".join(DEFAULT)]["thr"]
    pl = ad.StartPlanner(grid, thr0["enter"], thr0["exit"], M=a.M, lo=-a.plan_before, hi=a.after, fine_gap=3)
    while True:
        wave = pl.next_wave()
        if not wave:
            break
        for i in wave:
            pl.feed(i, m0.score(None, feat, combo, pcs[i]) if i in pcs else 0.0)
    b, state, why = pl.result
    fast = {"start_seg_off": None if b is None else round(grid[b], 1), "seg_b": b, "state": state, "why": why,
            "probes": len(pl.asked), "rounds": pl.rounds, "thr": thr0,
            "seg_a": pl.boundary[0] if pl.boundary else None}

    bnd = {}
    for key, r in results.items():
        if r["seg_b"] is None:
            r["landing"] = 0.0
            continue
        lname, feat, combo = key.split("/")
        bkey = (key, r["seg_b"])
        jpg = os.path.join(out, "granica.jpg") if key == "/".join(DEFAULT) else None
        bnd[bkey] = boundary(fr, segs, r["seg_b"] - 1, r["seg_b"], models[lname], feat, combo, r["thr"], S, jpg)
        r["boundary"] = bnd[bkey]
        r["landing"] = bnd[bkey]["landing"] if bnd[bkey]["landing"] is not None else round(r["start_seg_off"] - 1.5, 1)

    lname, feat, combo = DEFAULT
    if fast["seg_b"] is not None:
        ia = fast["seg_a"]
        fast["boundary"] = boundary(fr, segs, ia, fast["seg_b"], m0, feat, combo, thr0, S,
                                    extra=range(ia, fast["seg_b"] + 1))
        fast["landing"] = fast["boundary"]["landing"]
    else:
        fast["landing"] = 0.0
    results["fast:" + "/".join(DEFAULT)] = fast
    lname, feat, combo = DEFAULT
    m = models[lname]
    thr = results["/".join(DEFAULT)]["thr"]
    rows = [{"off": round(grid[i], 1), "key": fr.key(segs[i]),
             "score": round(m.score(None, feat, combo, cache_pc[lname][i]), 3)} for i in win]
    sheet(rows, fr.cache, os.path.join(out, "arkusz.jpg"), thr)
    Image.fromarray((models["warm"].mask * 255).astype("uint8")).resize((768, 432)).save(os.path.join(out, "maska_kanalu.png"))
    costs = [c for c in fr.costs if c.get("ok") is not None]
    if gt is not None:
        for r in results.values():
            r["error_s"] = round(r["landing"] - (gt.get("start") or 0.0), 1)
    res = {"channel": a.channel, "epg_start": a.epg_start, "tz": a.tz, "duration_min": a.duration,
           "segments_in_list": n, "segment_s": round(float(np.median([s["dur"] for s in segs])), 2),
           "ground_truth": gt, "models": {k: m.summary() for k, m in models.items()},
           "probe_cost": {"new_probes": len(costs), "wall_s": round(wall, 1),
                          "avg_kb": round(float(np.mean([c["bytes"] for c in costs])) / 1024) if costs else None,
                          "avg_ttfb_s": round(float(np.mean([c["ttfb"] for c in costs])), 3) if costs else None,
                          "avg_time_s": round(float(np.mean([c["time"] for c in costs])), 3) if costs else None,
                          "avg_decode_s": round(float(np.mean([c["decode"] for c in costs])), 3) if costs else None,
                          "failures": sum(1 for c in costs if not c["ok"])},
           "variants": results, "window": rows}
    json.dump(res, open(os.path.join(out, "wyniki.json"), "w"), ensure_ascii=False, indent=1, default=str)
    print("══ %s  EPG %s  prawda: %s" % (a.channel, a.epg_start, gt))
    print("  maska ciepła: %d px, składowe %d, główna %s, stabilne %s; zimna: %d px; koszt %s" % (
        models["warm"].mask.sum(), len(models["warm"].comps), models["warm"].main, models["warm"].stable,
        (models["cold"] if "cold" in models else models["list16"]).mask.sum(), res["probe_cost"]))
    for key, r in results.items():
        print("  %-20s %-6s frag %6s  ląd %6s  błąd %6s  prób %2d rund %d  in %.2f out %.2f med %.2f otsu %s" % (
            key, r["state"], r["start_seg_off"], r["landing"], r.get("error_s"), r["probes"], r["rounds"],
            r["thr"]["enter"], r["thr"]["exit"], r["thr"]["median"], r["thr"]["otsu_ok"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

### prototype/evaluate.py (64 linii)

```python
# === FILE: prototype/evaluate.py ===
#!/usr/bin/env python3
"""Zbiorcze metryki z wyników adprobe.py: błąd lądowania względem ground_truth.json, próbki, rundy
i szacowany czas do wyniku z kosztów zmierzonych w tym samym przebiegu.

Użycie: evaluate.py out/ ground_truth.json [--variant warm/ncc/mainbest]

Szacunek czasu (tryb A, 4 zapytania naraz):
  rundy planera × średni czas próbki (TTFB + ~700 KB, zmierzone w wyniki.json)
  + rundy pełnych fragmentów granicznych × czas pobrania fragmentu (≈ długość / szybkość pobierania)
  + dekodowanie klatek kluczowych granicy (~0,3 s na fragment, równolegle).
Błąd: lądowanie − prawdziwy start. Ujemny = pokazuje końcówkę planszy (do przyjęcia), dodatni = ucina
początek programu. Dla "expect": "samo P" poprawny wynik to brak przewijania."""
import argparse, glob, json, math, os

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("gt")
ap.add_argument("--variant", default="warm/ncc/mainbest")
ap.add_argument("--speed", type=float, default=4.8, help="pobieranie pełnego fragmentu: × czas rzeczywisty")
a = ap.parse_args()
gt = json.load(open(a.gt))
rows = []
for f in sorted(glob.glob(os.path.join(a.out, "*Z", "wyniki.json"))):
    w = json.load(open(f))
    ch = w["channel"]
    if ch not in gt:
        continue
    t = gt[ch]
    pc = w.get("probe_cost") or {}
    seg = w.get("segment_s") or 6.4
    for key in (a.variant, "fast:" + a.variant):
        v = w["variants"].get(key)
        if not v:
            continue
        b = v.get("boundary") or {}
        nfull = b.get("full_segments", 0)
        probe_t = (pc.get("avg_time_s") or 1.2) + (pc.get("avg_decode_s") or 0.15)   # zmierzone 5.12: 1,2 s + 0,15 s
        full_rounds = math.ceil(nfull / 4) if nfull else 0
        est = v["rounds"] * probe_t + full_rounds * (seg / a.speed) + (0.3 if nfull else 0.0)
        land = v.get("landing")
        if t.get("expect") == "samo P":
            ok = v["state"].startswith("samo P") or (land is not None and land <= 0.5)
            err = None
        elif "start" in t and land is not None:
            err = round(land - t["start"], 1)
            ok = -5.0 <= err <= 2.0
        else:
            err, ok = None, None
        rows.append((ch, key, v["state"], land, t.get("start"), err, ok, v.get("probes"), v["rounds"], nfull, round(est, 1)))

hdr = ("kanał", "wariant", "stan", "ląd", "prawda", "błąd", "ok", "próbki", "rundy", "pełne", "czas≈s")
print(" | ".join(hdr))
for r in rows:
    print(" | ".join("" if x is None else str(x) for x in r))
for key in (a.variant, "fast:" + a.variant):
    sel = [r for r in rows if r[1] == key]
    if not sel:
        continue
    errs = [r[5] for r in sel if r[5] is not None]
    oks = [r[6] for r in sel if r[6] is not None]
    print("\n%s: %d/%d poprawnych (−5…+2 s albo brak przewijania), |błąd| maks %s s, próbki %s–%s, rundy %s–%s, "
          "czas≈ %s–%s s" % (key, sum(oks), len(oks), max((abs(e) for e in errs), default=None),
                             min(r[7] for r in sel), max(r[7] for r in sel), min(r[8] for r in sel),
                             max(r[8] for r in sel), min(r[10] for r in sel), max(r[10] for r in sel)))
```

### prototype/test_adskip.py (95 linii)

```python
# === FILE: prototype/test_adskip.py ===
#!/usr/bin/env python3
"""Deterministyczne testy StartPlanner i land() na syntetycznych osiach czasu odwzorowujących przypadki z 5.12.2026.
Uruchom: python3 -I test_adskip.py (bez sieci, bez ffmpeg)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import adskip_detect as ad  # noqa: E402

SEG = 6.5
GRID = [round(-180 + SEG * i, 2) for i in range(int(800 / SEG))]
ENTER, EXIT = 0.5, 0.3


def run(score_at, fine_gap=1, M=0.0):
    """score_at(t) → wynik pierwszej klatki kluczowej fragmentu zaczynającego się w t."""
    pl = ad.StartPlanner(GRID, ENTER, EXIT, M=M, fine_gap=fine_gap)
    while True:
        w = pl.next_wave()
        if not w:
            break
        for i in w:
            pl.feed(i, score_at(GRID[i]))
    b, state, why = pl.result
    return (None if b is None else GRID[b]), state, pl


def blocks(*rs, dips=()):
    """Wynik 1,0 poza blokami R [a, b); 0,0 w blokach; pojedyncze ciemne sceny w `dips`."""
    def f(t):
        if any(abs(t - d) < 0.1 for d in dips):
            return 0.1
        return 0.0 if any(a <= t < b for a, b in rs) else 1.0
    return f


def check(name, cond, info=""):
    print("%-58s %s %s" % (name, "OK " if cond else "BŁĄD", info))
    return cond


ok = True
# TV4 5.12: pojedynczy spot przy −26 s, blok +1…+17,7 s (3 fragmenty), krok 30 s go przeskakiwał
t4 = [g for g in GRID if -27 < g < -20]
tv4 = blocks((t4[0], t4[0] + SEG), (0.5, 17.7))
for fg in (1, 3):
    s, st, _ = run(tv4, fg)
    ok &= check("TV4: blok 17 s po EPG znaleziony (fine_gap=%d)" % fg, s is not None and 17.7 <= s <= 17.7 + SEG, (s, st))
# Polsat 5.12: blok +36…+57 s i pojedyncza ciemna scena programu przy ~+102 s
d = [g for g in GRID if 100 < g < 107][0]
pol = blocks((-30, 0), (36, 57), dips=(d,))
for fg in (1, 3):
    s, st, _ = run(pol, fg)
    ok &= check("Polsat: ciemna scena w oknie potwierdzenia (fine_gap=%d)" % fg, s is not None and 55 <= s <= 64, (s, st))
# TVP Info 5.12: logo przez całe okno, jedna ciemna klatka przy −167 s → samo P
d2 = [g for g in GRID if -170 < g < -160][0]
s, st, _ = run(blocks(dips=(d2, d2 - 60, 40.0)))
ok &= check("TVP Info: brak bloku → samo P", s is None and st == "samo P", (s, st))
# Blok tuż przed oknem: −150…−125 s (poprzedni program) → nie przewijaj
s, st, _ = run(blocks((-150, -125)))
ok &= check("blok przed EPG−120 s → nie przewijaj", s is None, (s, st))
# TVN 5.12: napisy z logo, reklamy +50…+99 s
s, st, _ = run(blocks((50, 99.4)))
ok &= check("TVN: P→R→P", s is not None and 99 <= s <= 106 and st == "P→R→P", (s, st))
# Przerwa w programie po EPG+180 s → samo P
s, st, _ = run(blocks((240, 400)))
ok &= check("blok po EPG+180 s → samo P (przerwa w programie)", s is None, (s, st))

# land(): TVN 24 — czerń 4,3 s kończy się 13,5 s przed logo (czołówka bez belki)
kf = [(t / 2, 0.0) for t in range(0, 38)] + [(19.5 + t / 2, 0.9) for t in range(0, 20)]
x, tl, why = ad.land(kf, ENTER, EXIT, silence=[(1.4, 5.6)], black=[(1.7, 6.0)])
ok &= check("land TVN 24: koniec długiej czerni 13,5 s przed logo", abs(x - 6.0) < 0.01, (x, tl, why))
# land(): TV4 — krótka cisza między spotami 12 s przed logo → ignoruj, 1,5 s przed logo
kf = [(t / 2, 0.0) for t in range(0, 38)] + [(19.6 + t / 2, 0.9) for t in range(0, 20)]
x, tl, why = ad.land(kf, ENTER, EXIT, silence=[(7.2, 7.6)])
ok &= check("land TV4: krótka cisza między spotami ignorowana", abs(x - 18.1) < 0.01, (x, tl, why))
# land(): Polsat News — krótka cisza 2,3 s przed logo → koniec ciszy
x, tl, why = ad.land([(15.0, 0.0), (18.2, 0.0), (19.3, 0.53), (20.1, 0.53)], ENTER, EXIT, silence=[(16.8, 17.0)])
ok &= check("land Polsat News: krótka cisza tuż przed logo", abs(x - 17.0) < 0.01, (x, tl, why))
# land(): Nowa TV 5.12 — czołówka z logo od +45,9 s, dwa błyski bez logo (0,5 s i 0,9 s) przy +53,6 i +56,2 s
kf = [(36.9, 0.0), (39.0, 0.02), (42.9, 0.21), (44.8, 0.01), (45.9, 0.81), (48.0, 0.97), (49.0, 0.50),
      (51.9, 0.97), (53.6, 0.25), (54.1, 0.73), (55.2, 0.60), (56.2, 0.0), (57.1, 0.97), (60.5, 0.91)]
x, tl, why = ad.land(kf, 0.49, 0.30, silence=[(37.6, 37.9)])
ok &= check("land Nowa TV: krótkie błyski bez logo nie przesuwają startu", tl == 45.9 and abs(x - 44.4) < 0.01,
            (x, tl, why))
# land(): zniknięcie logo > 6 s (np. dalsze reklamy) dalej przesuwa start za nie
kf = [(0.0, 0.9), (2.0, 0.9), (4.0, 0.0), (8.0, 0.0), (11.0, 0.9), (13.0, 0.9)]
x, tl, why = ad.land(kf, ENTER, EXIT)
ok &= check("land: przerwa w logo 7 s → start po niej", tl == 11.0, (x, tl, why))
# land(): TVN 24 z maską z 16 klatek — belka wjeżdża 0,30 → 0,40, t_logo 21,5 s; czerń kończy się 15,5 s
# wcześniej, ale tylko 12,5 s przed początkiem narastania belki (18,5 s) → koniec czerni
kf = [(t / 2, 0.0) for t in range(0, 37)] + [(18.5, 0.30), (19.5, 0.35), (20.5, 0.37), (21.5, 0.40), (22.5, 0.42)]
x, tl, why = ad.land(kf, 0.378, 0.227, silence=[(1.4, 5.6)], black=[(1.7, 6.0)])
ok &= check("land TVN 24 (zimna maska): okno liczone od narastania belki", tl == 21.5 and abs(x - 6.0) < 0.01,
            (x, tl, why))
print("\nWSZYSTKO OK" if ok else "\nSĄ BŁĘDY")
sys.exit(0 if ok else 1)
```

### prototype/cold_test.py (53 linii)

```python
# === FILE: prototype/cold_test.py ===
#!/usr/bin/env python3
"""Eksperyment: ile klatek i jaki próg stałości wystarcza na zimny start (bez pamięci kanału).
Używa klatek z pamięci podręcznej adprobe.py (bez pobierania obrazu; pobiera tylko listę HLS).
Wynik na poziomie fragmentu (bez dokładnej granicy). Użycie: cold_test.py PLAYLIST.m3u8 ground_truth.json"""
import datetime as dt, json, os, re, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adprobe as P  # noqa: E402
ad = P.ad
CH = [("PL: TVN", "16:55", 65), ("PL: Polsat HD", "17:00", 50), ("PL: TVN 24", "17:00", 75),
      ("PL: Polsat News HD", "17:00", 75), ("PL: TVP Info", "17:30", 40), ("PL: TV4 HD", "17:00", 60)]
VARIANTS = [("list8 p0.80", 8, 0.80, 0.6), ("list8 p1.00", 8, 1.00, 0.75), ("list12 p0.90", 12, 0.90, 0.6),
            ("list16 p0.85", 16, 0.85, 0.6), ("list16 p0.90", 16, 0.90, 0.6), ("list30 p0.80", 30, 0.80, 0.6)]
m3u, gtf = sys.argv[1], sys.argv[2]
gt = json.load(open(gtf))
chans = P.channels(m3u)
for name, hm, dur in CH:
    S = dt.datetime.strptime("2026-12-04 " + hm, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()
    segs = P.media("%s&utc=%d&lutc=%d" % (chans[name], int(S) - 180, int(time.time())))
    fr = P.Frames(os.path.join("out", re.sub(r"[^\w-]+", "_", name).strip("_") + "_frames"), 700_000)
    grid = [s["wall"] - S for s in segs]
    n = len(segs)
    win = [i for i, t in enumerate(grid) if -180 <= t <= 480]
    g = {}
    for i in win:
        g[i] = fr.get(segs[i])
    truth = (gt.get(name) or {}).get("start")
    out = []
    for label, k, pers, keep in VARIANTS:
        idx = [int(j * (n - 1) / (k - 1)) for j in range(k)]
        lum = [fr.get(segs[i]) for i in idx]
        lum = [x for x in lum if x is not None]
        m = ad.ChannelModel(lum, persist=pers, keep_frac=keep)
        if not m.comps:
            out.append("%s: brak maski" % label)
            continue
        ls = [m.score(x) for x in lum]
        thr = ad.thresholds(ls, [ls[j] for j in m.kept])
        pl = ad.StartPlanner(grid, thr["enter"], thr["exit"], lo=-120, hi=480)
        while True:
            wave = pl.next_wave()
            if not wave:
                break
            for i in wave:
                pl.feed(i, m.score(g[i]) if g.get(i) is not None else 0.0)
        b, state, _ = pl.result
        est = grid[b] if b is not None else 0.0
        err = None if truth is None else round(est - truth, 1)
        out.append("%s: %s %s (błąd fragmentu %s, maska %d px/%d skł.)" % (label, state, None if b is None else round(est, 1),
                                                                         err, m.mask.sum(), len(m.comps)))
    print("══", name, "prawda", truth)
    for o in out:
        print("   ", o)
```

## Część X. Zmiany po sprawdzianie na 15 kanałach (diff)

Kod zamrożony przed sprawdzianem (sha256 `adskip_detect.py` c1991182…, `adprobe.py` 02690609…) dał 11/15. Zmiany po sprawdzianie:
1. **Tolerancja krótkich zniknięć logo** przy wyznaczaniu `t_logo` (`_only_dips`, `max_dip` = 6 s).
2. **Okno wstecz liczone od początku narastania logo** (`logo_rise`).
3. **Pobieranie pełnych fragmentów wstecz** do `t_rise` − 15 s zamiast `t_logo` − 15 s.

### adskip_detect.py

```diff
--- zamrożony/adskip_detect.py
+++ obecny/adskip_detect.py
@@ -469,16 +469,50 @@
         return [ix[-1] + k * 2 ** q for q in range(self.par)]
 
 
+def _only_dips(kf, exit_, max_dip):
+    """Czy po pojawieniu się logo każde jego zniknięcie (ciąg klatek ≤ exit) trwa ≤ max_dip s.
+    Długość = od pierwszej klatki bez logo do następnej z logo; ciąg na końcu okna liczy się do
+    ostatniej klatki + 1 s (dłuższe przerwy za granicą wyklucza potwierdzenie planera)."""
+    j = 0
+    while j < len(kf):
+        if kf[j][1] > exit_:
+            j += 1
+            continue
+        k = j
+        while k < len(kf) and kf[k][1] <= exit_:
+            k += 1
+        end = kf[k][0] if k < len(kf) else kf[-1][0] + 1.0
+        if end - kf[j][0] > max_dip:
+            return False
+        j = k
+    return True
+
+
+def logo_rise(keyframes, t_logo, exit_):
+    """Początek narastania logo: najwcześniejsza klatka przed t_logo, od której do t_logo wszystkie
+    klatki są > exit. Belka TVN 24 wjeżdża ~3 s (wyniki 0,30 → 0,40), a przy masce z 16 klatek t_logo
+    wypada 2 s później niż przy pełnej; okno `before` liczone od t_logo gubiło wtedy czarną planszę."""
+    ts = [t for t, _ in keyframes]
+    i = ts.index(t_logo)
+    while i > 0 and keyframes[i - 1][1] > exit_:
+        i -= 1
+    return keyframes[i][0]
+
+
 def land(keyframes, enter, exit_, silence=(), black=(), before=15.0, after=0.5, default_back=1.5,
-         near=3.0, strong=1.0):
+         near=3.0, strong=1.0, max_dip=6.0):
     """Dokładny punkt startu w granicznym fragmencie.
 
     keyframes: [(czas, wynik)] rosnąco; silence/black: [(start, koniec)] w tej samej skali.
-    t_logo = pierwsza klatka kluczowa z logo (≥ enter), po której logo już nie znika (> exit).
+    t_logo = pierwsza klatka kluczowa z logo (≥ enter), po której logo znika najwyżej na max_dip s
+    naraz. Sprawdzian 5.12 (Nowa TV, Polsat Cafe, TVP 2): jasne błyski i jasna czołówka chowają logo
+    na 1–5 s; reguła „logo już nigdy nie znika” przesuwała start o 2–10 s w głąb czołówki.
+    Koszt: TVP 1 4.12 ląduje zaraz po planszy „Reklama”, 20 s przed czołówką Wiadomości, bo studio
+    i spot wizerunkowy TVP mają logo (strona bezpieczna: widz ogląda autopromocję kanału).
     Kandydaci: koniec ciszy/czerni
       - w [t_logo − near, t_logo + after] dowolnej długości,
-      - w [t_logo − before, t_logo − near) tylko trwającej ≥ strong s (plansza „reklama”, czerń
-        kończąca blok), bo krótka cisza 0,2–0,5 s to zwykle przerwa MIĘDZY spotami (TV4 5.12: cisza
+      - w [t_rise − before, t_logo − near) tylko trwającej ≥ strong s, t_rise = logo_rise()
+        (plansza „reklama”, czerń kończąca blok), bo krótka cisza 0,2–0,5 s to zwykle przerwa MIĘDZY spotami (TV4 5.12: cisza
         0,4 s 12 s przed logo, wylądowałoby w środku reklam).
     Ląduje na końcu OSTATNIEGO kandydata; bez kandydatów 1,5 s przed t_logo (lepiej pokazać 2 s
     końcówki planszy niż uciąć początek dialogu).
@@ -486,18 +520,19 @@
     „reklama” i czerń do +6,0 s (4,3 s), czołówka 12 s bez belki, belka od +18,5 s)."""
     t_logo = None
     for i, (t, s) in enumerate(keyframes):
-        if s >= enter and all(x > exit_ for _, x in keyframes[i:]):
+        if s >= enter and _only_dips(keyframes[i:], exit_, max_dip):
             t_logo = t
             break
     if t_logo is None:
         return None, None, "brak stabilnego logo w granicznym fragmencie"
+    t_rise = logo_rise(keyframes, t_logo, exit_)
     cands = []
     for s, e in list(silence) + list(black):
-        if s > t_logo + after or e < t_logo - before:
+        if s > t_logo + after or e < t_rise - before:
             continue
         if e >= t_logo - near or e - s >= strong:
             cands.append(e)
     if cands:
         x = max(min(e, t_logo + after) for e in cands)
-        return max(x, t_logo - before), t_logo, "koniec ciszy/czerni"
+        return max(x, t_rise - before), t_logo, "koniec ciszy/czerni"
     return t_logo - default_back, t_logo, "brak ciszy/czerni: %.1f s przed logo" % default_back
```

### prototype/adprobe.py

```diff
--- zamrożony/prototype/adprobe.py
+++ obecny/prototype/adprobe.py
@@ -137,10 +137,12 @@
     for i in sorted({ia, ib, *extra}):
         add(i)
     rows.sort(key=lambda r: r[0])
-    _, t_logo, _ = ad.land([(t, s) for t, s, _ in rows], thr["enter"], thr["exit"])
+    kf0 = [(t, s) for t, s, _ in rows]
+    _, t_logo, _ = ad.land(kf0, thr["enter"], thr["exit"])
     if t_logo is not None:
+        t_rise = ad.logo_rise(kf0, t_logo, thr["exit"])
         i = ia
-        while i > 0 and segs[i]["wall"] - S > t_logo - look_back:
+        while i > 0 and segs[i]["wall"] - S > t_rise - look_back:
             i -= 1
             add(i)
         rows.sort(key=lambda r: r[0])
```
