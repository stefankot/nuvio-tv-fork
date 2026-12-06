# 03. Pobieranie i dekodowanie na Androidzie

## 1. Co przychodzi od dostawcy (pomiar 6.12.2026, po jednym pełnym fragmencie z 39 kanałów holdoutu 3)

| Wideo | Dźwięk | Kanałów |
|---|---|---|
| H.264 1920×1080 **z przeplotem** (field_order tt), 25 kl./s (pola 50/s) | **MP2** 48 kHz stereo | 33 |
| H.264 720×576 z przeplotem (SD, piksele niekwadratowe) | MP2 (4), **AC-3** (1) | 5 |
| H.264 1920×1080 progresywne 25 kl./s | **AAC** | 1 |

- `color_range`: `tv` albo brak (ffmpeg traktuje brak jak `tv`).
- Fragment ~6,1–6,6 s, 1,4–6,7 MB.
- **5–8 klatek I na fragment** (co ~1 s). Każdy pakiet z klatką I ma w kontenerze flagę klucza (random access);
  pierwsza klatka fragmentu jest kluczowa.
- Dostawca nie obsługuje `Range`. Lista HLS bez szyfrowania (bez `#EXT-X-KEY`).

## 2. Klatka próbna: pobranie do końca pierwszej klatki kluczowej

Port `prototype/ts_cut.py` (`KeyframeCutter`) to czysta logika:

- Czytaj odpowiedź strumieniowo kawałkami po 16 KB i karm pakietami TS po 188 B.
- PID wideo = pierwszy PES z `stream_id` 0xE0–0xEF.
- Licz początki PES (PUSI) na PID wideo.
- Zakończ na początku PES nr 2 (`n_pes = 2`: klatka kluczowa + drugi PES, czyli drugie pole przy PAFF).
- W PES nr 1 sprawdź NAL 5 (IDR) albo 7 (SPS). Gdy go nie ma, czytaj do limitu 700 KB.
- Utrata synchronizacji (bajt ≠ 0x47) → limit.
- Zamknij odpowiedź (OkHttp `response.close()`), żeby nie ciągnąć reszty.
- Test JVM: próbki `segment_*_cut.ts` mają w `expected.json` długość `cut_bytes`. Cięcie pełnego fragmentu musi dać
  dokładnie tyle.

## 3. Dekodowanie klatki do lumy 384×216

1. **Źródło bajtów**: `MediaExtractor.setDataSource(MediaDataSource)` (API 23+, `minSdk` Nuvio = 24) na tablicy
   bajtów, bez pliku. Wybierz ścieżkę `video/avc`.
2. **Dekoder**: **programowy** (`c2.android.avc.decoder` albo `OMX.google.h264.decoder`, z `MediaCodecList`, filtr
   `isSoftwareOnly` na API 29+ albo prefiks nazwy). Na boksach TV liczba sprzętowych instancji H.264 bywa 1–2,
   a jedną trzyma ExoPlayer, druga bywa zajęta przez podgląd listy kanałów Live TV.
   - Jedna instancja dekodera na detekcję, używana po kolei.
   - Klatka I 1080i w programowym dekoderze to rząd kilkudziesięciu ms. **Zmierz** na docelowym urządzeniu.
3. **Karmienie**:
   - Podaj wszystkie próbki wideo z wyciętego bufora (przy PAFF dwa pola = dwie próbki), potem
     `BUFFER_FLAG_END_OF_STREAM`.
   - Weź **pierwszą** klatkę wyjściową.
   - Bez EOS część dekoderów trzyma klatkę (kolejność B-klatek).
4. **Płaszczyzna Y**: `codec.getOutputImage(index)` (`YUV_420_888`). Używaj `rowStride`/`pixelStride` i
   `cropRect`: dekodery oddają 1920×1088 z przycięciem do 1080.
5. **Skalowanie „area”** do 384×216:
   - 1920×1080: dokładnie średnia bloków 5×5.
   - 720×576 (SD): ogólne skalowanie powierzchniowe z ułamkowymi wagami. Każdy piksel wyjścia = średnia pikseli
     wejścia ważona częścią wspólną powierzchni.
   - Bez korekty proporcji: ffmpeg też skaluje prosto do 384×216.
