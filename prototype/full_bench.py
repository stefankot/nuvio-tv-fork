#!/usr/bin/env python3
"""Pomiar u dostawcy: ile trwa pobranie PEŁNYCH fragmentów granicy przy kilku połączeniach naraz.

Do tej pory model czasu zakładał prędkość zmierzoną dla jednego połączenia (pełny fragment ~4,8 ×
szybciej niż trwa). Tu mierzymy fale:
  * N pełnych fragmentów naraz, N ∈ {1, 2, 3, 4, 6, 8} (pobranie granicy po zakończeniu szukania),
  * fale mieszane jak przy pobieraniu na zapas (speculative_boundary): c próbek ciętych po klatce
    kluczowej (ts_cut + dekodowanie) + f pełnych fragmentów w tej samej fali: 2+4 i 4+2 (par 6),
    4+4 i 2+6 (par 8). Mierzymy, o ile pełne fragmenty spowalniają próbki tej samej fali.

Fragmenty losowane bez powtórzeń z listy catch-upu, poza oknem −180…+600 s i poza klatkami uczącymi,
żeby nie trafiać w to, co wcześniejsze pomiary już pobrały (możliwa pamięć podręczna serwera).
Kolejność wariantów mieszana losowo w każdym powtórzeniu. Wyniki bez adresów (tokeny zostają lokalnie).

Użycie: full_bench.py PLAYLIST.m3u8 --programs holdout_selection.json [--channels 6] [--reps 2] [--json out.json]
"""
import argparse, concurrent.futures as cf, datetime as dt, json, os, random, statistics as st, sys, tempfile, time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import adskip_detect as ad  # noqa: E402
import ts_cut  # noqa: E402
from adprobe import channels, media, UA  # noqa: E402

FULL_N = (1, 2, 3, 4, 6, 8)
MIXED = ((2, 4), (4, 2), (4, 4), (2, 6))        # (próbki cięte, pełne fragmenty) w jednej fali


def fetch(seg, kind, tmpdir, tag):
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(urllib.request.Request(seg["url"], headers={"User-Agent": UA}), timeout=60) as r:
            ttfb = time.monotonic() - t0
            data = r.read() if kind == "full" else ts_cut.read_keyframe(r, cap=700_000)
        t_net = time.monotonic() - t0
    except Exception as e:
        return {"kind": kind, "ok": False, "error": type(e).__name__ + ":" + str(getattr(e, "code", ""))[:20],
                "time": time.monotonic() - t0}
    out = {"kind": kind, "ok": True, "bytes": len(data), "ttfb": ttfb, "net": t_net, "dur": seg["dur"]}
    if kind == "full":
        out["speed"] = seg["dur"] / t_net                  # ile × szybciej niż czas odtwarzania
        out["total"] = t_net
    else:
        p = os.path.join(tmpdir, tag + ".ts")
        open(p, "wb").write(data)
        t1 = time.monotonic()
        g = ad.luma_keyframe(p)
        out["decode"] = time.monotonic() - t1
        out["ok"] = g is not None
        out["total"] = t_net + out["decode"]
        os.remove(p)
    return out


def wave(segs, kinds, td):
    t0 = time.monotonic()
    with cf.ThreadPoolExecutor(len(kinds)) as ex:
        res = list(ex.map(lambda x: fetch(x[1], x[2], td, "%d" % x[0]), [(k, s, kd) for k, (s, kd) in
                                                                          enumerate(zip(segs, kinds))]))
    return time.monotonic() - t0, res


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else float("nan")


