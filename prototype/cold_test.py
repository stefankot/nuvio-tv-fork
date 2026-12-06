#!/usr/bin/env python3
"""Eksperyment: ile klatek i jaki próg stałości wystarcza na zimny start (bez pamięci kanału).
Używa klatek z pamięci podręcznej adprobe.py (bez pobierania obrazu; pobiera tylko listę HLS).
Wynik na poziomie fragmentu (bez dokładnej granicy). Użycie: cold_test.py PLAYLIST.m3u8 ground_truth.json"""
import datetime as dt, json, os, re, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adprobe as P  # noqa: E402
ad = P.ad
CH = [("PL: TVN", "16:55", 65), ("PL: Polsat HD", "17:00", 50), ("PL: TVN 24", "17:00", 75),
      ("PL: Polsat News HD", "17:00", 75), ("PL: TVP Info", "17:30", 40), ("PL: TV4 HD", "17:00", 60)]
VARIANTS = [("list8 p0.80", 8, 0.80, 0.6), ("list8 p1.00", 8, 1.00, 0.75), ("list12 p0.90", 12, 0.90, 0.6),
            ("list16 p0.85", 16, 0.85, 0.6), ("list16 p0.90", 16, 0.90, 0.6), ("list30 p0.80", 30, 0.80, 0.6)]
m3u, gtf = sys.argv[1], sys.argv[2]
gt = json.load(open(gtf))
chans = P.channels(m3u)
for name, hm, dur in CH:
    S = dt.datetime.strptime("2026-12-04 " + hm, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()
    segs = P.media("%s&utc=%d&lutc=%d" % (chans[name], int(S) - 180, int(time.time())))
    fr = P.Frames(os.path.join("out", re.sub(r"[^\w-]+", "_", name).strip("_") + "_frames"), 700_000)
    grid = [s["wall"] - S for s in segs]
    n = len(segs)
    win = [i for i, t in enumerate(grid) if -180 <= t <= 480]
    g = {}
    for i in win:
        g[i] = fr.get(segs[i])
    truth = (gt.get(name) or {}).get("start")
    out = []
    for label, k, pers, keep in VARIANTS:
        idx = [int(j * (n - 1) / (k - 1)) for j in range(k)]
        lum = [fr.get(segs[i]) for i in idx]
        lum = [x for x in lum if x is not None]
        m = ad.ChannelModel(lum, persist=pers, keep_frac=keep)
        if not m.comps:
            out.append("%s: brak maski" % label)
            continue
        ls = [m.score(x) for x in lum]
        thr = ad.thresholds(ls, [ls[j] for j in m.kept])
        pl = ad.StartPlanner(grid, thr["enter"], thr["exit"], lo=-120, hi=480)
        while True:
            wave = pl.next_wave()
            if not wave:
                break
            for i in wave:
                pl.feed(i, m.score(g[i]) if g.get(i) is not None else None)   # None = brak klatki, nie reklama
        b, state, _ = pl.result
        est = grid[b] if b is not None else 0.0
        err = None if truth is None else round(est - truth, 1)
        out.append("%s: %s %s (błąd fragmentu %s, maska %d px/%d skł.)" % (label, state, None if b is None else round(est, 1),
                                                                         err, m.mask.sum(), len(m.comps)))
    print("══", name, "prawda", truth)
    for o in out:
        print("   ", o)