6. **Przeliczenie zakresu** (WAŻNE): ffmpeg w `format=gray` rozciąga zakres TV. Sprawdzone na danych: dopasowanie
   `gray ≈ 1,1638·Y − 18,49`, czyli `255/219` i `−16·255/219`.
   - Port: `luma = clamp(round((Y − 16) · 255 / 219), 0, 255)` po skalowaniu.
   - Wynik: średnia |Δ| względem ffmpeg 0,13 poziomu, maks. 1, 87 % pikseli identycznych.
   - Bez przeliczenia średnia |Δ| ≈ 8,7. To ma znaczenie, bo progi krawędzi (24, 36) są bezwzględne.
   - Źródło o pełnym zakresie (`color_range` = pc / `yuvj420p`): bez przeliczenia. Tu nie występuje.
7. **Bez usuwania przeplotu.** Klatka z dwóch pól jak z dekodera.

Kontrola: `nuvio_decode_samples/<program>/segment_*_cut.ts` → porównaj z `segment_*_cut_luma.png` (wynik ffmpeg).

- Średnia |Δ| ≤ 1,5 poziomu.
- Wynik `score` modelu z `fixtures/model_samples` dla tej klatki |Δ| ≤ 0,02, jeśli klatka jest w próbkach.

## 4. Pełny fragment: klatki kluczowe, cisza, czerń (`SegmentAnalyzer`)

**Wspólna skala czasu**: wszystkie czasy względem **PTS pierwszej klatki kluczowej wideo** fragmentu (sync sample).
Python odejmuje to samo (`_start_time`). Dźwięk i obraz z jednego `MediaExtractor` mają wspólną podstawę PTS.

### 4.1 Klatki kluczowe

- Próbki z `SAMPLE_FLAG_SYNC`. Na tych danych każda klatka I ma flagę klucza w kontenerze.
- Do sprawdzenia na urządzeniu: liczba i czasy próbek sync = `keyframe_times` w `expected.json` (5–8 na fragment).
- Jeśli `MediaExtractor` oznacza tylko IDR: parsuj `slice_type` pierwszego wycinka w jednostce dostępu (ue(v) po
  `first_mb_in_slice`; 2/7 = I).
- Każdą klatkę kluczową dekoduj osobno:
  - `codec.flush()`;
  - próbka klatki (+ druga próbka pola przy PAFF);
  - EOS, potem `stop/configure/start`. Albo osobna instancja na fragment.
  - Klatka I nie potrzebuje wcześniejszych klatek.
- Czas = PTS próbki − PTS pierwszej. Kolejność **stabilna** po czasie: zdublowane PTS zostają w kolejności
  dekodowania (było tak na TVP 1).
- Luma jak w §3.

### 4.2 Cisza (odpowiednik `silencedetect=n=-45dB:d=0.2`)

- Dekoduj pierwszą ścieżkę audio do PCM:
  - **MP2**: `MediaCodec` `audio/mpeg-L2` jest na wielu SoC TV, ale nie w AOSP. Brak → rozszerzenie FFmpeg z Nuvio
    (`lib-decoder-ffmpeg`, Media3 `FfmpegAudioDecoder` / `FfmpegLibrary.supportsFormat`);
  - **AC-3**, **AAC**: zwykle `MediaCodec`.
- Próbka „cicha”, gdy |x| < 10^(−45/20) ≈ 0,005623 pełnej skali (int16: < 184).
- Cisza = ciąg cichych próbek **we wszystkich kanałach** trwający ≥ 0,2 s.
  - Początek = czas pierwszej cichej próbki ciągu.
  - Koniec = czas pierwszej głośnej.
- Ciąg trwający do końca fragmentu: ffmpeg nie podaje końca, a `_pairs` daje start + 1 s. Rób tak samo.
- Kontrola: `expected.json` → `analysis.silence` ±0,05 s.

### 4.3 Czerń (odpowiednik `scale=192:108,blackdetect=d=0.04:pic_th=0.92:pix_th=0.10`)

