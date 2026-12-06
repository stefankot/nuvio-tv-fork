#!/usr/bin/env python3
"""PEŁNA paczka do Gemini Deep Research: cała treść ~900 plików z handoff/adskip_sprawdzenie_2026-12-06.zip
w 8 plikach (limit Gemini: ZIP najwyżej 10 plików i 100 MB, do 10 plików w jednym zapytaniu).

- Tekst (dokumenty, kod, wyniki, logi, prawda, surowe wyniki.json wszystkich przebiegów) idzie jako UTF-8 .txt,
  ze znacznikami „===== PLIK: ścieżka =====”.
  - Kopie kodu (frozen_holdout*, before_opt, exp_noyadif) jako diff względem wersji głównej.
  - JSON zapisany zwięźle; z list okna usunięte tylko identyfikatory fragmentów („key”).
- Obrazy (arkusze klatek, granice, maski) idą jako PDF-y, jeden obraz na stronę z podpisem.
- Spis w 00 pokazuje, do którego pliku trafił każdy z ~900 plików. Skrypt sprawdza, że nic nie zostało pominięte.

Użycie: gemini_pack_full.py [--src ../handoff/adskip_sprawdzenie_2026-12-06.zip]
                            [--out ../handoff/gemini_pelna_2026-12-06] [--zip ../handoff/adskip_gemini_pelna_2026-12-06.zip]"""
import argparse, difflib, glob, json, os, subprocess, sys, tempfile, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.argv, _argv = sys.argv[:1], sys.argv
import eval_holdout2 as ev  # noqa: E402
from holdout2_causes import CAUSE  # noqa: E402
sys.argv = _argv

ap = argparse.ArgumentParser()
ap.add_argument("--src", default=os.path.join(ROOT, "handoff", "adskip_sprawdzenie_2026-12-06.zip"))
ap.add_argument("--out", default=os.path.join(ROOT, "handoff", "gemini_pelna_2026-12-06"))
ap.add_argument("--zip", default=os.path.join(ROOT, "handoff", "adskip_gemini_pelna_2026-12-06.zip"))
ap.add_argument("--quality", type=int, default=72)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
for f in glob.glob(os.path.join(a.out, "*")):
    os.remove(f)

# ───────────── lista plików źródłowych (dokładnie ta z paczki ~900 plików) ─────────────
tmp = tempfile.mkdtemp(prefix="gpf_")
with zipfile.ZipFile(a.src) as z:
    for info in z.infolist():
        name = info.filename
        if not info.flag_bits & 0x800:          # nazwa bez flagi UTF-8: zipfile czyta ją jako cp437
            try:
                name = name.encode("cp437").decode("utf-8")
            except UnicodeError:
                pass
        dst = os.path.join(tmp, name)
        if name.endswith("/"):
            os.makedirs(dst, exist_ok=True)
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as fo:
            fo.write(z.read(info))
top = os.path.join(tmp, os.listdir(tmp)[0])
ALL = sorted(os.path.relpath(os.path.join(dp, f), top) for dp, dn, fn in os.walk(top) for f in fn)
WHERE = {}          # ścieżka → plik wyjściowy


def path(rel):
    """Bieżąca wersja z drzewa projektu, a gdy jej nie ma, kopia z paczki."""
    p = os.path.join(ROOT, rel)
    return p if os.path.exists(p) else os.path.join(top, rel)


def rd(rel):
    return open(path(rel), encoding="utf-8", errors="replace").read()


def compact_json(rel):
    o = json.loads(rd(rel))

    def strip(x):
        if isinstance(x, dict):
            if "window" in x and isinstance(x["window"], list):
                for w in x["window"]:
                    if isinstance(w, dict):
                        w.pop("key", None)
            for v in x.values():
                strip(v)
        elif isinstance(x, list):
            for v in x:
                strip(v)
    strip(o)
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"))


def section(rel, body, note=""):
    return "\n===== PLIK: %s%s =====\n%s\n===== KONIEC: %s =====\n" % (rel, " (" + note + ")" if note else "", body.rstrip(), rel)


def write_txt(name, title, intro, rels, render):
    parts = ["%s\n%s\n%s\n" % (title, "=" * len(title), intro.strip())]
    for rel in rels:
        body, note = render(rel)
        parts.append(section(rel, body, note))
        WHERE[rel] = name
    open(os.path.join(a.out, name), "w", encoding="utf-8").write("\n".join(parts))


