## v2 vs v1: 95 programów (bez ograniczenia łącza (pomiar z chmury))

Poza oceną (brak wyniku albo etykiety): PL: Metro HD|2026-12-05 21:20

| Wersja | n | ścisła | 95 % CI | łagodna | szkodliwe | czas śr. | mediana | p90 | ≤ 5 s | pełne fragm. śr. |
|---|---|---|---|---|---|---|---|---|---|---|
| v1 par6 | 95 | 59/95 (62.1 %) | 52.1–71.2 % | 59/95 (62.1 %) | 9/95 (9.5 %) | 5.57 s | 5.01 s | 7.77 s | 47/95 | 2.99 |
| v2 par6 | 95 | 69/95 (72.6 %) | 62.9–80.6 % | 70/95 (73.7 %) | 5/95 (5.3 %) | 5.07 s | 4.02 s | 8.07 s | 54/95 | 1.98 |
| v1 par4 | 95 | 59/95 (62.1 %) | 52.1–71.2 % | 59/95 (62.1 %) | 8/95 (8.4 %) | 6.55 s | 6.27 s | 8.56 s | 19/95 | 2.94 |
| v2 par4 | 95 | 68/95 (71.6 %) | 61.8–79.7 % | 69/95 (72.6 %) | 4/95 (4.2 %) | 5.97 s | 5.32 s | 9.17 s | 47/95 | 1.92 |
| v1 par8 | 95 | 59/95 (62.1 %) | 52.1–71.2 % | 59/95 (62.1 %) | 8/95 (8.4 %) | 4.99 s | 4.19 s | 7.02 s | 66/95 | 2.89 |
| v2 par8 | 95 | 71/95 (74.7 %) | 65.2–82.4 % | 72/95 (75.8 %) | 4/95 (4.2 %) | 4.58 s | 3.81 s | 7.32 s | 69/95 | 1.89 |

### v2 par6: pewność HIGH/LOW (#6)

- HIGH (przewija sam, z „Cofnij”): 74 programów, poprawnie 56/74 (75.7 %), szkodliwie 1/74 (1.4 %)
- LOW (przycisk „Pomiń reklamy →”): 21 programów; przycisk prowadzi we właściwe miejsce w 13/21 (61.9 %), w głąb programu w 4/21 (19.0 %)
- tryb „auto tylko HIGH” (LOW = bez przewijania): poprawnie 58/95 (61.1 %), szkodliwie 1/95 (1.1 %)

### par6 według: licencja

| licencja | n | v1 ścisła | v2 ścisła | v1 szkodliwe | v2 szkodliwe | v1 czas | v2 czas |
|---|---|---|---|---|---|---|---|
| KRRiT | 82 | 56/82 (68.3 %) | 63/82 (76.8 %) | 8 | 4 | 5.37 s | 4.83 s |
| zagraniczna | 13 | 3/13 (23.1 %) | 6/13 (46.2 %) | 1 | 1 | 6.81 s | 6.59 s |

### par6 według: profil v2

| profil v2 | n | v1 ścisła | v2 ścisła | v1 szkodliwe | v2 szkodliwe | v1 czas | v2 czas |
|---|---|---|---|---|---|---|---|
| ALWAYS_ON_LOGO | 6 | 3/6 (50.0 %) | 2/6 (33.3 %) | 0 | 0 | 4.59 s | 3.59 s |
| NEWS_BAR | 12 | 4/12 (33.3 %) | 8/12 (66.7 %) | 7 | 2 | 5.20 s | 6.35 s |
| PROMO_WITH_LOGO | 22 | 9/22 (40.9 %) | 14/22 (63.6 %) | 0 | 1 | 7.09 s | 6.87 s |
| STD_LOGO | 55 | 43/55 (78.2 %) | 45/55 (81.8 %) | 2 | 2 | 5.15 s | 4.23 s |

### par6 według: typ kanału

