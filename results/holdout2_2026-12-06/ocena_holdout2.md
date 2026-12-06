## Holdout 2: 95 programów z oceną, 39 z 36 kanałów nowych

- poza oceną: PL: Metro HD|2026-12-05 21:20 (brak wyniki.json)

### Skuteczność i czas (model czasu: zmierzony 6.12, bez ograniczenia łącza (jak w pomiarze z chmury))

| Wariant | zbiór | n | ścisła | 95 % CI | łagodna | 95 % CI | ucina program | czas śr. | mediana | p90 | ≤ 5 s | odtworzenie = zapis |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| par6 (cięcie TS, runda 1.11 s) | wszystkie | 95 | 59 (62.1 %) | 52.1–71.2 % | 59 (62.1 %) | 52.1–71.2 % | 12 | 5.57 s | 5.01 s | 7.77 s | 47/95 | 92/95 |
| par6 (cięcie TS, runda 1.11 s) | start w oknie | 88 | 58 (65.9 %) | 55.5–75.0 % | 58 (65.9 %) | 55.5–75.0 % | 10 | 5.50 s | 5.01 s | 7.60 s | 43/88 | 85/88 |
| par4 (cięcie TS, runda 1.07 s) | wszystkie | 95 | 59 (62.1 %) | 52.1–71.2 % | 59 (62.1 %) | 52.1–71.2 % | 12 | 6.55 s | 6.27 s | 8.56 s | 19/95 | 93/95 |
| par4 (cięcie TS, runda 1.07 s) | start w oknie | 88 | 58 (65.9 %) | 55.5–75.0 % | 58 (65.9 %) | 55.5–75.0 % | 10 | 6.54 s | 6.27 s | 8.46 s | 15/88 | 86/88 |
| par8 (cięcie TS, runda 1.17 s) | wszystkie | 95 | 59 (62.1 %) | 52.1–71.2 % | 59 (62.1 %) | 52.1–71.2 % | 12 | 4.99 s | 4.19 s | 7.02 s | 66/95 | 91/95 |
| par8 (cięcie TS, runda 1.17 s) | start w oknie | 88 | 58 (65.9 %) | 55.5–75.0 % | 58 (65.9 %) | 55.5–75.0 % | 10 | 4.96 s | 4.19 s | 7.02 s | 62/88 | 84/88 |

### Wariant par6 według: typ kanału

| typ kanału | n | ścisła | łagodna | ucina program | czas śr. |
|---|---|---|---|---|---|
| informacyjny | 15 | 7 (47 %) | 7 (47 %) | 6 | 5.72 s |
| naziemny tematyczny | 28 | 17 (61 %) | 17 (61 %) | 2 | 5.34 s |
| ogólny | 17 | 13 (76 %) | 13 (76 %) | 1 | 5.33 s |
| płatny rozrywkowy | 29 | 19 (66 %) | 19 (66 %) | 2 | 5.19 s |
| sportowy | 6 | 3 (50 %) | 3 (50 %) | 1 | 8.74 s |

### Wariant par6 według: kanał nowy / ze starych zbiorów

| kanał nowy / ze starych zbiorów | n | ścisła | łagodna | ucina program | czas śr. |
|---|---|---|---|---|---|
| kanał ze starych zbiorów | 56 | 38 (68 %) | 38 (68 %) | 9 | 5.54 s |
| nowy kanał | 39 | 21 (54 %) | 21 (54 %) | 3 | 5.60 s |

### Wariant par6 według: pora

| pora | n | ścisła | łagodna | ucina program | czas śr. |
|---|---|---|---|---|---|
| popołudnie | 33 | 20 (61 %) | 20 (61 %) | 5 | 5.13 s |
| rano | 30 | 16 (53 %) | 16 (53 %) | 4 | 5.18 s |
| wieczór | 32 | 23 (72 %) | 23 (72 %) | 3 | 6.38 s |