# ───────────── 01 dokumenty ─────────────
docs = [r for r in ["SPRAWDZENIE_2026-12-06.md", "PROMPT.md", "HANDOFF.md", "OPTYMALIZACJA_2026-12-06.md", "README.md"] if r in ALL]
write_txt("01_DOKUMENTY.txt", "01 Dokumenty projektu (najnowszy stan na początku)",
          "Kolejność:\n"
          "1. raport ze sprawdzenia 6.12 (holdout 2);\n"
          "2. pełne zadanie i historia wyników (PROMPT.md);\n"
          "3. streszczenie stanu;\n"
          "4. optymalizacja z 6.12 (czasy w niej są za optymistyczne, korekta na jej początku);\n"
          "5. opis plików.",
          docs, lambda r: (rd(r), ""))

# ───────────── 02 kod (kopie jako diff) ─────────────
COPY_DIRS = ("prototype/frozen_holdout/", "prototype/frozen_holdout2/", "prototype/before_opt/", "prototype/exp_noyadif/")
code = [r for r in ALL if r.endswith(".py") or os.path.basename(r) in (".gitignore", ".env.example") or r.endswith(".sha256")]
main_code = [r for r in code if not r.startswith(COPY_DIRS)]
copies = [r for r in code if r.startswith(COPY_DIRS)]


def ref_of(rel):
    b = os.path.basename(rel)
    for c in ("adskip_detect.py" if b.startswith("adskip_detect") else None, "prototype/" + b, b):
        if c and c in ALL and not c.startswith(COPY_DIRS):
            return c
    return None


def render_code(rel):
    if rel not in copies:
        return rd(rel), ""
    ref = ref_of(rel)
    if not ref:
        return rd(rel), "kopia, pełny tekst"
    d = list(difflib.unified_diff(rd(ref).splitlines(), rd(rel).splitlines(), "a/" + ref, "b/" + rel, n=2, lineterm=""))
    if not d:
        return "(identyczny z %s)" % ref, "kopia"
    return "\n".join(d), "kopia zamrożona/eksperymentalna: diff względem %s; linie '-' są w wersji głównej, '+' w tej kopii" % ref


write_txt("02_KOD.txt", "02 Cały kod (Python)",
          "Rdzeń: adskip_detect.py (maska logo, wynik klatki, StartPlanner, land()), prototype/ts_cut.py,\n"
          "prototype/adprobe.py (pełny przebieg), replay.py (planer i model czasu bez sieci).\n"
          "Kopie zamrożone i eksperymentalne są na końcu, jako diff względem wersji głównej:\n"
          "- frozen_holdout: kod sprawdzianu na 15 kanałach;\n"
          "- frozen_holdout2: kod holdout 2;\n"
          "- before_opt: przed optymalizacją 6.12;\n"
          "- exp_noyadif: eksperyment bez yadif.\n"
          "Uwaga: od 6.12 główny adskip_detect.py nie używa yadif, więc diff frozen_holdout2 pokazuje tę zmianę.",
          sorted(main_code, key=lambda r: (r != "adskip_detect.py", r != "prototype/ts_cut.py", r != "prototype/adprobe.py",
                                         r != "replay.py", r)) + copies, render_code)

# ───────────── 03 wyniki, pomiary, logi, prawda ─────────────
res = [r for r in ALL if (r.startswith("results/") or r == "results.log" or r.startswith("data/")
                          or (r.startswith("prototype/") and r.count("/") == 1 and r.endswith((".json", ".log"))))]
logs = [r for r in ALL if r.startswith("prototype/out") and r.endswith(".log")]
res = [r for r in res if r not in logs] + logs


def render_res(rel):
    if rel.endswith(".json"):
        return compact_json(rel), "JSON zwięźle"
    return rd(rel), ""