| typ kanału | n | v1 ścisła | v2 ścisła | v1 szkodliwe | v2 szkodliwe | v1 czas | v2 czas |
|---|---|---|---|---|---|---|---|
| informacyjny | 15 | 7/15 (46.7 %) | 10/15 (66.7 %) | 6 | 1 | 5.72 s | 5.04 s |
| naziemny tematyczny | 28 | 17/28 (60.7 %) | 20/28 (71.4 %) | 1 | 1 | 5.34 s | 5.02 s |
| ogólny | 17 | 13/17 (76.5 %) | 14/17 (82.4 %) | 0 | 1 | 5.33 s | 4.86 s |
| płatny rozrywkowy | 29 | 19/29 (65.5 %) | 20/29 (69.0 %) | 1 | 1 | 5.19 s | 4.37 s |
| sportowy | 6 | 3/6 (50.0 %) | 5/6 (83.3 %) | 1 | 1 | 8.74 s | 9.36 s |

### par6 według: pora

| pora | n | v1 ścisła | v2 ścisła | v1 szkodliwe | v2 szkodliwe | v1 czas | v2 czas |
|---|---|---|---|---|---|---|---|
| popołudnie | 33 | 20/33 (60.6 %) | 27/33 (81.8 %) | 4 | 2 | 5.13 s | 4.81 s |
| rano | 30 | 16/30 (53.3 %) | 20/30 (66.7 %) | 3 | 0 | 5.18 s | 4.71 s |
| wieczór | 32 | 23/32 (71.9 %) | 22/32 (68.8 %) | 2 | 3 | 6.38 s | 5.68 s |

### par6 według: przyczyna błędu v1 (− = v1 poprawnie)

| przyczyna błędu v1 (− = v1 poprawnie) | n | v1 ścisła | v2 ścisła | v1 szkodliwe | v2 szkodliwe | v1 czas | v2 czas |
|---|---|---|---|---|---|---|---|
| - | 59 | 59/59 (100.0 %) | 57/59 (96.6 %) | 0 | 1 | 5.00 s | 4.44 s |
| A | 16 | 0/16 (0.0 %) | 4/16 (25.0 %) | 0 | 1 | 6.72 s | 5.77 s |
| B | 8 | 0/8 (0.0 %) | 5/8 (62.5 %) | 8 | 1 | 5.00 s | 6.12 s |
| C | 6 | 0/6 (0.0 %) | 0/6 (0.0 %) | 1 | 1 | 5.51 s | 6.20 s |
| D | 3 | 0/3 (0.0 %) | 1/3 (33.3 %) | 0 | 1 | 10.22 s | 7.60 s |
| E | 2 | 0/2 (0.0 %) | 2/2 (100.0 %) | 0 | 0 | 9.44 s | 6.96 s |
| F | 1 | 0/1 (0.0 %) | 0/1 (0.0 %) | 0 | 0 | 4.02 s | 4.74 s |

### Zmiany wyniku v1 → v2 (par6)

