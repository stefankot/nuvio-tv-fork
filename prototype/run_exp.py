#!/usr/bin/env python3
"""Uruchamia zamrożony detektor (frozen_holdout2/) na wszystkich programach holdout2_selection.json.

Kanały równolegle (--jobs), programy jednego kanału po kolei (wspólna pamięć klatek kanału).
Wyjście każdego programu idzie do pliku w out_holdout2/logs/, nie na ekran: wyniki detektora czytamy
dopiero po oznaczeniu prawdy (oznaczanie na ślepo).

Użycie: run_holdout2.py PLAYLIST.m3u8 [--jobs 3] [--out out_holdout2]
"""
import argparse, concurrent.futures as cf, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
A_DIR = os.environ.get("ADPROBE_DIR", "frozen_holdout2")


def run_channel(m3u, progs, out):
    done = []
    for p in progs:
        tag = re.sub(r"[^\w-]+", "_", p["channel"]).strip("_") + "_" + p["epg_start_utc"].replace("-", "").replace(
            " ", "_").replace(":", "") + "Z"
        log = os.path.join(out, "logs", tag + ".log")
        if os.path.exists(log) and "══" in open(log, encoding="utf-8", errors="replace").read():
            done.append((tag, 0, 0.0))
            continue
        cmd = [sys.executable, "-I", os.path.join(HERE, A_DIR, "adprobe.py"), m3u,
               "--channel", p["channel"], "--epg-start", p["epg_start_utc"], "--tz", "UTC",
               "--duration", str(p["minutes"]), "--quick", "--par", "6", "--extra-par", "4,8", "--ts-cut",
               "--probe-s", "1.11", "--workers", "6", "--out", out]
        t0 = time.monotonic()
        rc = 1
        for attempt in range(2):
            with open(log, "w") as f:
                rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=HERE)
            if rc == 0:
                break
            time.sleep(5)
        done.append((tag, rc, time.monotonic() - t0))
        print("%s rc=%d %.0f s" % (tag, rc, time.monotonic() - t0), flush=True)
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("m3u")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--out", default="out_holdout2")
    ap.add_argument("--selection", default="holdout2_selection.json")
    a = ap.parse_args()
    sel = json.load(open(os.path.join(HERE, a.selection)))
    out = os.path.join(HERE, a.out)
    os.makedirs(os.path.join(out, "logs"), exist_ok=True)
    by_ch = {}
    for p in sel:
        by_ch.setdefault(p["channel"], []).append(p)
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        res = [r for rs in ex.map(lambda ps: run_channel(a.m3u, ps, out), by_ch.values()) for r in rs]
    bad = [r for r in res if r[1] != 0]
    print("gotowe: %d programów, błędy: %d %s" % (len(res), len(bad), [b[0] for b in bad]))


if __name__ == "__main__":
    main()
