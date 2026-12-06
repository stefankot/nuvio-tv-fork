# Handoff: pomijanie reklam w catch-upie IPTV (polskie kanały), stan na 6.12.2026 (wieczór)

> **Wdrożenie w aplikacji Nuvio:** paczka [`handoff_nuvio/`](handoff_nuvio/HANDOFF_NUVIO.md): specyfikacja v2.1,
> plan integracji, dekodowanie na Androidzie, fixtures 120 programów z kontrolą 120/120, prompt dla modelu.
>
> **Najnowsze (6.12 wieczór): AdSkip v2 i ślepy holdout 3**, szczegóły w `ADSKIP_V2_2026-12-06.md`.
>
> Wdrożone rekomendacje #1–#7 z analizy zewnętrznej (`docs/analiza_zewnetrzna_v2/`).
> - **Holdout 2 (zbiór roboczy):** v2 trafia w 72,6% (v1: 62,1%).
> - **Ślepy holdout 3** (120 programów, 40 kanałów, 1, 2 i 6.12): v2 trafia w **53,3%** (v1: 55,8%), szkodliwych jest **14,2%** (v1: 8,3%). v2 nie jest lepsze od v1.
> - **Przyczyna:** leniwa granica #4 (9 z 13 pogorszeń) i krótkie bloki LOW.
> - **v2.1** (te dwie zmiany wycofane; domyślna w kodzie): 54,2% trafień, 5,8% szkodliwych. Wybrana po obejrzeniu holdoutu 3, więc to nie jest wynik ślepy.
> - **Cel < 2% szkodliwych:** nieosiągnięty.
>
> Sekcje poniżej opisują stan sprzed v2 (holdout 2).

## Cel

Przy włączeniu programu z catch-upu aplikacja ma przeskoczyć reklamy przed jego początkiem (programy zaczynają się zwykle 0,5–4 min po godzinie z EPG) i nie uciąć początku programu. Docelowo w OwnTV Core (Android TV, playlista ~55 000 kanałów). Szczegółowe zadanie dla modelu na Macu: `PROMPT.md`. Zacznij od niego, ten plik to tylko streszczenie.

## Stan

- **Dostawca** (hls.gd, sekcja 2 w `PROMPT.md`): lista catch-upu od razu cała (~3 h, z czasem ściennym), fragmenty 6,2–6,6 s, brak znaczników reklam, brak Range. Tryb A: próbkowanie pierwszych klatek kluczowych wybranych fragmentów, 4 zapytania naraz.
- **Algorytm** (sekcja 4 w `PROMPT.md`, kod `adskip_detect.py`):
  1. Maska oprawy kanału z 16–30 klatek z całej listy.
  2. Planer startu jako czysta maszyna stanów, w indeksach fragmentów.
  3. Dokładna granica z pełnych fragmentów granicznych: pojawienie się logo plus cisza i czerń.
- **Sprawdzony na 21 programach z 21 kanałów** (4–5.12.2026): 6 strojących (sekcja 3a) i 15 nowych kanałów, na kodzie zamrożonym przed testem (sekcja 3b).
- **Zoptymalizowany 6.12** według zewnętrznej analizy (P1–P10, sekcja 3c i `OPTYMALIZACJA_2026-12-06.md`): te same lądowania, krótszy czas do wyniku, odporność na utracone próbki, ~40× tańszy wynik klatki.
- **Sprawdzony 6.12 na nowym, niezależnym zbiorze 95 programów z 36 kanałów** (holdout 2, sekcja 3d i `SPRAWDZENIE_2026-12-06.md`): **62%**, nie 86%. Zmierzone też pełne fragmenty przy 6–8 naraz (poprawiony model czasu), M per kanał (bez zysku) i dekodowanie bez yadif (wdrożone).

## Skuteczność

**Wynik niezależny: holdout 2** (6.12; 95 programów, 36 kanałów, 3–5.12, rano/popołudnie/wieczór; wybór i kod zamrożone przed przebiegiem, prawda oznaczona na ślepo):

| Miara (6 naraz, cięcie TS) | Wynik | 95% CI |
|---|---|---|
| Ściśle: błąd −5…+2 s albo brak przewijania tam, gdzie nie ma reklam | 59/95 = **62%** | 52–71% |
| To samo, gdy start jest w oknie szukania EPG −120…+480 s | 58/88 = 66% | 56–75% |
| Przewija w głąb programu (szkodzi) | 9/95 = **9,5%** | |
| Nie przewija albo zostawia część reklam lub zapowiedzi (jak bez funkcji) | 27/95 = 28% | |
| Programy bez reklam: nie przewinął (poprawnie) | 10/10 | |

4 i 8 naraz dają tę samą skuteczność (62%).

