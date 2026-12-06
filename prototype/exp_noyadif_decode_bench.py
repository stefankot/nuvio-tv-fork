#!/usr/bin/env python3
"""Eksperyment 2: czas dekodowania pierwszej klatki kluczowej z yadif i bez, na tych samych pełnych fragmentach
(po jednym losowym z każdego kanału w out_holdout2/*_frames), 3 powtórzenia na przemian, jeden proces.
Użycie: exp_noyadif_decode_bench.py out_holdout2"""
import glob, os, random, subprocess, sys, time, statistics as st
import numpy as np
root = sys.argv[1]
files = sorted(glob.glob(os.path.join(root, "*_frames", "*_full.ts")))
by = {}
for f in files:
    by.setdefault(os.path.dirname(f), []).append(f)
random.seed(7)
pick = [random.choice(v) for k, v in sorted(by.items())]
W, H = 384, 216
VF = {"yadif": "select='eq(pict_type,I)',yadif=mode=0:parity=-1:deint=1", "bez": "select='eq(pict_type,I)'"}
out = os.path.join(os.environ.get("TMPDIR", "/tmp"), "yb_preview.jpg")
def dec(f, vf):
    cmd = ["ffmpeg", "-v", "error", "-y", "-skip_frame", "nokey", "-i", f, "-map", "0:v:0", "-frames:v", "1",
           "-vf", vf + ",scale=%d:%d:flags=area,format=gray" % (W, H), "-f", "rawvideo", "pipe:1",
           "-map", "0:v:0", "-frames:v", "1", "-vf", vf + ",scale=480:-2", out]
    t = time.perf_counter(); r = subprocess.run(cmd, capture_output=True); dt = time.perf_counter() - t
    return dt, np.frombuffer(r.stdout[:W * H], np.uint8).astype(np.float32) if len(r.stdout) >= W * H else None
T = {"yadif": [], "bez": []}; diffs = []
for f in pick:
    for rep in range(3):
        order = ["yadif", "bez"] if rep % 2 == 0 else ["bez", "yadif"]
        res = {}
        for k in order:
            dt, a = dec(f, k and VF[k]); T[k].append(dt); res[k] = a
    if res["yadif"] is not None and res["bez"] is not None:
        diffs.append(float(np.mean(np.abs(res["yadif"] - res["bez"]))))
print("plików", len(pick), "pomiarów", len(T["yadif"]))
for k in T:
    print(k, "mediana %.0f ms, średnio %.0f ms" % (1000 * st.median(T[k]), 1000 * st.mean(T[k])))
print("różnica luma (śr. |Δ| na piksel, 0-255): mediana %.2f, maks %.2f" % (st.median(diffs), max(diffs)))
