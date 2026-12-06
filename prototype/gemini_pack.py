#!/usr/bin/env python3
"""Paczka do Gemini Deep Research. Zasady załączników Gemini Apps:
- ZIP: najwyżej 10 plików w środku, do 100 MB, bez audio i wideo;
- do 10 plików w jednym zapytaniu, każdy do 100 MB;
- Deep Research najpewniej czyta PDF, zwykły tekst i obrazy.

Dlatego paczka ma 9 plików, płasko (bez folderów), z nazwami ASCII. Kod, dokumenty i dane idą jako UTF-8 .txt,
każdy złożony z kilku plików źródłowych ze znacznikami „===== PLIK: … =====”. Klatki programów z błędem
idą jako jeden PDF.

Użycie: gemini_pack.py [--out ../handoff/gemini_2026-12-06] [--zip ../handoff/adskip_gemini_2026-12-06.zip]"""
import argparse, glob, json, os, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.argv, _argv = sys.argv[:1], sys.argv
import eval_holdout2 as ev  # noqa: E402
sys.argv = _argv

ap = argparse.ArgumentParser()
ap.add_argument("--out", default=os.path.join(ROOT, "handoff", "gemini_2026-12-06"))
ap.add_argument("--zip", default=os.path.join(ROOT, "handoff", "adskip_gemini_2026-12-06.zip"))
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
for f in glob.glob(os.path.join(a.out, "*")):
    os.remove(f)


def rd(rel):
    return open(os.path.join(ROOT, rel), encoding="utf-8").read()


def bundle(name, title, rels, intro=""):
    parts = ["%s\n%s\n" % (title, "=" * len(title))]
    if intro:
        parts.append(intro.strip() + "\n")
    parts.append("Zawartość (pliki źródłowe w tej kolejności):\n" + "\n".join("  - " + r for r in rels) + "\n")
    for r in rels:
        parts.append("\n\n===== PLIK: %s =====\n\n%s" % (r, rd(r).rstrip() + "\n"))
        parts.append("===== KONIEC PLIKU: %s =====\n" % r)
    open(os.path.join(a.out, name), "w", encoding="utf-8").write("".join(parts))


# ───────────── przyczyny błędów holdout 2 (ręczna klasyfikacja po odczycie wyników; SPRAWDZENIE, sekcja 4) ─────────────
from holdout2_causes import CAUSE  # noqa: E402

J = json.load(open(os.path.join(ROOT, "results/holdout2_2026-12-06/ocena_holdout2.json"), encoding="utf-8"))
GT = json.load(open(os.path.join(HERE, "ground_truth_holdout2.json"), encoding="utf-8"))
progs = J["programs"]
fails = [p for p in progs if not p["par6"]["strict"]]
assert len(fails) == 36 and all(p["key"] in CAUSE for p in fails), [p["key"] for p in fails if p["key"] not in CAUSE]
assert len(CAUSE) == 36


def f1(x):
    return "–" if x is None else "%+.1f" % x


# ───────────── 00: start ─────────────
counts = {}
for p in fails:
    counts[CAUSE[p["key"]][0]] = counts.get(CAUSE[p["key"]][0], 0) + 1
