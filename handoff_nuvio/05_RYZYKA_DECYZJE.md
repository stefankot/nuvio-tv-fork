# 05. Ryzyka, decyzje, znane błędy, otwarte pytania

## 1. Skuteczność realnie (holdout 3, v2.1, 6 pobrań naraz, 120 programów)

| Wynik | Programów | Co widzi widz |
|---|---|---|
| ściśle dobrze (lądowanie −5…+2 s) | 53 | przewinięte na start |
| dobrze bez przewijania (program już trwał / brak reklam) | 12 | nic się nie dzieje |
| łagodnie dobrze (plansza przed startem) | 1 | |
| **nie przewinął** (zostają reklamy/zapowiedzi) | 22 | jak dziś, bez szkody |
| **za wcześnie** (−163…−5 s; 15 z nich w −60…−5 s, zwykle zapowiedzi z logo) | 18 | część reklam / zapowiedzi zostaje, bez szkody |
| **ucina program** | 14 | z tego **7 szkodliwych** (detektor przeskoczył start o 2,3–22 s), 7 bez przewijania, gdy program zaczął się przed EPG |

Szkodliwe:

| Kanał | Program | Przeskok |
|---|---|---|
| Polsat Sport 1 | 2.12 07:30 | +22 s |
| Eurosport 2 | 1.12 09:59 | +5 s |
| Eurosport 2 | 1.12 11:00 | +5 s |
| Eurosport 2 | 2.12 17:59 | +5 s |
| TV Puls 2 | 1.12 20:00 | +3,5 s |
| Polsat Cafe | 2.12 21:00 | +3 s |
| Metro | 1.12 16:20 | +2,3 s |

Dwa z nich (TV Puls 2, Metro) naprawia wariant „bez czerni” (03, §5).

Przekroje:

| Grupa | Ściśle dobrze |
|---|---|
| kanały KRRiT | 60/93 (64,5 %) |
| kanały zagraniczne | 5/27 (18,5 %) |
| NEWS_BAR | 11/15 |
| PROMO_WITH_LOGO | 14/30 |
| ALWAYS_ON_LOGO | 2/8 |
| STD_LOGO | 38/67 |

Wnioski dla produktu:

1. **Przycisk zamiast automatu** jako domyślny tryb.
   - Pomyłka „za wcześnie” lub „nie przewinął” jest nieszkodliwa.
   - Szkodliwy jest tylko skok za daleko: 5–6 %. Przy przycisku widz widzi, dokąd skacze, a przy pomyłce wraca
     „Cofnij”.
2. **Auto tylko HIGH** jako opcja: 48 % trafień, 5 % szkodliwych na ślepym zbiorze.
3. **Kanały zagraniczne** (AXN, AXN White, Discovery, TLC, Animal Planet, ID, Eurosport 1/2, Comedy Central):
   skuteczność niska.
   - Rozważ wyłączenie auto dla nich: lista kanałów albo przełącznik per kanał w panelu kanału. Detekcja i przycisk
     mogą zostać.
   - Nie zgaduj licencji z nazwy. Lista z `prototype/eval_v2.py` (`FOREIGN`) dotyczy tylko tego dostawcy.

## 2. Ryzyka wdrożenia (w kolejności wagi)

1. **Czas analizy granicy na urządzeniu.** Pełne dekodowanie 1080i dla czerni może trwać sekundy na słabym boksie.
   Lekarstwo: okno (03, §5 A, dokładne), potem „bez czerni” (B). Zmierz najpierw.
2. **Dźwięk MP2** (37 z 40 kanałów): brak dekodera w AOSP. Potrzebny dekoder sprzętowy SoC albo rozszerzenie FFmpeg
   z Nuvio. Bez ciszy lądowanie spada do „2 s przed logo”, co jest gorsze, ale bezpieczne.
3. **Wyścig o pasmo z odtwarzaczem** na starcie: 12–15 MB w ~6 s.
   - Ustawienie `par` 4/6/8.
   - Przy słabym łączu par 4. Model daje +1 s, szkodliwe bez zmian.