write_txt("03_WYNIKI_POMIARY_PRAWDA.txt", "03 Wyniki, pomiary, prawdziwe starty, wybory programów i logi",
          "Kolejność:\n"
          "1. results/: tabele ocen holdout 2, pomiary dostawcy, optymalizacja z 6.12, pomiar etapu 1\n"
          "   (tokeny zamienione na <UKRYTE>);\n"
          "2. data/adskip_data_21.json: dane do odtwarzania bez sieci;\n"
          "3. prototype/*.json: prawdziwe starty (ground_truth*), wybory programów;\n"
          "4. logi przebiegów i logi każdego programu.\n"
          "Czasy w prawdzie i w wynikach są w sekundach względem godziny startu z EPG (EPG w UTC; czas polski = UTC + 1).",
          res, render_res)

# ───────────── 04 dane programów: czytelny opis holdout 2 + surowe wyniki.json wszystkich przebiegów ─────────────
lite = tempfile.mkdtemp(prefix="gpl_")
subprocess.run([sys.executable, "-I", os.path.join(HERE, "gemini_pack.py"), "--out", lite, "--zip", os.path.join(lite, "x.zip")],
               check=True, capture_output=True)
t07 = open(os.path.join(lite, "07_DANE_PROGRAMOW_I_PRAWDA.txt"), encoding="utf-8").read()
readable = t07[:t07.index("\n===== PLIK:")]
wj = [r for r in ALL if r.startswith("prototype/out") and r.endswith(".json")]
parts = ["04 Dane programów", "=================",
         "Część 1: czytelny opis każdego z 95 programów holdout 2 (prawda, wynik, przyczyna błędu, model logo, wynik",
         "klatki co fragment, granica). Część 2: surowe wyniki.json WSZYSTKICH przebiegów w zwięzłym JSON.",
         "Przebiegi:",
         "- out_holdout2: 95 programów, kod zamrożony;",
         "- out_noyadif: 24 programy bez yadif;",
         "- out_fix: 21 programów po poprawkach z 5.12;",
         "- out_opt: te same 21 po optymalizacji 6.12;",
         "- out_holdout: 15 kanałów, kod zamrożony;",
         "- out: strojenie na 6 programach.",
         "W listach okna usunięto tylko identyfikatory fragmentów („key”).", "",
         "############ CZĘŚĆ 1 ############", readable.split("\n", 2)[2] if readable.startswith("07") else readable,
         "############ CZĘŚĆ 2: surowe wyniki.json ############"]
for rel in wj:
    parts.append(section(rel, compact_json(rel), "JSON zwięźle"))
    WHERE[rel] = "04_DANE_PROGRAMOW.txt"
open(os.path.join(a.out, "04_DANE_PROGRAMOW.txt"), "w", encoding="utf-8").write("\n".join(parts))

# ───────────── 08 AdSkip v2 i ślepy holdout 3 (6.12 wieczór) ─────────────
import gemini_v2 as g2  # noqa: E402


def render_v2(rel):
    if rel.endswith("pamiec_kanalow.json"):
        o = json.loads(rd(rel))
        for ch in o.values():
            for pr in ch.get("programmes", []):
                for b in pr.get("bumpers", []):
                    b.pop("vec", None)
        return json.dumps(o, ensure_ascii=False, separators=(",", ":")), "JSON zwięźle, bez wektorów środka plansz"
    if rel.endswith(".json"):
        return compact_json(rel), "JSON zwięźle"
    return rd(rel), ""


v2_parts = ["08 AdSkip v2 i ślepy holdout 3 (6.12.2026 wieczór, najnowszy stan)", "=" * 66, g2.INTRO,
            "W tej pełnej wersji dodatkowo: tabele dla łącza 100 i 50 Mb/s, JSON-y ocen, test n_pes=1, pamięć kanałów,",
            "kod zamrożonego v2 jako diff względem v2.1. Surowe wyniki programów są w 09_ADSKIP_V2_WYNIKI_PROGRAMOW.txt.", ""]
for rel in g2.DOCS + g2.TABLES_FULL + g2.CODE + ["prototype/pamiec_kanalow.json"] + g2.DATA:
    body, note = render_v2(rel)
    v2_parts.append(section(rel, body, note))
    WHERE[rel] = "08_ADSKIP_V2_HOLDOUT3.txt"
for fz, ref in g2.FROZEN:
    d = list(difflib.unified_diff(rd(ref).splitlines(), rd(fz).splitlines(), "a/" + ref, "b/" + fz, n=2, lineterm=""))
    v2_parts.append(section(fz, "\n".join(d) or "(identyczny z %s)" % ref,
                            "zamrożone v2: diff względem %s (v2.1); linie '-' są w v2.1, '+' w zamrożonym v2" % ref))
