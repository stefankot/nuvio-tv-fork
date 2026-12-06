#!/usr/bin/env python3
"""v2 #4: cięcie próbki po 1 PES (n_pes=1) zamiast 2, bez yadif. Offline na zapisanych pełnych fragmentach.

Dla każdego pełnego fragmentu (<klucz>_full.ts, wszystkie kanały holdout 2): ucinamy początek jak
ts_cut.read_keyframe przy n_pes=1 i n_pes=2, dekodujemy luma_keyframe (bez yadif) i porównujemy z pierwszą
klatką kluczową całego pliku (średnia różnica bezwzględna luminancji, 0–255). Udane = zdekodowane i
różnica < 1,0. Wynik: rozmiary (mediana, p95), odsetek udanych, różnice.

Użycie: exp_npes1.py [--out out_holdout2] [--max 400] [--json wynik.json]
"""
import argparse, glob, json, os, random, sys, tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import adskip_detect as ad  # noqa: E402
import ts_cut  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out_holdout2")
    ap.add_argument("--max", type=int, default=400)
    ap.add_argument("--json")
    a = ap.parse_args()
    files = sorted(glob.glob(os.path.join(HERE, a.out, "*_frames", "*_full.ts")))
    random.Random(2026).shuffle(files)
    files = files[: a.max]
    tmp = tempfile.mkdtemp(dir=os.environ.get("BUMPER_TMP"))
    rows = []
    for f in files:
        data = open(f, "rb").read()
        ref = ad.luma_keyframe(f)
        r = {"file": os.path.relpath(f, HERE), "full_kb": len(data) // 1024, "ref_ok": ref is not None}
        for n in (1, 2):
            L = ts_cut.cut_length(data, n_pes=n, cap=700_000)
            cut = data[: (L if L is not None else 700_000)]
            p = os.path.join(tmp, "c%d.ts" % n)
            open(p, "wb").write(cut)
            g = ad.luma_keyframe(p)
            d = None if (g is None or ref is None) else float(np.abs(g - ref).mean())
            r["n%d" % n] = {"kb": len(cut) / 1024, "ok": g is not None, "diff": d, "recognised": L is not None}
        rows.append(r)
    for p in glob.glob(os.path.join(tmp, "*")):
        os.remove(p)
    os.rmdir(tmp)
    rows = [r for r in rows if r["ref_ok"]]
    out = {"n_files": len(rows), "channels": len({r["file"].split("/")[1] for r in rows})}
    for n in (1, 2):
        kb = sorted(r["n%d" % n]["kb"] for r in rows)
        ok = [r for r in rows if r["n%d" % n]["ok"]]
        exact = [r for r in ok if r["n%d" % n]["diff"] is not None and r["n%d" % n]["diff"] < 1.0]
        diffs = sorted(r["n%d" % n]["diff"] for r in ok if r["n%d" % n]["diff"] is not None)
        out["n_pes=%d" % n] = {
            "median_kb": round(kb[len(kb) // 2], 1), "p95_kb": round(kb[int(0.95 * (len(kb) - 1))], 1),
            "mean_kb": round(sum(kb) / len(kb), 1), "decoded": len(ok), "same_as_full": len(exact),
            "diff_median": round(diffs[len(diffs) // 2], 3) if diffs else None,
            "diff_max": round(diffs[-1], 3) if diffs else None}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    bad = [(r["file"], r["n1"]) for r in rows if not (r["n1"]["ok"] and r["n1"]["diff"] is not None and r["n1"]["diff"] < 1.0)]
    print("n_pes=1 nieudane / różne:", len(bad))
    for b in bad[:10]:
        print("  ", b)
    if a.json:
        json.dump({"summary": out, "rows": rows}, open(a.json, "w"), ensure_ascii=False, indent=0)


if __name__ == "__main__":
    main()
