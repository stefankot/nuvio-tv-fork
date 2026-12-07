# Wybór kraju · prototypy HTML

Propozycje ekranu wyboru kraju dla Live TV w NuvioTV, w dwóch rundach. Wszystko jest w stylu tvOS i steruje się jak pilotem.

- **Runda 2 (4K, layouty 5–8):** Ziemia widziana z kosmosu, oświetlona tak jak w tej chwili. Widać dzień, zmierzch i noc ze światłami miast, a gwiazdy i słońce obracają się razem z globem. Najpierw wybierasz region, potem kraj, a fokus startuje na Twoim kraju. Ekran kraju ma kategorie w jednej kolumnie (góra–dół na d-padzie), a cały glob zostaje na ekranie.
- **Runda 1 (1080p, layouty 1–4):** szklany glob 3D ze słupkami kanałów i zdjęciem kraju w tle.

Najpierw otwórz **`index.html`**. To galeria wszystkich layoutów z podglądem, z rundą 2 na górze.

## Uruchomienie

- Otwórz `index.html` w Chrome, Edge, Safari lub Firefoksie. Prototypy działają wprost z dysku (`file://`), bez serwera i bez internetu.
- Runda 2 jest rysowana na stałej planszy **3840 × 2160** (4K UHD, 16:9). Plansza nie jest responsywna: skaluje się w całości do okna, a resztę wypełniają czarne pasy. Na pełnym ekranie (F11) widać ją tak jak na telewizorze. Runda 1 ma planszę 1920 × 1080.
- Potrzebny jest WebGL 2. Rozdzielczość renderowania globu dopasowuje się sama do wydajności urządzenia.
- Jeśli wolisz serwer lokalny: `python3 -m http.server` w tym katalogu.

## Sterowanie

| Klawiatura | Pilot | Działanie |
|---|---|---|
| ← ↑ → ↓ | D-pad | ruch fokusu: regiony, kraje, kategorie, kanały; w layoutach 5–7 → z listy krajów przechodzi na glob |
| Enter / Spacja | OK | wejdź w region, otwórz kraj, kategorię lub kanał |
| Esc / Backspace | Wstecz | wróć poziom wyżej |
| P | Play/Pause | w `index.html`: runda 2 otwiera się w przyspieszonym czasie, runda 1 z podróżą |

Myszą też się da. Kliknięcie kraju na globie go wybiera, przeciągnięcie obraca glob, a kółko myszy przewija listy.

## Runda 2 · 4K · Ziemia z kosmosu

Wszystkie cztery mają ten sam przebieg: **region → kraj → kategoria → kanał**. Na starcie fokus stoi na Twoim kraju (z `?c=`, a bez tego ze strefy czasowej przeglądarki; domyślnie Polska). Przy każdym kraju widać lokalną godzinę i porę dnia: dzień, złota godzina, zmierzch albo noc. Na ekranie kraju jest odliczanie do najbliższego wschodu lub zachodu słońca.

5. **Orbita** (`5-orbita.html`): bezpośredni następca wersji 1. Po lewej szklany panel: najpierw regiony z liczbą krajów i kanałów, potem kraje. Po prawej Ziemia w naturalnych barwach, najbliżej zdjęcia referencyjnego. Na ekranie kraju są nagłówek, fakty i zdjęcie, a obok panel z kategoriami jedna pod drugą; kanały wysuwają się w arkuszu w tym samym panelu.
6. **Pasmo** (`6-pasmo.html`): regiony to zakładki w szklanym pasku u góry. Strzałkami w bok zmieniasz kontynent bez wchodzenia głębiej, a glob od razu tam leci. Ciepła, złota kolorystyka. Na ekranie kraju planeta odsuwa się w lewo, a kategorie i kanały stoją obok siebie.
7. **Atlas** (`7-atlas.html`): regiony i kraje w dwóch szklanych kolumnach naraz, jak w Ustawieniach tvOS. Ruch po regionach od razu zmienia listę krajów i obraca glob. Granice państw są delikatnie zaznaczone. Ekran kraju: nagłówek u góry, pod nim kolumny kategorii i kanałów.
8. **Kino** (`8-kino.html`): najbardziej filmowa. Wielki tytuł regionu, strzałkami w bok przewijasz regiony jak strony, a pod spodem jest prosta lista krajów. Glob jest największy, z mocniejszą atmosferą i odblaskiem słońca na oceanach. Kraj otwiera się w karcie ze zdjęciem.

