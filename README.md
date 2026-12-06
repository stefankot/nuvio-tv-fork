# Pomijanie reklam przed programem w catch-upie IPTV (polskie kanały)

Detektor dla aplikacji IPTV na Android TV. Przy włączeniu programu z catch-upu przeskakuje reklamy, zapowiedzi i plansze przed właściwym początkiem programu, nie ucinając jego początku. Prototyp jest w Pythonie, docelowo Kotlin.

**Stan na 6.12.2026 (wieczór):** wdrożone rekomendacje AdSkip v2 (#1–#7). Na ślepym holdoucie 3 (120 programów, 40 kanałów, inne dni) v2 trafia w **53%** (v1: 56%) i częściej przewija w głąb programu (14% wobec 8%). Wersja v2.1 (wycofana leniwa granica #4 i krótkie bloki LOW): 54% trafień i 6% szkodliwych, ale wybrana po obejrzeniu holdoutu 3. Szczegóły: [`ADSKIP_V2_2026-12-06.md`](ADSKIP_V2_2026-12-06.md). Wcześniej: holdout 2, 62% ([`SPRAWDZENIE_2026-12-06.md`](SPRAWDZENIE_2026-12-06.md)).

## Od czego zacząć

| Dla kogo | Plik |
|---|---|
| **Wdrożenie w Nuvio (model AI / programista)** | [`handoff_nuvio/HANDOFF_NUVIO.md`](handoff_nuvio/HANDOFF_NUVIO.md): specyfikacja v2.1, plan integracji z forkiem Nuvio, dekodowanie na Androidzie, złote dane testowe (120 programów), gotowy prompt |
| Model AI (np. Gemini) | [`gemini/00_START_TUTAJ.txt`](gemini/00_START_TUTAJ.txt): cel, ograniczenia, przyczyny błędów, pytania do analizy, mapa plików |
| Szybki przegląd | [`HANDOFF.md`](HANDOFF.md) |
| Pełne zadanie i historia wyników | [`PROMPT.md`](PROMPT.md) |
| **AdSkip v2 i ślepy holdout 3 (najnowsze)** | [`ADSKIP_V2_2026-12-06.md`](ADSKIP_V2_2026-12-06.md); tabele w `results/v2_2026-12-06/` |
| Rekomendacje v2 (analiza zewnętrzna) | [`docs/analiza_zewnetrzna_v2/`](docs/analiza_zewnetrzna_v2/) |
| Sprawdzenie na holdoucie 2 | [`SPRAWDZENIE_2026-12-06.md`](SPRAWDZENIE_2026-12-06.md) |
| Optymalizacja z 6.12 | [`OPTYMALIZACJA_2026-12-06.md`](OPTYMALIZACJA_2026-12-06.md) |
| Zewnętrzna analiza architektury | [`docs/analiza_zewnetrzna/`](docs/analiza_zewnetrzna/) |

## Zawartość

- `adskip_detect.py`: detektor (maska logo, wynik klatki, planer `StartPlanner`, lądowanie `land()`).
- `replay.py`: odtwarzanie planera bez sieci.
- `catchup_probe.py`: pomiar dostawcy.
- `prototype/`:
  - prototyp, ocena, testy i pomiary;
  - zbiory testowe z prawdziwymi startami (`ground_truth*.json`);
  - wyniki każdego programu (`out*/…/wyniki.json`, maski logo, logi).
- `results/`: tabele ocen i pomiarów.
- `gemini/`: wszystko w 9 plikach do czytania przez model (8 × tekst i PDF z klatkami 36 błędnych programów).
- `gemini_pelna/`: tekst wszystkich ~900 plików projektu w 5 plikach, ze spisem w `00_START_TUTAJ.txt`.

Nie ma tu:
- arkuszy klatek JPG (~200 MB) i paczek ZIP;
- pamięci podręcznej fragmentów wideo;
- adresów strumieni z tokenami.

## Test dostawcy (`catchup_probe.py`)

Skrypt `catchup_probe.py` sprawdza u Twojego dostawcy IPTV, którą metodę wykrywania reklam da się zastosować. Mierzy:
- format catch-upu,
- prędkość buforowania,
- pobieranie równoległe i kilka sesji naraz,
- obsługę Range i odstęp klatek kluczowych.

Z opcją `--frames` robi też pierwszy test maski oprawy kanału na prawdziwych klatkach. Do tego obok skryptu musi leżeć `adskip_detect.py` (wspólny detektor).

### Instalacja

| System | Polecenia |
|---|---|
| Windows | `winget install Python.Python.3.12` i `winget install Gyan.FFmpeg`, potem `py -m pip install numpy pillow` |
| macOS | `brew install python ffmpeg`, potem `pip3 install numpy pillow` |
| Linux | `sudo apt install python3 python3-pip ffmpeg`, potem `pip3 install numpy pillow` |

### Uruchomienie

Uruchom na komputerze w tej samej sieci co telewizor:

```
python catchup_probe.py "LINK_DO_PLAYLISTY" --epg "https://epg.team/1.1.xml.tar.gz" --channels "TVN,Polsat,TVN24,Polsat News" --frames
```

Playlistę czyta strumieniowo, więc działa też przy 55 000 kanałów. Z tej samej nazwy wybiera kanał z polskiej grupy (albo z prefiksem `PL:`) z `tvg-id` i najdłuższym catch-upem.

- `--channels`: nazwy kanałów z playlisty, po przecinku. Weź co najmniej jeden zwykły i jeden informacyjny.
- `--at "2026-12-04 20:00"`: testuje programy trwające o tej godzinie (czas lokalny), zamiast wyboru automatycznego (program sprzed około doby).
- `--max-parallel 2`: jeśli dostawca ma ścisły limit połączeń, ogranicza test równoległy do 2.
- `--no-sessions`: pomija test kilku sesji naraz, gdybyś nie chciał ryzykować wyrzucenia z konta.

Jeden kanał to 2–4 minuty i zwykle 50–150 MB. Na kanał przypada też 45 s, w których odtwarzanie i druga sesja działają równocześnie. Na czas testu wyłącz IPTV na telewizorze, bo inaczej wyniki testu kilku sesji będą fałszywe.

### Co odesłać

Z folderu `catchup_test/`:
- `catchup_report.json`: tokeny, loginy i hasła z linków są w nim zamienione na `<UKRYTE>`. Mimo to przejrzyj go przed wysłaniem.
- `klatki_*/maska.png` i `klatki_*/timeline.csv` dla każdego kanału.
- Opcjonalnie kilka klatek `start_*.jpg` z okolic, gdzie skrypt wskazał początek programu.

### Prototyp i testy (folder `prototype/`)

Wszystko poniżej uruchamiaj przez `python3 -I`.

**Przebieg na prawdziwych danych**
- `adprobe.py` (v4): dla jednego programu pobiera klatki z okna startu, uczy maskę, uruchamia planer i ustala dokładną granicę. Wyniki zapisuje w `<out>/<kanał>_<data>/` (`wyniki.json`, arkusze klatek). Prawdziwe starty bierze z `--gt`.
  - `--quick`: maska ciepła (30 klatek) i zimna (16).
  - `--par 4 --extra-par 6,8`: równoległość planera.
  - `--ts-cut`: próbka tylko do końca pierwszej klatki kluczowej.
  - `--no-spec`: bez pobierania pełnych fragmentów granicy na zapas.
- `evaluate.py out ground_truth_all.json [--variants …]`: zbiorcze metryki (błąd lądowania, próbki, rundy, szacowany czas) dla wszystkich wariantów w wynikach.

**Bez sieci, na zapisanych danych** (`../data/adskip_data_21.json`)
- `../replay.py ../data/adskip_data_21.json --par 4,6,8 [--no-spec] [--probe-s 1.07]`: planer i lądowanie dla 21 programów.
- `compare_opt.py`: tabela przed/po optymalizacji 6.12 ze zmierzonym czasem rundy.
- `fail_sim.py`: Monte Carlo utraty próbek, kod przed (`before_opt/`) kontra po.
- `ncc_check.py out_fix`: czy nowy wynik klatki (ROI-NCC) jest taki jak stary i ile szybciej.
- `idr_size.py out_opt`: ile bajtów wystarcza do zdekodowania pierwszej klatki kluczowej.
- `test_adskip.py`: testy planera, lądowania, parsera ciszy i wyniku klatki, w tym testy regresji poprawek z 6.12. Bez sieci i bez ffmpeg.

**Pomiar u dostawcy**
- `par_bench.py`: czas rundy przy 4/6/8 zapytaniach naraz, dla 700 KB i dla cięcia TS.
- `full_bench.py`: pełne fragmenty granicy przy 1–8 naraz oraz fale mieszane (próbki z pełnymi fragmentami).

**Holdout 2** (6.12, 95 programów z 36 kanałów)
- `holdout2_select.py`: reguła wyboru (EPG, stałe ziarno). Wynik w `holdout2_selection.json`, sumy kodu i prawdy w `holdout2_frozen.sha256`.
- `run_holdout2.py`: zamrożony detektor (`frozen_holdout2/`) na wszystkich programach. Wyniki w `out_holdout2/`.
- `gt_sheet.py overview|dense`: arkusze klatek z ciszą i czernią do oznaczania prawdy na ślepo.
- `ground_truth_holdout2.json`: prawdziwe starty z opisem.
- `eval_holdout2.py [--bandwidth 100] [--list] [--md plik] [--json plik]`: skuteczność ze 95% CI, skutek dla widza, podziały, przyczyny błędów, czas przy 4/6/8 naraz. Działa bez sieci.
- Eksperyment 2 (bez yadif):
  - `exp_noyadif/`: kopia zamrożonego kodu, a w niej `VF_KEY` bez yadif;
  - `run_exp.py`: uruchomienie z `ADPROBE_DIR=exp_noyadif`;
  - `exp_noyadif_selection.json`: wybór programów;
  - `exp_noyadif_compare.py`: porównanie wyników;
  - `exp_noyadif_decode_bench.py`: pomiar czasu dekodowania.
- `m_channel_loo.py`: pamięć przesunięcia M per kanał. Planer odtwarzany z M liczonym z pozostałych programów kanału.
- `gemini_pack.py`: paczka do Gemini Deep Research (`handoff/adskip_gemini_2026-12-06.zip`). 9 plików, płasko: tekst UTF-8 i PDF z klatkami błędów, bo ZIP dla Gemini może mieć najwyżej 10 plików.
- `gemini_pack_full.py`: pełna paczka do Gemini (`handoff/adskip_gemini_pelna_2026-12-06.zip`). Cała treść ~900 plików z paczki sprawdzenia w 8 plikach: 5 × tekst i 3 × PDF z klatkami. Spis w `00` pokazuje, gdzie trafił każdy plik.

**AdSkip v2 i holdout 3** (6.12 wieczór, opis w `../ADSKIP_V2_2026-12-06.md`)
- `adprobe_v2.py`: v2.1 dla jednego programu (profile kanału, maska narożna, bramka migotania, sprawdzenie zapowiedzi PROMO, lądowanie NEWS_BAR, okno do +900 s, pewność HIGH/LOW). `--lazy-boundary --short-low` przywraca zamrożone v2.
- `run_v2.py`: wszystkie programy pliku wyboru (`--memory pamiec_kanalow.json`).
- `bumper_ocr.py` → `bumper_memory.py`: pamięć kanałów (OCR plansz, dHash + NCC, flaga PROMO) z innych programów kanału, wynik w `pamiec_kanalow.json`.
- `eval_v2.py`: ocena v1 vs v2 (CI, szkodliwe, HIGH/LOW, licencja, profil, czas przy 4/6/8 naraz i `--bandwidth`).
- `compare_v2.py`, `mechanisms_v2.py`, `roznice_v1_v2.py`: tabela v1 → v2 → v2.1, wpływ poszczególnych mechanizmów, lista różnic.
- `exp_npes1.py`: test n_pes=1 (#4; nie wdrożony).
- `holdout3_select.py`, `holdout3_selection.json` (+ `.sha256`), `ground_truth_holdout3.json` (+ `.sha256`): holdout 3. `prefetch.py`: pobranie jego klatek przed oznaczaniem, bez uruchamiania detektora.
- `frozen_v2/` + `frozen_v2.sha256`: v2 zamrożone przed holdoutem 3.

**Moduły**
- `ts_cut.py`: strumieniowe cięcie fragmentu TS po pierwszej klatce kluczowej.
- `cold_test.py`: ile klatek uczących wystarcza na zimny start.

**Zbiory**
- `ground_truth.json`: 6 programów strojących z 4.12.
- `ground_truth_holdout.json`: 15 nowych kanałów z 4–5.12 (wybór w `holdout_selection.json`, sumy zamrożonego kodu w `holdout_frozen.sha256`).
- `ground_truth_all.json`: oba razem.

**Przebiegi**
- `out/`: strojenie, 27 wariantów.
- `out_holdout/`: 15 kanałów na zamrożonym kodzie.
- `out_fix/`: wszystkie 21 programów po poprawkach z 5.12 (stan przed optymalizacją).
- `out_opt/`: te same 21 programów na kodzie po optymalizacji 6.12, przy 4, 6 i 8 naraz.
- `out_holdout2/`: 95 programów holdout 2 na zamrożonym kodzie, przy 4, 6 i 8 naraz.
- `out_noyadif/`: 24 programy z holdout 2 bez yadif.
- `out_v2_h2/`, `out_v2_h2_nomem/`, `out_v21a_h2/`, `out_v21_h2/`: holdout 2 na v2, v2 bez pamięci, v2.1 A i v2.1.
- `out_holdout3/`, `out_v2_h3/`, `out_v21a_h3/`, `out_v21_h3/`: holdout 3 na v1, zamrożonym v2, v2.1 A i v2.1.

Wyniki z 5.12.2026 są w sekcjach 3a (strojenie) i 3b (15 nowych kanałów) pliku `PROMPT.md`. Optymalizacja z 6.12: sekcja 3c i `OPTYMALIZACJA_2026-12-06.md`; surowe wyniki pomiarów w `results/opt_2026-12-06/`. Sprawdzenie z 6.12 (pełne fragmenty, holdout 2, M per kanał, bez yadif) jest w sekcji 3d i w `SPRAWDZENIE_2026-12-06.md`. Wyniki leżą w `results/full_bench_2026-12-06/` i `results/holdout2_2026-12-06/`. AdSkip v2 i holdout 3: sekcja 3e, `ADSKIP_V2_2026-12-06.md` i `results/v2_2026-12-06/`.
