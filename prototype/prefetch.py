#!/usr/bin/env python3
"""Pobranie surowych danych zbioru sprawdzającego do pamięci klatek (bez uruchamiania detektora).

Dla każdego programu z pliku wyboru: lista catch-upu (3 h od EPG−180 s), pierwsze klatki kluczowe (cięcie TS)
  * wszystkich fragmentów od EPG−180 do EPG+900 s (okno v2 z przedłużeniem do +900 s),
  * 30 równomiernie z całej listy (maska ciepła), 16 z listy (zimna),
  * 9 z programu w +10…+45 min (zapasowa maska narożna v2).
Zapis: <out>/<kanał>_frames/<czas_ms>.npy/.jpg (jak adprobe) i <out>/<tag>/segments.json (czasy i długości
fragmentów, bez adresów: adresy z tokenem nie trafiają na dysk). Wyników detektora tu nie ma.

Użycie: prefetch.py PLAYLIST.m3u8 --selection holdout3_selection.json --out out_holdout3 [--jobs 3] [--workers 6]
"""
import argparse, concurrent.futures as cf, datetime as dt, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import adprobe  # noqa: E402


def tag(ch, epg):
    return re.sub(r"[^\w-]+", "_", ch).strip("_") + "_" + epg.replace("-", "").replace(" ", "_").replace(":", "") + "Z"


def sets(grid, n, minutes, before=180, after=900):
    win = [i for i, t in enumerate(grid) if -before <= t <= after]
    warm = [int(k * (n - 1) / 29) for k in range(30)]
    list16 = [int(k * (n - 1) / 15) for k in range(16)]
    a0, a1 = 600.0, min(2700.0, 0.9 * minutes * 60, grid[-1])
    corner = sorted({min(range(n), key=lambda i: abs(grid[i] - (a0 + (a1 - a0) * k / 8))) for k in range(9)})
    return win, warm, list16, corner


def one(m3u, p, out, workers, cut=True):
    t = tag(p["channel"], p["epg_start_utc"])
    d = os.path.join(out, t)
    os.makedirs(d, exist_ok=True)
    if os.path.exists(os.path.join(d, "segments.json")) and json.load(open(os.path.join(d, "segments.json"))).get("done"):
        return t, "już jest", 0
    S = dt.datetime.strptime(p["epg_start_utc"], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()
    live = adprobe.channels(m3u)[p["channel"]]
    segs = adprobe.media("%s&utc=%d&lutc=%d" % (live, int(S) - 180, int(time.time())))
    grid = [s["wall"] - S for s in segs]
    win, warm, list16, corner = sets(grid, len(segs), p["minutes"])
    slug = re.sub(r"[^\w-]+", "_", p["channel"]).strip("_")
    fr = adprobe.Frames(os.path.join(out, slug + "_frames"), 700_000, cut=cut)
    need = sorted(set(win) | set(warm) | set(list16) | set(corner))
    with cf.ThreadPoolExecutor(workers) as ex:
        got = list(ex.map(lambda i: fr.get(segs[i]) is not None, need))
    json.dump({"channel": p["channel"], "epg_start_utc": p["epg_start_utc"], "S": S,
               "segments": [{"wall": s["wall"], "dur": s["dur"], "key": fr.key(s)} for s in segs],
               "sets": {"window": win, "warm": warm, "list16": list16, "corner": corner},
               "failed": [i for i, ok in zip(need, got) if not ok], "done": True},
              open(os.path.join(d, "segments.json"), "w"))
    return t, "ok", sum(not x for x in got)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("m3u")
    ap.add_argument("--selection", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    sel = json.load(open(a.selection))
    by_ch = {}
    for p in sel:
        by_ch.setdefault(p["channel"], []).append(p)

    def run(ps):
        res = []
        for p in ps:
            for attempt in range(3):
                try:
                    r = one(a.m3u, p, a.out, a.workers)
                    break
                except Exception as e:
                    r = (tag(p["channel"], p["epg_start_utc"]), "błąd: %s" % str(e)[:60], -1)
                    time.sleep(5)
            print("%s %s nieudane=%s" % r, flush=True)
            res.append(r)
        return res
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        res = [r for rs in ex.map(run, by_ch.values()) for r in rs]
    print("gotowe: %d, błędy: %d" % (len(res), sum(r[2] < 0 for r in res)))


if __name__ == "__main__":
    main()