def summary(waves):
    lines = ["Pełne fragmenty, N naraz (bez próbek):",
             "  N   fal  fala med / p90 / maks [s]   jeden fragm. med [s]  prędkość med / p10 [×]  "
             "suma Mb/s med   MB/fragm.  błędy"]
    for n in FULL_N:
        ws = [w for w in waves if w["type"] == "full" and w["n"] == n]
        rq = [r for w in ws for r in w["req"]]
        ok = [r for r in rq if r["ok"]]
        if not ws:
            continue
        walls = [w["wall"] for w in ws]
        agg = [sum(r["bytes"] for r in w["req"] if r["ok"]) * 8 / 1e6 / w["wall"] for w in ws]
        lines.append("  %-3d %4d  %.2f / %.2f / %.2f           %.2f                  %.1f / %.1f              %5.0f"
                     "          %.2f       %d/%d" % (
                         n, len(ws), st.median(walls), q(walls, .9), max(walls), st.median(r["net"] for r in ok),
                         st.median(r["speed"] for r in ok), q([r["speed"] for r in ok], .1), st.median(agg),
                         st.mean(r["bytes"] for r in ok) / 1e6, len(rq) - len(ok), len(rq)))
    lines.append("Fale mieszane (próbki cięte + pełne fragmenty naraz):")
    lines.append("  c+f   fal  fala med / p90 [s]  próbka med / p90 [s]  pełny med / p90 [s]  prędkość pełnych med [×]"
                 "  błędy")
    for c, f in MIXED:
        ws = [w for w in waves if w["type"] == "mixed" and (w["c"], w["f"]) == (c, f)]
        if not ws:
            continue
        rq = [r for w in ws for r in w["req"]]
        cut = [r for r in rq if r["ok"] and r["kind"] == "cut"]
        full = [r for r in rq if r["ok"] and r["kind"] == "full"]
        walls = [w["wall"] for w in ws]
        cut_round = [max(r["total"] for r in w["req"] if r["kind"] == "cut" and r["ok"]) for w in ws
                     if any(r["kind"] == "cut" and r["ok"] for r in w["req"])]
        lines.append("  %d+%d  %4d  %.2f / %.2f          %.2f / %.2f (runda %.2f)  %.2f / %.2f          %.1f"
                     "                     %d/%d" % (
                         c, f, len(ws), st.median(walls), q(walls, .9), st.median(r["total"] for r in cut),
                         q([r["total"] for r in cut], .9), st.median(cut_round), st.median(r["net"] for r in full),
                         q([r["net"] for r in full], .9), st.median(r["speed"] for r in full),
                         len([r for r in rq if not r["ok"]]), len(rq)))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("m3u")
    ap.add_argument("--programs", required=True, help="JSON z channel / epg_start_utc (np. holdout_selection.json)")
    ap.add_argument("--channels", type=int, default=6)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--pause", type=float, default=0.5)
    ap.add_argument("--json")
    ap.add_argument("--seed", type=int, default=12)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    live = channels(a.m3u)
    progs = json.load(open(a.programs))[:a.channels]
    waves = []
    with tempfile.TemporaryDirectory() as td:
        for pr in progs:
            S = dt.datetime.strptime(pr["epg_start_utc"], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()
            segs = media("%s&utc=%d&lutc=%d" % (live[pr["channel"]], int(S) - 180, int(time.time())))
            n = len(segs)
            taken = {int(k * (n - 1) / 29) for k in range(30)} | {int(k * (n - 1) / 15) for k in range(16)}
            pool = [s for i, s in enumerate(segs) if s["wall"] - S > 600 and i not in taken]
            rng.shuffle(pool)
            print("## %s  fragmentów w puli: %d" % (pr["channel"], len(pool)), flush=True)
            for rep in range(a.reps):
                combos = [("full", n_, 0, n_) for n_ in FULL_N] + [("mixed", c + f, c, f) for c, f in MIXED]
                rng.shuffle(combos)
                for typ, tot, c, f in combos:
                    if len(pool) < tot:
                        print("  za mało fragmentów w puli", flush=True)
                        break
                    sel = [pool.pop() for _ in range(tot)]
                    kinds = ["cut"] * c + ["full"] * (tot - c)
                    wall, res = wave(sel, kinds, td)
                    w = {"channel": pr["channel"], "type": typ, "n": tot, "c": c, "f": tot - c, "wall": wall,
                         "req": res, "rep": rep}
                    waves.append(w)
                    full = [r for r in res if r["kind"] == "full" and r["ok"]]
                    cut = [r for r in res if r["kind"] == "cut" and r["ok"]]
                    print("  %-5s c=%d f=%d  fala %.2f s  pełne: med %.2f s (%.1f×)  próbki: maks %s  błędy %d" % (
                        typ, c, tot - c, wall, st.median(r["net"] for r in full) if full else float("nan"),
                        st.median(r["speed"] for r in full) if full else float("nan"),
                        "%.2f s" % max(r["total"] for r in cut) if cut else "-",
                        sum(1 for r in res if not r["ok"])), flush=True)
                    time.sleep(a.pause)
    if a.json:
        json.dump(waves, open(a.json, "w"), indent=1)
    print()
    print(summary(waves))


if __name__ == "__main__":
    main()
