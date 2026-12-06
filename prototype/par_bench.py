#!/usr/bin/env python3
"""Pomiar u dostawcy: ile trwa jedna runda próbek przy `par` zapytaniach naraz (4/6/8) i przy dwóch
sposobach czytania próbki: zwykłe 700 KB albo strumieniowe cięcie po klatce kluczowej (ts_cut.py).

Runda = `par` zapytań wysłanych naraz o różne fragmenty z okna −180…+480 s; czas rundy = najdłuższe
zapytanie + dekodowanie klatki (ffmpeg, równolegle). Kolejność (par, tryb) mieszana losowo w każdym
powtórzeniu, żeby pora dnia nie faworyzowała żadnego wariantu. Wyniki bez adresów (tokeny zostają lokalnie).

Użycie: par_bench.py PLAYLIST.m3u8 --programs holdout_selection.json [--channels 6] [--reps 3] [--json out.json]
"""
import argparse, concurrent.futures as cf, datetime as dt, json, os, random, subprocess, sys, tempfile, time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import adskip_detect as ad  # noqa: E402
import ts_cut  # noqa: E402
from adprobe import channels, media, UA  # noqa: E402

CAP = 700_000


def fetch(url, mode, tmpdir, tag):
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
            ttfb = time.monotonic() - t0
            data = r.read(CAP) if mode == "700k" else ts_cut.read_keyframe(r, cap=CAP)
        t_net = time.monotonic() - t0
    except Exception as e:
        return {"ok": False, "error": type(e).__name__ + ":" + str(getattr(e, "code", ""))[:20],
                "time": time.monotonic() - t0}
    p = os.path.join(tmpdir, tag + ".ts")
    open(p, "wb").write(data)
    t1 = time.monotonic()
    g = ad.luma_keyframe(p)
    dec = time.monotonic() - t1
    os.remove(p)
    return {"ok": g is not None, "bytes": len(data), "ttfb": ttfb, "net": t_net, "decode": dec, "total": t_net + dec}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("m3u")
    ap.add_argument("--programs", required=True, help="JSON z channel / epg_start_utc (np. holdout_selection.json)")
    ap.add_argument("--channels", type=int, default=6)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--pars", default="4,6,8")
    ap.add_argument("--pause", type=float, default=0.5)
    ap.add_argument("--json")
    ap.add_argument("--seed", type=int, default=6)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    live = channels(a.m3u)
    progs = json.load(open(a.programs))[:a.channels]
    pars = [int(x) for x in a.pars.split(",")]
    waves = []
    with tempfile.TemporaryDirectory() as td:
        for pr in progs:
            S = dt.datetime.strptime(pr["epg_start_utc"], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()
            segs = media("%s&utc=%d&lutc=%d" % (live[pr["channel"]], int(S) - 180, int(time.time())))
            pool = [s["url"] for s in segs if -180 <= s["wall"] - S <= 480]
            print("##", pr["channel"], "fragmentów w oknie:", len(pool), flush=True)
            for rep in range(a.reps):
                combos = [(p, m) for p in pars for m in ("700k", "cut")]
                rng.shuffle(combos)
                for par, mode in combos:
                    urls = rng.sample(pool, par)
                    t0 = time.monotonic()
                    with cf.ThreadPoolExecutor(par) as ex:
                        res = list(ex.map(lambda x: fetch(x[1], mode, td, "%d" % x[0]), enumerate(urls)))
                    wall = time.monotonic() - t0
                    waves.append({"channel": pr["channel"], "par": par, "mode": mode, "wall": wall, "req": res})
                    ok = [r for r in res if r.get("ok")]
                    print("  par=%d %-4s runda %.2f s  ok %d/%d  śr. %.0f KB  TTFB maks %.2f s" % (
                        par, mode, wall, len(ok), len(res), sum(r["bytes"] for r in ok) / max(1, len(ok)) / 1000,
                        max((r["ttfb"] for r in ok), default=0)), flush=True)
                    time.sleep(a.pause)
    if a.json:
        json.dump(waves, open(a.json, "w"), indent=1)
    import statistics as st
    print("\npar  tryb  rund  runda med / p90 / maks [s]   TTFB med  pobranie med  dekod. med  śr. KB  błędy")
    for par in pars:
        for mode in ("700k", "cut"):
            ws = [w for w in waves if w["par"] == par and w["mode"] == mode]
            rq = [r for w in ws for r in w["req"]]
            ok = [r for r in rq if r.get("ok")]
            walls = sorted(w["wall"] for w in ws)
            p90 = walls[min(len(walls) - 1, int(0.9 * len(walls)))]
            print("%-4d %-5s %4d  %.2f / %.2f / %.2f           %.2f      %.2f          %.2f        %4.0f   %d/%d" % (
                par, mode, len(ws), st.median(walls), p90, walls[-1], st.median(r["ttfb"] for r in ok),
                st.median(r["net"] for r in ok), st.median(r["decode"] for r in ok),
                sum(r["bytes"] for r in ok) / max(1, len(ok)) / 1000, len(rq) - len(ok), len(rq)))


if __name__ == "__main__":
    main()