START = """00_START_TUTAJ – pomijanie reklam przed programem w catch-upie IPTV (polskie kanały). Stan na 6.12.2026.
=====================================================================================================

PO CO TA PACZKA
Prośba o niezależną analizę (Deep Research) algorytmu, który przy włączeniu programu z catch-upu (nagrania
z ostatnich dni) ma przeskoczyć reklamy, zapowiedzi i plansze przed właściwym początkiem programu i nie uciąć
jego początku. Algorytm działa, ale na niezależnym zbiorze 95 programów trafia w 62% (nie w ≥ 90%, które było
celem). Potrzebna jest analiza przyczyn i propozycje poprawek popartych źródłami (literatura, praktyka
nadawców, przepisy, istniejące narzędzia), możliwe do zrobienia na Android TV.

OGRANICZENIA (stałe)
- Odtwarzacz: aplikacja IPTV na Android TV (ExoPlayer, Kotlin). Playlista ~55 000 kanałów.
- Dostawca (HLS): lista fragmentów catch-upu od razu cała (~3 h, z czasem ściennym PDT), fragmenty TS
  6,2–6,6 s (~4,1 MB), brak znaczników reklam (SCTE-35, CUE), brak zapytań Range. Program zaczyna się zwykle
  0,5–4 min po godzinie z EPG (czasem kilka minut wcześniej albo ponad 8 min później).
- Detektor nie widzi całego nagrania: pobiera pierwsze klatki kluczowe wybranych fragmentów (próbki,
  ~150 KB każda, 4–8 naraz), a potem 1–2 pełne fragmenty przy znalezionej granicy (cisza, czerń, wejście logo).
- Cel czasu: wynik ≤ 5 s od kliknięcia. Teraz 5,0 s średnio przy 8 naraz, z serwera w chmurze.
- Zasada asymetrii: lepiej nie przewinąć albo zostawić kilka sekund reklamy niż uciąć program.
  Ocena ścisła: błąd lądowania −5…+2 s; gdy nie ma reklam, poprawnie znaczy „nie przewijaj”.
- Klatka: 384×216 w skali szarości. Model kanału to maska statycznej oprawy (logo), uczona z 16–30 klatek
  z całej listy catch-upu. Wynik klatki to korelacja (NCC) w obszarach logo.

GŁÓWNA REGUŁA DETEKTORA I JEJ SŁABOŚĆ
„Logo kanału widoczne = program, brak logo = reklama.” Planer (maszyna stanów) szuka przejścia R→P w oknie
EPG −120…+480 s, krok 3 fragmenty (~20 s), potem zawęża i ląduje przy wejściu logo (albo na ciszy lub czerni
tuż przed nim).

PRZYCZYNY 36 BŁĘDÓW NA 95 PROGRAMACH (6 naraz)
  A  16  logo kanału widoczne w przerwie przed programem: na zapowiedziach (autopromocji) między reklamami
         a programem, a na części kanałów (np. AXN, WP, Zoom TV, Polsat Play) także na reklamach. Detektor
         nie widzi bloku albo uznaje zapowiedzi za program: nie przewija albo ląduje za wcześnie. Bez szkody,
         ale zostają reklamy. W 07 przy każdym programie jest linia PRZED STARTEM: ile klatek okna przed
         startem ma logo.
  B   8  czołówka programu bez logo (głównie kanały informacyjne): lądowanie przy logo ucina 2–59 s (szkodliwe).
  C   6  start poza oknem szukania (−509 s … +1925 s).
  D   3  brak modelu logo (pusta maska) albo inne logo w transmisji (mecz).
  E   2  krótki blok reklam (< 15 s albo 2 fragmenty).
  F   1  niejednoznaczna prawda.
Podział według typu kanału:
- ogólne: 76%;
- płatne rozrywkowe: 66%;
- naziemne tematyczne: 61%;
- sportowe: 50%;
- informacyjne: 47%.

Programy bez reklam: 10/10 poprawnie.

PYTANIA DO ANALIZY
1. Przyczyna A (największa): jak niezawodnie wykryć KONIEC bloku reklamowego, gdy po reklamach są
   zapowiedzi z logo kanału, a na części kanałów logo jest też na reklamach? Kandydaci:
   - plansza „Reklama” / „ogłoszenie nadawcy” / „Ostrzeżenie” przed i po bloku (szablon per kanał, OCR);
   - dźwięk (głośność reklam vs programu, jingle kanału, odcisk audio);
   - zmiana tła logo;
   - piktogram kategorii wiekowej, który w Polsce pojawia się na starcie programu;
   - napisy z tytułem.
   Co wymagają polskie przepisy (ustawa o radiofonii i telewizji, rozporządzenia KRRiT) o oddzielaniu
   reklam i oznaczaniu audycji (np. plansza „reklama”, oznaczenie wiekowe na początku audycji) i czy
   da się na tym oprzeć detektor?
2. Przyczyna B: jak znaleźć początek czołówki bez logo, nie ucinając programu? Kandydaci:
   - cięcia scen;
   - zmiana charakterystyki dźwięku;
   - plansza końca reklam;
   - polityka lądowania z zapasem.
3. Przyczyna C: jak szerokie okno i jak szukać poza nim tanio (koszt: rundy po ~1,1 s)? Czy EPG z innych
   źródeł albo dane nadawcy dają dokładniejsze godziny?
4. Jak robią to inni? Przykłady:
   - Comskip;
   - MythTV commercial flagging;
   - Plex / Channels DVR;
   - SponsorBlock-podobne bazy;
   - publikacje o wykrywaniu reklam w TV (logo, czerń, cisza, audio fingerprinting, uczenie maszynowe na
     klatkach).

   Co z tego da się zrobić, gdy mamy tylko próbki klatek kluczowych i 1–2 pełne fragmenty, ≤ 5 s,
   na Android TV?
5. Metodologia: czy ocena (zbiór roboczy holdout 2, potem nowy zamrożony holdout 3) jest poprawna? Ile
   programów trzeba, żeby wykazać ≥ 90% z sensowną pewnością?
6. Czego nie mierzyliśmy (sieć domowa, Android TV obok grającego odtwarzacza) i jak to zaplanować.

Odpowiedź: konkretne zmiany algorytmu z oczekiwanym zyskiem na przyczynach A–F, kosztem czasu i ryzykiem
ucięcia programu; źródła do każdej tezy.

MAPA PLIKÓW
  00_START_TUTAJ.txt                 ten plik
  01_RAPORT_SPRAWDZENIE.txt          raport z 6.12: holdout 2 (95 programów), przyczyny błędów, czasy, eksperymenty
  02_ZADANIE_I_ARCHITEKTURA.txt      pełne zadanie i historia wyników (PROMPT.md): dostawca, algorytm (sekcja 4),
                                     wcześniejsze testy (3a, 3b), optymalizacja (3c), sprawdzenie (3d)
  03_HANDOFF_OPTYMALIZACJA.txt       streszczenie stanu, decyzje, optymalizacja z 6.12 (z korektą), opis skryptów
  04_KOD_DETEKTOR.txt                adskip_detect.py (maska, wynik klatki, StartPlanner, land()) + ts_cut.py
  05_KOD_PROTOTYP_I_OCENA.txt        prototyp (adprobe.py), odtwarzanie bez sieci (replay.py), ocena, testy, pomiary
  06_WYNIKI_POMIAROW.txt             tabele: ocena holdout 2 (każdy program), łącze 100/50 Mb/s, pomiary dostawcy
  07_DANE_PROGRAMOW_I_PRAWDA.txt     dla każdego z 95 programów:
                                     - prawdziwy start z opisem tego, co widać;
                                     - wynik i przyczyna błędu;
                                     - model logo;
                                     - wynik klatki co fragment w oknie;
                                     - cisza, czerń i klatki przy granicy.
                                     Do tego wybór programów i dane 21 starszych programów.
  08_KLATKI_BLEDOW.pdf               arkusze klatek dla 36 programów z błędem (co widać przed startem programu)
  09_ADSKIP_V2_HOLDOUT3.txt          NAJNOWSZE: AdSkip v2 (rekomendacje #1–#7), ślepy holdout 3 (120 programów),
                                     v2.1; raport, tabele v1 → v2 → v2.1, kod v2, prawda holdoutu 3

UWAGI
- Czasy „+39,3 s” to sekundy względem godziny startu z EPG. Godziny EPG w kluczach są w UTC
  (czas polski = UTC + 1).
- „R→P” = reklamy, potem program. „P→R→P” = koniec poprzedniego programu, reklamy, program.
  „samo P” = brak przerwy (nie przewijaj).
- Holdout 2 wybrany i oceniony z kodem zamrożonym przed przebiegiem; prawda oznaczona na ślepo. Po tej
  analizie holdout 2 staje się zbiorem roboczym, a wynik po poprawkach trzeba sprawdzić na nowym zbiorze.
- Paczka nie zawiera adresów strumieni ani tokenów.

PROPONOWANY PROMPT DO DEEP RESEARCH
Przeanalizuj załączony projekt (zacznij od 00_START_TUTAJ.txt i 01_RAPORT_SPRAWDZENIE.txt). To detektor
reklam przed początkiem programu w catch-upie IPTV na polskich kanałach, działający na próbkach klatek
kluczowych HLS na Android TV. Na niezależnym zbiorze 95 programów trafia w 62%. Odpowiedz na pytania 1–6
z pliku 00. Najważniejsze: jak wykrywać koniec bloku reklamowego, gdy po reklamach są zapowiedzi z logo
kanału (przyczyna A), oraz początek czołówek bez logo (przyczyna B). Sprawdź polskie przepisy o oddzielaniu
reklam i oznaczaniu audycji, istniejące narzędzia (Comskip, MythTV i inne) oraz publikacje. Dla każdej
propozycji podaj oczekiwany zysk na przyczynach A–F (liczby programów z pliku 07), koszt czasu (budżet ≤ 5 s,
runda ~1,1 s) i ryzyko ucięcia programu. Podaj źródła. Uwzględnij plik 09: wdrożone już rekomendacje AdSkip v2
na ślepym holdoucie 3 nie poprawiły wyniku (53–56 %), więc proponuj zmiany inne niż tam opisane albo wyjaśnij,
dlaczego zadziałałyby lepiej.
"""
import gemini_v2 as g2  # noqa: E402
_i = START.index("\n\nPO CO TA PACZKA")
START = START[:_i] + "\n\n" + (g2.NEWS % "09_ADSKIP_V2_HOLDOUT3.txt").rstrip() + START[_i:]
open(os.path.join(a.out, "00_START_TUTAJ.txt"), "w", encoding="utf-8").write(START)
assert counts == {"A": 16, "B": 8, "C": 6, "D": 3, "E": 2, "F": 1}, counts

