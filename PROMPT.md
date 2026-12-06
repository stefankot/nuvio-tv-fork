# Zadanie: wykrywanie i pomijanie reklam w catch-upie IPTV (polskie kanały)

Pracujesz samodzielnie na moim Macu (macOS). Prowadź całość od pomiarów do gotowego silnika. Nie odsyłaj mi pośrednich wyników do ręcznego uruchamiania. Pytaj tylko wtedy, gdy naprawdę utkniesz albo gdy decyzja należy do mnie. Pisz do mnie po polsku.

## 1. Cel

Chcę, żeby aplikacja IPTV na Android TV sama pomijała reklamy w **catch-upie** (programy sprzed godzin lub dni, odtwarzane z archiwum dostawcy, a nie z nagrań na dysku):

1. **Reklamy na początku programu.** EPG zwykle podaje start o 1–2 min za wcześnie (programy zaczynają się później), więc „oglądaj od początku” trafia w blok reklamowy. Aplikacja ma znaleźć prawdziwy początek programu i tam przeskoczyć.
2. **Przerwy w środku programu.** Zaznaczenie na pasku przewijania i przycisk „Pomiń reklamę” albo automatyczny przeskok.

Wynikiem ma być **przenośny silnik** (logika i parametry), niezależny od konkretnej aplikacji. Silnik IPTV w mojej aplikacji prawdopodobnie wymienię na **OwnTV Core** (open source, Kotlin, Android: `github.com/ahXN00/OwnTV_Core`, moduły `core` i `player-core`, Live TV na ExoPlayer/Media3). Lepiej radzi sobie z moją liczbą kanałów, czyli **około 55 000**. Integracja z aplikacją ma teraz niski priorytet, opisz ją tylko w skrócie (sekcja 8).

## 2. Dane dostępowe (TAJNE)

- Playlista M3U z catch-upem 7 dni: w zmiennej `PLAYLIST_URL` w pliku `.env` w folderze projektu (wpisuję ją tam sam; ten prompt jej nie zawiera). Jeśli `.env` nie ma, poproś mnie o link jednym zdaniem.
- EPG XMLTV (±1 dzień): `https://epg.team/1.1.xml.tar.gz`

Zasady:
- Link do playlisty zawiera mój token. Nie wpisuj go do żadnego pliku w repozytorium, raportu ani commita. Czytaj go tylko z `.env` (dodanego do `.gitignore`) albo ze zmiennej środowiskowej.
- W raportach zamieniaj tokeny i loginy z linków na `<UKRYTE>`.
- Playlista ma około 55 000 kanałów, więc parsuj ją strumieniowo, bez wczytywania wszystkiego w pamięć. Kanały wybieraj po nazwie i `tvg-id`, a EPG dopasowuj po `tvg-id` (zapasowo po znormalizowanej nazwie).
- **Szanuj dostawcę.** Domyślnie najwyżej 2 zapytania naraz, chyba że pomiar pokaże, że więcej jest bezpieczne. Nie przekraczaj łącznie około 6 GB pobranych danych. Pobieraj najniższą jakość, gdy wystarcza. Przed testem kilku sesji naraz napisz mi jednym zdaniem, żebym wyłączył IPTV na telewizorze.

### Co już wiadomo o tej playliście (sprawdzone 5.12.2026)

- Playlista działa też pod `https://hls.gd/...` (ta sama ścieżka). Ma **349 kanałów**: 180 w grupie „2. Poland”, 11 informacyjnych, reszta to inne grupy.
- **Catch-up** jest opisany wyłącznie atrybutem `timeshift="N"`, bez `catchup` i `catchup-source`: 7 dni na 210 kanałach, 3 dni na 14, 0 na 124. Aplikacje IPTV traktują to jako rodzaj **shift**, czyli dopisują `&utc=START&lutc=TERAZ` do linku na żywo.
- **Linki kanałów:** `http://8.hls.gd/chNNN/mono.m3u8?token=…`. Każdy kanał ma własny podpisany token, który może wygasać albo być związany z IP, więc nie zapisuj starych linków na długo. Działają też przez `https://`.

### Zmierzone 5.12.2026 (z serwera w chmurze, nie z mojej sieci; 6 kanałów: TVN, Polsat, TVN 24, Polsat News, TVP Info, TV4)

Na Macu powtórz tylko szybki pomiar na 2 kanałach (czy w mojej sieci jest tak samo), nie cały etap 1.

- **Lista catch-upu jest od razu cała:** `&utc=START&lutc=TERAZ` zwraca `#EXT-X-ENDLIST` i zawsze ok. 3 h (10 800 s) od START, niezależnie od długości programu. Każdy fragment ma `#EXT-X-PROGRAM-DATE-TIME` (czas ścienny), pierwszy fragment = dokładnie START. Fragmenty 6,2–6,6 s.
- **Jedna jakość:** brak listy wariantów; H.264 1080i (25 lub 50 pól), 3,9–5,7 Mb/s, dźwięk MP2. „Najniższej jakości” nie ma.
- **Brak znaczników reklam** (CUE-OUT/IN, DATERANGE, SCTE-35) na wszystkich 6 kanałach.
- **Szybkość:** jedno połączenie 4,7–4,9× czasu rzeczywistego (19–25 Mb/s), TTFB ok. 0,5 s; 2 zapytania naraz 8–9,5×, 4 naraz 16–18× (73–100 Mb/s), zero błędów.
- **Kilka sesji naraz:** odtwarzanie + drugi catch-up tego samego kanału + kanał na żywo, bez błędów i bez wyrzucania na żadnym kanale.
- **Range nie działa** (HTTP 200, całe ciało). Zamiast tego czytaj tylko początek fragmentu i zamykaj połączenie: ~700 KB wystarcza na pierwszą klatkę kluczową. Zmierzony koszt takiej próbki: średnio 684 KB, 1,2 s (TTFB 0,64 s), dekodowanie 0,28 s (4 próbki naraz).
- **Równoległość i cięcie próbki (pomiar 6.12, `prototype/par_bench.py`; 8 kanałów, 24 rundy na wariant, 1056 zapytań, 0 błędów):**
  - runda 4 / 6 / 8 próbek naraz (700 KB, z dekodowaniem): mediana 1,32 / 1,36 / 1,41 s; TTFB 0,60–0,61 s, nie rośnie przy 8 naraz;
  - ze strumieniowym cięciem po pierwszej klatce kluczowej (`prototype/ts_cut.py`): 118–132 KB na próbkę, runda 1,07 / 1,11 / 1,17 s;
  - na 190 zapisanych pełnych fragmentach 21 kanałów cięcie zawsze daje klatkę: średnio 148 KB, mediana 139 KB, p95 293 KB, maks 393 KB (`prototype/idr_size.py`).
