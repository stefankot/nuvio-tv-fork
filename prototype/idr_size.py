#!/usr/bin/env python3
"""Ile bajtów początku fragmentu TS wystarczy, żeby zdekodować pierwszą klatkę kluczową?

Dla każdego zapisanego pełnego fragmentu (*_full.ts w katalogach klatek):
  1. ffprobe → pozycje pakietów wideo w pliku; koniec pierwszej klatki kluczowej = pozycja następnego
     pakietu wideo (początek kolejnego PES), zaokrąglona w górę do pakietu TS 188 B;
  2. dekoduje luma_keyframe() z: 700 000 B (obecna próbka), z cięcia po klatce kluczowej i z cięcia
     po kolejnym pakiecie wideo; porównuje z obrazem z 700 KB: średnia różnica jasności i różnica
     WYNIKU klatki (ChannelModel z 30 zapisanych klatek kanału, równo z całej pamięci podręcznej).
Uwaga: yadif (usuwanie przeplotu) bierze sąsiednią klatkę; w 700 KB bywa już druga klatka kluczowa,
po cięciu jej nie ma, więc obraz różni się trochę na krawędziach ruchu nawet przy poprawnym cięciu.
Wynik: rozkład potrzebnych bajtów (mediana, p95, maks.) i wpływ na wynik klatki.

Użycie: python3 -I idr_size.py out_opt [--limit N] [--json wynik.json]
"""
import argparse, glob, json, os, subprocess, sys, tempfile
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import adskip_detect as ad  # noqa: E402

PROBE = 700_000


def video_packets(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pos,size,flags",
                        "-of", "csv=p=0", path], capture_output=True, text=True, timeout=60)
    out = []
    for line in r.stdout.splitlines():
        p = line.split(",")
        if len(p) >= 3 and p[1].isdigit():
            out.append((int(p[1]), int(p[0]), p[2]))      # (pos, size, flags)
    return out


def luma_prefix(path, n, tmpdir):
    data = open(path, "rb").read(n)
    t = os.path.join(tmpdir, "cut.ts")
    open(t, "wb").write(data)
    return ad.luma_keyframe(t), len(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--json")
    a = ap.parse_args()
    files = sorted(set(os.path.realpath(f) for f in glob.glob(os.path.join(a.out, "*_frames", "*_full.ts"))))
    if a.limit:
        files = files[:a.limit]
    rows, models = [], {}
    with tempfile.TemporaryDirectory() as td:
        for f in files:
            d = os.path.dirname(f)
            if d not in models:
                npy = sorted(x for x in glob.glob(os.path.join(d, "*.npy")))
                learn = [np.load(npy[int(k * (len(npy) - 1) / 29)]).astype(np.float32) for k in range(30)]
                models[d] = ad.ChannelModel(learn)
            m = models[d]
            pk = video_packets(f)
            kidx = next((k for k, p in enumerate(pk) if "K" in p[2]), None)
            if kidx is None or kidx + 2 >= len(pk):
                continue
            ref, _ = luma_prefix(f, PROBE, td)
            if ref is None:
                continue
            res = {"file": os.path.basename(os.path.dirname(f)).replace("_frames", "") + "/" + os.path.basename(f),
                   "size": os.path.getsize(f), "kf_pos": pk[kidx][0], "kf_size": pk[kidx][1],
                   "score700": round(m.score(ref), 4)}
            for name, nxt in (("cut1", kidx + 1), ("cut2", kidx + 2)):
                n = -(-pk[nxt][0] // 188) * 188
                g, got = luma_prefix(f, n, td)
                res[name] = n
                res[name + "_mad"] = None if g is None else round(float(np.abs(g - ref).mean()), 3)
                res[name + "_dscore"] = None if g is None else round(m.score(g) - res["score700"], 4)
            rows.append(res)
            print("%-44s wynik %.3f | cięcie1 %6d B: |Δ|śr %s, Δwynik %s | cięcie2 %6d B: |Δ|śr %s, Δwynik %s" % (
                res["file"][-44:], res["score700"], res["cut1"], res["cut1_mad"], res["cut1_dscore"],
                res["cut2"], res["cut2_mad"], res["cut2_dscore"]), flush=True)
    print()
    for name in ("cut1", "cut2"):
        dec = [r for r in rows if r[name + "_dscore"] is not None]
        ds = np.abs([r[name + "_dscore"] for r in dec])
        v = np.array([r[name] for r in rows]) / 1000
        print("%s: zdekodowane %d/%d; bajty mediana %.0f KB, p95 %.0f KB, maks %.0f KB; |Δwynik| mediana %.3f, "
              "p95 %.3f, maks %.3f" % (name, len(dec), len(rows), np.median(v), np.percentile(v, 95), v.max(),
                                       np.median(ds), np.percentile(ds, 95), ds.max()))
    by_ch = {}
    for r in rows:
        by_ch.setdefault(r["file"].split("/")[0], []).append(r["cut2"] / 1000)
    for ch, v in sorted(by_ch.items()):
        print("  %-22s n=%2d  cięcie2 mediana %4.0f KB, maks %4.0f KB" % (ch, len(v), np.median(v), max(v)))
    if a.json:
        json.dump(rows, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
