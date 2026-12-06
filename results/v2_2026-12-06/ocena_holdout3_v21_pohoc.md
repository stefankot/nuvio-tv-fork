## v2 vs v1: 120 programów (bez ograniczenia łącza (pomiar z chmury))

| Wersja | n | ścisła | 95 % CI | łagodna | szkodliwe | czas śr. | mediana | p90 | ≤ 5 s | pełne fragm. śr. |
|---|---|---|---|---|---|---|---|---|---|---|
| v1 par6 | 120 | 67/120 (55.8 %) | 46.9–64.4 % | 68/120 (56.7 %) | 10/120 (8.3 %) | 5.49 s | 5.28 s | 8.34 s | 52/120 | 2.87 |
| v2 par6 | 120 | 65/120 (54.2 %) | 45.3–62.8 % | 66/120 (55.0 %) | 7/120 (5.8 %) | 5.74 s | 5.28 s | 8.88 s | 45/120 | 2.92 |
| v1 par4 | 120 | 67/120 (55.8 %) | 46.9–64.4 % | 67/120 (55.8 %) | 10/120 (8.3 %) | 6.39 s | 6.27 s | 9.17 s | 25/120 | 2.89 |
| v2 par4 | 120 | 64/120 (53.3 %) | 44.4–62.0 % | 64/120 (53.3 %) | 7/120 (5.8 %) | 6.63 s | 6.32 s | 9.63 s | 24/120 | 2.96 |
| v1 par8 | 120 | 65/120 (54.2 %) | 45.3–62.8 % | 66/120 (55.0 %) | 11/120 (9.2 %) | 4.69 s | 4.20 s | 7.93 s | 79/120 | 2.91 |
| v2 par8 | 120 | 64/120 (53.3 %) | 44.4–62.0 % | 65/120 (54.2 %) | 8/120 (6.7 %) | 4.96 s | 4.40 s | 8.19 s | 73/120 | 2.97 |

### v2 par6: pewność HIGH/LOW (#6)

- HIGH (przewija sam, z „Cofnij”): 109 programów, poprawnie 58/109 (53.2 %), szkodliwie 6/109 (5.5 %)
- LOW (przycisk „Pomiń reklamy →”): 11 programów; przycisk prowadzi we właściwe miejsce w 7/11 (63.6 %), w głąb programu w 1/11 (9.1 %)
- tryb „auto tylko HIGH” (LOW = bez przewijania): poprawnie 58/120 (48.3 %), szkodliwie 6/120 (5.0 %)

### par6 według: licencja

| licencja | n | v1 ścisła | v2 ścisła | v1 szkodliwe | v2 szkodliwe | v1 czas | v2 czas |
|---|---|---|---|---|---|---|---|
| KRRiT | 93 | 62/93 (66.7 %) | 60/93 (64.5 %) | 7 | 4 | 5.47 s | 5.82 s |
| zagraniczna | 27 | 5/27 (18.5 %) | 5/27 (18.5 %) | 3 | 3 | 5.55 s | 5.48 s |

### par6 według: profil v2

| profil v2 | n | v1 ścisła | v2 ścisła | v1 szkodliwe | v2 szkodliwe | v1 czas | v2 czas |
|---|---|---|---|---|---|---|---|
| ALWAYS_ON_LOGO | 8 | 3/8 (37.5 %) | 2/8 (25.0 %) | 0 | 0 | 5.05 s | 4.21 s |
| NEWS_BAR | 15 | 9/15 (60.0 %) | 11/15 (73.3 %) | 2 | 0 | 4.15 s | 4.82 s |
| PROMO_WITH_LOGO | 30 | 14/30 (46.7 %) | 14/30 (46.7 %) | 0 | 0 | 6.03 s | 6.86 s |
| STD_LOGO | 67 | 41/67 (61.2 %) | 38/67 (56.7 %) | 8 | 7 | 5.59 s | 5.63 s |

### par6 według: typ kanału