- **Klatki kluczowe co 0,8–1,2 s**, fragment zaczyna się od klatki kluczowej. Ale pierwsza *wyświetlana* klatka bywa klatką B z poprzedniej GOP (TVP Info: kaszana z bloków). Dekoduj samą klatkę I (`-vf select='eq(pict_type,I)'`, na Androidzie: pierwsza klatka z flagą klucza).
- **Wniosek: tryb A** (sekcja 4.5) dla całego dostawcy. Poprzednie przypuszczenie o trybie C było błędne.
- **EPG:** nagłówek playlisty wskazuje `https://epg.team/3.1.xml.gz`. Użyj go, jeśli `1.1.xml.tar.gz` nie pokrywa tych `tvg-id` (format `chNNN`).
- Nazwy kanałów mają prefiks `PL: `, np. „PL: Polsat HD”, „PL: Polsat News HD”.

## 3. Co już ustalono (nie powtarzaj tej analizy)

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

## 3a. Wyniki testów z 5.12.2026 (prototyp, 6 programów z 4.12)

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
3. Reguła „≥ 80% P” przy 4 próbkach odrzuciła prawdziwy start Polsatu w wariancie szybszym. Wtedy dodane zagęszczanie okna; od 6.12 wystarcza sprawdzanie sąsiadów próbki R (4.2).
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

## 3b. Sprawdzian na 15 nowych kanałach (5.12.2026, programy z 4–5.12)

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

Wyniki: `prototype/out_holdout/` (zamrożony kod, log `out_holdout_run.log`) i `prototype/out_fix/` (po poprawkach, wszystkie 21 programów, tryb `--quick`). Metryki: `python3 -I prototype/evaluate.py prototype/out_fix prototype/ground_truth_all.json` (wszystkie warianty; jeden wariant: `--variants list16/ncc/mainbest`).

## 3c. Optymalizacja 6.12.2026 (analiza zewnętrzna, poprawki P1–P10)

Zewnętrzna analiza architektury wskazała 11 problemów (P1–P11). Wdrożone są P1–P10. Pełny raport z liczbami: `OPTYMALIZACJA_2026-12-06.md`.

**Skuteczność bez zmian.** Prawdziwy przebieg na tych samych 21 programach (`prototype/out_opt/`) daje 18/21, z identycznymi lądowaniami jak 5.12, także przy 6 i 8 zapytaniach naraz i przy zimnym starcie.

**Czas do wyniku** (zmierzony czas rundy u dostawcy × rundy z prawdziwego przebiegu; z serwera w chmurze, nie z sieci domowej). **Uwaga, ta tabela jest za optymistyczna:** liczyła pełne fragmenty granicy jako jedną falę po 1,33 s. Poprawione wartości są w sekcji 3d. Dla 6 naraz z cięciem TS to 4,8 s i 10/21, a nie 4,4 s i 20/21.

| Konfiguracja | Czas średnio | Zakres | ≤ 5 s |
|---|---|---|---|
| przed (5.12): 4 naraz, 700 KB | 7,3 s | 5,5–10,9 s | 0/21 |
| po: 4 naraz, 700 KB, pełne fragmenty granicy na zapas | 6,5 s | 5,3–9,5 s | 0/21 |
| po: 4 naraz, cięcie TS | 5,6 s | 4,3–7,8 s | 10/21 |
| po: 6 naraz, cięcie TS | **4,4 s** | 3,3–7,0 s | **20/21** |
| po: 8 naraz, cięcie TS | 3,9 s | 2,3–6,3 s | 16/21 |

**Odporność na utratę próbek** (`prototype/fail_sim.py`, 200 losowań × 21 programów, 10% próbek utraconych; poprawne wśród przebiegów, które da się ocenić bez sieci):

| Kod | Bez ponowienia | Z 1 ponowieniem |
|---|---|---|
| przed: utracona próbka = 0,0 = reklama | 76,3% | 85,0% |
| P1 dokładnie z analizy: sam None | 65,2% | 83,5% |
| po: None + pytanie o sąsiadów | **82,3%** | **85,4%** |

Bez utraty: 85,7%. Najwięcej daje ponowienie. Sam None z analizy gubił bloki (32% programów z reklamami bez przewinięcia), więc dodałem sąsiadów (sekcja 4.2). Fałszywych przewinięć programów bez reklam nie było w żadnym wariancie, także w kodzie „przed” (analiza podawała 4,2%).

**Koszt CPU:** `ChannelModel.score()` liczy tylko w ramkach (ROI) aktywnych składowych: 1,7 → 0,04 ms na klatkę (~40×), wyniki identyczne (różnica ≤ 3·10⁻⁷ na 3167 klatkach).

**Nie wdrożono:**
- **P11** (długa czerń zachodząca za `t_logo`): analiza nie dała poprawki, tylko eksperyment 3 (czerń z głośnym dźwiękiem to nie przerwa). TV 6 dalej +1,2 s, w kryterium.
- **Zmiana `strong` na 0,8 s:** analiza ostrzega przed nią (dopasowanie do jednego kanału).

**Do sprawdzenia na urządzeniu:** 6–8 zapytań naraz i cięcie TS w sieci domowej, obok grającego ExoPlayera (eksperyment 1 analizy). Pełne fragmenty przy 6–8 naraz są już zmierzone w chmurze (sekcja 3d).

## 3d. Sprawdzenie 6.12.2026: nowy niezależny zbiór 95 programów, pełne fragmenty przy 6–8 naraz

Pełny raport: `SPRAWDZENIE_2026-12-06.md`.

