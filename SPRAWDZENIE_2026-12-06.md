# Sprawdzenie 6.12.2026: pełne fragmenty przy 6–8 naraz, nowy niezależny zbiór 96 programów, pozostałe eksperymenty

Ciąg dalszy `OPTYMALIZACJA_2026-12-06.md`. Wszystkie pomiary sieciowe są z serwera w chmurze, nie z Twojej sieci domowej ani z Android TV.

## Wynik w skrócie

| Pytanie | Odpowiedź |
|---|---|
| Ile trwa pobranie pełnych fragmentów granicy przy 6–8 naraz? | Fala 6 lub 8 pełnych fragmentów (~4,1 MB każdy): **1,57 s** (mediana), 1 fragment: 1,38 s. Przepustowość przy 8 naraz ~163 Mb/s, 0 błędów. Pobieranie na zapas nie spowalnia próbek. |
| Czy wcześniejsze czasy do wyniku były dobre? | **Były za optymistyczne.** Stary model liczył pełne fragmenty jako jedną falę po 1,33 s. Po poprawce (zmierzone fale, dwa etapy granicy) na 21 starych programach: 6 naraz z cięciem TS **4,8 s** średnio i 10/21 ≤ 5 s (wcześniej podawałem 4,4 s i 20/21). |
| Skuteczność na nowym, niezależnym zbiorze | **59/95 = 62 %** (95 % CI 52–71 %); przy starcie w oknie szukania 58/88 = 66 % (CI 56–75 %). **Nie 86 % i nie ≥ 90 %.** |
| Czy przewija w głąb programu (szkodzi)? | 9/95 = 9,5 % (7 z nich to 2–18 s, 1 to 59 s, 1 to 11 min na transmisji na żywo). W 27/95 = 28 % nie przewija albo zostawia część reklam (jak bez tej funkcji). |
| Czas do wyniku na nowym zbiorze (chmura) | 6 naraz: 5,6 s średnio (mediana 5,0 s, 47/95 ≤ 5 s); **8 naraz: 5,0 s** (mediana 4,2 s, 66/95 ≤ 5 s). |
| Pamięć przesunięcia M per kanał | **Nic nie daje** (rundy 3,75 → 3,79): starty na tym samym kanale różnią się o ~94 s (mediana rozrzutu). |
| Bez yadif (eksperyment 2) | **Ten sam wynik na 24/24 programach**, dekodowanie klatki 181 → 122 ms (mediana, −33 %). **Wdrożone** w `adskip_detect.py`. |
| Czerń + głośność (P11, eksperyment 3), przerwy w środku programu (eksperyment 4) | Nie zrobione, powód w sekcji 7. |

## 1. Pełne fragmenty granicy przy 1–8 naraz (`prototype/full_bench.py`)

Pomiar 6.12 u dostawcy: 6 kanałów (TVP 1, TVP 2, TVN 7, Polsat 2, TV Puls, TV 6), fragmenty losowane bez powtórzeń z całej listy catch-upu (~1500 na kanał), poza oknem startu i klatkami uczącymi (bez trafień w pamięć podręczną serwera), po 12 fal na każdą liczbę naraz, kolejność wariantów losowa. Fala = N pełnych fragmentów pobieranych równolegle, czas do ostatniego bajtu ostatniego z nich.

| Pełne fragmenty naraz | Mediana fali | p90 |
|---|---|---|
| 1 | 1,38 s | 1,48 s |
| 2 | 1,38 s | 1,48 s |
| 3 | 1,43 s | 1,52 s |
| 4 | 1,50 s | 1,53 s |
| 6 | 1,57 s | 1,74 s |
| 8 | 1,57 s | 1,67 s |

- Fale mieszane (próbki z cięciem TS + pełne fragmenty naraz, jak przy pobieraniu na zapas): mediana rundy próbek 0,98–1,06 s, czyli tyle co bez pełnych fragmentów. Pobieranie na zapas nie opóźnia szukania.
- Przepustowość przy 8 naraz: ~163 Mb/s. **W sieci domowej to pełne fragmenty decydują o czasie**: 8 × 4,1 MB to ~33 MB/s, więc przy 100 Mb/s fala 8 fragmentów trwa ≥ 3,2 s.
- Szczegóły: `results/full_bench_2026-12-06/` (`full_bench.log`, `full_bench.json`, `compare_measured_full.md`).

