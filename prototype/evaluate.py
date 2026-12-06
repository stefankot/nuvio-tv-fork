#!/usr/bin/env python3
"""Zbiorcze metryki z wyników adprobe.py: błąd lądowania względem ground_truth.json, próbki, rundy
i szacowany czas do wyniku.

Użycie: evaluate.py out/ ground_truth.json [--variants warm/ncc/mainbest,par6:warm/ncc/mainbest]
Bez --variants: wszystkie warianty z plików.

Czas: pole est_s z wyniki.json (adprobe v4: rundy × 1,35 s + ⌈pełne fragmenty nie pobrane na zapas / par⌉
× seg / 4,8 + 0,3 s). Dla starych plików (bez est_s) ten sam wzór bez pobierania na zapas, par = 4.
Błąd: lądowanie − prawdziwy start. Ujemny = pokazuje końcówkę planszy (do przyjęcia), dodatni = ucina
początek programu. Dla "expect": "samo P" poprawny wynik to brak przewijania."""
import argparse, glob, json, math, os

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("gt")
ap.add_argument("--variants", default="", help="lista kluczy wariantów po przecinku (domyślnie wszystkie)")
ap.add_argument("--probe-s", type=float, default=1.35, help="czas rundy próbek dla starych plików")
ap.add_argument("--speed", type=float, default=4.8, help="pobieranie pełnego fragmentu: × czas rzeczywisty")
a = ap.parse_args()
gt = json.load(open(a.gt))
rows = []
order = []
want = [x for x in a.variants.split(",") if x]
for f in sorted(glob.glob(os.path.join(a.out, "*Z", "wyniki.json"))):
    w = json.load(open(f))
    ch = w["channel"]
    if ch not in gt:
        continue
    t = gt[ch]
    seg = w.get("segment_s") or 6.4
    for key, v in w["variants"].items():
        if want and key not in want:
            continue
        if key not in order:
            order.append(key)
        b = v.get("boundary") or {}
        nfull = b.get("full_segments", 0)
        if "est_s" in v:
            est = v["est_s"]
        else:
            est = v["rounds"] * a.probe_s + ((math.ceil(nfull / 4) * seg / a.speed + 0.3) if nfull else 0.0)
        land = v.get("landing")
        if t.get("expect") == "samo P":
            ok = v["state"].startswith("samo P") or (land is not None and land <= 0.5)
            err = None
        elif "start" in t and land is not None:
            err = round(land - t["start"], 1)
            ok = -5.0 <= err <= 2.0
        else:
            err, ok = None, None
        rows.append((ch, key, v["state"], land, t.get("start"), err, ok, v.get("probes"), v["rounds"], nfull, round(est, 1)))

hdr = ("kanał", "wariant", "stan", "ląd", "prawda", "błąd", "ok", "próbki", "rundy", "pełne", "czas≈s")
print(" | ".join(hdr))
for r in rows:
    print(" | ".join("" if x is None else str(x) for x in r))
for key in order:
    sel = [r for r in rows if r[1] == key]
    errs = [r[5] for r in sel if r[5] is not None]
    oks = [r[6] for r in sel if r[6] is not None]
    est = [r[10] for r in sel]
    print("\n%s: %d/%d poprawnych (−5…+2 s albo brak przewijania), |błąd| maks %s s, próbki śr. %.1f, rundy śr. %.1f, "
          "czas≈ %.1f–%.1f s (śr. %.1f), ≤ 5 s: %d/%d" % (
              key, sum(oks), len(oks), max((abs(e) for e in errs), default=None), sum(r[7] for r in sel) / len(sel),
              sum(r[8] for r in sel) / len(sel), min(est), max(est), sum(est) / len(est), sum(x <= 5.0 for x in est),
              len(est)))