**Holdout 2.**
- **Wybór:** reguła wyboru i kod (`prototype/frozen_holdout2/`, ten sam detektor co po 3c) zamrożone przed przebiegiem. 96 programów z 36 kanałów (15 nowych), 3–5.12, rano, popołudnie i wieczór. Losowo spośród programów 20–150 min, bez telezakupów i bez 21 starych programów.
- **Prawda:** oznaczona ręcznie na ślepo, przed odczytem wyników (`prototype/ground_truth_holdout2.json`, sha256 w `holdout2_frozen.sha256`).
- **Poza oceną:** Metro 5.12 21:20, bo dostawca zwraca złą listę fragmentów.

| 6 naraz, cięcie TS | Wynik | 95% CI |
|---|---|---|
| ściśle (−5…+2 s; bez reklam: brak przewijania) | **59/95 = 62%** | 52–71% |
| start w oknie EPG −120…+480 s | 58/88 = 66% | 56–75% |
| przewija w głąb programu (szkodzi) | 9/95 = 9,5% | |
| nie przewija albo zostawia część reklam lub zapowiedzi (jak bez funkcji) | 27/95 = 28% | |
| programy bez reklam: nie przewinął | 10/10 | |

4 i 8 naraz dają tę samą skuteczność. 86% z 21 starych programów było zawyżone przez strojenie na nich.

**Przyczyny 36 błędów:**

| Przyczyna | Liczba |
|---|---|
| logo kanału widoczne na zapowiedziach przed programem (detektor bierze je za program) | 16 |
| czołówka bez logo kanału, ucina 2–59 s (szkodliwe; TVN 24, Polsat News ×3, wPolsce ×2, Polsat 2, TV Puls 2) | 8 |
| start poza oknem | 6 |
| brak modelu logo | 3 |
| krótki blok | 2 |
| niejednoznaczna prawda | 1 |

Skuteczność według typu kanału:

| Typ kanału | Wynik |
|---|---|
| ogólne | 76% |
| płatne rozrywkowe | 66% |
| naziemne tematyczne | 61% |
| informacyjne | 47% |
| sportowe | 50% |

Warunek z 5.12 („planszę końca przerwy wdrażaj, gdy na nowym zbiorze < 90%”) jest spełniony. **Holdout 2 jest teraz zbiorem roboczym**, a skuteczność po poprawkach podawaj dopiero z holdout 3 (nowe dni, kod zamrożony).

**Pełne fragmenty granicy przy 1–8 naraz** (`prototype/full_bench.py`, `results/full_bench_2026-12-06/`):
- fala 1 / 4 / 6 / 8 pełnych fragmentów (~4,1 MB) trwa 1,38 / 1,50 / 1,57 / 1,57 s (mediana);
- przy 8 naraz ~163 Mb/s, 0 błędów;
- pełne fragmenty pobierane na zapas nie spowalniają rund próbek (fale mieszane).

**Poprawiony model czasu** (`replay.py`, `est_time`):
- zmierzone fale pełnych fragmentów;
- dwa etapy granicy;
- gotowość fragmentów pobranych na zapas;
- `--bandwidth` dla łącza domowego.

| Konfiguracja | 21 starych: średnio (≤ 5 s) | holdout 2: średnio, mediana (≤ 5 s) |
|---|---|---|
| przed (5.12): 4 naraz, 700 KB | 7,9 s (0/21) | |
| 4 naraz, cięcie TS | 6,0 s (5/21) | 6,6 s, 6,3 s (19/95) |
| 6 naraz, cięcie TS | 4,8 s (10/21) | 5,6 s, 5,0 s (47/95) |
| **8 naraz, cięcie TS** | **4,2 s (16/21)** | **5,0 s, 4,2 s (66/95)** |
| 8 naraz, łącze 100 / 50 Mb/s | 4,5 / 5,7 s | 5,3 / 6,3 s |

Rekomendacja zmienia się na **8 naraz** (jeśli w sieci domowej nie rośnie TTFB). W sieci domowej o czasie decydują pełne fragmenty granicy (8 × 4,1 MB).

**Pamięć przesunięcia M per kanał:** odtworzenie planera z M z pozostałych programów kanału nie skraca czasu (rundy 3,75 → 3,79). Rozrzut startów na kanale to mediana 94 s, więcej niż krok planera. Nie wdrażaj.

**Bez yadif** (eksperyment 2 analizy, 24 losowe programy holdout 2):
- ten sam stan i lądowanie w 24/24;
- dekodowanie klatki 181 → 122 ms (mediana).

Usunięte z `adskip_detect.py`.

**Nie zrobione:**
- P11 (czerń z głośnością): żaden błąd holdout 2 nie wynika z czerni;
- przerwy w środku programu: najpierw sygnał końca przerwy.

## 3e. AdSkip v2 i ślepy holdout 3 (6.12.2026 wieczór)

Pełny raport: `ADSKIP_V2_2026-12-06.md`. Rekomendacje: `docs/analiza_zewnetrzna_v2/rekomendacje_v2_2026-12-06.txt` (nadrzędne).

**Wdrożone:**
- #1 strażnik pustej maski, maska narożna, bramka migotania;
- #2 profile STD / PROMO_WITH_LOGO / ALWAYS_ON_LOGO, pamięć plansz z innych programów kanału (OCR tesseract zamiast ML Kit, dHash + NCC, role AD_END / AD_START / PROMO_END);
- #3 lądowanie NEWS_BAR (plansza / cięcie + cisza / −8 s), default_back 2,0 s;
- #4 leniwa granica 1-etapowa; n_pes=1 odrzucone (dekoduje 146/400);
- #5 okno do +900 s;
- #6 pewność HIGH/LOW.

**#7 holdout 3:**
- 120 programów, 40 kanałów (4 nowe zagraniczne), dni 1, 2 i 6.12.
- Reguła wyboru, prawda (ślepo) i kod v2 zamrożone przed przebiegiem.

**Wyniki** (6 naraz, ściśle / szkodliwe / czas w chmurze):

| | holdout 2 (dev) | holdout 3 (ślepy) |
|---|---|---|
| v1 | 62,1% / 9,5% / 5,57 s | 55,8% / 8,3% / 5,49 s |
| v2 zamrożone | 72,6% / 5,3% / 5,07 s | **53,3% / 14,2% / 4,94 s** |
| v2.1 (po holdoucie 3) | 65,3% / 3,2% / 5,77 s | 54,2% / 5,8% / 5,74 s |