### Poprawiony model czasu (`replay.py`, `prototype/compare_opt.py`)

Czas = rundy próbek × zmierzona runda, a potem pełne fragmenty granicy, nie pobrane wcześniej na zapas, falami po `par`, w dwóch etapach (przedział granicy; fragmenty dobrane wstecz po znalezieniu logo). Fragment pobrany na zapas w rundzie r jest gotowy po (r − 1) × runda + fala tylu fragmentów, ile zamówiono w tej rundzie. Na końcu +0,3 s na analizę. Opcja `--bandwidth` ogranicza łącze. Wiersze „przed” są przeliczone tym samym modelem.

21 starych programów, chmura:

| Konfiguracja | Średnio | ≤ 5 s |
|---|---|---|
| przed (5.12): 4 naraz, 700 KB | 7,9 s | 0/21 |
| 4 naraz, cięcie TS | 6,0 s | 5/21 |
| 6 naraz, 700 KB | 5,4 s | 8/21 |
| 6 naraz, cięcie TS | 4,8 s (3,3–7,3) | 10/21 |
| 8 naraz, 700 KB | 4,7 s | 15/21 |
| **8 naraz, cięcie TS** | **4,2 s** | **16/21** |

Przy łączu 100 Mb/s: przed 8,0 s, 6 naraz z cięciem 5,0 s, 8 naraz 4,5 s. Przy 50 Mb/s: 9,0 / 5,9 / 5,7 s.

**Wniosek:** 8 naraz z cięciem TS jest teraz lepsze niż 6 (wcześniej rekomendowałem 6). Warunek jest ten sam: w sieci domowej i obok grającego ExoPlayera może wyjść inaczej.

## 2. Nowy niezależny zbiór (holdout 2): jak zrobiony

Reguła wyboru i kod zamrożone **przed** pobraniem czegokolwiek z tych programów (`prototype/holdout2_frozen.sha256`, 01:49 UTC).

- **Kanały:** 36, czyli 21 z poprzednich zbiorów i 15 nowych (Metro, Zoom TV, WP, Fokus TV, Super Polsat, TV Puls 2, Polsat Play, TVP Seriale, AXN, Comedy Central, Discovery, TLC, TVN Fabula, Polsat Sport 1, Eurosport 1).
- **Dni i pory:** 3, 4 i 5.12. Rano (7–12), popołudnie (12–18), wieczór (18–23), każda pora kanału z innego dnia.
- **Losowanie:** ze stałym ziarnem spośród programów 20–150 min z EPG, bez telezakupów i bez 21 programów z wcześniejszych zbiorów. 108 kandydatów, losowo 12 kanałów oddaje po jednym, zostaje **96 programów**.
- **Uruchomienie:** zamrożony detektor `prototype/frozen_holdout2/` (sha256 `adskip_detect.py` 50b224e2…, ten sam co po optymalizacji), 6 naraz, warianty 4 i 8, cięcie TS. Wyniki szły tylko do plików.
- **Prawda:** oznaczona ręcznie **na ślepo**, przed otwarciem wyników detektora:
  - podgląd pierwszych klatek fragmentów, potem gęste klatki co 0,5 s z pełnych fragmentów, z listą ciszy i czerni (`prototype/gt_sheet.py`);
  - etykiety z opisem w `prototype/ground_truth_holdout2.json`, sha256 zapisany 09:05 UTC, przed odczytem wyników.
- **Konwencja prawdy:** start to pierwsza klatka właściwego programu (czołówka albo treść). Przed nim są:
  - reklamy z planszami sponsorów;
  - plansze „Reklama” i „ogłoszenie nadawcy”;
  - zapowiedzi kanału;
  - plansze „za chwilę”. Te dostają `ok_from` w metryce łagodnej.

  Zmiana programu bez reklam ma `expect: "samo P"`.
