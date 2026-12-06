## Holdout 2: 95 programów z oceną, 39 z 36 kanałów nowych

- poza oceną: PL: Metro HD|2026-12-05 21:20 (brak wyniki.json)

### Skuteczność i czas (model czasu: zmierzony 6.12, łącze 100 Mb/s)

| Wariant | zbiór | n | ścisła | 95 % CI | łagodna | 95 % CI | ucina program | czas śr. | mediana | p90 | ≤ 5 s | odtworzenie = zapis |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| par6 (cięcie TS, runda 1.11 s) | wszystkie | 95 | 59 (62.1 %) | 52.1–71.2 % | 59 (62.1 %) | 52.1–71.2 % | 12 | 5.71 s | 5.01 s | 7.91 s | 47/95 | 92/95 |
| par6 (cięcie TS, runda 1.11 s) | start w oknie | 88 | 58 (65.9 %) | 55.5–75.0 % | 58 (65.9 %) | 55.5–75.0 % | 10 | 5.65 s | 5.01 s | 7.77 s | 43/88 | 85/88 |
| par4 (cięcie TS, runda 1.07 s) | wszystkie | 95 | 59 (62.1 %) | 52.1–71.2 % | 59 (62.1 %) | 52.1–71.2 % | 12 | 6.61 s | 6.27 s | 8.61 s | 18/95 | 93/95 |
| par4 (cięcie TS, runda 1.07 s) | start w oknie | 88 | 58 (65.9 %) | 55.5–75.0 % | 58 (65.9 %) | 55.5–75.0 % | 10 | 6.60 s | 6.27 s | 8.61 s | 14/88 | 86/88 |
| par8 (cięcie TS, runda 1.17 s) | wszystkie | 95 | 59 (62.1 %) | 52.1–71.2 % | 59 (62.1 %) | 52.1–71.2 % | 12 | 5.27 s | 4.68 s | 7.02 s | 57/95 | 91/95 |
| par8 (cięcie TS, runda 1.17 s) | start w oknie | 88 | 58 (65.9 %) | 55.5–75.0 % | 58 (65.9 %) | 55.5–75.0 % | 10 | 5.27 s | 4.68 s | 7.02 s | 53/88 | 84/88 |

### Wariant par6 według: typ kanału

| typ kanału | n | ścisła | łagodna | ucina program | czas śr. |
|---|---|---|---|---|---|
| informacyjny | 15 | 7 (47 %) | 7 (47 %) | 6 | 5.81 s |
| naziemny tematyczny | 28 | 17 (61 %) | 17 (61 %) | 2 | 5.48 s |
| ogólny | 17 | 13 (76 %) | 13 (76 %) | 1 | 5.47 s |
| płatny rozrywkowy | 29 | 19 (66 %) | 19 (66 %) | 2 | 5.36 s |
| sportowy | 6 | 3 (50 %) | 3 (50 %) | 1 | 8.86 s |

### Wariant par6 według: kanał nowy / ze starych zbiorów

| kanał nowy / ze starych zbiorów | n | ścisła | łagodna | ucina program | czas śr. |
|---|---|---|---|---|---|
| kanał ze starych zbiorów | 56 | 38 (68 %) | 38 (68 %) | 9 | 5.69 s |
| nowy kanał | 39 | 21 (54 %) | 21 (54 %) | 3 | 5.74 s |

### Wariant par6 według: pora

| pora | n | ścisła | łagodna | ucina program | czas śr. |
|---|---|---|---|---|---|
| popołudnie | 33 | 20 (61 %) | 20 (61 %) | 5 | 5.33 s |
| rano | 30 | 16 (53 %) | 16 (53 %) | 4 | 5.31 s |
| wieczór | 32 | 23 (72 %) | 23 (72 %) | 3 | 6.48 s |

### Wariant par6 według: dzień (EPG, czas polski)

| dzień (EPG, czas polski) | n | ścisła | łagodna | ucina program | czas śr. |
|---|---|---|---|---|---|
| 03.12 | 30 | 17 (57 %) | 17 (57 %) | 4 | 5.63 s |
| 04.12 | 35 | 23 (66 %) | 23 (66 %) | 3 | 5.74 s |
| 05.12 | 30 | 19 (63 %) | 19 (63 %) | 5 | 5.76 s |

### Wariant par6 według: rodzaj przejścia (prawda)

| rodzaj przejścia (prawda) | n | ścisła | łagodna | ucina program | czas śr. |
|---|---|---|---|---|---|
| bez reklam (zmiana programu / ciągła transmisja) | 10 | 10 (100 %) | 10 (100 %) | 0 | 4.44 s |
| reklamy przed startem | 76 | 49 (64 %) | 49 (64 %) | 8 | 5.93 s |
| start poza oknem −120…+480 s | 6 | 0 (0 %) | 0 (0 %) | 2 | 5.54 s |
| tylko zapowiedzi kanału | 3 | 0 (0 %) | 0 (0 %) | 2 | 4.78 s |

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