**Wnioski:**
- **v2 nie generalizuje.** Leniwa granica #4 daje 9 z 13 pogorszeń na holdoucie 3 (ląduje 3–13 s w programie, bo nie widzi ciszy/czerni ani wcześniejszego wejścia logo).
- Krótkie bloki LOW: 1 trafienie i 3 szkodliwe na 6.
- Na obu zbiorach pomaga tylko lądowanie NEWS_BAR: holdout 3, 18 programów z belką, szkodliwe 2 → 0.
- PROMO_WITH_LOGO na holdoucie 3: ściśle 14 → 12, szkodliwe 0 → 3.
- Licencja, holdout 3: KRRiT v1 66,7%, v2 62,4%, v2.1 64,5%; zagraniczne 18,5% / 22,2% / 18,5%.
- **v2.1** (domyślna w `prototype/adprobe_v2.py`; `--lazy-boundary --short-low` = zamrożone v2) wycofuje #4 i krótkie bloki LOW.
- Cel < 2% szkodliwych nieosiągnięty.
- Holdout 3 jest teraz zbiorem roboczym.

## 4. Algorytm (strojony na 21 programach 5.12.2026, zoptymalizowany 6.12; na niezależnym holdout 2: 62%, popraw według 3d; v2 i v2.1: sekcja 3e)

Wspólny kod detektora jest w `adskip_detect.py`, prototyp i symulacja planera w `prototype/adprobe.py` (sekcja 3a). Odtwarzanie planera i lądowania bez sieci na zapisanych danych 21 programów: `python3 -I replay.py data/adskip_data_21.json --par 4,6,8`. Zacznij od nich zamiast pisać od zera.

### 4.1 Klatka i maska oprawy kanału

- **Klatka:** pierwsza klatka kluczowa fragmentu (`-skip_frame nokey` i `select=eq(pict_type,I)`), bez usuwania przeplotu, skalowanie **raz**, metodą area (średnia z bloków), prosto do 384×216 w skali szarości, bez pośredniego JPEG. Przy 1920×1080 to dokładnie średnia z bloków 5×5. Python i Kotlin muszą skalować identycznie. Bez `yadif` od 6.12. Średnia 5×5 i tak łączy oba pola. Na 24 programach wynik był ten sam, a dekodowanie o ~1/3 szybsze (sekcja 3d). W Kotlinie też nie usuwaj przeplotu.
- **Maska z wielu programów:** klatki uczące rozłóż na całej liście catch-upu (u tego dostawcy 3 h, czyli kilka programów). Maska z jednego programu łapie jego napisy (TVN: „DETEKTYWI”, Polsat: plakietka „premiera”) i na zmierzonych danych dawała błąd startu 50–160 s.
- **Uczenie dwuetapowe** (reklamy zajmują do 25–30% czasu i zaniżają stałość prawdziwego logo):
  1. maska wstępna: stałość krawędzi (`|dx|+|dy| > 24`) ≥ 0,45,
  2. wynik każdej klatki uczącej na masce wstępnej; zostaw górne 60% klatek (odrzuć dolny klaster = reklamy),
  3. maska końcowa: stałość ≥ 0,80 tylko na klatkach programu.
- **Pasy letterbox:** wiersz/kolumnę, gdzie maska zajmuje > 50%, usuwaj tylko wtedy, gdy obszar za linią jest naprawdę czarny (średnia jasność < 15). Ślepe cięcie wycinało belkę informacyjną TVN 24 / Polsat News / TVP Info.
- **Składowe spójne** (osobne wyspy: logo, zegar, belka, piktogram wieku 7/12/16/18), oceniane **osobno**. Główna składowa = największa stałość × powierzchnia; stabilne = stałość ≥ 0,9 (do 3). Wynik klatki = max(główna, najlepsza ze stabilnych), nie średnia z całości: zniknięcie belki („PILNE”, inny układ) albo innego piktogramu wieku nie zbija wtedy wyniku.
- **Wynik składowej:** `ncc`, korelacja kształtu mapy gradientu w ramce składowej z jej wzorcem (średni gradient z klatek programu), na pikselach maski z marginesem 1 px. Nie zależy od kontrastu, więc łapie półprzezroczyste logo na jasnym tle i odrzuca reklamy z własnym logo w tym samym rogu (Polsat: „agata” – odsetek krawędzi 0,48, `ncc` 0,01).
  - Gradient liczony tylko w ramkach (ROI) aktywnych składowych (główna + do 3 stabilnych), wzorzec znormalizowany raz przy nauce (średnia 0, norma). Wynik identyczny jak pełnoekranowo z `np.corrcoef`, ~40× szybciej (3c).
  - Cechy `ori` (orientacja gradientu) i `edge` (odsetek krawędzi), porównane w 3a, usunięte 6.12: nie wpływały na decyzje.
- **Progi** względem mediany wyniku klatek programu (med):
  - histereza: wejście w program ≥ 0,50 × med, zejście do reklamy ≤ 0,30 × med (bez migotania na jasnych klatkach);
  - stan początkowy histerezy z pierwszej **jednoznacznej** próbki (≥ wejście albo ≤ zejście). Pojedyncza próbka pomiędzy progami na lewym brzegu tworzyła fałszywe R (Polsat Cafe przy 6 naraz: 3 zbędne rundy);
  - próg Otsu usunięty 6.12 (był tylko diagnostyką; na TVP Info ciął program na pół).
- Maskę uczysz od nowa, gdy mediana wyniku w programie wyraźnie spada (świąteczne logo, oprawa „pilne”, wybory).
- **Znana słabość (otwarta):** na TVP Info poprzedni program (serwis z tą samą belką i logo) miał wynik 0,5–0,6, a „Forum” 0,99. Główna składowa maski objęła stały w „Forum” obszar tytułu na belce. Próg wejścia 0,50 × med leży wtedy tuż pod wynikiem zwykłego programu. Sprawdź na większym zbiorze medianę wyniku osobno dla każdego programu na liście. Jeśli któryś ma < 0,7 × mediany ogólnej, licz progi od dolnego kwantyla (np. 20%) wyników klatek programu albo dziel składowe drobniej (logo i zegar osobno od belki).

### 4.2 Reguły czasowe