### Wariant par6 według: dzień (EPG, czas polski)

| dzień (EPG, czas polski) | n | ścisła | łagodna | ucina program | czas śr. |
|---|---|---|---|---|---|
| 03.12 | 30 | 17 (57 %) | 17 (57 %) | 4 | 5.44 s |
| 04.12 | 35 | 23 (66 %) | 23 (66 %) | 3 | 5.64 s |
| 05.12 | 30 | 19 (63 %) | 19 (63 %) | 5 | 5.62 s |

### Wariant par6 według: rodzaj przejścia (prawda)

| rodzaj przejścia (prawda) | n | ścisła | łagodna | ucina program | czas śr. |
|---|---|---|---|---|---|
| bez reklam (zmiana programu / ciągła transmisja) | 10 | 10 (100 %) | 10 (100 %) | 0 | 4.44 s |
| reklamy przed startem | 76 | 49 (64 %) | 49 (64 %) | 8 | 5.76 s |
| start poza oknem −120…+480 s | 6 | 0 (0 %) | 0 (0 %) | 2 | 5.51 s |
| tylko zapowiedzi kanału | 3 | 0 (0 %) | 0 (0 %) | 2 | 4.46 s |

### Skutek dla widza (względem odtwarzania od startu z EPG bez tej funkcji)

| Wariant | poprawnie | bez szkody (nie przewinął albo zostaje część reklam) | szkodliwie (przewinął w głąb programu) |
|---|---|---|---|
| par6 | 59 (62.1 %) | 27 (28.4 %) | 9 (9.5 %): TVN 24 +18 s, Polsat News HD +8 s, Polsat News HD +4 s, Polsat News HD +7 s, Polsat 2 HD +59 s, wPolsce.pl HD +4 s, wPolsce.pl HD +10 s, TV Puls 2 +2 s, Eurosport 1 HD +686 s |
| par4 | 59 (62.1 %) | 28 (29.5 %) | 8 (8.4 %): TVN 24 +18 s, Polsat News HD +8 s, Polsat News HD +4 s, Polsat News HD +7 s, Polsat 2 HD +59 s, wPolsce.pl HD +4 s, wPolsce.pl HD +10 s, TV Puls 2 +2 s |
| par8 | 59 (62.1 %) | 28 (29.5 %) | 8 (8.4 %): TVN 24 +18 s, Polsat News HD +8 s, Polsat News HD +4 s, Polsat News HD +7 s, Polsat 2 HD +59 s, wPolsce.pl HD +4 s, wPolsce.pl HD +10 s, TV Puls 2 +2 s |

### Rodzaje wyników (wariant par6)

- ok: 49
- nie przewinął (zostaje reklama/zapowiedzi): 16
- ucina program: 12
- ok (bez przewijania): 10
- za wcześnie (zostaje część reklam/zapowiedzi): 8

### Programy z błędem (wariant par6, ścisła)

