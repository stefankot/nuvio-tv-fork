#!/usr/bin/env python3
"""Sprawdza próbki obrazowe (fixtures/model_samples/<program>/) na referencyjnym detektorze: wzorzec testów portu
modelu maski, wyniku klatki, cięć sceny, dHash/wektora środka i końców plansz na Kotlin.

Dla każdej próbki: model z klatek PNG (ciepła 30; narożna 9) → maska identyczna z mask_*.png, składowe, główna,
stabilne, zachowane klatki, progi; score() każdej klatki; klatki kluczowe granicy: wynik, dHash, wektor środka,
cięcia (hard_cuts), końce plansz AD_END (pamięć kanału z prototype/pamiec_kanalow.json); na koniec zgodność
z wejściami land_v2 w fixtures/programmes/<program>.json.

Użycie: python3 handoff_nuvio/tools/check_model_samples.py [-v]     Kod wyjścia 0 = wszystko zgodne.
Tolerancje (jak dla Kotlina): maska i składowe dokładnie; wyniki i progi |Δ| ≤ 1e-4; czasy ±1e-3 s.
"""
import glob, json, os, sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "prototype"))
import adskip_detect as ad  # noqa: E402

TOL = 1e-4


def load(path):
    return np.asarray(Image.open(path), np.float32)


def close(a, b, tol=TOL):
    return (a is None and b is None) or (a is not None and b is not None and abs(a - b) <= tol)


def check_model(errs, d, name, exp, frames, mask_png, builder):
    lum = [frames[i] for i in exp["learn_idx"]]
    m = builder(lum)
    thr, ls = ad.model_thresholds(m, lum)
    want = load(os.path.join(d, mask_png)) > 127
    if not np.array_equal(m.mask, want):
        errs.append("%s: maska różni się w %d px" % (name, int((m.mask != want).sum())))
    if m.summary() != exp["summary"]:
        errs.append("%s: składowe %s ≠ %s" % (name, m.summary(), exp["summary"]))
    if m.kept != exp["kept"]:
        errs.append("%s: zachowane klatki %s ≠ %s" % (name, m.kept, exp["kept"]))
    for k, v in exp["thresholds"].items():
        if not close(thr[k], v):
            errs.append("%s: próg %s %.6f ≠ %.6f" % (name, k, thr[k], v))
    if any(not close(x, y) for x, y in zip(ls, exp["learn_scores"])):
        errs.append("%s: wyniki uczące różne" % name)
    return m


def main():
    verbose = "-v" in sys.argv
    base = os.path.join(HERE, "..", "fixtures", "model_samples")
    bad = 0
    dirs = sorted(glob.glob(os.path.join(base, "*")))
    for d in dirs:
        exp = json.load(open(os.path.join(d, "expected.json")))
        errs = []
        frames = {int(os.path.basename(p)[:-4]): load(p) for p in glob.glob(os.path.join(d, "frames", "*.png"))}
        wm = check_model(errs, d, "ciepła", exp["warm"], frames, "mask_warm.png", ad.ChannelModel)
        cm = None
        if "corner" in exp:
            cm = check_model(errs, d, "narożna", exp["corner"], frames, "mask_corner.png", ad.corner_model)
        for i, g in frames.items():
            if not close(wm.score(g), exp["frame_scores_warm"][str(i)]):
                errs.append("score ciepła klatki %d" % i)
            if cm is not None and not close(cm.score(g), exp["frame_scores_corner"][str(i)]):
                errs.append("score narożna klatki %d" % i)
        bd = exp.get("boundary")
        if bd:
            mdl = cm if bd["model"] == "corner" else wm
            rows = bd["keyframes"]
            gs = [load(os.path.join(d, r["file"])) for r in rows]
            for r, g in zip(rows, gs):
                if not close(mdl.score(g), r["score"]):
                    errs.append("score klatki granicy %s" % r["file"])
                if "%016x" % ad.dhash(g) != r["dhash"]:
                    errs.append("dHash %s" % r["file"])
                v = ad.centre_vec(g)
                if any(not close(float(x), y, 1e-5) for x, y in zip(v[:8], r["centre_vec_head"])) or \
                        not close(float(np.abs(v).sum()), r["centre_vec_l1"], 1e-3):
                    errs.append("wektor środka %s" % r["file"])
            cuts = ad.hard_cuts([(r["t"], g) for r, g in zip(rows, gs)])
            want = bd["hard_cuts"]
            if len(cuts) != len(want) or any(not close(a, x[0], 1e-3) or not close(c, x[1]) for (a, c), x in zip(cuts, want)):
                errs.append("cięcia %s ≠ %s" % ([(round(a, 3), round(c, 4)) for a, c in cuts], want))
            # zgodność z wejściami land_v2 w fixtures programu (te same klatki kluczowe i wyniki)
            fx = json.load(open(os.path.join(HERE, "..", "fixtures", "programmes", exp["id"] + ".json")))
            calls = [c for c in fx["land_calls"] if len(c["inputs"]["keyframes"]) == len(rows)]
            if not calls:
                errs.append("brak wywołania land_v2 z %d klatkami" % len(rows))
            else:
                kf = calls[0]["inputs"]["keyframes"]
                if any(not close(r["t"], t, 1e-3) or not close(r["score"], s) for r, (t, s) in zip(rows, kf)):
                    errs.append("klatki granicy ≠ wejścia land_v2 w fixtures/programmes")
                if any(not close(a, b, 1e-3) for a, b in zip(sorted(bd["board_ends"]), sorted(calls[0]["inputs"]["ad_end"]))):
                    errs.append("końce plansz %s ≠ %s" % (bd["board_ends"], calls[0]["inputs"]["ad_end"]))
        bad += bool(errs)
        print("%s: %s" % (exp["id"], "ok" if not errs else "%d różnic" % len(errs)))
        if errs and verbose:
            print("  " + "\n  ".join(errs[:20]))
    print("próbek %d, zgodnych %d" % (len(dirs), len(dirs) - bad))
    return 1 if bad or not dirs else 0


if __name__ == "__main__":
    sys.exit(main())
