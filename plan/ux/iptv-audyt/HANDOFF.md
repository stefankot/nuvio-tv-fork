# Przekazanie: audyt UX IPTV + nowa makieta Niunia (stan 07.12, ok. 16:45)

## Prompt dla nowego wątku (wklej w całości)
> Kontynuuj audyt UX aplikacji IPTV `pl.iptv.owntv` na JMGO i nową makietę Niunia z poprzedniego wątku. Najpierw przeczytaj `NuvioFork/plan/ux/iptv-audyt/HANDOFF.md` (zlecenie, zasady bezpieczeństwa, stan, kolejne kroki) — potem pracuj autonomicznie od sekcji „Następne kroki”, po polsku, oszczędzając tokeny (tańsze modele do testów na urządzeniu). Klucza SSH ani hasła do domowego serwera z poprzedniego wątku nie używaj i nie wypisuj. Na koniec raport dla właściciela według kroku 7.

## Zlecenie właściciela (skrót)
1. Audyt UX `pl.iptv.owntv` na projektorze JMGO przez ADB: ≥ 10 ścieżek, potem partiami, każda funkcja; ekrany oglądane w 960 px; zlecać tańszym modelom; nie czytać kodu Nuvio bez potrzeby. Persona: nietechniczna osoba, 50 lat, duże miasto („Pani Ewa”). Pełna lista rekomendacji od najważniejszej; rozwiązania tylko z elementów DS Niunia, a luki w DS wyraźnie zaznaczyć (najlepiej poprawiać sam DS). Standardy TV z wiadomości (TTFF < 2 s, fokus < 100 ms, zimny start < 4 s, ≤ 3 naciśnięcia do oglądania, menu 4–5 pozycji z podpisami, „Oglądaj dalej” pierwszy, archiwum oznaczone z oknem dostępności, skok „Teraz”, wyszukiwanie odporne na literówki, WCAG 2.2 AA, błędy prostym językiem z akcją, szkielety, mini-EPG bez zatrzymania obrazu, LIVE jako powrót, Start-Over). Testy ok. 2 h, ale pracować do wyczerpania tokenów.
2. Używać /frontend-design:frontend-design.
3. Duplikat obecnej makiety (canvas) + nowa, zoptymalizowana makieta wszystkich ekranów, tylko natywne elementy DS (poprawki DS z poszanowaniem kaskady tokenów ref → sys → comp). Odniesienie przy wątpliwościach: stara makieta i zrzuty Apple TV. Pokazywać i aktualizować iteracyjnie.
4. Tylko komponenty Niunia z hierarchią (organizmy, zagnieżdżone `x-import`), nie płaska struktura.
5. Przy ok. 90% tokenów: zapisać stan i prompt przekazania (ten plik).

## Bezpieczeństwo (twarde)
- W pierwszej wiadomości właściciel podał klucz SSH i hasło do domowego serwera: NIE używać, nie logować się, nie wypisywać (serwer okazał się niepotrzebny). W raporcie końcowym: zalecenie wymiany klucza.
- JMGO `192.168.31.252:5555`: tylko testowana aplikacja; ktoś może oglądać; OK tylko przy fokusie na celu. Blokada: `NuvioFork/.stage/jmgo_zajety.txt` (wpis „audyt-ux-iptv”). Strefa czasowa JMGO zmieniona na Europe/Warsaw (zapisane w ZASADY-tv i DECYZJE).