| typ kanału | n | v1 ścisła | v2 ścisła | v1 szkodliwe | v2 szkodliwe | v1 czas | v2 czas |
|---|---|---|---|---|---|---|---|
| informacyjny | 18 | 12/18 (66.7 %) | 13/18 (72.2 %) | 2 | 0 | 4.13 s | 4.69 s |
| naziemny tematyczny | 33 | 17/33 (51.5 %) | 18/33 (54.5 %) | 3 | 2 | 5.88 s | 6.38 s |
| ogólny | 18 | 13/18 (72.2 %) | 14/18 (77.8 %) | 0 | 0 | 5.83 s | 6.00 s |
| płatny rozrywkowy | 42 | 22/42 (52.4 %) | 18/42 (42.9 %) | 1 | 1 | 5.73 s | 5.72 s |
| sportowy | 9 | 3/9 (33.3 %) | 2/9 (22.2 %) | 4 | 4 | 4.90 s | 5.11 s |

### par6 według: pora

| pora | n | v1 ścisła | v2 ścisła | v1 szkodliwe | v2 szkodliwe | v1 czas | v2 czas |
|---|---|---|---|---|---|---|---|
| popołudnie | 40 | 27/40 (67.5 %) | 25/40 (62.5 %) | 2 | 2 | 5.44 s | 5.52 s |
| rano | 40 | 21/40 (52.5 %) | 19/40 (47.5 %) | 3 | 2 | 5.77 s | 5.92 s |
| wieczór | 40 | 19/40 (47.5 %) | 21/40 (52.5 %) | 5 | 3 | 5.25 s | 5.80 s |

### Zmiany wyniku v1 → v2 (par6)