open(os.path.join(a.out, "08_ADSKIP_V2_HOLDOUT3.txt"), "w", encoding="utf-8").write("\n".join(v2_parts))
r_parts = ["09 Surowe wyniki programów: v1, v2 i v2.1 na holdoucie 3 oraz v2 i v2.1 na holdoucie 2", "=" * 82,
           "Zwięzły JSON każdego programu: profil, model logo, planer (stan, próbki, rundy, odrzucone granice),",
           "granica (pełne fragmenty, klatki kluczowe czas:wynik, cisza, czerń, cięcia, plansze), lądowanie, pewność,",
           "czas z modelu, przy 4, 6 i 8 naraz. W v1 (wyniki.json) także okno: wynik klatki co fragment −180…+480 s.",
           "Czasy w s względem startu z EPG. Prawda holdoutu 3 jest w 08.",
           "Przebiegi:", *["- %s: %s" % (d, opis) for d, _, opis in g2.RUNS], ""]
for d, fname, opis in g2.RUNS:
    for f in sorted(glob.glob(os.path.join(ROOT, d, "*", fname))):
        rel = os.path.relpath(f, ROOT)
        r_parts.append(section(rel, compact_json(rel), "JSON zwięźle; " + opis))
open(os.path.join(a.out, "09_ADSKIP_V2_WYNIKI_PROGRAMOW.txt"), "w", encoding="utf-8").write("\n".join(r_parts))

# ───────────── 05–07 PDF z obrazami ─────────────
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
fb, fs = ImageFont.truetype(FONT, 26), ImageFont.truetype(FONT, 19)
W = 1600
J = json.load(open(path("results/holdout2_2026-12-06/ocena_holdout2.json"), encoding="utf-8"))
GT = json.load(open(path("prototype/ground_truth_holdout2.json"), encoding="utf-8"))
PROG = {p["key"]: p for p in J["programs"]}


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


def caption(lines_spec):
    d = ImageDraw.Draw(Image.new("RGB", (W, 10)))
    rows = []
    for txt, font in lines_spec:
        rows += [(ln, font) for ln in (wrap(d, txt, font, W - 40) or [""])]
    h = 16 + sum(34 if f is fb else 26 for _, f in rows) + 8
    im = Image.new("RGB", (W, h), "white")
    d = ImageDraw.Draw(im)
    y = 12
    for ln, f in rows:
        d.text((20, y), ln, fill="black", font=f)
        y += 34 if f is fb else 26
    return im


def page(cap_lines, img_rel=None, img_scale=None):
    parts = [caption(cap_lines)]
    if img_rel:
        im = Image.open(path(img_rel)).convert("RGB")
        if img_scale:
            im = im.resize((int(im.width * img_scale), int(im.height * img_scale)), Image.LANCZOS)
        if im.width > W:
            im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
        parts.append(im)
    out = Image.new("RGB", (W, sum(p.height for p in parts)), "white")
    y = 0
    for p in parts:
        out.paste(p, (0, y))
        y += p.height
    return out


IMGS = [r for r in ALL if r.lower().endswith((".jpg", ".png"))]


def f1(x):
    return "–" if x is None else "%+.1f" % x


def h2_key_of(tag_):
    for k in PROG:
        ch, epg = k.split("|")
        if ev.tag(ch, epg) == tag_:
            return k
    return None


def prog_pages(run, tag_, imgs, cap_extra):
    pages = []
    order = sorted(imgs, key=lambda r: (0 if r.endswith("maska_kanalu.png") else 1 if r.endswith("granica.jpg")
                                        else 2 if r.endswith("arkusz.jpg") else 3 if "_overview" in r else 4, r))
    for i, r in enumerate(order):
        name = os.path.basename(r)
        what = {"maska_kanalu.png": "maska oprawy kanału (białe = piksele logo, 384×216)",
                "granica.jpg": "granica: klatki kluczowe pełnych fragmentów przy przejściu, wynik klatki, cisza/czerń, lądowanie",
                "arkusz.jpg": "arkusz próbek detektora: klatka, czas względem EPG, wynik klatki (zielony ≥ próg)"}.get(
            name, ("overview (prawda, na ślepo): pierwsza klatka każdego fragmentu, czas względem EPG" if "_overview" in name
                   else "dense (prawda, na ślepo): klatki co ~0,5 s z pełnych fragmentów, czas względem EPG"))
        cap = [("%s | %s | %s" % (run, tag_, name), fs), (what, fs)]
        if i == 0:
            cap = [(cap_extra[0], fb)] + [(x, fs) for x in cap_extra[1:]] + cap
        pages.append(page(cap, r, 2.0 if name.endswith(".png") else None))
        WHERE[r] = None   # uzupełniane po zapisie PDF
    return pages