- **Każda** klatka (nie tylko kluczowe) skalowana do 192×108, w zakresie TV, **bez** przeliczenia z §3.6.
- Piksel czarny, gdy Y ≤ 16 + 0,10·219 ≈ 37,9.
- Klatka czarna, gdy ≥ 92 % pikseli czarnych.
- Czerń = ciąg czarnych klatek trwający ≥ 0,04 s. Początek = PTS pierwszej, koniec = PTS pierwszej nieczarnej.
- Progi według dokumentacji ffmpeg. **Zweryfikuj** na próbkach (`analysis.black` ±0,05 s, np. TVN Turbo 5,16–6,12 s,
  Polsat News 0,48–0,56 s).
- To jedyny krok wymagający dekodowania **wszystkich** klatek. Patrz §5.

## 5. Budżet czasu i optymalizacje

**Serwer** (4 vCPU, ffmpeg) na pełny fragment 6 s 1080i:

| Krok | Czas |
|---|---|
| klatki kluczowe | 0,16 s |
| cisza | 0,19 s |
| **czerń** | **0,61 s** |
| przesunięcie startu | 0,12 s |
| klatka próbna | 0,07 s |

Model czasu do wyniku (5,7 s przy par 6) liczy analizę granicy jako stałe 0,3 s, bo ffmpeg działał równolegle
z pobieraniem. Na urządzeniu analiza 3 fragmentów może zająć sekundy, a pełne dekodowanie 1080i na rdzeniach ARM
jest drogie.

Kolejność optymalizacji:

1. **Etap A: zachowuje wynik co do bitu.**
   - Najpierw klatki kluczowe wszystkich użytych fragmentów (tanie) → końcowe `t_logo`, `t_rise`, liczone ze
     wszystkich klatek po cofnięciu.
   - Potem ciszę i czerń licz tylko w oknie `[t_rise − 16 s, t_logo + 1 s]`; dla NEWS_BAR `[t_rise − 26 s,
     t_rise + 1 s]`.
   - Dlaczego to dokładne:
     - `land_v2` używa tylko zdarzeń, które kończą się ≥ `t_rise − 15` (NEWS: P2 ≥ `t_rise − 22`) i zaczynają
       ≤ `t_logo + 0,5`;
     - zapas 1 s zachowuje kryterium „trwa ≥ 1 s” dla ciszy przyciętej na brzegu okna.
   - Fragmenty spoza okna nie potrzebują dźwięku ani pełnego dekodowania.
2. **Etap B: uproszczenie „bez czerni”, decyzja właściciela.** Liczone post hoc na zapisanych danych:

   | Zbiór | Zmienione lądowania | Ściśle | Szkodliwe |
   |---|---|---|---|
   | holdout 2 | 9 z 95 | 62 → 62 | 3 → 3 |
   | holdout 3 | 12 z 120 | 65 → 67 | 7 → 5 |

   - Lądowanie przesuwa się zwykle o ~2 s wcześniej (koniec ciszy zamiast końca czerni). Żadne trafne nie przestało
     być trafne.
   - Całkowicie usuwa pełne dekodowanie wideo: zostają tylko klatki kluczowe + dźwięk.
   - Oczekiwane wyniki tego wariantu: `expected_no_black` przy każdym wywołaniu `land_v2` w fixtures; sprawdza je
     `check_fixtures.py`.
   - Rekomendacja: **wdrożyć najpierw z czernią w oknie (A)**. Jeśli na urządzeniu analiza granicy > 1,5 s,
     przełączyć na „bez czerni” (B) flagą. To nie pogarsza wyników na żadnym z dwóch zbiorów, ale wybór jest
     post hoc, więc decyzja należy do właściciela.
3. Równoległość: fragmenty granicy analizuj równolegle (po jednym dekoderze programowym na wątek, najwyżej 2–3
   naraz), w miarę jak dochodzą z sieci.

Cel: analiza granicy ≤ 1,5 s na boksie klasy Amlogic S905X4 / Chromecast z Google TV. **Zmierz**, zanim
cokolwiek przyspieszysz.