# ───────────── 01–06: dokumenty, kod, wyniki ─────────────
bundle("01_RAPORT_SPRAWDZENIE.txt", "01 Raport ze sprawdzenia 6.12.2026 rano (holdout 2; najnowszy stan: 09)", ["SPRAWDZENIE_2026-12-06.md"])
bundle("09_ADSKIP_V2_HOLDOUT3.txt", "09 AdSkip v2 i ślepy holdout 3 (6.12.2026 wieczór, najnowszy stan)",
       g2.DOCS + g2.TABLES + g2.CODE + g2.DATA, g2.INTRO)
bundle("02_ZADANIE_I_ARCHITEKTURA.txt", "02 Zadanie, dostawca, algorytm i historia wyników (PROMPT.md)", ["PROMPT.md"],
       "Najważniejsze: sekcja 2 (dostawca), sekcja 4 (algorytm), sekcje 3a–3d (wyniki kolejnych testów).")
bundle("03_HANDOFF_OPTYMALIZACJA.txt", "03 Streszczenie stanu, optymalizacja z 6.12 i opis skryptów",
       ["HANDOFF.md", "OPTYMALIZACJA_2026-12-06.md", "README.md"],
       "Uwaga: czasy w OPTYMALIZACJA są za optymistyczne. Korekta jest na jej początku i w 01.")