- **Poza oceną:** 1 program, Metro 5.12 21:20. Archiwum dostawcy dla Metro zwraca dla każdego czasu tę samą, złą listę 6 fragmentów (sprzed ~10 h), więc ocenianych jest **95**.

## 3. Skuteczność na holdout 2 (`prototype/eval_holdout2.py`)

**Metryka ścisła** jak dotąd: błąd lądowania −5…+2 s; dla „samo P” brak przewijania (albo lądowanie ≤ 0,5 s). **Metryka łagodna** dodatkowo przyjmuje lądowanie od `ok_from` do start + 2 s. Na tym zbiorze nic nie zmienia.

| Wariant | Zbiór | n | Ściśle | 95 % CI | Przewija w głąb programu |
|---|---|---|---|---|---|
| 6 naraz | wszystkie | 95 | **59 (62,1 %)** | 52,1–71,2 % | 9 |
| 6 naraz | start w oknie −120…+480 s | 88 | 58 (65,9 %) | 55,5–75,0 % | 8 |
| 4 naraz | wszystkie | 95 | 59 (62,1 %) | 52,1–71,2 % | 8 |
| 8 naraz | wszystkie | 95 | 59 (62,1 %) | 52,1–71,2 % | 8 |

**Skutek dla widza** (6 naraz), względem odtwarzania od EPG bez tej funkcji:

| Skutek | Programy |
|---|---|
| poprawnie | 59 (62 %) |
| bez szkody: nie przewinął albo zostaje część reklam lub zapowiedzi | 27 (28 %) |
| szkodliwie: przewinął w głąb programu | 9 (9,5 %) |

Szkodliwe przypadki:
- TVN 24: +18 s;
- Polsat News: +8, +4 i +7 s;
- wPolsce: +4 i +10 s;
- TV Puls 2: +2 s;
- Polsat 2: +59 s;
- Eurosport, transmisja na żywo, która zaczęła się 8,5 min przed EPG: +686 s. Przy 4 i 8 naraz tu nie przewinął.

**Podział (6 naraz, ściśle):**

| Grupa | n | Ściśle |
|---|---|---|
| kanały ze starych zbiorów | 56 | 38 (68 %) |
| nowe kanały | 39 | 21 (54 %) |
| ogólne | 17 | 13 (76 %) |
| płatne rozrywkowe | 29 | 19 (66 %) |
| naziemne tematyczne | 28 | 17 (61 %) |
| informacyjne | 15 | 7 (47 %) |
| sportowe | 6 | 3 (50 %) |
| rano / popołudnie / wieczór | 30 / 33 / 32 | 53 / 61 / 72 % |
| reklamy przed startem | 76 | 49 (64 %) |
| bez reklam (zmiana programu, ciągła transmisja) | 10 | **10 (100 %)** |
| start poza oknem −120…+480 s | 6 | 0 |
| tylko zapowiedzi kanału | 3 | 0 |

Fałszywych przewinięć tam, gdzie nie ma reklam, nie było (10/10).

Pełne tabele (każdy program, każdy wariant): `results/holdout2_2026-12-06/ocena_holdout2.md` (`.json`). Wersje z łączem 100 i 50 Mb/s: `ocena_holdout2_100Mb.md`, `ocena_holdout2_50Mb.md`.

### Dlaczego 62 %, a nie 86 %

21 starych programów to głównie wieczór na dużych kanałach ogólnych. Na tych samych programach stroiłem algorytm, więc 86 % było zawyżone. Pierwszy zbiór odłożony (15 programów, kod zamrożony) dawał 73 %, z szerokim przedziałem. Nowy zbiór mierzy to samo dokładniej i obejmuje pory i kanały, na których założenie detektora („logo kanału = program, brak logo = reklama”) często nie działa.

## 4. Przyczyny 36 błędów (6 naraz; podział ręczny, po odczycie wyników)