| program | prawda | v1 ląd | v1 wynik | v2 ląd | v2 wynik | v2 pewność | v2 profil | uwagi v2 |
|---|---|---|---|---|---|---|---|---|
| TVN|2026-12-03 10:30 | 39.3 | 39.6 | ok | 39.1 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVN|2026-12-04 13:40 | -9.4 | -10.9 | ok | -11.4 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVN|2026-12-05 18:00 | 1.1 | 1.5 | ok | 1.0 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat HD|2026-12-05 11:55 | -50.5 | 0.0 | ucina program | -51.3 | ok | LOW | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo; krótki blok 12 s |
| Polsat HD|2026-12-03 19:30 | 195.5 | 194.7 | ok | 194.2 | ok | LOW | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo; w oknie potwierdzenia pojedyncze R |
| TVN 24|2026-12-03 12:00 | 28.5 | 46.8 | ucina program | 28.0 | ok | LOW | NEWS_BAR | NEWS_BAR: cięcie sceny + koniec ciszy; lądowanie: NEWS_BAR: cięcie sceny + koniec ciszy |
| Polsat News HD|2026-12-03 07:00 | 0.0 | 7.9 | ucina program | -2.0 | ok | LOW | NEWS_BAR | NEWS_BAR: 8 s przed wjazdem belki; lądowanie: NEWS_BAR: 8 s przed wjazdem belki |
| Polsat News HD|2026-12-04 14:00 | 18.4 | 22.3 | ucina program | 13.4 | ok | LOW | NEWS_BAR | NEWS_BAR: 8 s przed wjazdem belki; lądowanie: NEWS_BAR: 8 s przed wjazdem belki |
| Polsat News HD|2026-12-05 18:15 | 253.8 | 260.9 | ucina program | 246.0 | ok łagodnie (plansza przed startem) | LOW | NEWS_BAR | NEWS_BAR: 8 s przed wjazdem belki; lądowanie: NEWS_BAR: 8 s przed wjazdem belki |
| TVP Info|2026-12-03 20:45 | 12.9 | 13.4 | ok | 4.9 | za wcześnie (zostaje część reklam/zapowiedzi) | LOW | ALWAYS_ON_LOGO | NEWS_BAR: 8 s przed wjazdem belki; lądowanie: NEWS_BAR: 8 s przed wjazdem belki |
| TV4 HD|2026-12-05 09:35 | 39.9 | 40.7 | ok | 40.2 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TV4 HD|2026-12-03 16:00 | 15.8 | 17.7 | ok | 17.2 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVP 1 HD|2026-12-04 16:25 | 288.7 | 288.3 | ok | 287.8 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVP 1 HD|2026-12-05 18:00 | 52.4 | 0.0 | nie przewinął (zostaje reklama/zapowiedzi) | 56.7 | ucina program | LOW | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo; maska narożna |
| TVP 2 HD|2026-12-04 06:30 | 85.3 | 39.3 | za wcześnie (zostaje część reklam/zapowiedzi) | 38.8 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVP 2 HD|2026-12-05 14:20 | 230.3 | 228.5 | ok | 228.0 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVP 2 HD|2026-12-03 17:50 | 101.1 | 98.4 | ok | 97.9 | ok | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVN 7|2026-12-05 06:35 | 55.1 | 53.6 | ok | 53.1 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVN 7|2026-12-03 11:25 | 113.5 | 111.8 | ok | 111.3 | ok | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat 2 HD|2026-12-03 09:30 | 56.2 | 115.2 | ucina program | 0.0 | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | nie znalazłem przejścia reklamy → program – nie przewijam |
| Polsat 2 HD|2026-12-05 19:00 | 164.8 | 166.5 | ok | 166.0 | ok | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TV 6|2026-12-03 14:25 | 159.5 | 158.8 | ok | 158.3 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TTV|2026-12-04 11:35 | 19.7 | 0.0 | nie przewinął (zostaje reklama/zapowiedzi) | 19.6 | ok | LOW | PROMO_WITH_LOGO | koniec ciszy/czerni; krótki blok 13 s |
| TTV|2026-12-05 20:00 | 220.4 | 126.9 | za wcześnie (zostaje część reklam/zapowiedzi) | 126.4 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat Cafe HD|2026-12-04 09:30 | 51.0 | 49.9 | ok | 49.4 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVN Turbo|2026-12-05 19:00 | 0.8 | 0.9 | ok | 1.6 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Stopklatka TV|2026-12-03 17:35 | 246.4 | 246.4 | ok | 246.5 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Nowa TV HD|2026-12-04 19:10 | 184.2 | 0.0 | nie przewinął (zostaje reklama/zapowiedzi) | 183.4 | ok | LOW | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo; krótki blok 13 s |
| wPolsce.pl HD|2026-12-04 09:00 | 34.1 | 38.1 | ucina program | 36.1 | ok | LOW | NEWS_BAR | NEWS_BAR: cięcie sceny + koniec ciszy; lądowanie: NEWS_BAR: cięcie sceny + koniec ciszy |
| wPolsce.pl HD|2026-12-05 11:00 | 56.2 | 65.8 | ucina program | 56.3 | ok | HIGH | NEWS_BAR | NEWS_BAR: koniec planszy reklama |
| TVN 24 BiS|2026-12-05 10:35 | -67.8 | -67.8 | ok | -67.9 | ok | LOW | NEWS_BAR | NEWS_BAR: cięcie sceny + koniec ciszy; lądowanie: NEWS_BAR: cięcie sceny + koniec ciszy |
| TVN 24 BiS|2026-12-04 18:00 | 18.6 | 0.0 | ok (bez przewijania) | 636.7 | ucina program | LOW | NEWS_BAR | NEWS_BAR: 8 s przed wjazdem belki; w oknie potwierdzenia pojedyncze R; lądowanie: NEWS_BAR: 8 s przed wjazdem belki; okno +900 |
| WP|2026-12-03 16:00 | 101.4 | -39.7 | za wcześnie (zostaje część reklam/zapowiedzi) | 101.5 | ok | LOW | PROMO_WITH_LOGO | koniec ciszy/czerni; krótki blok 13 s; zapowiedzi pominięte [-39.7] |
| WP|2026-12-04 21:00 | 71.6 | 70.0 | ok | 69.5 | ok | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TV Puls 2|2026-12-04 20:00 | 36.8 | 38.5 | ok | 38.0 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat Play HD|2026-12-04 12:30 | 66.3 | 0.0 | nie przewinął (zostaje reklama/zapowiedzi) | 69.6 | ucina program | LOW | PROMO_WITH_LOGO | koniec ciszy/czerni; krótki blok 14 s |
| AXN|2026-12-04 19:05 | 221.7 | 0.0 | nie przewinął (zostaje reklama/zapowiedzi) | 163.0 | za wcześnie (zostaje część reklam/zapowiedzi) | LOW | ALWAYS_ON_LOGO | brak ciszy/czerni: 2.0 s przed logo; krótki blok 13 s |
| Comedy Сentral HD|2026-12-03 07:00 | 8.7 | -9.9 | za wcześnie (zostaje część reklam/zapowiedzi) | 8.8 | ok | HIGH | STD_LOGO | koniec ciszy/czerni |
| Comedy Сentral HD|2026-12-05 19:00 | -33.2 | 0.0 | ucina program | -60.0 | za wcześnie (zostaje część reklam/zapowiedzi) | LOW | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo; krótki blok 11 s |
| TLC HD|2026-12-05 08:00 | 17.5 | 14.1 | ok | 13.6 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TLC HD|2026-12-03 14:00 | 17.6 | 14.0 | ok | 13.5 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TLC HD|2026-12-04 20:00 | 30.4 | 26.9 | ok | 26.4 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVN Fabula|2026-12-03 09:55 | 92.9 | 91.1 | ok | 90.6 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVN Fabula|2026-12-04 19:00 | 17.1 | 15.8 | ok | 15.3 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat Sport 1 HD|2026-12-05 16:50 | 14.4 | 13.7 | ok | 13.2 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Eurosport 1 HD|2026-12-05 08:25 | 18.9 | 0.0 | nie przewinął (zostaje reklama/zapowiedzi) | 18.4 | ok | LOW | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo; PROMO: po odrzuceniu pierwszej granicy limit (limit próbek – nie przewijam); maska narożna; migotanie; zapowiedzi pominięte [23.1, 106.0] |
| Eurosport 1 HD|2026-12-03 16:30 | 19.2 | 6.8 | za wcześnie (zostaje część reklam/zapowiedzi) | 19.2 | ok | LOW | PROMO_WITH_LOGO | koniec ciszy/czerni; PROMO: po odrzuceniu pierwszej granicy limit (limit próbek – nie przewijam); migotanie; zapowiedzi pominięte [23.6] |
| Eurosport 1 HD|2026-12-04 18:30 | -508.6 | 177.1 | ucina program | 162.7 | ucina program | LOW | NEWS_BAR | NEWS_BAR: 8 s przed wjazdem belki; PROMO: po odrzuceniu pierwszej granicy limit (limit próbek – nie przewijam); lądowanie: NEWS_BAR: 8 s przed wjazdem belki; migotanie; zapowiedzi pominięte [200.5] |