bundle("04_KOD_DETEKTOR.txt", "04 Kod detektora (Python, wzorzec dla wersji w Kotlinie)",
       ["adskip_detect.py", "prototype/ts_cut.py"],
       "adskip_detect.py zawiera:\n"
       "- dekodowanie klatki (ffmpeg);\n"
       "- ChannelModel (maska logo, wynik ROI-NCC);\n"
       "- progi;\n"
       "- StartPlanner (czysta maszyna stanów, bez I/O);\n"
       "- land() (lądowanie na ciszy, czerni albo wejściu logo).\n"
       "ts_cut.py czyta strumieniowo fragment TS tylko do końca pierwszej klatki kluczowej.")
bundle("05_KOD_PROTOTYP_I_OCENA.txt", "05 Prototyp, odtwarzanie bez sieci, ocena, testy i pomiary",
       ["prototype/adprobe.py", "replay.py", "prototype/eval_holdout2.py", "prototype/test_adskip.py",
        "prototype/holdout2_select.py", "prototype/run_holdout2.py", "prototype/gt_sheet.py",
        "prototype/full_bench.py", "prototype/par_bench.py", "prototype/m_channel_loo.py",
        "prototype/exp_noyadif_compare.py", "prototype/exp_noyadif_decode_bench.py", "prototype/compare_opt.py",
        "prototype/fail_sim.py", "prototype/evaluate.py", "prototype/cold_test.py", "catchup_probe.py"],
       "Kod pomocniczy. Rdzeń algorytmu jest w 04.\n"
       "- adprobe.py: pełny przebieg dla jednego programu.\n"
       "- replay.py: planer i model czasu na zapisanych danych.\n"
       "- eval_holdout2.py: ocena holdout 2.\n"
       "- catchup_probe.py: pomiar dostawcy (etap 1).")
