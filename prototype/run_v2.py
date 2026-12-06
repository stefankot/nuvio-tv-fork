#!/usr/bin/env python3
"""Uruchamia adprobe_v2.py na wszystkich programach pliku wyboru (kanały równolegle, programy kanału po kolei).

Wyjście programu idzie do <out>/logs/<tag>.log; wyniki do <out>/<tag>/wyniki_v2.json.
Użycie: run_v2.py PLAYLIST.m3u8 --selection holdout2_selection.json --frames-root out_holdout2 --out out_v2_h2
          [--memory pamiec_kanalow.json] [--jobs 3] [--force]
"""
import argparse, concurrent.futures as cf, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))


def tag(ch, epg):
    return re.sub(r"[^\w-]+", "_", ch).strip("_") + "_" + epg.replace("-", "").replace(" ", "_").replace(":", "") + "Z"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("m3u")
    ap.add_argument("--selection", required=True)
    ap.add_argument("--frames-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--memory")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--extra", default="", help="dodatkowe argumenty adprobe_v2.py")
    a = ap.parse_args()
    sel = json.load(open(os.path.join(HERE, a.selection) if not os.path.isabs(a.selection) else a.selection))
    os.makedirs(os.path.join(a.out, "logs"), exist_ok=True)
    by_ch = {}
    for p in sel:
        by_ch.setdefault(p["channel"], []).append(p)

    def run(ps):
        res = []
        for p in ps:
            t = tag(p["channel"], p["epg_start_utc"])
            if not a.force and os.path.exists(os.path.join(a.out, t, "wyniki_v2.json")):
                res.append((t, 0, 0.0))
                continue
            slug = re.sub(r"[^\w-]+", "_", p["channel"]).strip("_")
            cmd = [sys.executable, "-I", os.path.join(HERE, "adprobe_v2.py"), a.m3u, "--channel", p["channel"],
                   "--epg-start", p["epg_start_utc"], "--duration", str(p["minutes"]),
                   "--frames", os.path.join(a.frames_root, slug + "_frames"), "--out", a.out] + a.extra.split()
            if a.memory:
                cmd += ["--memory", a.memory]
            t0 = time.monotonic()
            rc = 1
            for attempt in range(2):
                with open(os.path.join(a.out, "logs", t + ".log"), "w") as f:
                    rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=HERE)
                if rc == 0:
                    break
                time.sleep(5)
            res.append((t, rc, time.monotonic() - t0))
            print("%s rc=%d %.0f s" % res[-1], flush=True)
        return res
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        res = [r for rs in ex.map(run, by_ch.values()) for r in rs]
    bad = [r[0] for r in res if r[1] != 0]
    print("gotowe: %d programów, błędy: %d %s" % (len(res), len(bad), bad))


if __name__ == "__main__":
    main()