| Przyczyna | Programy | Skutek | Gdzie |
|---|---|---|---|
| **Logo kanału widoczne na zapowiedziach przed programem.** Detektor bierze blok zapowiedzi za program („samo P”, „brak” albo lądowanie w zapowiedziach). | 16 (17 %) | bez szkody: zostają zapowiedzi lub reklamy | AXN ×3, WP ×2, Polsat Play ×2, Discovery ×2, Comedy Central ×2, TTV ×2, Super Polsat, Zoom TV, Eurosport (12 s za wcześnie) |
| **Czołówka programu bez logo kanału.** Logo pojawia się dopiero po kilku sekundach, a lądowanie jest przy logo. | 8 (8 %) | **szkodliwie**, ucina 2–59 s | TVN 24, Polsat News ×3, wPolsce ×2, Polsat 2, TV Puls 2 |
| **Start poza oknem szukania** (EPG − 120 s … EPG + 480 s) | 6 (6 %) | zwykle bez szkody; Eurosport przewinął 11 min w głąb transmisji | Polsat +772 s, Nowa TV −214 i +517 s, Republika +1925 s, Metro +485 s, Eurosport −509 s |
| Brak modelu logo (pusta maska) albo inne logo w transmisji | 3 | bez szkody | wPolsce (maska 0 px), Eurosport (maska 0 px), TVP 1 (mecz) |
| Krótki blok reklam w oknie (< 15 s albo 2 fragmenty) | 2 | bez szkody | Nowa TV, Polsat (start −50 s) |
| Niejednoznaczna prawda | 1 | | TVP 2 (świąteczna zapowiedź z prowadzącymi) |

**Wniosek.** Główne źródło błędów to zapowiedzi kanału z logo (17 %). To jest dokładnie przypadek, na który wcześniej odkładałem wykrywanie planszy końca przerwy („Reklama”, „TLC REKLAMA”, „wPolsce24 REKLAMA”, „polsat sport reklama”, TVP „Reklama”, AXN „Ostrzeżenie”) z warunkiem: „gdy na nowym zbiorze wyjdzie < 90 %”. Wyszło 62 %. Drugie źródło, szkodliwe, to czołówki bez logo na kanałach informacyjnych. Prosta polityka „bez ciszy i czerni: ląduj 10–15 s przed narastaniem logo zamiast 1,5 s” zamienia ucięcie programu na kilka sekund reklamy.

**Nie stroiłem algorytmu na tym zbiorze.** Każda poprawka zmierzona na holdout 2 nie byłaby już niezależnym wynikiem. Holdout 2 może teraz służyć jako zbiór roboczy, a poprawki trzeba potwierdzić na nowym zbiorze z innych dni (holdout 3).

## 5. Eksperyment 2: dekodowanie bez yadif

**Jak:** kopia zamrożonego kodu (`prototype/exp_noyadif/`), jedyna zmiana to `VF_KEY` bez yadif. Ten sam pełny przebieg (maska, planer, granica, 6 naraz, cięcie TS) na losowej próbce 24 programów holdout 2 (ziarno „2026:noyadif”, `prototype/exp_noyadif_selection.json`), wyniki w `prototype/out_noyadif/`.

| | Z yadif (zamrożony) | Bez yadif |
|---|---|---|
| Poprawnie (ściśle) | 17/24 | 17/24 |
| Ten sam stan i lądowanie co do 0,1 s | | **24/24** |
| Dekodowanie klatki, czysty pomiar: 36 fragmentów z 36 kanałów, 3 powtórzenia na przemian, jeden proces | mediana 181 ms (średnio 233 ms) | mediana **122 ms** (średnio 127 ms) |
| Dekodowanie w przebiegach (3 programy równolegle, zaszumione) | 140 ms | 124 ms |
| Różnica obrazu (luma 384×216, średnie \|Δ\| na piksel, skala 0–255) | | mediana 0,25, maks 7,6 |

**Wniosek:** yadif nic nie wnosi. Logo jest statyczne, a przeplot psuje tylko ruch. Kosztuje ~1/3 czasu dekodowania klatki. **Usunąłem go z `adskip_detect.py`**; 57 testów bez sieci przechodzi. Dla wersji na Androida to też prościej: pierwsza klatka kluczowa z MediaCodec bez usuwania przeplotu.

Możliwy dalszy krok, nie zrobiony: cięcie TS kończy się na trzecim PES, bo yadif potrzebował następnego pola. Bez yadif mogłoby wystarczyć mniej bajtów na próbkę. Przed zmianą trzeba to zmierzyć jak w sekcji 3c.