- **Potwierdzenie programu:** pełne 60 s danych za przejściem R→P (nie akceptuj na brzegu okna z mniejszą ilością danych); co najmniej 80% próbek P i nigdy dwa R z rzędu.
  - „Dwa R z rzędu” dotyczy **sąsiednich fragmentów**, nie sąsiednich próbek. Każdą próbkę R w oknie potwierdzenia sprawdź pobraniem fragmentów obok. Na TV4 przy rzadkich próbkach blok 3 fragmentów (+1…+14 s) wyglądał jak jedno R i planer przyjął start 25 s za wcześnie.
  - Pojedyncze R w oknie potwierdzenia sprawdza właśnie pobranie sąsiadów; osobne „zagęszczanie okna” usunięte 6.12 jako zdublowane. Na Polsacie jedna ciemna scena programu (+102 s) odrzucała prawdziwy start.
  - Dwa **sąsiednie** fragmenty R w oknie potwierdzenia odrzucają kandydata od razu, bez dalszych rund (TTV: 2 rundy mniej). Odrzucony kandydat jest pamiętany po fragmencie b.
- **Nieudana próbka (błąd sieci albo nie da się zdekodować) to stan „nieznany”, nie reklama** (`feed(i, None)`). Adapter ponawia ją raz; dopiero potem przekazuje None.
  - Dawniej wynik 0,0 = R: kilka utraconych próbek w programie bez reklam dawało fałszywy blok (test: przewinięcie do +41 s).
  - Zamiast nieudanego fragmentu planer pyta o obu sąsiadów. Przy kroku 3 fragmentów każdy blok 3 fragmentów dalej zawiera próbkę. Sam None (jak w analizie) gubił bloki: przy 10% utraty 65,2% poprawnych, z sąsiadami 82,3% (3c).
  - Gdy nie da się zawęzić, bo fragment pomiędzy się nie udał, granicę rozstrzygają pełne fragmenty a…b. Gdy nie da się sprawdzić długości bloku, kandydat jest odrzucany (strona bezpieczna).
- **Blok bez oprawy przed programem ≥ 15 s**, liczone od pierwszego fragmentu R do pierwszego fragmentu P (przy fragmentach 6,2–6,6 s to ≥ 3 fragmenty R z rzędu). Jeśli przed blokiem nie ma jeszcze próbki, pobierz fragment, który musiałby jeszcze należeć do bloku. Pojedynczy fragment R to ciemna scena programu (TVP Info −167 s, Polsat +102 s) albo jeden spot między zapowiedziami z logo (TV4 −26 s). Zmierzone bloki przed programem: TV4 ~17 s (+1…+17,7), Polsat ~20 s, TVN ~50 s, TVN 24 i Polsat News kończą się na +1,4 i +16,3 s. W 3b jeden z 13 bloków był krótszy: Polsat 2, ~10 s (plansza „ogłoszenie nadawcy” i jeden spot). Planer go pominął, czyli nie przewinął 84 s zapowiedzi; to strona bezpieczna. Plansza „ogłoszenie nadawcy” może tu pozwolić przyjąć krótszy blok (3b).
- **Okno szukania startu: od EPG − 120 s do EPG + 180 s.** Na TVP Info planer z oknem od −180 s znalazł przejście 2,5 min przed EPG, czyli koniec poprzedniego programu.
- **Trzy stany okna startu:**
  - `R→P` (blok bez oprawy, potem program): przewiń;
  - `P→R→P` (poprzedni program, napisy końcowe lub zapowiedzi **z logo**, potem reklamy, potem program): przewiń, jeśli blok bez oprawy zaczyna się przed EPG+180 s. Później to już przerwa w programie;
  - `samo P` (program już trwa albo kanał bez reklam) i `samo R` (błąd maski albo duże opóźnienie): **nie przewijaj**.
- **Przerwa w środku programu:** najwyżej 20 min (Polska łączy dwa bloki na przełomie godziny), pod warunkiem pewnego powrotu oprawy po bloku. Dłuższa oznacza błąd, więc nie pomijasz.

### 4.3 Dokładna granica (asymetryczny margines)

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

### 4.4 Pamięć per kanał, start zimny i ciepły

- Zapamiętuj per kanał:
  - maskę i wzorce składowych, zbudowane jako część wspólna z kilku programów: piktogramy wieku i chwilowe belki odpadną albo trafią do maski pomocniczej;
  - progi;
  - ~~medianę przesunięcia prawdziwego startu względem EPG (M)~~: sprawdzone 6.12, nie skraca czasu (rozrzut startów na kanale ~94 s, sekcja 3d); planer zaczyna od EPG (M = 0).
- **Ciepły start** (maska w pamięci): tylko planer startu. Cel ≤ 5 s jest osiągalny tylko tak.
- **Zimny start** (nowy kanał): 16 klatek uczących rozłożonych na całej liście catch-upu (kilka programów), próg stałości 0,85–0,90. To 4 rundy po 4 próbki (≈ 5,4 s) albo 2 rundy po 8. Pełną maskę (30 klatek) douczaj w tle podczas oglądania. Recenzja proponowała 6–8 klatek, ale na danych z 5.12 (sekcja 3a):
  - 8 klatek z jednego programu łapało jego napisy (TVN: „DETEKTYWI”, start nieznaleziony), a na TVN 24 pomijało 14,5 s programu;
  - 8 klatek z całej listy zawodziło na TVN, TVN 24 i TV4;
  - 16 klatek dawało ten sam fragment startu co 30 klatek na wszystkich 6 kanałach;
  - na 15 kanałach z 3b 16 klatek dało to samo lądowanie co 30 klatek wszędzie poza wPolsce (+14,0 zamiast +9,9 s, oba błędne), czyli też 12/15.
- Na zimno odtwarzaj od razu od EPG i przeskakuj do przodu, gdy wynik będzie gotowy (4.5).
- **Start-over** (program trwa na żywo od kilkunastu minut): fragmentów z dalszej części programu jeszcze nie ma. Użyj maski z pamięci albo ucz z dostępnego zakresu listy (u tego dostawcy lista sięga 3 h wstecz, więc obejmuje poprzednie programy).

### 4.5 Planer próbek i tryb pobierania