bundle("06_WYNIKI_POMIAROW.txt", "06 Tabele wyników i pomiarów",
       ["results/holdout2_2026-12-06/ocena_holdout2.md", "results/holdout2_2026-12-06/ocena_holdout2_100Mb.md",
        "results/holdout2_2026-12-06/ocena_holdout2_50Mb.md", "results/holdout2_2026-12-06/exp2_bez_yadif.md",
        "results/holdout2_2026-12-06/exp2_dekodowanie.log", "results/holdout2_2026-12-06/m_per_kanal.log",
        "results/full_bench_2026-12-06/full_bench.log", "results/full_bench_2026-12-06/compare_measured_full.md",
        "results/full_bench_2026-12-06/compare_old_model.md", "results/opt_2026-12-06/par_bench.log",
        "results/opt_2026-12-06/compare.md", "results/opt_2026-12-06/replay_par4_6_8.txt",
        "results/opt_2026-12-06/fail_sim.txt", "results/opt_2026-12-06/ncc_check.txt",
        "results/opt_2026-12-06/idr_size.log", "results/opt_2026-12-06/evaluate_out_opt.txt",
        "results/opt_2026-12-06/test_adskip.txt"],
       "Pierwsze trzy to ocena holdout 2:\n"
       "- skuteczność z 95% CI;\n"
       "- skutek dla widza;\n"
       "- podziały;\n"
       "- każdy program przy 4, 6 i 8 naraz.\n"
       "Dalej:\n"
       "- eksperyment bez yadif;\n"
       "- M per kanał;\n"
       "- pobieranie pełnych fragmentów przy 1–8 naraz;\n"
       "- pomiary optymalizacji z 6.12 (na 21 starszych programach).")

# ───────────── 07: dane programów i prawda ─────────────
L = ["07 Dane programów holdout 2, prawdziwe starty i wybór",
     "======================================================", "",
     "Dla każdego z 95 ocenianych programów (kolejność: najpierw 36 z błędem według przyczyny, potem poprawne):",
     "- PRAWDA: start właściwego programu w s względem EPG, rodzaj przejścia, opis tego, co widać.",
     "  Oznaczone ręcznie na ślepo z klatek co 0,5 s.",
     "- WYNIK: wynik detektora przy 6 naraz (stan, lądowanie, ocena, próbki, rundy, czas z modelu).",
     "  Przy 4 i 8 naraz tylko różnice.",
     "- PRZYCZYNA: ręczna klasyfikacja błędu, litery jak w 00.",
     "- MODEL LOGO:",
     "  - maska (piksele 384×216);",
     "  - składowe (box y0,y1,x0,x1, stałość);",
     "  - progi wejścia i wyjścia;",
     "  - mediana wyniku klatek programu.",
     "- PRZED STARTEM: ile klatek okna od −120 s do (start − 3 s) ma logo (wynik ≥ próg wejścia).",
     "  Przy P→R→P liczy się tu też koniec poprzedniego programu.",
     "- OKNO: wynik klatki (0 = brak logo, ~1 = logo) dla pierwszej klatki kluczowej każdego fragmentu.",
     "  Zakres −180…+480 s względem EPG, format czas:wynik. Planer widzi tylko część z nich (próbki).",
     "- GRANICA:",
     "  - klatki kluczowe pełnych fragmentów przy granicy (czas:wynik);",
     "  - cisza i czerń (od–do, s);",
     "  - wejście logo t_logo i wybrany punkt lądowania.", ""]
