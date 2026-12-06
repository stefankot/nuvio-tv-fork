#!/usr/bin/env python3
"""Wspólna część paczek Gemini (gemini_pack.py, gemini_pack_full.py): AdSkip v2 i ślepy holdout 3 (6.12.2026 wieczór).

Ścieżki względem katalogu projektu. Wyniki programów (wyniki*.json) tylko w pełnej paczce, zwięźle.
"""

NEWS = """NAJNOWSZE (6.12.2026 wieczór): AdSkip v2 i ślepy holdout 3. Szczegóły w pliku %s.
- Wdrożone rekomendacje #1–#7 z analizy zewnętrznej „AdSkip v2”:
  - #1 maska narożna i bramka migotania;
  - #2 profile kanału i pamięć plansz;
  - #3 lądowanie NEWS_BAR;
  - #4 leniwa granica;
  - #5 okno do +900 s;
  - #6 HIGH/LOW;
  - #7 holdout 3 ze 120 programów.
- Holdout 2 (zbiór roboczy): v2 72,6 %% (v1 62,1 %%), szkodliwe 5,3 %% (v1 9,5 %%).
- ŚLEPY holdout 3 (120 programów, 40 kanałów, 1, 2 i 6.12; wybór, prawda i kod zamrożone przed przebiegiem):
  - v2: 53,3 %%, szkodliwe 14,2 %%;
  - v1: 55,8 %%, szkodliwe 8,3 %%.
  v2 nie generalizuje. Przyczyna: leniwa granica #4 (9 z 13 pogorszeń) i krótkie bloki LOW.
- v2.1 (#4 i krótkie bloki LOW wycofane): holdout 3 54,2 %%, szkodliwe 5,8 %%. Wersję wybrano po obejrzeniu
  holdoutu 3, więc ten wynik nie jest ślepy.
- Na obu zbiorach pomaga tylko lądowanie NEWS_BAR (#3).
- Cel < 2 %% szkodliwych nieosiągnięty.
- Kanały zagraniczne (AXN, Discovery, Eurosport, …): ~20 %%.
Pliki niżej (01–08) opisują stan sprzed v2 (holdout 2), ale kod i dokumenty (PROMPT, HANDOFF, README,
adskip_detect.py) są już w wersji v2.1.

"""

DOCS = ["ADSKIP_V2_2026-12-06.md", "docs/analiza_zewnetrzna_v2/rekomendacje_v2_2026-12-06.txt"]

TABLES = ["results/v2_2026-12-06/porownanie_v1_v2_v21.md", "results/v2_2026-12-06/porownanie_v1_v2_v21_bw100.md",
          "results/v2_2026-12-06/porownanie_v1_v2_v21_bw50.md", "results/v2_2026-12-06/mechanizmy_v2_holdout3.md",
          "results/v2_2026-12-06/mechanizmy_v2_dev_holdout2.md", "results/v2_2026-12-06/roznice_v1_v2_holdout3.txt",
          "results/v2_2026-12-06/ocena_holdout3.md", "results/v2_2026-12-06/ocena_holdout3_v21_pohoc.md",
          "results/v2_2026-12-06/ocena_dev_holdout2.md", "results/v2_2026-12-06/ocena_dev_holdout2_v21.md",
          "results/v2_2026-12-06/ablacja_bez_pamieci_dev_holdout2.md"]

# w pełnej paczce dodatkowo: wersje dla łącza 100 i 50 Mb/s, JSON-y ocen, test n_pes=1
TABLES_FULL = TABLES + [
    "results/v2_2026-12-06/ocena_holdout3_bw100.md", "results/v2_2026-12-06/ocena_holdout3_bw50.md",
    "results/v2_2026-12-06/ocena_holdout3_v21_pohoc_bw100.md", "results/v2_2026-12-06/ocena_holdout3_v21_pohoc_bw50.md",
    "results/v2_2026-12-06/ocena_dev_holdout2_bw100.md", "results/v2_2026-12-06/ocena_dev_holdout2_bw50.md",
    "results/v2_2026-12-06/ocena_dev_holdout2_v21_bw100.md", "results/v2_2026-12-06/ocena_dev_holdout2_v21_bw50.md",
    "results/v2_2026-12-06/ocena_holdout3.json", "results/v2_2026-12-06/ocena_holdout3_v21_pohoc.json",
    "results/v2_2026-12-06/exp_npes1.json"]   # oceny dev i ablacji A: tabele .md wyżej (JSON-y w repozytorium)

CODE = ["prototype/adprobe_v2.py", "prototype/run_v2.py", "prototype/bumper_ocr.py", "prototype/bumper_memory.py",
        "prototype/eval_v2.py", "prototype/compare_v2.py", "prototype/mechanisms_v2.py", "prototype/roznice_v1_v2.py",
        "prototype/exp_npes1.py", "prototype/holdout3_select.py"]

# zamrożone v2: diff względem wersji roboczej (v2.1)
FROZEN = [("prototype/frozen_v2/adskip_detect.py", "adskip_detect.py"),
          ("prototype/frozen_v2/prototype/adprobe_v2.py", "prototype/adprobe_v2.py")]

DATA = ["prototype/ground_truth_holdout3.json", "prototype/holdout3_selection.json",
        "prototype/ground_truth_holdout3.sha256", "prototype/holdout3_selection.sha256", "prototype/frozen_v2.sha256"]

# surowe wyniki programów (tylko pełna paczka): (katalog, plik wyniku, opis)
RUNS = [("prototype/out_holdout3", "wyniki.json", "holdout 3, v1 (zamrożony kod holdoutu 2)"),
        ("prototype/out_v2_h3", "wyniki_v2.json", "holdout 3, v2 zamrożone"),
        ("prototype/out_v21_h3", "wyniki_v2.json", "holdout 3, v2.1"),
        ("prototype/out_v2_h2", "wyniki_v2.json", "holdout 2, v2"),
        ("prototype/out_v21_h2", "wyniki_v2.json", "holdout 2, v2.1")]

INTRO = """AdSkip v2 i ślepy holdout 3 (6.12.2026 wieczór): raport, rekomendacje, tabele, kod v2 i prawda holdoutu 3.
Kolejność:
1. ADSKIP_V2_2026-12-06.md: raport (wynik w skrócie, wdrożenie #1–#7, wyniki v1 → v2 → v2.1, przyczyny,
   co dalej);
2. pełny tekst rekomendacji v2 (analiza zewnętrzna, nadrzędna);
3. tabele:
   - porównanie v1 → v2 → v2.1 (chmura, 100 i 50 Mb/s);
   - wpływ mechanizmów;
   - lista różnic v1/v2;
   - oceny programów;
4. kod v2: adprobe_v2.py (v2.1, przełączniki --lazy-boundary --short-low = zamrożone v2), pamięć kanałów
   (bumper_ocr.py, bumper_memory.py), ocena (eval_v2.py) i porównania;
5. prawda holdoutu 3 (JSON, klucz kanał|start EPG UTC; czasy w s względem EPG), wybór programów, sumy zamrożenia.
Detektor (adskip_detect.py) jest w pliku z kodem detektora, już w wersji v2.1."""