def build_pdf(name, title, legend, groups):
    pages = [page([(title, fb)] + [(x, fs) for x in legend])]
    for run, tag_, imgs, cap_extra in groups:
        pages += prog_pages(run, tag_, imgs, cap_extra)
        for r in imgs:
            WHERE[r] = name
    pages[0].save(os.path.join(a.out, name), "PDF", resolution=150, save_all=True, append_images=pages[1:],
                  quality=a.quality)
    return len(pages)


def groups_for(run_prefix, keys_filter=None):
    by = {}
    for r in IMGS:
        parts = r.split("/")
        if not parts[1].startswith(run_prefix) or parts[1] != run_prefix:
            continue
        if parts[2] == "gt":
            base = os.path.basename(r)
            tag_ = base[:base.index("_overview")] if "_overview" in base else base[:base.index("_dense")]
        else:
            tag_ = parts[2]
        by.setdefault(tag_, []).append(r)
    out = []
    for tag_, imgs in sorted(by.items()):
        k = h2_key_of(tag_) if run_prefix in ("out_holdout2", "out_noyadif") else None
        assert k or run_prefix not in ("out_holdout2", "out_noyadif"), tag_
        if keys_filter is not None and keys_filter(k) is False:
            continue
        if k:
            p, g = PROG[k], GT[k]
            r6 = p["par6"]
            extra = ["%s | EPG %s UTC | %s" % (k.split("|")[0], k.split("|")[1], p.get("title", "")),
                     "PRAWDA: start %s s (%s). %s" % (f1(g["start"]), g.get("kind", ""), g.get("note", "")),
                     "DETEKTOR (6 naraz, zamrożony kod): %s, lądowanie %s s → %s" % (
                         r6["state"], f1(r6["land"]), "POPRAWNIE" if r6["strict"] else r6["kind"])]
            if k in CAUSE:
                extra.append("PRZYCZYNA BŁĘDU: " + CAUSE[k])
        else:
            extra = ["%s | %s" % (run_prefix, tag_)]
        out.append((run_prefix, tag_, imgs, extra))
    return out


fails = {k for k, p in PROG.items() if not p["par6"]["strict"]}
LEG = ["Każda strona: podpis (przebieg | program | plik) i jeden obraz. Pierwsza strona programu ma prawdę i wynik detektora.",
       "Czasy na obrazach są w sekundach względem startu z EPG.",
       "Szare lub pokruszone klatki to artefakty dekodowania bez klatek odniesienia, a nie treść programu.",
       "Przyczyny błędów:",
       "- A: logo kanału widoczne w przerwie (na zapowiedziach, na części kanałów także na reklamach);",
       "- B: czołówka bez logo, przez co ucina początek;",
       "- C: start poza oknem −120…+480 s;",
       "- D: brak modelu logo albo inne logo;",
       "- E: krótki blok;",
       "- F: niejednoznaczna prawda."]
g_fail = sorted(groups_for("out_holdout2", lambda k: k in fails), key=lambda g: (CAUSE.get(h2_key_of(g[1]) or "", ""), g[1]))
n5 = build_pdf("05_KLATKI_HOLDOUT2_BLEDY.pdf", "05 Holdout 2: 36 programów z błędem (według przyczyny A–F)", LEG, g_fail)
n6 = build_pdf("06_KLATKI_HOLDOUT2_POPRAWNE.pdf", "06 Holdout 2: 59 programów poprawnych", LEG,
               groups_for("out_holdout2", lambda k: k not in fails))
n7 = build_pdf("07_KLATKI_STARSZE_PRZEBIEGI.pdf",
               "07 Starsze przebiegi: 21 programów (out_fix: po poprawkach 5.12, out_opt: po optymalizacji 6.12) "
               "i 24 programy bez yadif (out_noyadif)", LEG,
               groups_for("out_fix") + groups_for("out_opt") + groups_for("out_noyadif"))