**Przyczyny błędów:**
- logo kanału widoczne na zapowiedziach przed programem: 16;
- czołówka bez logo, przez co ucina 2–59 s: 8, głównie kanały informacyjne;
- start poza oknem szukania: 6;
- brak modelu logo: 3;
- krótki blok: 2;
- niejednoznaczna prawda: 1.

Szczegóły w `SPRAWDZENIE_2026-12-06.md`, sekcje 3–4.

Wcześniejsze liczby są zawyżone przez strojenie:
- 21 programów, na których stroiłem: 18/21 = 86%;
- pierwszy odłożony zbiór (15 programów): 11/15 = 73%.

**Czas do wyniku** (rundy z przebiegu × czas rundy zmierzony u dostawcy; pełne fragmenty granicy falami zmierzonymi 6.12, model w `replay.py`; z serwera w chmurze):

| Konfiguracja | 95 programów holdout 2: średnio (≤ 5 s) | 21 starych: średnio (≤ 5 s) |
|---|---|---|
| przed (5.12): 4 naraz, 700 KB | | 7,9 s (0/21) |
| 4 naraz, cięcie TS | 6,6 s | 6,0 s (5/21) |
| 6 naraz, cięcie TS | 5,6 s (47/95) | 4,8 s (10/21) |
| **8 naraz, cięcie TS** | **5,0 s (66/95)** | **4,2 s (16/21)** |
| 8 naraz, łącze 100 Mb/s | 5,3 s | 4,5 s |
| 8 naraz, łącze 50 Mb/s | 6,3 s | 5,7 s |

**Poprawka:** wcześniej podawałem dla 6 naraz 4,4 s i 20/21. Stary model zakładał, że pełne fragmenty granicy pobierają się w jednej fali po 1,33 s.
- Zmierzona fala 6–8 pełnych fragmentów (~4,1 MB każdy) trwa 1,57 s.
- Granica bywa pobierana w dwóch etapach.

W sieci domowej obok grającego ExoPlayera nadal niezmierzone.

## Kluczowe decyzje

- **≥ 90% programów wystarcza: nie komplikuj algorytmu dalej** (decyzja z 5.12). Warunek był taki: wykrywanie planszy końca przerwy (OCR albo szablon) wdrażaj tylko wtedy, gdy na nowym zbiorze wyjdzie < 90%. **Na holdout 2 wyszło 62%, więc warunek jest spełniony** (sekcja 8 `SPRAWDZENIE_2026-12-06.md`).
- **Holdout 2 i holdout 3 są teraz zbiorami roboczymi** (holdout 3 użyty 6.12 do diagnozy v2 i wyboru v2.1). Kolejny ślepy wynik wymaga holdoutu 4 (inne dni, kod i etykiety zamrożone przed przebiegiem).
- **v2.1 (6.12):** leniwa granica #4 wycofana (granica zawsze do t_rise − 15 s jak v1); bloki 10–15 s odrzucane jak v1, a nie przyjmowane jako LOW. Zostają: maska narożna i bramka migotania (#1), profile i pamięć plansz (#2), lądowanie NEWS_BAR (#3, jedyna zmiana skuteczna na obu zbiorach), okno do +900 s (#5), HIGH/LOW (#6). n_pes=1 odrzucone (dekoduje 146/400).
- **Przy wątpliwości lepiej nie przewinąć albo wylądować za wcześnie niż uciąć program** (asymetryczny margines −5…+2 s).
- **Maska z całej listy, nie z jednego programu**, bo inaczej łapie napisy programu. Zimny start: 16 klatek.
- **Planer:**
  - 8 zapytań naraz (6.12, po pomiarze pełnych fragmentów); 6 albo 4, jeśli w sieci domowej 8 naraz psuje odtwarzanie albo podnosi TTFB;
  - próbka czytana strumieniowo tylko do końca pierwszej klatki kluczowej (`prototype/ts_cut.py`), bezpiecznik 700 KB;
  - nieudana próbka: jedno ponowienie, potem `None` (nieznany, nie reklama) i pytanie o obu sąsiadów;
  - pełne fragmenty granicy pobierane na zapas w wolnych slotach fali;
  - krok co 3 fragmenty;
  - okno szukania od EPG − 120 s do EPG + 480 s (przy samym P do przodu najwyżej do EPG + 180 s);
  - minimalny blok reklam 15 s;
  - potwierdzenie programu: 60 s danych za przejściem, w tym ≥ 80% próbek z logo.
- **Klatka bez yadif** (6.12): ten sam wynik na 24/24 programach, dekodowanie o ~1/3 szybsze.
- **Granica:** logo może zniknąć na ≤ 6 s (błyski w czołówce). Cisza lub czerń jest kandydatem na punkt lądowania, gdy kończy się w ciągu 3 s przed logo albo trwa ≥ 1 s w oknie 15 s przed początkiem narastania logo.