| program | tytuł | prawda | rodzaj | lądowanie | stan | błąd | wynik |
|---|---|---|---|---|---|---|---|
| PL: Polsat HD|2026-12-04 10:40 | Na ratunek 112: Ojcowizna (943) | 772.5 | P→R→P, start poza oknem detektora (> +480 s) | 0.0 | limit | -772.5 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: Polsat HD|2026-12-05 11:55 | Pokochaj lub sprzedaj (4) | -50.5 | R→P | 0.0 | limit | 50.5 | ucina program |
| PL: TVN 24|2026-12-03 12:00 | Serwis informacyjny, Prognoza pogody | 28.5 | R→P | 46.8 | R→P | 18.3 | ucina program |
| PL: Polsat News HD|2026-12-03 07:00 | Nowy dzień | 0.0 | R→P | 7.9 | R→P | 7.9 | ucina program |
| PL: Polsat News HD|2026-12-04 14:00 | W rytmie dnia - serwis informacyjny | 18.4 | R→P | 22.3 | R→P | 3.9 | ucina program |
| PL: Polsat News HD|2026-12-05 18:15 | Prezydenci i premierzy | 253.8 | R→P (plansza 'za chwilę' 71 s) | 260.9 | R→P | 7.1 | ucina program |
| PL: TVP 1 HD|2026-12-05 18:00 | Piłka nożna kobiet: Eliminacje mistrzost | 52.4 | P→R→P | 0.0 | samo R | -52.4 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: TVP 2 HD|2026-12-04 06:30 | Pytanie na śniadanie - pobudka | 85.3 | R→P (niejednoznaczne: świąteczna zapowiedź z prowadzącymi) | 39.3 | R→P | -46.0 | za wcześnie (zostaje część reklam/zapowiedzi) |
| PL: Polsat 2 HD|2026-12-03 09:30 | Sekrety rodziny: Spalony dom (304) | 56.2 | P→R→P (tylko zapowiedzi kanału) | 115.2 | R→P | 59.0 | ucina program |
| PL: TTV|2026-12-04 11:35 | Zakup w ciemno 3 (20/40) | 19.7 | P→R→P | 0.0 | brak | -19.7 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: TTV|2026-12-05 20:00 | Gogglebox. Przed telewizorem 23 (7/15) | 220.4 | P→R→P | 126.9 | P→R→P | -93.5 | za wcześnie (zostaje część reklam/zapowiedzi) |
| PL: Nowa TV HD|2026-12-05 06:30 | Interwencja - taka jest Polska (574) | -213.9 | start przed EPG (poza oknem) | 0.0 | samo P | 213.9 | ucina program |
| PL: Nowa TV HD|2026-12-03 15:00 | Świat według Bundych 4: 976-SHOE (65) | 516.5 | start po oknie (poza oknem) | 0.0 | samo P | -516.5 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: Nowa TV HD|2026-12-04 19:10 | Miodowe lata: W pułapce (45) | 184.2 | P→R→P | 0.0 | limit | -184.2 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: TV Republika|2026-12-03 07:30 | Michał #Rachoń | 1925.3 | start po oknie (poza oknem) | 0.0 | samo P | -1925.3 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: wPolsce.pl HD|2026-12-04 09:00 | Kontra | 34.1 | P→R→P | 38.1 | R→P | 4.0 | ucina program |
| PL: wPolsce.pl HD|2026-12-05 11:00 | Raport extra | 56.2 | P→R→P | 65.8 | R→P | 9.6 | ucina program |
| PL: wPolsce.pl HD|2026-12-03 20:45 | Polityka na deser | 149.6 | P→R→P | 0.0 | limit | -149.6 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: Metro HD|2026-12-04 12:40 | Fachowcy (5/20) | 484.5 | start po oknie (poza oknem) | 0.0 | samo P | -484.5 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: Zoom TV|2026-12-04 07:00 | Strażnik Teksasu 5: Ostatnia deska ratun | 122.7 | P→R→P | 87.4 | P→R→P | -35.3 | za wcześnie (zostaje część reklam/zapowiedzi) |
| PL: WP|2026-12-05 08:05 | Komisarz Cassandre: Zbrodnie w Alpach 7  | 49.5 | P→R→P | 0.0 | samo P | -49.5 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: WP|2026-12-03 16:00 | Inspektor Vera 3 (2) | 101.4 | P→R→P | -39.7 | R→P | -141.1 | za wcześnie (zostaje część reklam/zapowiedzi) |
| PL: Super Polsat HD|2026-12-03 17:25 | Świat według Kiepskich: Upiór (495) | 169.1 | P→R→P | 0.0 | brak | -169.1 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: TV Puls 2|2026-12-03 15:00 | Koci domek Gabi: Bandytek Najkotek (23) | 35.1 | P→zapowiedź kanału→P | 37.4 | P→R→P | 2.3 | ucina program |
| PL: Polsat Play HD|2026-12-03 10:30 | Hardkorowy lombard (33) | 95.3 | P→R→P | 0.0 | samo P | -95.3 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: Polsat Play HD|2026-12-04 12:30 | Hardkorowy lombard (43) | 66.3 | P→R→P | 0.0 | brak | -66.3 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: AXN|2026-12-05 07:45 | Zabójcza broń (9) | 64.1 | P→R→P | 0.0 | samo P | -64.1 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: AXN|2026-12-03 11:35 | Detektyw Monk 2 (10) | 199.3 | P→R→P | 0.0 | samo P | -199.3 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: AXN|2026-12-04 19:05 | Castle 4 (21) | 221.7 | P→R→P | 0.0 | brak | -221.7 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: Comedy Сentral HD|2026-12-03 07:00 | Dwóch i pół: Najgorsze to dorobić się ga | 8.7 | P→R→P | -9.9 | P→R→P | -18.6 | za wcześnie (zostaje część reklam/zapowiedzi) |
| PL: Comedy Сentral HD|2026-12-05 19:00 | Dwoje do poprawki | -33.2 | P→R→P | 0.0 | limit | 33.2 | ucina program |
| PL: Discovery HD|2026-12-04 10:00 | Złoto drwali: Z powrotem wśród żywych | 26.6 | P→R→P | -68.9 | R→P | -95.5 | za wcześnie (zostaje część reklam/zapowiedzi) |
| PL: Discovery HD|2026-12-05 14:00 | Celnicy na straży Niemiec: To będzie kos | 42.1 | P→R→P | -1.2 | R→P | -43.3 | za wcześnie (zostaje część reklam/zapowiedzi) |
| PL: Eurosport 1 HD|2026-12-05 08:25 | Kombinacja norweska kobiet: Zawody Pucha | 18.9 | P→R→P | 0.0 | limit | -18.9 | nie przewinął (zostaje reklama/zapowiedzi) |
| PL: Eurosport 1 HD|2026-12-03 16:30 | Skeleton: Zawody Pucharu Świata w Altenb | 19.2 | P→R→P | 6.8 | R→P | -12.4 | za wcześnie (zostaje część reklam/zapowiedzi) |
| PL: Eurosport 1 HD|2026-12-04 18:30 | Narciarstwo alpejskie: Zawody Pucharu Św | -508.6 | start przed EPG (poza oknem) | 177.1 | P→R→P | 685.7 | ucina program |