order = sorted(fails, key=lambda p: (CAUSE[p["key"]], p["key"])) + [p for p in progs if p["par6"]["strict"]]
for p in order:
    k = p["key"]
    ch, epg = k.split("|")
    g = GT[k]
    w = json.load(open(os.path.join(HERE, "out_holdout2", ev.tag(ch, epg), "wyniki.json"), encoding="utf-8"))
    v = w["variants"]["warm/ncc/mainbest"]
    r6 = p["par6"]
    L.append("### %s | EPG %s UTC | %s | %s, %s, %s" % (ch, epg, p.get("title", ""), p["channel_type"], p["slot"],
                                                      "nowy kanał" if p["new_channel"] else "kanał ze starych zbiorów"))
    L.append("PRAWDA: start %s s, %s%s%s. Opis: %s" % (
        f1(g["start"]), g.get("kind", ""), "; oczekiwane: " + g["expect"] if g.get("expect") else "",
        "; ok_from %s" % f1(g["ok_from"]) if g.get("ok_from") is not None else "", g.get("note", "")))
    L.append("WYNIK (6 naraz): %s, lądowanie %s s, błąd %s s → %s; próbki %s, rundy %s, czas z modelu %.1f s; uzasadnienie: %s" % (
        r6["state"], f1(r6["land"]), f1(r6["err"]) if r6["err"] is not None else "–",
        "POPRAWNIE" if r6["strict"] else "BŁĄD (" + r6["kind"] + ")", r6["probes"], r6["rounds"], r6["t"], v.get("why", "")))
    for par in ("par4", "par8"):
        rv = p[par]
        if (rv["land"], rv["state"]) != (r6["land"], r6["state"]):
            L.append("  przy %s naraz inaczej: %s, lądowanie %s s → %s" % (par[3:], rv["state"], f1(rv["land"]),
                                                                    "poprawnie" if rv["strict"] else rv["kind"]))
    if k in CAUSE:
        L.append("PRZYCZYNA: " + CAUSE[k])
    m = w["models"]["warm"]
    thr = v.get("thr") or {}
    L.append("MODEL LOGO: maska %s px; składowe %s; progi wejście %s / wyjście %s; mediana programu %s" % (
        m.get("mask_px"), "; ".join("box %s stałość %s" % (c["box_y0y1x0x1"], c["persist"]) for c in m.get("components", [])) or "brak",
        thr.get("enter"), thr.get("exit"), thr.get("median")))
    pre = [x for x in w.get("window", []) if x.get("score") is not None and -120 <= x["off"] < (g["start"] or 0) - 3]
    if thr.get("enter") is not None and pre:
        L.append("PRZED STARTEM: %d klatek okna, z logo %d (%.0f%%)" % (
            len(pre), sum(x["score"] >= thr["enter"] for x in pre), 100.0 * sum(x["score"] >= thr["enter"] for x in pre) / len(pre)))
    L.append("OKNO: " + " ".join("%+.0f:%.2f" % (x["off"], x["score"]) if x.get("score") is not None else "%+.0f:?" % x["off"]
                                 for x in w.get("window", [])))
    b = v.get("boundary")
    if b:
        L.append("GRANICA: t_logo %s s, lądowanie %s s (%s); cisza %s; czerń %s" % (
            f1(b.get("t_logo")), f1(b.get("landing")), b.get("why", ""),
            " ".join("%.1f–%.1f" % tuple(x) for x in b.get("silence", [])) or "brak",
            " ".join("%.1f–%.1f" % tuple(x) for x in b.get("black", [])) or "brak"))
        L.append("  klatki kluczowe pełnych fragmentów: " + " ".join("%+.1f:%.2f" % (t, s) for t, s in b.get("keyframes", [])))
    else:
        L.append("GRANICA: brak (nie było przejścia do przewinięcia)")
    L.append("")
miss = J.get("missing", [])
L.append("Poza oceną: %s (dostawca zwraca dla Metro złą listę fragmentów)." % ", ".join(m[0] if isinstance(m, list) else str(m) for m in miss))
L.append("")
for rel, title in [("prototype/ground_truth_holdout2.json", "Prawdziwe starty holdout 2 (JSON, klucz: kanał|start EPG UTC)"),
                   ("prototype/holdout2_selection.json", "Wybór 96 programów holdout 2 (JSON, z EPG)"),
                   ("prototype/ground_truth_all.json", "Prawdziwe starty 21 starszych programów (JSON)"),
                   ("data/adskip_data_21.json", "Dane 21 starszych programów do odtwarzania bez sieci (JSON, replay.py)")]:
    L.append("\n===== PLIK: %s – %s =====\n" % (rel, title))
    L.append(rd(rel).rstrip())
    L.append("===== KONIEC PLIKU: %s =====" % rel)