| Wynik pomiaru | Tryb |
|---|---|
| Lista fragmentów catch-upu od razu cała (ENDLIST albo pełna długość), co najmniej 2 zapytania naraz bez wyrzucania sesji, pobieranie ≥ 2× szybciej niż odtwarzanie | **A** |
| Lista cała, ale równoległe zapytania albo druga sesja psują odtwarzanie | **B** |
| Lista rośnie w czasie rzeczywistym (`?utc=`) albo catch-up to jeden strumień TS (brak listy fragmentów: każda próbka to nowy link od danej sekundy; bufor do przodu w trakcie odtwarzania można pożyczyć z B) | **C** |

**Planer startu = czysta maszyna stanów** (`StartPlanner` w `adskip_detect.py`). Zwraca listę fragmentów do pobrania i przyjmuje wyniki. Nie robi I/O, więc ten sam kod działa w trybach A, B i C.

- Planer liczy w **indeksach fragmentów**, nie w sekundach. Krok k = round(20 s / długość fragmentu), u tego dostawcy 3 fragmenty (~19,5 s). Blok ≥ 20 s zawiera ≥ 3 początki fragmentów, więc próbka co 3. fragment zawsze go trafi. Blok 13–19 s (TV4: ~17 s) trafi tylko wtedy, gdy obejmuje 3 początki. Na większym zbiorze policz, ile bloków jest krótszych niż 19,5 s; jeśli dużo, użyj k = 2 kosztem jednej rundy więcej. Na 18 programach z reklamami (3a, 3b) krótsze były dwa: TV4 (~17 s, trafiony) i Polsat 2 (~10 s, pominięty przez minimum 15 s, nie przez krok).
- Fala 1, równolegle: m − k, m, m + k, m + 2k (m = fragment z czasem EPG + M); przy `par` = 6/8: m − k … m + (par − 2)k.
  - Recenzja proponowała M i M + 90 s, a pierwsza wersja M − 30, M, M + 30, M + 60 s. Krok 30 s w sekundach, przyciągany do fragmentów, przeskoczył 17-sekundowy blok na TV4 (próbki −6 s i +28 s, obie z logo). Krok 90 s przeskakiwałby go jeszcze częściej, bo poprzedni program, napisy i zapowiedzi też mają logo (TVN, Polsat, TV4).
  - Przy dostawcy z limitem 2 zapytań wyślij falę w dwóch połowach.
- Jest przejście R→P: wyszukiwanie wielosekcyjne (do 4 punktów naraz) aż do sąsiednich fragmentów, a w tej samej fali próbki potwierdzające +30 i +60 s oraz sąsiedzi każdej próbki R w oknie potwierdzenia (4.2).
- Same R: skoki do przodu o k, 2k, 4k… fragmentów, ale tylko do końca okna; przy dużym `par` wolne miejsca rozkładają się równo do końca okna (dawniej przy 8 naraz połowa próbek szła poza okno, do +2458 s). Same P: wstecz (do EPG − 120 s) i do przodu (do EPG + 180 s), razem do `par` próbek; gdy wstecz nie ma już miejsca, wszystkie idą do przodu.
- **Limit próbek** = max(28, 5 × par + 8): przy 8 naraz stałe 28 kończyło TTV „limitem”.
- **Pełne fragmenty granicy na zapas** (`speculative_boundary`): gdy fala ma mniej próbek niż `par`, a jest już wąski kandydat R→P (≤ 3 fragmenty), wolne miejsca pobierają w całości b, b − 1, … Oszczędza zwykle rundę pełnych fragmentów; przy odrzuconym kandydacie kosztuje tylko transfer.
- **Liczba zapytań naraz:** u tego dostawcy 4, 6 i 8 naraz bez błędów i bez wzrostu TTFB (sekcja 2). Rekomendacja od 6.12: 8 (po pomiarze pełnych fragmentów: 4,2 s zamiast 4,8 s przy 6), o ile w sieci domowej obok grającego ExoPlayera nie rośnie TTFB; inaczej 6.
- **Wariant szybszy** (`fine_gap=3`) usunięty 6.12: po pobieraniu na zapas nie dawał zysku czasu, a miał osobną ścieżkę bez zapasowego lądowania (zamrożony kod: brak lądowania na TTV i TVN Style).
- **Odtwarzanie w czasie szukania:** przy wyniku `samo P` niczego nie przewijasz, a ustalenie tego trwa najdłużej (TVP Info: 5 rund). Dlatego nie blokuj odtwarzania na cały czas szukania. Pokaż ładowanie najwyżej przez ~3 s. Jeśli wyniku nie ma, zacznij od EPG i przeskocz **do przodu**, gdy przyjdzie R→P. Nigdy nie cofaj automatycznie o więcej niż kilka sekund.
- Próbki siatki i zawężania czytają tylko początek fragmentu. Z Range: zakres bajtów. Bez Range (ten dostawca): strumień TS tylko do końca pierwszej klatki kluczowej, potem zamknięcie połączenia (`prototype/ts_cut.py`):
  - licz początki PES (flaga PUSI) na ścieżce wideo i przerwij na początku trzeciego: klatka kluczowa plus jeden PES, bo przy przeplocie drugie pole albo początek następnej klatki domyka dekodowanie;
  - bezpiecznik 700 KB; gdy pierwszy PES nie ma NAL IDR/SPS, czytaj zwykłe 700 KB;
  - średnio 148 KB zamiast 700 KB, wynik klatki różni się o ≤ 0,045 (p95 0,008) od dekodowania z 700 KB.
- Pełny fragment pobierasz tylko dla 1–2 fragmentów granicznych (4.3).
- Jeśli HLS ma osobny wariant audio (`#EXT-X-MEDIA:TYPE=AUDIO`), fragment wideo nie zawiera dźwięku. Do ciszy pobierz wtedy odpowiadający fragment audio.
- Środek programu (tryb A): rzadki skan w tle co 30–60 s, do 10 min przed bieżącą pozycją, i te same reguły. B i C jak wcześniej:
  - B: duży bufor do przodu tylko dla catch-upu i analiza klatek kluczowych z danych, które odtwarzacz i tak pobiera;
  - C: wykrycie zniknięcia oprawy na bieżąco, potem próbki nowymi linkami.

**Krok 0 we wszystkich trybach:** jeśli lista catch-upu zawiera `#EXT-X-CUE-OUT/IN`, `#EXT-X-DATERANGE` ze SCTE35 lub `#EXT-OATCLS-SCTE35`, użyj tych znaczników. U tego dostawcy ich nie ma.