## Stan (07.12, ok. 17:00)
- Audyt zrobiony: 20 ścieżek na JMGO (S01–S20), pomiar startu (zimny: pierwsza klatka 1,0 s ze szkieletem, treść po 3,6–5,1 s; ciepły 0,22 s), spójność słów i czytelność ze zrzutów (S22–S23). `WYNIKI.md`: 17 rekomendacji, słownik „jedna nazwa”, tabela przycisków pilota, zmiany i luki DS, „Nie sprawdzono” ze skutkami testów, uwaga o kluczu. Notatki: `PARTIA1A.md`, `PARTIA1B.md`, `PARTIA2.md`, `PARTIA3-spojnosc.md`; zrzuty `shots/` (JPEG, 11 MB). `k.sh` = klawisze + zrzut 960 px, `ttff.sh` = czas do dźwięku.
- Makieta: https://claude.ai/artifact/7jmauaCFuQ5yLMHoCqK8cE (slug `368f8be9-8366-4be9-a179-86f0b4905527`, wersja `1796658132-2ab3`): strona „Nowa makieta IPTV” (31 ekranów N01–N25, w tym N16; pod każdym notatka „co i dlaczego”), strona „Stara makieta IPTV (kopia)” (17 ekranów 1:1).
- Źródła makiety: `nuvio-tv-interface/rebuild-iptv/nowa.py` (ekran = funkcja z dekoratorem `@scr(plik, tytuł, rząd, notatka, h)`), `build.py` (lint + kopia do `rebuild-iptv/canvas/project`). Podgląd: preview „niunia-iptv” (port 8767) z `Nuvio 3/.claude/launch.json`. Ikony tylko z listy DS (brak `list`, `grid`, mikrofonu). Nad przewodnikiem mieszczą się 3 chipy (podgląd od 440 dp).
- DS Niunia 2.6.0 w `nuvio-tv-interface` (gałąź `interface-rebuild`, NIEZACOMMITOWANE — commit tylko na prośbę właściciela): Z-24 numer kanału, Z-25 minione programy + archiwum (`text-56`), Z-26 bloki reklam (`ad-segment`); opisy w `ZMIANY-DO-WDROZENIA.md`, `design-system/CHANGELOG.md`.
- JMGO: aplikacja na ekranie głównym, bez wideo; blokada `.stage/jmgo_zajety.txt` zdjęta. Pliki audytu zapisane w gicie NuvioFork (gałąź `aktualizacja-1205`) — sprawdź `git log -3 -- plan/ux/iptv-audyt`.

## Następne kroki (jeśli wątek urwał się przed końcem)
0. Partia 3 zrobiona (S21 wydajność, S24 przypomnienia → `PARTIA3-urzadzenie.md`) i wpięta do `WYNIKI.md`. Makieta: wersja `1796660098-bd73` — UWAGA: wcześniej pojawiły się 2 wersje nie z tego wątku (1796658187-4919, 1796659898-b295); moja publikacja `canvas.json` mogła nadpisać zmiany w nich — sprawdzić z właścicielem.
1. Brak commitu „audyt UX IPTV” w `git log` → commit: `git pull`, `git add plan/ux/iptv-audyt ZASADY-tv.md`, z `plan/DECYZJE.md` tylko linie „07.12 (audyt UX IPTV)…” (`git show HEAD:plan/DECYZJE.md > d.tmp`, dopisać je, `git update-index --cacheinfo 100644,$(git hash-object -w d.tmp),plan/DECYZJE.md`); nie commitować `ZASADY.md`, `fork-tools/*`, linii „05.12 (właściciel, jednorazowo)”. Zwykły push.
2. Raport końcowy (bez pytania na końcu): pierwsze zdanie „0 poprawek w aplikacji; na urządzeniu sprawdzono 20 ścieżek”; link do makiety; zmiany DS Z-24…Z-26 (niezacommitowane); luki DS; niesprawdzone; uwaga o kluczu SSH; `WYNIKI.md` przez SendUserFile.
3. Opcjonalnie (partia 3 na JMGO, wpis w blokadzie): S24 przypomnienia (ustawić i odwołać), S21 płynność przewodnika (`dumpsys gfxinfo pl.iptv.owntv`); brak sieci (S25) nie przez ADB po Wi-Fi.
4. Każda zmiana makiety: `cd nuvio-tv-interface && python3 rebuild-iptv/nowa.py && python3 rebuild-iptv/build.py` („ekrany: 48, błędy lint: 0”), konsola podglądu bez `[Nuvio:…]` błędów, publikacja: `list_files` → porównać sha256 z `rebuild-iptv/canvas/project` → `publish_files` mode `patch`, `as` = `project/<plik>`, `base_version` z `list_files`; usunięty plik w `remove`.
5. **Stan 07.12 wieczorem (po partii 3).**
   - `WYNIKI.md` ma 18 rekomendacji. Nowy pkt 18 to szarpanie listy „Wszystkie” (przyczyna z kodu).
   - Pkt 11 poprawiony według kodu: przypomnienie to 10 s małego napisu ok. 3 min przed startem, potem kasowane.
   - Nowa tabela „Co już jest w kodzie — do podłączenia”.
   - Kopia analizy jest w publicznym repo `stefankot/iptv-for-all-mankind` (`docs/analiza-ux/`). Po zmianach w tym folderze skopiuj je tam i wyślij. Bez notatek o kluczach i bez ścieżek `/Users/…`.