## Zawartość paczki

| Ścieżka | Co to jest |
|---|---|
| `PROMPT.md` | pełne zadanie i wszystkie wyniki (sekcje 2, 3a, 3b, 3c, 4) |
| `OPTYMALIZACJA_2026-12-06.md` | optymalizacja z 6.12: co zmienione, pomiary, porównanie przed/po |
| `SPRAWDZENIE_2026-12-06.md` | sprawdzenie z 6.12: pełne fragmenty przy 6–8 naraz, holdout 2 (95 programów), M per kanał, bez yadif |
| `replay.py`, `data/adskip_data_21.json` | odtwarzanie planera i lądowania bez sieci na zapisanych danych 21 programów |
| `README.md` | opis plików i uruchamiania |
| `adskip_detect.py` | wspólny detektor: maska, wynik, progi, `StartPlanner`, `land()` |
| `catchup_probe.py` | pomiar dostawcy (etap 1) |
| `prototype/adprobe.py` | pełny przebieg dla jednego programu (pobiera klatki, uczy maskę, planer, granica); `--par`, `--ts-cut` |
| `prototype/ts_cut.py` | strumieniowe cięcie fragmentu TS po pierwszej klatce kluczowej |
| `prototype/par_bench.py`, `idr_size.py`, `fail_sim.py`, `compare_opt.py`, `ncc_check.py` | pomiary i porównania z 6.12 (opis w `README.md`) |
| `prototype/before_opt/` | kod sprzed optymalizacji (do porównań) |
| `prototype/evaluate.py` | metryki z wyników |
| `prototype/test_adskip.py` | 60 testów bez sieci (planer, lądowanie, parser ciszy, wynik klatki, regresje P1–P9, PROMO v2) |
| `prototype/cold_test.py` | ile klatek uczących na zimny start |
| `prototype/ground_truth*.json`, `holdout_selection.json` | prawdziwe starty i wybór programów |
| `prototype/frozen_holdout/`, `holdout_frozen.sha256` | kod zamrożony przed sprawdzianem na 15 kanałach |
| `prototype/out_fix/` | wyniki po poprawkach z 5.12 (przed optymalizacją), wszystkie 21 programów (`wyniki.json`, arkusze klatek, maska) |
| `prototype/out_opt/` | te same 21 programów po optymalizacji 6.12, przy 4, 6 i 8 naraz |
| `results/opt_2026-12-06/` | surowe wyniki pomiarów z 6.12 (dostawca, cięcie TS, Monte Carlo, testy) |
| `prototype/holdout2_select.py`, `holdout2_selection.json`, `holdout2_frozen.sha256`, `frozen_holdout2/`, `run_holdout2.py` | holdout 2: reguła wyboru, wybór 96 programów, zamrożony kod, przebieg |
| `prototype/gt_sheet.py`, `ground_truth_holdout2.json` | arkusze klatek do oznaczania na ślepo, prawdziwe starty 95 programów (z opisem) |
| `prototype/eval_holdout2.py`, `prototype/out_holdout2/` | ocena holdout 2 (skuteczność, CI, skutek dla widza, podziały, czas), `wyniki.json` każdego programu |
| `prototype/full_bench.py`, `results/full_bench_2026-12-06/` | pełne fragmenty przy 1–8 naraz i fale mieszane |
| `prototype/exp_noyadif/`, `run_exp.py`, `exp_noyadif_*.py`, `out_noyadif/` | eksperyment 2 (bez yadif) |
| `results/holdout2_2026-12-06/` | tabele ocen holdout 2 (chmura, 100 i 50 Mb/s), eksperyment 2 |
| `prototype/out_holdout/`, `prototype/out/` | `wyniki.json` z przebiegu zamrożonego i ze strojenia (27 wariantów) |
| `results/catchup_report.json`, `results.log` | pomiar dostawcy z 5.12 (tokeny zamienione na `<UKRYTE>`) |
| `.env.example`, `.gitignore` | wzór pliku z linkiem do playlisty |
| `ADSKIP_V2_2026-12-06.md`, `docs/analiza_zewnetrzna_v2/` | AdSkip v2: rekomendacje, wdrożenie, ślepy holdout 3, v2.1 |
| `prototype/adprobe_v2.py`, `run_v2.py`, `bumper_ocr.py`, `bumper_memory.py`, `pamiec_kanalow.json` | v2.1 (domyślnie) / v2 (`--lazy-boundary --short-low`), pamięć kanałów |
| `prototype/frozen_v2/`, `frozen_v2.sha256` | v2 zamrożone przed holdoutem 3 |
| `prototype/holdout3_select.py`, `holdout3_selection.json`, `ground_truth_holdout3.json` (+ `.sha256`) | holdout 3: reguła wyboru, 120 programów, prawda oznaczona na ślepo |
| `prototype/eval_v2.py`, `compare_v2.py`, `mechanisms_v2.py`, `roznice_v1_v2.py`, `exp_npes1.py` | ocena v1 vs v2, porównania, test n_pes=1 |
| `prototype/out_v2_h2*/`, `out_v21*_h2/`, `out_holdout3/`, `out_v2_h3/`, `out_v21*_h3/` | wyniki programów v1/v2/v2.1 na obu zbiorach |
| `results/v2_2026-12-06/` | tabele ocen v2 (chmura, 100 i 50 Mb/s), ablacje, test n_pes=1 |