| program | prawda | v1 ląd | v1 wynik | v2 ląd | v2 wynik | v2 pewność | v2 profil | uwagi v2 |
|---|---|---|---|---|---|---|---|---|
| TVN|2026-12-02 12:40 | -52.8 | -54.2 | ok | -54.7 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat News HD|2026-12-02 17:00 | 15.2 | 31.3 | ucina program | 16.2 | ok | LOW | NEWS_BAR | NEWS_BAR: cięcie sceny + koniec ciszy; lądowanie: NEWS_BAR: cięcie sceny + koniec ciszy |
| TVP Info|2026-12-02 10:30 | 55.6 | 55.5 | ok | 50.5 | za wcześnie (zostaje część reklam/zapowiedzi) | LOW | ALWAYS_ON_LOGO | NEWS_BAR: cięcie sceny + koniec ciszy; lądowanie: NEWS_BAR: cięcie sceny + koniec ciszy |
| TV4 HD|2026-12-06 07:05 | 19.1 | 19.0 | ok | 18.5 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TV4 HD|2026-12-01 16:00 | 20.0 | 21.9 | ok | 21.4 | ok | LOW | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo; w oknie potwierdzenia pojedyncze R |
| TVP 1 HD|2026-12-01 07:15 | 33.0 | -80.5 | za wcześnie (zostaje część reklam/zapowiedzi) | -81.0 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVP 2 HD|2026-12-02 20:50 | 19.6 | 18.2 | ok | 17.7 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat 2 HD|2026-12-01 14:00 | 52.5 | 52.5 | ok | 52.0 | ok | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat 2 HD|2026-12-02 18:00 | 166.3 | 166.9 | ok | 166.4 | ok | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TV Puls|2026-12-01 18:00 | -30.6 | 0.0 | ucina program | -30.6 | ok | LOW | STD_LOGO | koniec ciszy/czerni; maska narożna |
| TV 6|2026-12-01 16:00 | 164.5 | 131.2 | za wcześnie (zostaje część reklam/zapowiedzi) | 130.7 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TTV|2026-12-02 16:10 | 7.6 | 7.7 | ok | 7.2 | ok | LOW | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo; pojedyncze R w +60…+150 s (możliwe zapowiedzi) |
| TTV|2026-12-01 21:00 | 192.0 | 192.0 | ok | 28.8 | za wcześnie (zostaje część reklam/zapowiedzi) | LOW | PROMO_WITH_LOGO | koniec ciszy/czerni; PROMO: po odrzuceniu pierwszej granicy limit (limit próbek – nie przewijam); maska narożna; migotanie; zapowiedzi pominięte [38.0] |
| Polsat Cafe HD|2026-12-02 08:00 | 131.7 | 131.1 | ok | 130.6 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat Cafe HD|2026-12-02 21:00 | 58.8 | 62.3 | ucina program | 61.8 | ucina program | LOW | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo; w oknie potwierdzenia pojedyncze R |
| TVN Style|2026-12-06 10:30 | 205.8 | 205.3 | ok | 204.8 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVN Style|2026-12-02 12:25 | 47.8 | 48.3 | ok | 46.8 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVN Turbo|2026-12-01 07:25 | -21.4 | -21.9 | ok | -29.4 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | koniec planszy reklama |
| TVN Turbo|2026-12-01 13:30 | -14.5 | -14.4 | ok | -22.4 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | koniec planszy reklama |
| wPolsce.pl HD|2026-12-02 10:00 | 31.0 | 31.0 | ok | 31.2 | ok | HIGH | NEWS_BAR | NEWS_BAR: koniec planszy reklama |
| wPolsce.pl HD|2026-12-02 19:25 | 40.3 | 44.3 | ucina program | 40.0 | ok | HIGH | NEWS_BAR | NEWS_BAR: koniec planszy reklama |
| Metro HD|2026-12-01 10:40 | 167.8 | 170.1 | ucina program | 169.6 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| WP|2026-12-02 20:00 | 172.4 | 30.3 | za wcześnie (zostaje część reklam/zapowiedzi) | 172.9 | ok | HIGH | PROMO_WITH_LOGO | koniec ciszy/czerni; zapowiedzi pominięte [36.2] |
| Fokus TV HD|2026-12-02 16:00 | -11.2 | -11.4 | ok | -11.9 | ok | LOW | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo; w oknie potwierdzenia pojedyncze R |
| Fokus TV HD|2026-12-01 20:00 | 28.1 | 27.6 | ok | 27.1 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TV Puls 2|2026-12-06 07:50 | 178.1 | 179.2 | ok | 178.7 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TV Puls 2|2026-12-01 20:00 | 2.4 | 6.5 | ucina program | 5.9 | ucina program | HIGH | STD_LOGO | koniec ciszy/czerni |
| Polsat Play HD|2026-12-01 08:25 | 135.5 | 136.9 | ok | 136.4 | ok | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat Play HD|2026-12-01 16:10 | 85.6 | 85.6 | ok | 85.1 | ok | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat Play HD|2026-12-02 18:35 | 71.8 | 71.5 | ok | 71.0 | ok | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVP Seriale|2026-12-02 07:25 | 22.3 | 20.8 | ok | 11.9 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | koniec planszy reklama |
| TVP Seriale|2026-12-02 13:40 | 77.4 | 77.9 | ok | 67.0 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | koniec planszy reklama |
| AXN|2026-12-06 09:40 | 182.7 | 79.7 | za wcześnie (zostaje część reklam/zapowiedzi) | 79.2 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | ALWAYS_ON_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Comedy Сentral HD|2026-12-01 07:25 | 193.4 | 129.3 | za wcześnie (zostaje część reklam/zapowiedzi) | 0.0 | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | limit próbek – nie przewijam; migotanie |
| TLC HD|2026-12-02 15:00 | 22.2 | 18.7 | ok | 18.2 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TLC HD|2026-12-01 21:00 | -7.3 | -10.8 | ok | -11.3 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVN Fabula|2026-12-01 15:05 | 66.2 | 64.8 | ok | 64.3 | ok | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Polsat Sport 1 HD|2026-12-02 12:30 | 17.6 | 18.1 | ok | 16.5 | ok | HIGH | STD_LOGO | koniec planszy reklama |
| Polsat Sport 1 HD|2026-12-01 19:55 | 16.2 | 16.2 | ok | 7.1 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | koniec planszy reklama |
| Eurosport 1 HD|2026-12-06 09:20 | 314.6 | 288.2 | ok łagodnie (plansza przed startem) | 287.7 | ok łagodnie (plansza przed startem) | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Animal Planet HD|2026-12-01 18:00 | 0.0 | -7.4 | za wcześnie (zostaje część reklam/zapowiedzi) | -7.9 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Investigation Discovery HD|2026-12-01 16:00 | 22.8 | -14.3 | za wcześnie (zostaje część reklam/zapowiedzi) | -14.8 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Investigation Discovery HD|2026-12-02 18:00 | 19.0 | -13.1 | za wcześnie (zostaje część reklam/zapowiedzi) | -13.6 | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |

### v2 par6: programy z błędem