Tabela: `results/holdout2_2026-12-06/exp2_bez_yadif.md`, pomiar dekodowania: `exp2_dekodowanie.log`.

## 6. Pamięć przesunięcia M per kanał

Przesunięcie prawdziwego startu względem EPG na tym samym kanale (programy z reklamami, holdout 2):
- mediana rozrzutu (maks − min) to 94 s;
- tylko 6/30 kanałów mieści się w 30 s: TLC, TVN Turbo, TV Puls 2, Discovery, TV4, Polsat Play.

Odtworzenie planera z M liczonym bez sprawdzanego programu (mediana pozostałych programów kanału), 87 programów:
- 61 z tą samą granicą: rundy 3,75 → 3,79, czas 5,47 → 5,56 s (6 naraz);
- 26 zmieniło wynik planera, w obie strony.

**Wniosek:** M per kanał nie skraca czasu, bo planer już zaczyna od EPG z krokiem 20 s, a rozrzut startów jest większy. **Nie wdrażam.** Skrypt `prototype/m_channel_loo.py`, wynik `results/holdout2_2026-12-06/m_per_kanal.log`.

## 7. Czego nie zrobiłem i dlaczego

- **P11 / eksperyment 3 (czerń + głośność).** Poprawia tylko wybór punktu lądowania przy długiej czerni. W holdout 2 żaden błąd nie wynika z czerni, więc nie zmieniłby wyniku.
- **Eksperyment 4 (przerwy w środku programu).** To osobna funkcja (pomijanie przerw w trakcie oglądania), a nie start programu. Najpierw trzeba poprawić wykrywanie końca przerwy (sekcja 4), bo w środku programu działa ta sama reguła logo.
- **Sieć domowa i Android TV:** nadal tylko chmura.

## 8. Co dalej (propozycja)

1. **Plansza końca przerwy jako drugi sygnał** (szablon per kanał, uczony z klatek, które planer i tak pobiera). Mierzony na holdout 2 jako zbiorze roboczym. Cel: przyczyna nr 1, czyli 16 programów.
2. **Bezpieczniejsze lądowanie bez ciszy i czerni:** 10–15 s przed narastaniem logo. Cel: przyczyna nr 2, czyli 8 szkodliwych.
3. **Szersze okno** (np. EPG − 300 … + 900 s) z ostrożnością przy transmisjach na żywo. Cel: 6 programów. Koszt: więcej rund.
4. **Holdout 3** (≥ 80 programów z 8–10.12, kod zamrożony) jako niezależne potwierdzenie.

## 9. Jak powtórzyć

```bash
cd prototype
python3 -I eval_holdout2.py --list                    # tabela skuteczności i czasu (chmura)
python3 -I eval_holdout2.py --bandwidth 100           # łącze 100 Mb/s
python3 -I exp_noyadif_compare.py                     # eksperyment 2 (wyniki)
python3 -I exp_noyadif_decode_bench.py out_holdout2    # eksperyment 2 (czas dekodowania; potrzebne pełne fragmenty w pamięci podręcznej)
python3 -I compare_opt.py                             # 21 starych programów, poprawiony model czasu
python3 -I m_channel_loo.py                           # M per kanał
# z siecią (playlista z tokenem tylko w pliku lokalnym):
python3 -I full_bench.py pl.m3u8 --programs holdout_selection.json --reps 2 --json fb.json
python3 -I holdout2_select.py 3.1.xml.gz pl.m3u8      # wybór holdout 2 (EPG z nagłówka playlisty)
python3 -I run_holdout2.py pl.m3u8 --jobs 3           # zamrożony detektor na 96 programach
python3 -I gt_sheet.py overview --channel "PL: TVN" --epg "2026-12-03 10:30" --fetch pl.m3u8   # arkusz do oznaczania
python3 -I gt_sheet.py dense pl.m3u8 --channel "PL: TVN" --epg "2026-12-03 10:30" --range=30:45
```

Programy z 3.12 znikną z catch-upu około 10.12. Ocena bez sieci (`eval_holdout2.py`) działa na zapisanych `wyniki.json`, które są w paczce.