W paczce nie ma pamięci podręcznej klatek i fragmentów (~1 GB). `adprobe.py` pobierze je ponownie. Programy z 1.12 znikną z catch-upu około 8.12, z 2.12 około 9.12, z 3.12 około 10.12, z 4.12 około 11.12, a z 5.12 i 6.12 około 12–13.12. Po tych datach starego zbioru nie da się już przeliczyć od zera; zostają `wyniki.json`.

## Jak zacząć (Mac)

```
brew install python ffmpeg
pip3 install numpy pillow
cp .env.example .env   # wpisz PLAYLIST_URL
python3 -I prototype/test_adskip.py                                              # oczekiwane: WSZYSTKO OK (60)
python3 -I prototype/eval_holdout2.py                                            # holdout 2, bez sieci
python3 -I replay.py data/adskip_data_21.json --par 4,6,8                        # bez sieci
python3 -I prototype/evaluate.py prototype/out_opt prototype/ground_truth_all.json

# nowy przebieg (adprobe.py czyta playlistę z pliku; plik ma tokeny, jest w .gitignore)
set -a; source .env; set +a
curl -s "$PLAYLIST_URL" -o pl.m3u8
python3 -I prototype/adprobe.py pl.m3u8 --channel "PL: TVN" --epg-start "2026-12-04 17:55" \
  --duration 65 --quick --par 8 --ts-cut --out prototype/out_mac --gt prototype/ground_truth_all.json
python3 -I prototype/par_bench.py pl.m3u8 --programs prototype/holdout_selection.json   # 4/6/8 naraz w mojej sieci
```

`--epg-start` podajesz w czasie polskim (domyślne `--tz Europe/Warsaw`). Pliki `ground_truth*.json` mają czasy względem startu z EPG. Godziny EPG w UTC są w `holdout_selection.json` i w sekcji 3a.

## Następne kroki

**Po v2 (6.12 wieczór):** kroki 1–4 z listy poniżej zostały zrobione w v2: plansze (#2), lądowanie NEWS_BAR (#3), okno do +900 s (#5) i holdout 3 (#7). Na ślepym zbiorze nie dały poprawy, poza NEWS_BAR. Propozycje w `ADSKIP_V2_2026-12-06.md`, sekcja 4:
- cache startów (wzorzec SponsorBlock);
- tryb „tylko przycisk”;
- holdout 4 przed podaniem wyniku v2.1.

Kroki 5–7 nadal aktualne. Pierwotna lista (według `SPRAWDZENIE_2026-12-06.md`, sekcja 8):

1. **Plansza końca przerwy jako drugi sygnał.** Szablon per kanał albo OCR planszy „Reklama”, „ogłoszenie nadawcy” i podobnych. Cel: 16 programów, w których logo jest na zapowiedziach.
2. **Bezpieczniejsze lądowanie bez ciszy i czerni.** Ląduj 10–15 s przed narastaniem logo. Cel: 8 ucięć czołówek, głównie na kanałach informacyjnych.
3. **Szersze okno szukania**, np. EPG −300…+900 s, z ostrożnością przy transmisjach na żywo.
4. **Holdout 3.** Co najmniej 80 programów z innych dni, kod zamrożony przed przebiegiem. To będzie jedyny uczciwy wynik po poprawkach.
5. **Pomiar w mojej sieci i na Android TV** obok grającego ExoPlayera: `prototype/par_bench.py` i `prototype/full_bench.py`. Wybierz najwyższe `par`, przy którym TTFB rośnie o mniej niż 15% i nie ma błędów ani zacięć.
6. Przerwy w środku programu: jeszcze nietestowane.
7. `adskip-core` w Kotlinie i miejsca podpięcia w OwnTV Core (sekcja 8 `PROMPT.md`).

Pamięć przesunięcia M per kanał sprawdzona 6.12: nie skraca czasu. Nie wdrażaj.

## Bezpieczeństwo

Link do playlisty zawiera token: trzymaj go tylko w `.env` (jest w `.gitignore`) i nie wpisuj do plików, raportów ani commitów. W raportach zamieniaj tokeny na `<UKRYTE>`.