# ───────────── kontrola pokrycia i 00 ─────────────
missing = [r for r in ALL if not WHERE.get(r)]
assert not missing, missing[:20]
names_out = ["00_START_TUTAJ.txt"] + sorted(f for f in os.listdir(a.out))
start_lite = open(os.path.join(lite, "00_START_TUTAJ.txt"), encoding="utf-8").read()
head = start_lite[:start_lite.index("MAPA PLIKÓW")].replace("09_ADSKIP_V2_HOLDOUT3.txt", "08_ADSKIP_V2_HOLDOUT3.txt").replace(
    "Pliki niżej (01–08)", "Pliki niżej (01–07)")
tail = start_lite[start_lite.index("UWAGI"):]
mapa = """MAPA PLIKÓW (pełna wersja: cała treść ~900 plików projektu w 8 plikach + AdSkip v2 w plikach 08–09)
  00_START_TUTAJ.txt                 ten plik; na końcu spis wszystkich plików projektu i miejsce każdego z nich
  01_DOKUMENTY.txt                   raport ze sprawdzenia 6.12, pełne zadanie i historia wyników, stan, optymalizacja
  02_KOD.txt                         cały kod; kopie zamrożone i eksperymentalne jako diff
  03_WYNIKI_POMIARY_PRAWDA.txt       tabele ocen, pomiary dostawcy, prawdziwe starty, wybory programów, logi
  04_DANE_PROGRAMOW.txt              czytelny opis 95 programów holdout 2 + surowe wyniki.json wszystkich przebiegów
  05_KLATKI_HOLDOUT2_BLEDY.pdf       %d stron: klatki 36 programów z błędem (arkusze prawdy, granica, maska)
  06_KLATKI_HOLDOUT2_POPRAWNE.pdf    %d stron: klatki 59 poprawnych programów
  07_KLATKI_STARSZE_PRZEBIEGI.pdf    %d stron: klatki 21 starszych programów (2 przebiegi) i 24 bez yadif
  08_ADSKIP_V2_HOLDOUT3.txt          NAJNOWSZE: AdSkip v2, ślepy holdout 3 (120 programów), v2.1 – raport, tabele,
                                     kod v2 (zamrożone v2 jako diff), prawda holdoutu 3, oceny
  09_ADSKIP_V2_WYNIKI_PROGRAMOW.txt  surowe wyniki v1/v2/v2.1 każdego programu holdoutu 3 i v2/v2.1 holdoutu 2

Najpierw przeczytaj 00, potem raport v2 (początek 08), potem raport z holdoutu 2 (początek 01), 05 i część 1 pliku 04.

""" % (n5, n6, n7)
spis = ["", "SPIS WSZYSTKICH %d PLIKÓW PROJEKTU → plik w tej paczce" % len(ALL)]
spis += ["  %s → %s" % (r, WHERE[r]) for r in ALL]
open(os.path.join(a.out, "00_START_TUTAJ.txt"), "w", encoding="utf-8").write(
    head.replace("00_START_TUTAJ – ", "00_START_TUTAJ (pełna wersja) – ") + mapa + tail + "\n".join(spis) + "\n")

names = sorted(os.listdir(a.out))
assert len(names) <= 10, names
if os.path.exists(a.zip):
    os.remove(a.zip)
with zipfile.ZipFile(a.zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for n in names:
        z.write(os.path.join(a.out, n), n)
tot_chars = 0
for n in names:
    sz = os.path.getsize(os.path.join(a.out, n))
    if n.endswith(".txt"):
        c = len(open(os.path.join(a.out, n), encoding="utf-8").read())
        tot_chars += c
        print("%-36s %8.0f KB  ~%4.0f tys. tokenów" % (n, sz / 1024, c / 3.2 / 1000))
    else:
        print("%-36s %8.0f KB" % (n, sz / 1024))
print("plików projektu: %d, wszystkie pokryte; tekst ~%.0f tys. tokenów (szac. 3,2 znaku/token)" % (len(ALL), tot_chars / 3.2 / 1000))
print("ZIP: %s  %.1f MB, %d plików" % (a.zip, os.path.getsize(a.zip) / 1e6, len(names)))
