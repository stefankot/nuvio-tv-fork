#!/usr/bin/env python3
"""OCR klatek z pamięci kanału (v2, rekomendacja #2 „Bumper Barrier”): offline odpowiednik nauki w tle.

W aplikacji: ML Kit na klatkach o małym ruchu w pobliżu przerw. Tu: tesseract (pol) na
  * podglądach pierwszych klatek kluczowych fragmentów (<klucz>.jpg, 480×270, powiększenie 2×),
  * klatkach kluczowych zapisanych pełnych fragmentów (<klucz>_full.ts, 960×540).
Wynik: <katalog_klatek>/ocr.json = {klucz: tekst, "<klucz>_full@<czas>": tekst}; liczony raz (dopisywany).

Użycie: bumper_ocr.py KATALOG_KLATEK [KATALOG_KLATEK ...] [--jobs 4] [--near-breaks out_holdout2]
"""
import argparse, concurrent.futures as cf, glob, json, os, re, subprocess, sys, tempfile

TMP = os.environ.get("BUMPER_TMP", tempfile.gettempdir())
# Jeden wątek OpenMP na proces tesseract: przy 4 procesach naraz domyślne wątki zagładzały procesor
# (6.12: > 20 s na klatkę, większość OCR kończyła się limitem czasu); z limitem 0,26 s na klatkę.
ENV = dict(os.environ, OMP_THREAD_LIMIT="1")


def ocr_png(png):
    """tesseract psm 11 (rozproszony tekst); na zaszumionych klatkach potrafi liczyć minutami → limit 12 s."""
    try:
        r = subprocess.run(["tesseract", png, "-", "-l", "pol", "--psm", "11"], capture_output=True, text=True,
                           timeout=12, env=ENV)
    except subprocess.TimeoutExpired:
        return ""
    return " ".join(r.stdout.split())


def ocr_jpg(jpg):
    from PIL import Image
    fd, png = tempfile.mkstemp(suffix=".png", dir=TMP)
    os.close(fd)
    try:
        Image.open(jpg).convert("L").resize((960, 540)).save(png)
        return ocr_png(png)
    finally:
        os.remove(png)


def full_frames(ts):
    """Klatki kluczowe pełnego fragmentu → [(czas_od_pierwszej_klatki_kluczowej, png)]."""
    d = tempfile.mkdtemp(dir=TMP)
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "info", "-nostats", "-skip_frame", "nokey", "-i", ts,
                        "-map", "0:v:0", "-vf", "select='eq(pict_type,I)',scale=960:540,format=gray,showinfo",
                        "-vsync", "0", os.path.join(d, "%03d.png")], capture_output=True, text=True)
    times = [float(x) for x in re.findall(r"pts_time:(-?[\d.]+)", r.stderr)]
    pngs = sorted(glob.glob(os.path.join(d, "*.png")))
    t0 = times[0] if times else 0.0
    return d, [(round(t - t0, 2), p) for t, p in zip(times, pngs)]


def near_breaks(fd, results_dir):
    """Klucze klatek okien programów tego kanału bez logo albo niejednoznacznych (wynik < enter) ± 1 sąsiad
    (odpowiednik „klatek przy przerwach”; reszta to program z logo, plansz tam nie ma)."""
    slug = os.path.basename(fd)[:-len("_frames")]
    keys = set()
    for f in glob.glob(os.path.join(results_dir, slug + "_2*", "wyniki.json")):
        w = json.load(open(f))
        enter = w["variants"]["warm/ncc/mainbest"]["thr"]["enter"]
        win = w["window"]
        for j, r in enumerate(win):
            if r["score"] < enter:
                keys.update(x["key"] for x in win[max(0, j - 1): j + 2])
    return keys


def run_dir(fd, jobs, results_dir=None):
    path = os.path.join(fd, "ocr.json")
    done = json.load(open(path)) if os.path.exists(path) else {}
    todo = []
    only = near_breaks(fd, results_dir) if results_dir else None
    for jpg in sorted(glob.glob(os.path.join(fd, "*.jpg"))):
        k = os.path.basename(jpg)[:-4]
        if only is not None and k not in only:
            continue
        if k not in done:
            todo.append((k, ocr_jpg, jpg))
    tmpdirs = []
    for ts in sorted(glob.glob(os.path.join(fd, "*_full.ts"))):
        k = os.path.basename(ts)[:-3]
        if any(x.startswith(k + "@") for x in done):
            continue
        d, fr = full_frames(ts)
        tmpdirs.append(d)
        todo += [("%s@%.2f" % (k, t), ocr_png, p) for t, p in fr]
    with cf.ThreadPoolExecutor(jobs) as ex:
        for (k, _, _), txt in zip(todo, ex.map(lambda j: j[1](j[2]), todo)):
            done[k] = txt
    for d in tmpdirs:
        for p in glob.glob(os.path.join(d, "*")):
            os.remove(p)
        os.rmdir(d)
    json.dump(done, open(path, "w"), ensure_ascii=False, indent=0)
    return len(todo)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--near-breaks", help="katalog wyników (…/<tag>/wyniki.json): OCR tylko klatek okna bez logo ± 1")
    a = ap.parse_args()
    for fd in a.dirs:
        n = run_dir(fd, a.jobs, a.near_breaks)
        print("%s: %d nowych" % (os.path.basename(fd), n), flush=True)


if __name__ == "__main__":
    sys.exit(main())