4. **Wyścig o dekoder sprzętowy.** Używaj dekodera programowego (03, §3).
5. **Inne rodzaje catch-upu** (Xtream, Flussonic, Default/Append) i inni dostawcy: nieprzetestowane.
   - Detektor zakłada listę HLS z `PROGRAM-DATE-TIME` sięgającą S−180 s.
   - Dla nieobsługiwanych rodzajów wyłącz go po cichu.
6. **Zmiana oprawy kanału** (nowe logo, sezonowe dodatki): maska w pamięci kanału zestarzeje się.
   - Odświeżaj co ~7 dni.
   - Przy „samo R” na kanale, który dotąd działał, przelicz maskę.
7. **Tokeny w linkach.** Logi, wyjątki i raporty awarii OkHttp mogą zawierać URL. Loguj tylko ścieżkę bez zapytania
   albo `<UKRYTE>`.
8. **Program „od początku” (start-over).** Lista kończy się na „teraz”. Dla świeżego programu klatek narożnych
   (+10…+45 min) może nie być. Kod to obsługuje (`grid[-1]`, model narożny z dostępnych klatek), ale nie było osobnego
   testu.

## 3. Decyzje (dlaczego tak, a nie inaczej)

| Decyzja | Uzasadnienie |
|---|---|
| v2.1, nie v2 | v2 na ślepym holdoucie 3: 53,3 % / 14,2 % szkodliwych. Winne leniwa granica (9 z 13 pogorszeń) i krótkie bloki LOW; v2.1 je wycofuje |
| NEWS_BAR zostaje | jedyny mechanizm v2 pomocny na obu zbiorach (holdout 3: 11/15 vs 9/15 w v1, 0 szkodliwych) |
| `n_pes = 2` | `n_pes = 1` dekoduje się w 146/400 przypadków |
| bez yadif | identyczne wyniki na 24 programach, −1/3 czasu dekodowania |
| krok 20 s (k = 3 fragmenty), lo −120, hi 480 → 900 | 01, §5 i PROMPT.md §4.5; krótsze kroki przeskakiwały bloki |
| M = 0 | mediana przesunięcia per kanał nie skraca czasu (rozrzut ~94 s) |
| maska z 30 klatek z 3 h | 8 klatek z jednego programu łapało jego napisy (PROMPT.md §4.4) |
| prawda (ground truth) ręczna, z arkuszy klatek | `prototype/out_holdout3/gt/*.jpg` (gałąź klatki) i notatki w `ground_truth_holdout3.json` |

Pełna historia: `PROMPT.md`, `HANDOFF.md`, `ADSKIP_V2_2026-12-06.md`, `OPTYMALIZACJA_2026-12-06.md`,
`SPRAWDZENIE_2026-12-06.md`, `docs/analiza_zewnetrzna_v2/rekomendacje_v2_2026-12-06.txt`.

## 4. Czego nie robić

- **Nie „ulepszaj” algorytmu podczas portu.** Właściciel: „Nie komplikuj dalej algorytmu”. Każda zmiana strojona na
  zbiorze roboczym (v2: 72,6 % na holdoucie 2) przegrała na ślepym zbiorze (53,3 %).
- Nie przewijaj automatycznie przy LOW.
- Nie uruchamiaj detekcji dla przewijania do dowolnej godziny (`commitScrub`) ani dla kolejnych części (`continueReplay`).
- Nie używaj danych z fixtures jako „pamięci kanału” w aplikacji. To dane testowe z grudnia 2026.

## 5. Otwarte pytania do właściciela

1. Domyślnie włączone AdSkip: tak/nie? Domyślnie auto: rekomendacja **nie**.
2. Wariant „bez czerni” od razu (prostszy i tańszy, post hoc nie gorszy) czy dopiero, gdy pomiar na urządzeniu pokaże
   potrzebę?
3. Czy etap 5 (pamięć kanału z OCR / ML Kit) w ogóle? Zysk na zbiorze roboczym ~2 pkt proc.
4. Wyłączenie auto dla kanałów zagranicznych: lista czy przełącznik per kanał?
5. Docelowe urządzenie referencyjne do pomiaru czasu.
