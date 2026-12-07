# Wybór kraju · prototypy HTML

Cztery propozycje ekranu wyboru kraju dla Live TV w NuvioTV. Na każdym jest szklany glob 3D, a na nim słupki z liczbą kanałów z publicznych list IPTV. W tle jest zdjęcie wybranego kraju, a po otwarciu kraju pojawiają się fakty o nim, kategorie programów i kanały. Wszystko jest w stylu tvOS i sterowane jak pilotem.

Najpierw otwórz **`index.html`**. To galeria czterech layoutów z podglądem.

## Uruchomienie

- Otwórz `index.html` w Chrome, Edge, Safari lub Firefoksie. Prototypy działają wprost z dysku (`file://`), bez serwera i bez internetu.
- Na pełnym ekranie (F11) widać je tak jak na telewizorze. Interfejs jest rozplanowany na scenie 1920 × 1080 i skaluje się do okna.
- Potrzebny jest WebGL 2. Rozdzielczość renderowania globu dopasowuje się sama do wydajności urządzenia.
- Jeśli wolisz serwer lokalny: `python3 -m http.server` w tym katalogu.

## Sterowanie

| Klawiatura | Pilot | Działanie |
|---|---|---|
| ← ↑ → ↓ | D-pad | ruch fokusu, lot po globie, obrót kółka |
| Enter / Spacja | OK | otwórz kraj, kategorię lub kanał |
| Esc / Backspace | Wstecz | wróć |
| P | Play/Pause | podróż: glob sam leci od kraju do kraju |

Myszą też się da. Kliknięcie kraju na globie go wybiera, przeciągnięcie obraca glob, a kółko myszy przewija listy. Podróż włącza się sama po 45 s bezczynności, a dowolny przycisk ją kończy.

## Layouty

1. **Noc** (`1-noc.html`): kryształ na czerni. Przezroczysty glob działa jak soczewka kulista i odwraca rozmyte zdjęcie za nim. Kraje są pigułkami w szklanym panelu po lewej (ranking, A–Z, regiony). Szczegóły kraju pokazują się nad ostrym zdjęciem, a obok jest panel z kategoriami i kanałami.
2. **Porcelana** (`2-porcelana.html`): mleczne szkło na bieli, jak produkt w studiu, z cieniem i kaustyką na podłodze. Lista krajów jest w białej szklanej karcie. Po wybraniu kraju wysuwa się karta w stylu App Store „Today” z kolorowym zdjęciem.
3. **Horyzont** (`3-horyzont.html`): zdjęcie na cały ekran, a ogromna szklana planeta wschodzi u dołu jak horyzont. Słupki świecą jak promienie. Kamera ustawia kraj na horyzoncie od strony, z której nadlatujesz, i działa na obu półkulach. Kraje są w karuzeli u dołu, a w szczegółach są półki kategorii i kanałów jak w aplikacji Apple TV.
4. **Koło** (`4-kolo.html`): czarno-białe zdjęcie, przydymiony glob ze srebrnym grawerem i kółko wyboru jak w iOS (region i kraj). Kółko to bęben 3D, a pasek wyboru działa jak soczewka. Po otwarciu kraju zdjęcie rozkwita kolorem, a kółko zamienia się w kategorie z podglądem kanałów.

## Parametry adresu

Przydają się do pokazów i zrzutów ekranu, np. `3-horyzont.html?c=AR&view=detail`.

| Parametr | Znaczenie |
|---|---|
| `c=PL` | kraj na start (kod ISO 3166-1) |
| `view=detail` | od razu szczegóły kraju |
| `journey` | od razu podróż |
| `idle=0` | podróż nie włącza się sama (`idle=20`: po 20 s) |
| `zone=globe` | fokus od razu na globie |
| `nonav` | bez paska przełączania layoutów u góry |
| `sheet` | lista kanałów pierwszej kategorii (layouty 1–3) |
| `card` | fokus na liście kanałów (layout 4) |
| `region=Europa` | region na kółku (layout 4) |

## Struktura