### Wszystkie programy (par6)

| program | prawda | ląd | błąd | wynik | próbki | rundy | pełne | czas |
|---|---|---|---|---|---|---|---|---|
| PL: TVN|2026-12-03 10:30 | 39.3 | 39.6 | 0.3 | ok | 11 | 3 | 4 | 4.02 |
| PL: TVN|2026-12-04 13:40 | -9.4 | -10.9 | -1.5 | ok | 10 | 3 | 4 | 3.90 |
| PL: TVN|2026-12-05 18:00 | 1.1 | 1.5 | 0.4 | ok | 8 | 2 | 4 | 4.29 |
| PL: Polsat HD|2026-12-04 10:40 | 772.5 | 0.0 | -772.5 | nie przewinął (zostaje reklama/zapowiedzi) | 38 | 8 | 0 | 8.88 |
| PL: Polsat HD|2026-12-05 11:55 | -50.5 | 0.0 | 50.5 | ucina program | 40 | 8 | 0 | 8.88 |
| PL: Polsat HD|2026-12-03 19:30 | 195.5 | 194.7 | -0.8 | ok | 23 | 5 | 4 | 6.12 |
| PL: TVN 24|2026-12-03 12:00 | 28.5 | 46.8 | 18.3 | ucina program | 10 | 2 | 5 | 4.22 |
| PL: TVN 24|2026-12-04 18:25 | 157.3 | 0.0 | None | ok (bez przewijania) | 16 | 3 | 0 | 3.33 |
| PL: Polsat News HD|2026-12-03 07:00 | 0.0 | 7.9 | 7.9 | ucina program | 9 | 2 | 5 | 4.27 |
| PL: Polsat News HD|2026-12-04 14:00 | 18.4 | 22.3 | 3.9 | ucina program | 10 | 2 | 5 | 5.33 |
| PL: Polsat News HD|2026-12-05 18:15 | 253.8 | 260.9 | 7.1 | ucina program | 22 | 4 | 5 | 7.55 |
| PL: TVP Info|2026-12-04 07:05 | 70.2 | 0.0 | None | ok (bez przewijania) | 16 | 3 | 0 | 3.33 |
| PL: TVP Info|2026-12-05 16:15 | 28.5 | 0.0 | None | ok (bez przewijania) | 16 | 3 | 0 | 3.33 |
| PL: TVP Info|2026-12-03 20:45 | 12.9 | 13.4 | 0.5 | ok | 10 | 2 | 5 | 5.33 |
| PL: TV4 HD|2026-12-05 09:35 | 39.9 | 40.7 | 0.8 | ok | 11 | 3 | 4 | 4.02 |
| PL: TV4 HD|2026-12-03 16:00 | 15.8 | 17.7 | 1.9 | ok | 11 | 3 | 5 | 5.40 |
| PL: TV4 HD|2026-12-04 18:00 | 42.3 | 41.9 | -0.4 | ok | 12 | 4 | 4 | 4.74 |
| PL: TVP 1 HD|2026-12-04 16:25 | 288.7 | 288.3 | -0.4 | ok | 27 | 5 | 5 | 7.60 |
| PL: TVP 1 HD|2026-12-05 18:00 | 52.4 | 0.0 | -52.4 | nie przewinął (zostaje reklama/zapowiedzi) | 24 | 4 | 0 | 4.44 |
| PL: TVP 2 HD|2026-12-04 06:30 | 85.3 | 39.3 | -46.0 | za wcześnie (zostaje część reklam/zapowiedzi) | 11 | 3 | 4 | 4.02 |
| PL: TVP 2 HD|2026-12-05 14:20 | 230.3 | 228.5 | -1.8 | ok | 17 | 3 | 4 | 6.39 |
| PL: TVP 2 HD|2026-12-03 17:50 | 101.1 | 98.4 | -2.7 | ok | 16 | 4 | 4 | 5.06 |
| PL: TVN 7|2026-12-05 06:35 | 55.1 | 53.6 | -1.5 | ok | 10 | 2 | 4 | 4.17 |
| PL: TVN 7|2026-12-03 11:25 | 113.5 | 111.8 | -1.7 | ok | 18 | 4 | 4 | 5.13 |
| PL: TVN 7|2026-12-04 17:00 | -126.7 | 0.0 | None | ok (bez przewijania) | 39 | 11 | 0 | 12.21 |
| PL: Polsat 2 HD|2026-12-03 09:30 | 56.2 | 115.2 | 59.0 | ucina program | 15 | 3 | 4 | 5.33 |
| PL: Polsat 2 HD|2026-12-05 19:00 | 164.8 | 166.5 | 1.7 | ok | 22 | 4 | 4 | 7.50 |
| PL: TV Puls|2026-12-04 07:00 | 29.4 | 29.1 | -0.3 | ok | 10 | 2 | 4 | 4.17 |
| PL: TV Puls|2026-12-05 14:00 | 143.5 | 0.0 | None | ok (bez przewijania) | 16 | 3 | 0 | 3.33 |
| PL: TV Puls|2026-12-03 21:10 | 66.8 | 67.1 | 0.3 | ok | 10 | 2 | 4 | 5.28 |
| PL: TV 6|2026-12-05 06:30 | 51.4 | 51.2 | -0.2 | ok | 10 | 2 | 4 | 5.28 |
| PL: TV 6|2026-12-03 14:25 | 159.5 | 158.8 | -0.7 | ok | 23 | 5 | 4 | 6.24 |
| PL: TV 6|2026-12-04 18:05 | 4.8 | 4.7 | -0.1 | ok | 10 | 3 | 4 | 3.95 |
| PL: TTV|2026-12-04 11:35 | 19.7 | 0.0 | -19.7 | nie przewinął (zostaje reklama/zapowiedzi) | 33 | 8 | 0 | 8.88 |
| PL: TTV|2026-12-05 20:00 | 220.4 | 126.9 | -93.5 | za wcześnie (zostaje część reklam/zapowiedzi) | 21 | 5 | 4 | 6.12 |
| PL: Polsat Cafe HD|2026-12-04 09:30 | 51.0 | 49.9 | -1.1 | ok | 10 | 2 | 5 | 4.22 |
| PL: Polsat Cafe HD|2026-12-05 13:05 | 138.3 | 138.1 | -0.2 | ok | 14 | 3 | 5 | 5.40 |
| PL: Polsat Cafe HD|2026-12-03 21:00 | 48.1 | 48.0 | -0.1 | ok | 14 | 3 | 4 | 5.33 |
| PL: TVN Style|2026-12-03 16:40 | 202.8 | 202.4 | -0.4 | ok | 19 | 4 | 5 | 5.18 |
| PL: TVN Style|2026-12-04 17:45 | 106.0 | 106.0 | 0.0 | ok | 16 | 3 | 5 | 5.33 |
| PL: TVN Turbo|2026-12-03 10:15 | 11.4 | 10.2 | -1.2 | ok | 9 | 2 | 4 | 4.22 |
| PL: TVN Turbo|2026-12-04 13:30 | 12.6 | 12.7 | 0.1 | ok | 9 | 2 | 4 | 4.22 |
| PL: TVN Turbo|2026-12-05 19:00 | 0.8 | 0.9 | 0.1 | ok | 9 | 2 | 5 | 4.27 |
| PL: Stopklatka TV|2026-12-04 09:55 | 42.7 | 42.7 | 0.0 | ok | 13 | 3 | 4 | 4.02 |
| PL: Stopklatka TV|2026-12-05 11:00 | 24.0 | 24.3 | 0.3 | ok | 11 | 3 | 4 | 4.02 |
| PL: Stopklatka TV|2026-12-03 17:35 | 246.4 | 246.4 | 0.0 | ok | 21 | 4 | 5 | 6.44 |
| PL: Nowa TV HD|2026-12-05 06:30 | -213.9 | 0.0 | 213.9 | ucina program | 16 | 3 | 0 | 3.33 |
| PL: Nowa TV HD|2026-12-03 15:00 | 516.5 | 0.0 | -516.5 | nie przewinął (zostaje reklama/zapowiedzi) | 16 | 3 | 0 | 3.33 |
| PL: Nowa TV HD|2026-12-04 19:10 | 184.2 | 0.0 | -184.2 | nie przewinął (zostaje reklama/zapowiedzi) | 39 | 9 | 0 | 9.99 |
| PL: TV Republika|2026-12-03 07:30 | 1925.3 | 0.0 | -1925.3 | nie przewinął (zostaje reklama/zapowiedzi) | 16 | 3 | 0 | 3.33 |
| PL: TV Republika|2026-12-04 16:10 | 303.5 | 0.0 | None | ok (bez przewijania) | 16 | 3 | 0 | 3.33 |
| PL: wPolsce.pl HD|2026-12-04 09:00 | 34.1 | 38.1 | 4.0 | ucina program | 11 | 3 | 4 | 4.02 |
| PL: wPolsce.pl HD|2026-12-05 11:00 | 56.2 | 65.8 | 9.6 | ucina program | 10 | 2 | 4 | 5.28 |
| PL: wPolsce.pl HD|2026-12-03 20:45 | 149.6 | 0.0 | -149.6 | nie przewinął (zostaje reklama/zapowiedzi) | 38 | 22 | 0 | 22.20 |
| PL: TVN 24 BiS|2026-12-05 10:35 | -67.8 | -67.8 | 0.0 | ok | 15 | 3 | 5 | 5.33 |
| PL: TVN 24 BiS|2026-12-04 18:00 | 18.6 | 0.0 | None | ok (bez przewijania) | 30 | 5 | 0 | 5.55 |
| PL: Metro HD|2026-12-04 12:40 | 484.5 | 0.0 | -484.5 | nie przewinął (zostaje reklama/zapowiedzi) | 13 | 3 | 0 | 3.33 |
| PL: Zoom TV|2026-12-04 07:00 | 122.7 | 87.4 | -35.3 | za wcześnie (zostaje część reklam/zapowiedzi) | 17 | 4 | 4 | 5.01 |
| PL: Zoom TV|2026-12-05 14:05 | 62.4 | 62.5 | 0.1 | ok | 12 | 3 | 4 | 4.02 |
| PL: WP|2026-12-05 08:05 | 49.5 | 0.0 | -49.5 | nie przewinął (zostaje reklama/zapowiedzi) | 16 | 3 | 0 | 3.33 |
| PL: WP|2026-12-03 16:00 | 101.4 | -39.7 | -141.1 | za wcześnie (zostaje część reklam/zapowiedzi) | 15 | 3 | 4 | 5.33 |
| PL: WP|2026-12-04 21:00 | 71.6 | 70.0 | -1.6 | ok | 10 | 2 | 5 | 4.22 |
| PL: Fokus TV HD|2026-12-03 07:00 | 158.5 | 0.0 | None | ok (bez przewijania) | 16 | 3 | 0 | 3.33 |
| PL: Fokus TV HD|2026-12-04 14:00 | 67.8 | 69.6 | 1.8 | ok | 15 | 4 | 4 | 6.44 |
| PL: Fokus TV HD|2026-12-05 20:00 | 9.1 | 10.5 | 1.4 | ok | 9 | 2 | 4 | 4.22 |
| PL: Super Polsat HD|2026-12-04 09:30 | 50.0 | 50.4 | 0.4 | ok | 11 | 3 | 4 | 3.90 |
| PL: Super Polsat HD|2026-12-05 11:25 | 159.3 | 159.4 | 0.1 | ok | 22 | 4 | 5 | 7.55 |
| PL: Super Polsat HD|2026-12-03 17:25 | 169.1 | 0.0 | -169.1 | nie przewinął (zostaje reklama/zapowiedzi) | 31 | 7 | 0 | 7.77 |
| PL: TV Puls 2|2026-12-03 15:00 | 35.1 | 37.4 | 2.3 | ucina program | 11 | 3 | 4 | 4.02 |
| PL: TV Puls 2|2026-12-04 20:00 | 36.8 | 38.5 | 1.7 | ok | 11 | 3 | 4 | 4.02 |
| PL: Polsat Play HD|2026-12-03 10:30 | 95.3 | 0.0 | -95.3 | nie przewinął (zostaje reklama/zapowiedzi) | 16 | 3 | 0 | 3.33 |
| PL: Polsat Play HD|2026-12-04 12:30 | 66.3 | 0.0 | -66.3 | nie przewinął (zostaje reklama/zapowiedzi) | 35 | 7 | 0 | 7.77 |
| PL: Polsat Play HD|2026-12-05 18:35 | 92.1 | 92.4 | 0.3 | ok | 15 | 3 | 4 | 5.33 |
| PL: TVP Seriale|2026-12-04 08:40 | 129.6 | 130.3 | 0.7 | ok | 17 | 3 | 4 | 6.39 |
| PL: TVP Seriale|2026-12-05 13:40 | 168.0 | 168.6 | 0.6 | ok | 19 | 4 | 4 | 5.18 |
| PL: TVP Seriale|2026-12-03 19:25 | 262.3 | 262.4 | 0.1 | ok | 22 | 4 | 4 | 6.39 |
| PL: AXN|2026-12-05 07:45 | 64.1 | 0.0 | -64.1 | nie przewinął (zostaje reklama/zapowiedzi) | 16 | 3 | 0 | 3.33 |
| PL: AXN|2026-12-03 11:35 | 199.3 | 0.0 | -199.3 | nie przewinął (zostaje reklama/zapowiedzi) | 16 | 3 | 0 | 3.33 |
| PL: AXN|2026-12-04 19:05 | 221.7 | 0.0 | -221.7 | nie przewinął (zostaje reklama/zapowiedzi) | 36 | 8 | 0 | 8.88 |
| PL: Comedy Сentral HD|2026-12-03 07:00 | 8.7 | -9.9 | -18.6 | za wcześnie (zostaje część reklam/zapowiedzi) | 9 | 2 | 5 | 5.18 |
| PL: Comedy Сentral HD|2026-12-05 19:00 | -33.2 | 0.0 | 33.2 | ucina program | 41 | 10 | 0 | 3.33 |
| PL: Discovery HD|2026-12-04 10:00 | 26.6 | -68.9 | -95.5 | za wcześnie (zostaje część reklam/zapowiedzi) | 16 | 4 | 4 | 5.01 |
| PL: Discovery HD|2026-12-05 14:00 | 42.1 | -1.2 | -43.3 | za wcześnie (zostaje część reklam/zapowiedzi) | 9 | 2 | 4 | 4.22 |
| PL: TLC HD|2026-12-05 08:00 | 17.5 | 14.1 | -3.4 | ok | 9 | 2 | 4 | 4.22 |
| PL: TLC HD|2026-12-03 14:00 | 17.6 | 14.0 | -3.6 | ok | 9 | 2 | 4 | 4.22 |
| PL: TLC HD|2026-12-04 20:00 | 30.4 | 26.9 | -3.5 | ok | 10 | 2 | 4 | 5.28 |
| PL: TVN Fabula|2026-12-03 09:55 | 92.9 | 91.1 | -1.8 | ok | 16 | 4 | 5 | 6.44 |
| PL: TVN Fabula|2026-12-04 15:05 | 76.3 | 74.2 | -2.1 | ok | 15 | 3 | 4 | 6.39 |
| PL: TVN Fabula|2026-12-04 19:00 | 17.1 | 15.8 | -1.3 | ok | 11 | 3 | 5 | 5.40 |
| PL: Polsat Sport 1 HD|2026-12-04 09:00 | 0.0 | 0.0 | None | ok (bez przewijania) | 16 | 3 | 0 | 3.33 |
| PL: Polsat Sport 1 HD|2026-12-05 16:50 | 14.4 | 13.7 | -0.7 | ok | 9 | 2 | 4 | 4.22 |
| PL: Polsat Sport 1 HD|2026-12-03 18:30 | 118.8 | 0.0 | None | ok (bez przewijania) | 15 | 3 | 0 | 3.33 |
| PL: Eurosport 1 HD|2026-12-05 08:25 | 18.9 | 0.0 | -18.9 | nie przewinął (zostaje reklama/zapowiedzi) | 39 | 24 | 0 | 26.64 |
| PL: Eurosport 1 HD|2026-12-03 16:30 | 19.2 | 6.8 | -12.4 | za wcześnie (zostaje część reklam/zapowiedzi) | 11 | 3 | 4 | 4.02 |
| PL: Eurosport 1 HD|2026-12-04 18:30 | -508.6 | 177.1 | 685.7 | ucina program | 25 | 7 | 5 | 10.88 |