### v2 par6: programy z błędem

| program | prawda | v2 ląd | stan | wynik | pewność | profil | uwagi |
|---|---|---|---|---|---|---|---|
| Polsat HD|2026-12-04 10:40 | 772.5 | 0.0 | limit | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | PROMO_WITH_LOGO | limit próbek – nie przewijam |
| Polsat News HD|2026-12-05 18:15 | 253.8 | 246.0 | R→P | ok łagodnie (plansza przed startem) | LOW | NEWS_BAR | NEWS_BAR: 8 s przed wjazdem belki |
| TVP Info|2026-12-03 20:45 | 12.9 | 4.9 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | LOW | ALWAYS_ON_LOGO | NEWS_BAR: 8 s przed wjazdem belki |
| TVP 1 HD|2026-12-05 18:00 | 52.4 | 56.7 | P→R→P | ucina program | LOW | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVP 2 HD|2026-12-04 06:30 | 85.3 | 38.8 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat 2 HD|2026-12-03 09:30 | 56.2 | 0.0 | brak | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | nie znalazłem przejścia reklamy → program – nie przewijam |
| TTV|2026-12-05 20:00 | 220.4 | 126.4 | P→R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Nowa TV HD|2026-12-05 06:30 | -213.9 | 0.0 | samo P | ucina program | HIGH | STD_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| Nowa TV HD|2026-12-03 15:00 | 516.5 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| TV Republika|2026-12-03 07:30 | 1925.3 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | NEWS_BAR | logo przez całe okno – program już trwa, nie przewijam |
| wPolsce.pl HD|2026-12-03 20:45 | 149.6 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | pusta maska ciepła i narożna – nie przewijam |
| TVN 24 BiS|2026-12-04 18:00 | 18.6 | 636.7 | P→R→P | ucina program | LOW | NEWS_BAR | NEWS_BAR: 8 s przed wjazdem belki |
| Metro HD|2026-12-04 12:40 | 484.5 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| Zoom TV|2026-12-04 07:00 | 122.7 | 87.4 | P→R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | PROMO_WITH_LOGO | koniec ciszy/czerni |
| WP|2026-12-05 08:05 | 49.5 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | PROMO_WITH_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| Super Polsat HD|2026-12-03 17:25 | 169.1 | 0.0 | brak | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | PROMO_WITH_LOGO | nie znalazłem przejścia reklamy → program – nie przewijam |
| TV Puls 2|2026-12-03 15:00 | 35.1 | 37.4 | P→R→P | ucina program | HIGH | STD_LOGO | koniec ciszy/czerni |
| Polsat Play HD|2026-12-03 10:30 | 95.3 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | PROMO_WITH_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| Polsat Play HD|2026-12-04 12:30 | 66.3 | 69.6 | P→R→P | ucina program | LOW | PROMO_WITH_LOGO | koniec ciszy/czerni |
| AXN|2026-12-05 07:45 | 64.1 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | ALWAYS_ON_LOGO | ALWAYS_ON_LOGO bez nauczonej planszy – nie przewijam (nauka w tle) |
| AXN|2026-12-03 11:35 | 199.3 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | ALWAYS_ON_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| AXN|2026-12-04 19:05 | 221.7 | 163.0 | P→R→P | za wcześnie (zostaje część reklam/zapowiedzi) | LOW | ALWAYS_ON_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Comedy Сentral HD|2026-12-05 19:00 | -33.2 | -60.0 | P→R→P | za wcześnie (zostaje część reklam/zapowiedzi) | LOW | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Discovery HD|2026-12-04 10:00 | 26.6 | -68.9 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | PROMO_WITH_LOGO | koniec ciszy/czerni |
| Discovery HD|2026-12-05 14:00 | 42.1 | -1.2 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | koniec ciszy/czerni |
| Eurosport 1 HD|2026-12-04 18:30 | -508.6 | 162.7 | P→R→P | ucina program | LOW | NEWS_BAR | NEWS_BAR: 8 s przed wjazdem belki |