open(os.path.join(a.out, "07_DANE_PROGRAMOW_I_PRAWDA.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n")

# ───────────── 08: PDF z klatkami błędów ─────────────
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
fb, fs = ImageFont.truetype(FONT, 26), ImageFont.truetype(FONT, 19)
W = 1600


def wrap(d, text, font, width):
    out, line = [], ""
    for word in text.split():
        t = (line + " " + word).strip()
        if d.textlength(t, font=font) > width and line:
            out.append(line)
            line = word
        else:
            line = t
    if line:
        out.append(line)
    return out


def text_page(lines_spec, h_min=300):
    tmp = Image.new("RGB", (W, 10))
    d = ImageDraw.Draw(tmp)
    rows = []
    for txt, font in lines_spec:
        for ln in (wrap(d, txt, font, W - 60) if txt else [""]):
            rows.append((ln, font))
    h = max(h_min, 30 + sum((36 if f is fb else 27) for _, f in rows) + 20)
    im = Image.new("RGB", (W, h), "white")
    d = ImageDraw.Draw(im)
    y = 30
    for ln, f in rows:
        d.text((30, y), ln, fill="black", font=f)
        y += 36 if f is fb else 27
    return im


pages = [text_page([
    ("08 Klatki programów z błędem – holdout 2, 36 z 95 programów (6 naraz)", fb), ("", fs),
    ("Każdy program ma nagłówek (prawda, wynik detektora, przyczyna) i arkusze klatek:", fs),
    ("• overview: pierwsza klatka kluczowa kolejnych fragmentów (co ~6,4 s), podpis = czas w s względem startu z EPG. "
     "Arkusze z przyrostkiem _b, _c, _d sięgają dalej (poza okno detektora).", fs),
    ("• dense: klatki co ~0,5 s z pełnych fragmentów wokół prawdziwego startu, ten sam czas względem EPG.", fs),
    ("Szare lub pokruszone klatki to artefakty dekodowania bez klatek odniesienia (nie treść).", fs), ("", fs),
    ("Przyczyny:", fs),
    ("A – logo kanału widoczne w przerwie: na zapowiedziach, na części kanałów także na reklamach (16); B – czołówka bez logo, ucina początek (8); "
     "C – start poza oknem −120…+480 s (6); D – brak modelu logo / inne logo (3); E – krótki blok (2); "
     "F – niejednoznaczna prawda (1).", fs),
    ("Liczby i pełne dane każdego programu: 07_DANE_PROGRAMOW_I_PRAWDA.txt.", fs)], 600)]
for p in sorted(fails, key=lambda p: (CAUSE[p["key"]], p["key"])):
    k = p["key"]
    ch, epg = k.split("|")
    g = GT[k]
    r6 = p["par6"]
    t = ev.tag(ch, epg)
    head = text_page([
        ("%s | EPG %s UTC | %s" % (ch, epg, p.get("title", "")), fb),
        ("PRAWDA: start %s s (%s). %s" % (f1(g["start"]), g.get("kind", ""), g.get("note", "")), fs),
        ("DETEKTOR (6 naraz): %s, lądowanie %s s → %s" % (r6["state"], f1(r6["land"]), r6["kind"]), fs),
        ("PRZYCZYNA: " + CAUSE[k], fs)], 10)
    imgs = [head]
    files = sorted(glob.glob(os.path.join(HERE, "out_holdout2", "gt", t + "_*.jpg")),
                   key=lambda f: (0 if "_overview" in f else 1, f))
    for f in files:
        im = Image.open(f).convert("RGB")
        if im.width > W:
            im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
        lab = text_page([(os.path.basename(f)[len(t) + 1:-4], fs)], 10)
        imgs += [lab, im]
    hgt = sum(i.height for i in imgs)
    page = Image.new("RGB", (W, hgt), "white")
    y = 0
    for i in imgs:
        page.paste(i, (0, y))
        y += i.height
    pages.append(page)
pdf = os.path.join(a.out, "08_KLATKI_BLEDOW.pdf")
pages[0].save(pdf, "PDF", resolution=150, save_all=True, append_images=pages[1:], quality=80)

# ───────────── ZIP (płasko, 9 plików) ─────────────
names = sorted(os.listdir(a.out))
assert len(names) <= 10, names
if os.path.exists(a.zip):
    os.remove(a.zip)
with zipfile.ZipFile(a.zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for n in names:
        z.write(os.path.join(a.out, n), n)
for n in names:
    print("%-34s %9.0f KB" % (n, os.path.getsize(os.path.join(a.out, n)) / 1024))
print("ZIP: %s  %.1f MB, %d plików" % (a.zip, os.path.getsize(a.zip) / 1e6, len(names)))