## 5. Etap 1: pomiary u dostawcy

Pełny pomiar 6 kanałów jest już zrobiony (sekcja 2). Na Macu powtórz go tylko na 2 kanałach, żeby sprawdzić, czy w mojej sieci wyniki są podobne (szybkość, równoległość, sesje). Użyj `catchup_probe.py` (obok musi leżeć `adskip_detect.py`). Najpierw przeczytaj oba pliki. Przygotowanie: `brew install python ffmpeg` (jeśli brak), `pip3 install numpy pillow`.

Przykład:

```
set -a; source .env; set +a
python3 catchup_probe.py "$PLAYLIST_URL" --epg "https://epg.team/1.1.xml.tar.gz" \
  --channels "TVN,TVN24" --frames --max-parallel 2
```

Skrypt czyta playlistę strumieniowo, linia po linii. Tokeny zapamiętuje tylko z linku playlisty i wybranych kanałów. Kanał wybiera według rankingu: dokładna nazwa, polska grupa lub prefiks `PL:`, `tvg-id`, dni catch-upu.

Skrypt sprawdza:
- rodzaj catch-upu z atrybutów M3U (`catchup`, `catchup-source`, `catchup-days`, także z nagłówka `#EXTM3U`),
- link catch-upu złożony tak jak aplikacje IPTV (shift `?utc=&lutc=`, append/default z szablonem, flussonic `index-START-DUR.m3u8`, Xtream `/timeshift/…`),
- HLS czy TS, czy lista jest cała, PDT, znaczniki reklam,
- prędkość względem odtwarzania, czas do pierwszego bajtu, 2 i 4 zapytania naraz, test kilku sesji (A gra, B otwiera ten sam kanał 20 min dalej, C kanał na żywo),
- Range, odstęp klatek kluczowych,
- klatki i maskę.

Dopasuj nazwy kanałów do tego, co faktycznie jest w playliście. Wynik etapu: tryb A, B lub C dla dostawcy (i ewentualne wyjątki per kanał) oraz zmierzony koszt jednej próbki: czas do pierwszego bajtu, MB, czas pobrania, czas dekodowania.

## 6. Etap 2: zbiór testowy i prawdziwe granice

- **Zakres:** co najmniej 15 programów z co najmniej 8 kanałów:
  - ogólne: TVN, Polsat, TVP1, TVP2, TV4, TVN7, Polsat 2, TV Puls itp.,
  - informacyjne: TVN24, Polsat News, TVP Info, Republika itp.
  - Mieszaj prime time i dzień. Uwzględnij programy z przerwami w środku (seriale, rozrywka) i bez nich (filmy na TVP bywają bez przerw).
- **Podział:** 10 programów do strojenia i co najmniej 5 **odłożonych** (holdout: inne pory dnia albo inne kanały). Na odłożonych liczysz metryki dopiero na końcu, bez dalszego strojenia, żeby nie dopasować parametrów pod ten konkretny zbiór.
- **Stan na 5.12:** 21 programów z 21 kanałów (`prototype/ground_truth.json` i `prototype/ground_truth_holdout.json`) już posłużyło do strojenia, także 15 z sekcji 3b. Nowy zbiór odłożony wybierz z innych dni i pór (rano, późny wieczór, weekend) i zamroź kod przed przebiegiem, jak w 3b. Przerw w środku programu jeszcze nie testowałem na żadnym kanale.
- **Klatki:**
  - w oknie startu każdy fragment (~6,5 s), jak w `prototype/adprobe.py`;
  - przy granicy wszystkie klatki kluczowe (`--dump-keyframes OD:DO`);
  - w środku programu najpierw rzadka siatka co 60 s. Zagęszczaj dopiero wokół znalezionych przerw, plus 2–3 losowe wycinki kontrolne na program.
- **Arkusze kontaktowe** (np. 10×N miniatur z czasem i wynikiem), żeby oglądać wiele klatek naraz. Nie oglądaj gęstych arkuszy całych programów, to za dużo obrazów.
- **Prawdziwe granice:** ustal je **sam, oglądając klatki**:
  - gdzie kończy się blok reklamowy i zaczyna program,
  - gdzie są przerwy w środku programu.

  Zapisz je do `ground_truth.json` z dokładnością do około 2 s (zagęść klatki przy granicy). Przy wątpliwościach (plansza sponsora, zapowiedź) zapisz, czym jest, i traktuj ją jako „do pominięcia razem z reklamami”, chyba że ma logo i jest częścią programu.
- **Notatki:** zapisuj, jak wyglądają przerwy na poszczególnych kanałach: czy jest plansza „REKLAMA”, czy sponsorzy mają logo, czy zapowiedzi mają logo. Już wiadomo (sekcje 3a i 3b): plansza „reklama” kończy blok (TVN 24, TVN 24 BiS, Polsat News, TVP 1, TVN Turbo, TV 6, wPolsce), „ogłoszenie nadawcy” go otwiera (Polsat, Polsat 2, TV4, TTV), zapowiedzi Polsatu i TVP oraz napisy końcowe TVN mają logo.
- Zacznij od `prototype/ground_truth.json` (6 programów z 4.12) i `prototype/ground_truth_holdout.json` (15 programów z 4–5.12), ustalonych z klatek kluczowych, i dopisuj kolejne.

## 7. Etap 3: prototyp, ocena i poprawki

1. **Prototyp w Pythonie** według sekcji 4: rozwijaj `adskip_detect.py` i `prototype/adprobe.py`. Brakuje jeszcze: pamięci per kanał z przesunięciem EPG, przerw w środku programu i douczania maski w tle.
2. **Planer próbek** dla trybu z etapu 1. Symuluj go na zebranych danych ze zmierzonym kosztem próbki, osobno dla startu ciepłego i zimnego, i podaj:
   - ile zapytań i MB potrzeba na start programu i na cały program,
   - ile rund (fal równoległych) i czas do wyniku.
3. **Metryki**, osobno dla kanałów ogólnych i informacyjnych:
   - błąd startu programu w sekundach (mediana i 90. percentyl),
   - skuteczność i precyzja przerw,
   - **fałszywe pominięcia programu** (najgorszy błąd).