**Glob w skrócie:**
- Położenie słońca jest liczone z prostych efemeryd (deklinacja, rektascensja, czas gwiazdowy), więc granica dnia i nocy jest taka jak w tej chwili. Zmierzch ma miękkie, ciepłe przejście.
- Strona nocna jest ciemnoniebieska, z widoczną rzeźbą terenu i złotymi światłami miast.
- Chmury rzucają cień. Na oceanie jest odblask słońca, a krawędź otacza niebieska atmosfera, która o zmierzchu robi się pomarańczowa.
- Niebo jest przypięte do gwiazd i obraca się z czasem gwiazdowym. Gdy kamera krąży wokół Ziemi, gwiazdy, Droga Mleczna i słońce przesuwają się razem z nią. Gwiazd jest 5044 (jaśniejsze niż 6 mag), z kolorami według wskaźnika barwy B–V. Słońce ma koronę i delikatną flarę, a schowane za Ziemią podświetla jej krawędź.
- Kanały to słupki światła z poświatą u podstawy. Ich wysokość to pierwiastek z liczby kanałów. Wybrany kraj ma obrys, a wybrany region jest podświetlony.
- Kamera leci po łuku na sprężynie i trzyma kraj nad środkiem tarczy. Cała planeta zostaje na ekranie także przy wyborze kanału.
- Każdy layout ma własny wygląd globu (`EarthGlobe.LOOKS`): `marble`, `dusk`, `atlas`, `cinema`.

## Parametry adresu

Przydają się do pokazów i zrzutów ekranu, np. `6-pasmo.html?c=JP&view=detail&sheet` albo `8-kino.html?rate=720`.

**Runda 2 (5–8):**

| Parametr | Znaczenie |
|---|---|
| `c=PL` | Twój kraj (kod ISO 3166-1); od niego startuje fokus |
| `t=2026-06-21T20:00Z` | inna chwila: słońce, pory dnia i zegary liczą się dla niej |
| `rate=720` | przyspieszony czas (720 = 12 minut na sekundę): dzień i noc przesuwają się po planecie |
| `region=as` | region na start: `eu`, `as`, `af`, `na`, `sa`, `oc`, `world` |
| `level=regions` | start na liście regionów (layout 5) |
| `view=detail` | od razu ekran kraju |
| `sheet` | z `view=detail`: od razu lista kanałów |
| `zone=globe` | fokus od razu na globie (layouty 5–7) |

**Runda 1 (1–4):**

| Parametr | Znaczenie |
|---|---|
| `c=PL` | kraj na start |
| `view=detail` | od razu szczegóły kraju |
| `journey` | od razu podróż |
| `idle=0` | podróż nie włącza się sama (`idle=20`: po 20 s) |
| `zone=globe` | fokus od razu na globie |
| `nonav` | bez paska przełączania layoutów u góry |
| `sheet` | lista kanałów pierwszej kategorii (layouty 1–3) |
| `card` | fokus na liście kanałów (layout 4) |
| `region=Europa` | region na kółku (layout 4) |

## Runda 1 · szklany glob

1. **Noc** (`1-noc.html`): kryształ na czerni. Przezroczysty glob działa jak soczewka kulista i odwraca rozmyte zdjęcie za nim. Kraje są pigułkami w szklanym panelu po lewej (ranking, A–Z, regiony).
2. **Porcelana** (`2-porcelana.html`): mleczne szkło na bieli, jak produkt w studiu, z cieniem i kaustyką na podłodze. Po wybraniu kraju wysuwa się karta w stylu App Store „Today” z kolorowym zdjęciem.
3. **Horyzont** (`3-horyzont.html`): zdjęcie na cały ekran, a ogromna szklana planeta wschodzi u dołu jak horyzont. Kraje są w karuzeli u dołu, a w szczegółach są półki kategorii i kanałów jak w aplikacji Apple TV.
4. **Koło** (`4-kolo.html`): czarno-białe zdjęcie, przydymiony glob ze srebrnym grawerem i kółko wyboru jak w iOS. Po otwarciu kraju zdjęcie rozkwita kolorem, a kółko zamienia się w kategorie.

W rundzie 1 podróż (glob sam leci od kraju do kraju) włącza się po 45 s bezczynności albo klawiszem P.

## Struktura

```
index.html                       galeria layoutów (plansza 4K)
5-orbita.html … 8-kino.html      runda 2, każdy layout to jeden plik HTML
1-noc.html … 4-kolo.html         runda 1
shared/core/earth-globe.js       runda 2: silnik Ziemi z kosmosu (three.js r187): słońce na żywo, atmosfera, chmury,
                                 gwiazdy, słupki, kamera, wybór kraju i regionu, d-pad po globie
shared/core/picker4k.js          runda 2: regiony, Twój kraj, czas lokalny i pora dnia, ekran kraju z kategoriami, plansza 4K
shared/core/ui4k.css             runda 2: komponenty tvOS / Liquid Glass na planszy 3840 × 2160
shared/core/glass-globe.js       runda 1: silnik szklanego globu
shared/core/ui.css               runda 1: komponenty na planszy 1920 × 1080
shared/core/app.js               wspólne: dane, polskie formatowanie, plansza, sprężyny, listy, zdjęcia, pilot
shared/core/icons.js             ikony kategorii i interfejsu
shared/core/font-inter.css       krój Inter (na urządzeniach Apple używany jest SF Pro)
shared/earth/                    tekstury Ziemi i nieba (data URI w plikach JS, dzięki czemu WebGL działa z file://)
shared/data/                     dane wygenerowane przez skrypty z tools/
shared/previews/                 podglądy do index.html
photos/XX.js                     zdjęcia krajów (AVIF 1280×720 w pliku JS)
tools/                           skrypty, które budują dane
```