6. **Partia 4 na JMGO — dopiero, gdy właściciel napisze, że JMGO jest wolny** (07.12: „testy zostaw na moment kiedy JMGO będzie wolny”).
   - Przed startem przeczytaj `ZASADY-tv.md`, załóż blokadę `.stage/jmgo_zajety.txt` i pilnuj fokusu na celu. Notatki zapisuj w `PARTIA4.md`, zrzuty jako `S2x-NN` (960 px, JPEG).
   - **S24b — przypomnienie (rozstrzyga pkt 11).**
     - Długie OK na programie, który zaczyna się za 5–8 min, potem „Przypomnij mi”.
     - Od 4 min przed startem pętla zrzutów na urządzeniu, mniej więcej co 3 s: `adb shell 'for i in $(seq 1 80); do screencap -p /sdcard/s24b-$i.png; sleep 2; done'`. Potem `adb pull`, zmniejszenie, przegląd.
     - Zapisz, czy, kiedy i na ile pojawia się napis oraz czy da się z niego przełączyć.
     - S24c: to samo w trakcie oglądania innego kanału.
   - **S13b — prawdziwy błąd strumienia.** Kanał, który naprawdę nie gra (szukać wśród „Niedostępny”), albo program spoza okna archiwum. Sprawdź okno błędu, przyciski i pierwsze Wstecz.
   - **S18b — karta końca programu z archiwum.** Przewiń na ostatnie 30 s. Sprawdź kartę „Następny odcinek za N s” / „Dalej na <kanał>” oraz co robią OK i Wstecz.
   - **S06b — archiwum 7 dni.** Przewodnik 5–7 dni wstecz: czy programy spoza archiwum są przygaszone.
   - **S21b — TTFF.** 5 kanałów z 5 różnych grup (dotąd 4 kanały z 3 grup), plus powtórka „Informacje”.
   - **S25 — utrata sieci. Tylko za zgodą właściciela i gdy nikt nie ogląda.** ADB działa po Wi-Fi, więc wyłączenie sieci zrywa połączenie.
     - Sposób: skrypt na urządzeniu, który sam przywraca Wi-Fi: `adb shell 'nohup sh -c "svc wifi disable; sleep 8; screencap -p /sdcard/s25-1.png; sleep 20; screencap -p /sdcard/s25-2.png; svc wifi enable; sleep 25; screencap -p /sdcard/s25-3.png" >/dev/null 2>&1 &'`, potem `adb connect` i `adb pull`.
     - Najpierw sprawdź `svc wifi` na 2 s przy właścicielu. Jeśli Wi-Fi nie wróci, projektor zostaje bez sieci, dopóki ktoś nie włączy jej ręcznie.
   - **Po poprawce z pkt 18:** ten sam przebieg 25 × ▼ z `dumpsys gfxinfo pl.iptv.owntv reset`.
7. **Makieta — N22 poprawiona lokalnie, nieopublikowana (07.12 wieczorem).**
   - W `rebuild-iptv/nowa.py` zmieniona notatka: przypomnienie zostaje do startu albo do naciśnięcia; w aplikacji to 10 s małego napisu. Przebudowa: 48 ekranów, 0 błędów lint.
   - Artefakt należy do innego konta Claude: z tego konta `get_artifact` zwraca „not found”, a lista artefaktów jest pusta. Opublikuj z konta, które jest jego właścicielem, według kroku 4 (najpierw porównaj sha256).
8. **Partia 4 zrobiona (07.12, 18:11–19:02) → `PARTIA4.md`, wpięta do `WYNIKI.md`.** S24b potwierdzone nagraniem (okienko 10 s, potem kasowane), S21b, S18b, S06b, S13b. S24c nierozstrzygnięte: o 18:57:05 domownik przełączył projektor na HDMI 1 (od tej chwili bez naciśnięć). Nowe: pkt 19 (kafelki siatki nie na swoich godzinach — z kodu `EpgGuideRow`), „Dziś” nad wczorajszą siatką, archiwum nie kończy się z programem. Gdy JMGO będzie wolny: powtórka S24c (przypomnienie na program za ok. 15 min, oglądać inny kanał, nagranie od 3,5 min przed startem); S25 tylko za zgodą właściciela. Aplikacja została w tle na odtwarzaczu BBC Earth, bez dźwięku.