4. **Próg wystarczalności (moja decyzja z 5.12):** jeśli algorytm działa na ≥ 90% programów, **nie komplikuj go dalej**. Nie dodawaj nowych sygnałów ani reguł (np. OCR planszy), żeby naprawić pojedyncze kanały. Najpierw zmierz skuteczność na nowym zbiorze odłożonym. OCR planszy „reklama” (3b) wdrażaj tylko, jeśli wyjdzie tam < 90%. Pracę poświęć raczej na czas do wyniku, przerwy w środku programu i integrację.
5. **Cele:**
   - start w ±3 s w co najmniej 90% programów,
   - zero fałszywych pominięć dłuższych niż 10 s,
   - co najmniej 90% przerw w środku znalezionych,
   - start programu ustalony w ≤ 5 s od kliknięcia na moim łączu.
6. **Poprawki** (tylko poniżej progu z punktu 4): przy porażkach analizuj przyczynę na klatkach i zmieniaj algorytm (np. uczenie maski od nowa, plansza „reklama” jako dodatkowy sygnał). Każdą zmianę oceniaj na całym zbiorze strojącym, żeby nie poprawić jednego kanału kosztem innych. Zbiór odłożony tylko na końcu.
7. **Opcjonalnie, jeśli zostanie czas:** zbuduj Comskip ze źródeł (`github.com/erikkaashoek/Comskip`, wymaga `brew install autoconf automake libtool pkgconf argtable ffmpeg`) i porównaj go na 3–4 programach (15-minutowe okno startu, ustawienia domyślne oraz tylko logo, `detect_method=2`). Chcę wiedzieć, czy prostsze podejście jest mniej niezawodne.

## 8. Etap 4: przenośny silnik i krótko o integracji

- **`adskip-core` w Kotlinie/JVM**, bez zależności od Androida i **bez I/O**:
  - typy danych;
  - uczenie maski, wynik, progi, reguły czasowe, punkt lądowania;
  - planer próbek jako **czysta maszyna stanów**: zwraca listę żądanych fragmentów/znaczników czasu, przyjmuje zdekodowane klatki (płaszczyzna Y 384×216) i opcjonalnie RMS dźwięku albo przedziały ciszy. Ten sam silnik obsługuje tryby A, B i C, różni się tylko adapter, który pobiera dane;
  - interfejs pamięci per kanał;
  - dokładnie określone skalowanie: średnia z bloków (area), identycznie jak `scale=384:216:flags=area` w prototypie; przy 1920×1080 to bloki 5×5;
  - wyjście: początek programu i lista przerw z pewnością wyniku.
  - Testy jednostkowe na danych z etapu 3: zapisz małe obrazy 384×216 (PNG/`.npy`) i oczekiwane wyniki jako fixture, nie wideo. Testy deterministycznie przechodzą tryby A, B i C (symulowane odpowiedzi), a wyniki mają się zgadzać z prototypem w Pythonie.
- **Opis adaptera Androida, bez pełnej implementacji:**
  - pobieranie fragmentu i dekodowanie pierwszej klatki kluczowej (MediaCodec w trybie ByteBuffer, sama płaszczyzna Y; albo FFmpeg): strumieniowo tylko do końca pierwszej klatki kluczowej (4.5), jedno ponowienie przy błędzie, potem `feed(i, None)`,
  - kopia klatek kluczowych z danych pobieranych przez ExoPlayer: `ExtractorsFactory` dla TS; dla HLS własny `HlsExtractorFactory` albo kopia segmentów na poziomie `DataSource`,
  - większy bufor do przodu tylko dla catch-upu,
  - interfejs: znaczniki na pasku, okienko „Pomiń reklamę”, komunikat „Pominięto reklamy (1:42), cofnij”.
- **OwnTV Core:** sklonuj repozytorium i znajdź, gdzie składane są linki catch-upu i gdzie `player-core` tworzy ExoPlayera dla Live TV. Wypisz miejsca podpięcia w `INTEGRATION.md`, bez przebudowy aplikacji.
- **Mój obecny fork** (`github.com/stefankot/nuvio-tv-fork`, baza NuvioTV Reshaped), tylko jako odniesienie:
  - catch-up: `reshaped/livetv/LiveTvRepository.kt` (`replayChannel()`) i `LiveTvCatchupLinks.kt`,
  - kopia klatek kluczowych i dźwięku dla strumieni nie-HLS: `PlayerRuntimeControllerAutomaticSubtitleSync.kt` (`autoSyncExtractorsFactory()`), `seekpreview/local/VideoKeyframeTap.kt`, `KeyframeThumbnailDecoder.kt`,
  - HLS bez kopii: `PlayerMediaSourceFactory.kt` (`HlsMediaSource.Factory`),
  - bufor 45 s: `NuvioExoPlayerPerformanceHelper.kt`.

## 9. Wyniki i sposób pracy

- **Struktura folderów:**
  - `measurements/` (raporty pomiarów),
  - `dataset/` (klatki, arkusze, `ground_truth.json`),
  - `prototype/` (Python),
  - `adskip-core/` (Kotlin),
  - `REPORT.md`,
  - `INTEGRATION.md`.
- **`REPORT.md`** (po polsku, zwięźle):
  - wyniki pomiarów dostawcy i wybrany tryb z uzasadnieniem,
  - opis przerw na polskich kanałach,
  - ostateczny algorytm i parametry,
  - metryki przed i po poprawkach,
  - porażki, których nie udało się naprawić,
  - porównanie z Comskipem (jeśli było).
- **`STATE.md`:** aktualizuj go **po każdym ukończonym etapie i podetapie**, niezależnie od limitów (co zrobione, gdzie są pliki, następny krok, kluczowe decyzje). Zwykle nie widzisz procentowego zużycia limitu, więc nie czekaj na nie.
- **Limity:** jeśli wskaźnik limitu 5-godzinnego przekroczy 95% albo tygodniowego 97%, skończ bieżący krok, zapisz pracę (commit lub pliki, `STATE.md`) i podaj mi krótki, samodzielny prompt do kontynuacji: cel, stan, gdzie są pliki, następny krok, kluczowe decyzje.
- **Rzetelność:** podawaj zmierzone wartości, a nie szacunki. Jeśli czegoś nie udało się sprawdzić, napisz to wprost.