```
index.html, 1-noc.html … 4-kolo.html   layouty (każdy to jeden plik HTML)
shared/core/glass-globe.js   silnik globu (three.js r187): szkło, grawer, słupki, kamera, podróż, d-pad
shared/core/app.js           wspólne: dane, polskie formatowanie, scena 1920×1080, sprężyny, listy, zdjęcia
shared/core/ui.css           komponenty tvOS / Liquid Glass (pigułki, przyciski, szkło, podpowiedzi pilota)
shared/core/icons.js         ikony kategorii i interfejsu
shared/core/font-inter.css   krój Inter (na urządzeniach Apple używany jest SF Pro)
shared/data/                 dane wygenerowane przez skrypty z tools/
shared/previews/             podglądy do index.html
photos/XX.js                 zdjęcia krajów (AVIF 1280×720 w pliku JS, dzięki czemu WebGL działa z file://)
tools/                       skrypty, które budują dane
```

**Silnik globu w skrócie:**
- Kula ze szkła łamie światło jak soczewka kulista: odwraca obraz, z dyspersją. Przy wielkiej planecie zamienia się w grubą szklaną kopułę.
- Studyjne światła dają odblaski Fresnela i blask krawędzi.
- Kontynenty są wygrawerowane kropkami jak laserem, z liniami granic i wybrzeży.
- Słupki są heksagonalne i mają świecącą podstawę i czubek. Ich wysokość to pierwiastek z liczby kanałów.
- Kamera leci po łuku na sprężynie, z ograniczeniem prędkości.
- Zdjęcie w tle powoli się przesuwa i przybliża (efekt Kena Burnsa) i ma własną korekcję kolorów.

## Dane i ich odświeżanie

| Plik | Skrypt | Źródło |
|---|---|---|
| `shared/data/iptv-stats.js` | `node tools/build-data.mjs` | [iptv-org/iptv](https://github.com/iptv-org/iptv) (API: kanały, strumienie, kategorie, kraje), [Free-TV/IPTV](https://github.com/Free-TV/IPTV), [Natural Earth](https://www.naturalearthdata.com/), [mledoze/countries](https://github.com/mledoze/countries) |
| `photos/*.js`, `shared/data/photos-meta.js` | `python3 tools/build-photos.py --raw <katalog> --download` | Wikimedia Commons, wybór w `tools/photos.json` |
| `shared/data/country-text.js` | `python3 tools/build-text.py` | Wikipedia (pl) |

Część krajów nie ma jeszcze zdjęcia, bo Wikimedia ograniczała tempo pobierania. Takie kraje wyświetlają się bez zdjęcia. `--download` pobiera tylko brakujące zdjęcia, a z `--refresh` wszystkie od nowa (to jest potrzebne, gdy zmienisz kadr w `photos.json`).

Kanał liczy się jako „grywalny”, gdy w iptv-org ma co najmniej jeden strumień i nie jest zamknięty, zablokowany ani NSFW. Dane są ze stanu z 7 grudnia 2026 r.: 181 krajów i 10 528 kanałów.

## Licencje i autorzy

- **Zdjęcia:** Wikimedia Commons. Autor i licencja każdego zdjęcia są w `shared/data/photos-meta.js` (pełne dane i linki w `tools/photos.json`) i wyświetlają się przy zdjęciu w każdym layoucie. Zdjęcia dostępne tylko na licencji GFDL zostały pominięte.
- **Opisy krajów:** Wikipedia (pl), CC BY-SA 4.0.
- **Granice państw:** Natural Earth (domena publiczna).
- **Dane krajów:** mledoze/countries (ODbL).
- **Rzeźba terenu i światła nocy:** NASA Visible Earth (przez przykłady three-globe).
- **Krój Inter:** SIL Open Font License 1.1 (`shared/core/font-inter.LICENSE.txt`).
- **three.js:** MIT.

## Do integracji w aplikacji

- Statystyki z `tools/build-data.mjs` mogą trafić do aplikacji jako asset JSON albo być liczone na urządzeniu z tej samej playlisty iptv-org, której Live TV już używa.
- Glob można przenieść jako WebView z tym silnikiem albo przepisać shadery na OpenGL ES lub AGSL w Compose. Shadery mają tylko kilka uniformów i nie zależą od three.js.
- Nawigacja d-padem (sąsiad w kierunku liczony na powierzchni globu) i sprężyny przekładają się wprost na `onKeyEvent` i `Animatable` w Compose.