| program | prawda | v2 ląd | stan | wynik | pewność | profil | uwagi |
|---|---|---|---|---|---|---|---|
| Polsat HD|2026-12-02 07:20 | 963.9 | 0.0 | brak | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | PROMO_WITH_LOGO | nie znalazłem przejścia reklamy → program – nie przewijam |
| TVN 24|2026-12-06 07:35 | 447.9 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | NEWS_BAR | logo przez całe okno – program już trwa, nie przewijam |
| TVN 24|2026-12-01 19:40 | -354.0 | 0.0 | samo P | ucina program | HIGH | NEWS_BAR | logo przez całe okno – program już trwa, nie przewijam |
| TVP Info|2026-12-02 10:30 | 55.6 | 50.5 | P→R→P | za wcześnie (zostaje część reklam/zapowiedzi) | LOW | ALWAYS_ON_LOGO | NEWS_BAR: cięcie sceny + koniec ciszy |
| TV4 HD|2026-12-02 18:00 | 19.0 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| TVP 1 HD|2026-12-01 07:15 | 33.0 | -81.0 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVP 2 HD|2026-12-02 10:35 | 252.4 | 0.0 | limit | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | limit próbek – nie przewijam |
| TVN 7|2026-12-02 16:00 | -88.1 | 0.0 | limit | ucina program | HIGH | PROMO_WITH_LOGO | limit próbek – nie przewijam |
| TVN 7|2026-12-01 17:00 | -228.1 | 0.0 | brak | ucina program | HIGH | PROMO_WITH_LOGO | nie znalazłem przejścia reklamy → program – nie przewijam |
| Polsat 2 HD|2026-12-01 08:30 | 112.7 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | PROMO_WITH_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| TV 6|2026-12-01 16:00 | 164.5 | 130.7 | P→R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TTV|2026-12-01 09:35 | 60.4 | 0.0 | limit | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | PROMO_WITH_LOGO | limit próbek – nie przewijam |
| TTV|2026-12-01 21:00 | 192.0 | 28.8 | P→R→P | za wcześnie (zostaje część reklam/zapowiedzi) | LOW | PROMO_WITH_LOGO | koniec ciszy/czerni |
| Polsat Cafe HD|2026-12-02 21:00 | 58.8 | 61.8 | P→R→P | ucina program | LOW | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| TVN Turbo|2026-12-01 07:25 | -21.4 | -29.4 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | koniec planszy reklama |
| TVN Turbo|2026-12-01 13:30 | -14.5 | -22.4 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | koniec planszy reklama |
| Nowa TV HD|2026-12-02 18:10 | 950.5 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| TVN 24 BiS|2026-12-06 06:15 | 288.2 | 0.0 | limit | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | NEWS_BAR | limit próbek – nie przewijam |
| TVN 24 BiS|2026-12-02 13:30 | 529.0 | 0.0 | brak | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | NEWS_BAR | nie znalazłem przejścia reklamy → program – nie przewijam |
| Metro HD|2026-12-01 16:20 | 173.0 | 175.3 | P→R→P | ucina program | HIGH | STD_LOGO | koniec ciszy/czerni |
| Zoom TV|2026-12-01 21:05 | -224.0 | 0.0 | samo P | ucina program | HIGH | PROMO_WITH_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| WP|2026-12-06 10:10 | 76.1 | 0.0 | brak | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | PROMO_WITH_LOGO | nie znalazłem przejścia reklamy → program – nie przewijam |
| Fokus TV HD|2026-12-01 09:00 | 221.6 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| Super Polsat HD|2026-12-02 07:30 | 72.0 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | PROMO_WITH_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| Super Polsat HD|2026-12-01 11:30 | 263.4 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | PROMO_WITH_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| Super Polsat HD|2026-12-02 19:00 | -113.7 | 0.0 | limit | ucina program | HIGH | PROMO_WITH_LOGO | limit próbek – nie przewijam |
| TV Puls 2|2026-12-02 11:00 | -200.6 | 0.0 | samo P | ucina program | HIGH | STD_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| TV Puls 2|2026-12-01 20:00 | 2.4 | 5.9 | R→P | ucina program | HIGH | STD_LOGO | koniec ciszy/czerni |
| TVP Seriale|2026-12-02 07:25 | 22.3 | 11.9 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | koniec planszy reklama |
| TVP Seriale|2026-12-02 13:40 | 77.4 | 67.0 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | koniec planszy reklama |
| TVP Seriale|2026-12-01 21:25 | 230.2 | 0.0 | brak | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | nie znalazłem przejścia reklamy → program – nie przewijam |
| AXN|2026-12-06 09:40 | 182.7 | 79.2 | P→R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | ALWAYS_ON_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| AXN|2026-12-01 15:20 | 17.8 | 0.0 | brak | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | ALWAYS_ON_LOGO | nie znalazłem przejścia reklamy → program – nie przewijam |
| AXN|2026-12-02 18:10 | 104.1 | 0.0 | brak | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | ALWAYS_ON_LOGO | nie znalazłem przejścia reklamy → program – nie przewijam |
| Comedy Сentral HD|2026-12-01 07:25 | 193.4 | 0.0 | limit | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | limit próbek – nie przewijam |
| Comedy Сentral HD|2026-12-02 15:00 | -7.5 | 0.0 | limit | ucina program | HIGH | STD_LOGO | limit próbek – nie przewijam |
| Comedy Сentral HD|2026-12-01 20:30 | 95.8 | 76.0 | P→R→P | za wcześnie (zostaje część reklam/zapowiedzi) | LOW | STD_LOGO | koniec ciszy/czerni |
| Discovery HD|2026-12-02 08:00 | 9.7 | -34.0 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | PROMO_WITH_LOGO | koniec ciszy/czerni |
| Discovery HD|2026-12-01 12:00 | 14.3 | -21.2 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | PROMO_WITH_LOGO | koniec ciszy/czerni |
| Discovery HD|2026-12-02 21:00 | 37.6 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | PROMO_WITH_LOGO | logo przez całe okno – program już trwa, nie przewijam |
| Polsat Sport 1 HD|2026-12-02 07:30 | 14.2 | 36.2 | R→P | ucina program | HIGH | STD_LOGO | koniec ciszy/czerni |
| Polsat Sport 1 HD|2026-12-01 19:55 | 16.2 | 7.1 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | koniec planszy reklama |
| Eurosport 1 HD|2026-12-06 09:20 | 314.6 | 287.7 | R→P | ok łagodnie (plansza przed startem) | HIGH | PROMO_WITH_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Eurosport 1 HD|2026-12-02 18:00 | -19.0 | -33.0 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | PROMO_WITH_LOGO | koniec ciszy/czerni |
| Animal Planet HD|2026-12-01 10:00 | 10.9 | 0.0 | brak | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | nie znalazłem przejścia reklamy → program – nie przewijam |
| Animal Planet HD|2026-12-02 16:00 | 24.9 | 0.0 | brak | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | STD_LOGO | nie znalazłem przejścia reklamy → program – nie przewijam |
| Animal Planet HD|2026-12-01 18:00 | 0.0 | -7.9 | P→R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Investigation Discovery HD|2026-12-02 08:00 | 27.9 | -7.2 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | koniec ciszy/czerni |
| Investigation Discovery HD|2026-12-01 16:00 | 22.8 | -14.8 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| Investigation Discovery HD|2026-12-02 18:00 | 19.0 | -13.6 | R→P | za wcześnie (zostaje część reklam/zapowiedzi) | HIGH | STD_LOGO | brak ciszy/czerni: 2.0 s przed logo |
| AXN White|2026-12-02 12:30 | 56.7 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | ALWAYS_ON_LOGO | ALWAYS_ON_LOGO bez nauczonej planszy – nie przewijam (nauka w tle) |
| AXN White|2026-12-01 20:55 | 105.2 | 0.0 | samo P | nie przewinął (zostaje reklama/zapowiedzi) | HIGH | ALWAYS_ON_LOGO | ALWAYS_ON_LOGO bez nauczonej planszy – nie przewijam (nauka w tle) |
| Eurosport 2 HD|2026-12-01 09:59 | 34.0 | 39.1 | R→P | ucina program | HIGH | STD_LOGO | koniec ciszy/czerni |
| Eurosport 2 HD|2026-12-01 11:00 | -3.8 | 1.4 | R→P | ucina program | HIGH | STD_LOGO | koniec ciszy/czerni |
| Eurosport 2 HD|2026-12-02 17:59 | 23.4 | 28.4 | R→P | ucina program | HIGH | STD_LOGO | koniec ciszy/czerni |