## Dane i ich odświeżanie

| Plik | Skrypt | Źródło |
|---|---|---|
| `shared/data/iptv-stats.js` | `node tools/build-data.mjs` | [iptv-org/iptv](https://github.com/iptv-org/iptv) (API: kanały, strumienie, kategorie, kraje), [Free-TV/IPTV](https://github.com/Free-TV/IPTV), [Natural Earth](https://www.naturalearthdata.com/), [mledoze/countries](https://github.com/mledoze/countries) |
| `shared/earth/*.js` | `python3 tools/build-earth.py --raw <katalog> --download` | Solar System Scope (przez przykłady three.js), NASA Blue Marble (przez przykłady three-globe), d3-celestial, Natural Earth |
| `shared/data/country-tz.js` | `python3 tools/build-tz.py` | tz database (`/usr/share/zoneinfo/zone.tab`): strefa czasowa stolicy dla każdego kraju |
| `photos/*.js`, `shared/data/photos-meta.js` | `python3 tools/build-photos.py --raw <katalog> --download` | Wikimedia Commons, wybór w `tools/photos.json` |
| `shared/data/country-text.js` | `python3 tools/build-text.py` | Wikipedia (pl) |

Część krajów nie ma jeszcze zdjęcia, bo Wikimedia ograniczała tempo pobierania. Takie kraje wyświetlają się bez zdjęcia. `--download` pobiera tylko brakujące zdjęcia, a z `--refresh` wszystkie od nowa (to jest potrzebne, gdy zmienisz kadr w `photos.json`).

Kanał liczy się jako „grywalny”, gdy w iptv-org ma co najmniej jeden strumień i nie jest zamknięty, zablokowany ani NSFW. Dane są ze stanu z 7 grudnia 2026 r.: 181 krajów i 10 528 kanałów.

## Licencje i autorzy

- **Mapy Ziemi (ląd, światła miast, chmury, rzeźba):** [Solar System Scope](https://www.solarsystemscope.com/textures/), CC BY 4.0, w wersji z przykładów three.js.
- **Głębia oceanu:** NASA Blue Marble Next Generation (domena publiczna), z przykładów three-globe.
- **Gwiazdy i Droga Mleczna:** [d3-celestial](https://github.com/ofrohn/d3-celestial) (BSD 3-Clause): katalog XHIP do 6 mag i obrys Drogi Mlecznej (J. R. Vieira).
- **Granice państw:** Natural Earth (domena publiczna).
- **Strefy czasowe:** tz database (domena publiczna).
- **Zdjęcia:** Wikimedia Commons. Autor i licencja każdego zdjęcia są w `shared/data/photos-meta.js` (pełne dane i linki w `tools/photos.json`) i wyświetlają się przy zdjęciu w każdym layoucie. Zdjęcia dostępne tylko na licencji GFDL zostały pominięte.
- **Opisy krajów:** Wikipedia (pl), CC BY-SA 4.0.
- **Dane krajów:** mledoze/countries (ODbL).
- **Rzeźba terenu i światła nocy w rundzie 1:** NASA Visible Earth (przez przykłady three-globe).
- **Krój Inter:** SIL Open Font License 1.1 (`shared/core/font-inter.LICENSE.txt`).
- **three.js:** MIT.

## Do integracji w aplikacji

- Statystyki z `tools/build-data.mjs` mogą trafić do aplikacji jako asset JSON albo być liczone na urządzeniu z tej samej playlisty iptv-org, której Live TV już używa.
- Położenie słońca, pora dnia i najbliższy wschód lub zachód (`EarthGlobe.sunAt`, `sunElevation`, `sunEvent`, `CP.phase`) to kilkadziesiąt linii czystej matematyki, które da się przepisać wprost na Kotlin.
- Glob można przenieść jako WebView z tym silnikiem albo przepisać shadery na OpenGL ES lub AGSL w Compose. Shadery mają tylko kilka uniformów i nie zależą od three.js.
- Nawigacja d-padem (sąsiad w kierunku liczony na powierzchni globu) i sprężyny przekładają się wprost na `onKeyEvent` i `Animatable` w Compose.
