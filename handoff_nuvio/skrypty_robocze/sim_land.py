import json, glob, sys
sys.path.insert(0, "/home/user/catchup-test")
import adskip_detect as ad
gt = {**json.load(open("/home/user/catchup-test/prototype/ground_truth.json")),
      **json.load(open("/home/user/catchup-test/prototype/ground_truth_holdout.json"))}

def cover(kf, i, exit_, win):
    t0 = kf[i][0]; end = t0 + win; on = tot = 0.0
    for j in range(i, len(kf)):
        a = kf[j][0]
        if a >= end: break
        b = min(kf[j + 1][0] if j + 1 < len(kf) else a + 1.0, end)
        tot += b - a; on += (b - a) if kf[j][1] > exit_ else 0.0
    return on / tot if tot else 0.0

def land2(kf, enter, exit_, sil, blk, before=15.0, after=0.5, default_back=1.5, near=3.0, strong=1.0,
          max_dip=6.0, min_cover=0.85, win=15.0):
    t_logo = None
    for i, (t, s) in enumerate(kf):
        if s >= enter and ad._only_dips(kf[i:], exit_, max_dip) and cover(kf, i, exit_, win) >= min_cover:
            t_logo = t; break
    if t_logo is None: return None, None
    c = [min(e, t_logo + after) for s_, e in list(sil) + list(blk)
         if t_logo - before <= e <= t_logo + after and (e >= t_logo - near or e - s_ >= strong)]
    return (max(c) if c else t_logo - default_back), t_logo

mc = float(sys.argv[1]) if len(sys.argv) > 1 else 0.85
for f in sorted(glob.glob("out_fix/*Z/wyniki.json")):
    w = json.load(open(f)); ch = w["channel"]; g = gt.get(ch, {})
    for key in ("warm/ncc/mainbest", "fast:warm/ncc/mainbest"):
        v = w["variants"][key]; b = v.get("boundary")
        if not b: continue
        thr = v["thr"]
        kf = [tuple(x) for x in b["keyframes"]]
        x, tl = land2(kf, thr["enter"], thr["exit"], b["silence"], b["black"], min_cover=mc)
        err = None if (x is None or g.get("start") is None) else round(x - g["start"], 1)
        print("%-18s %-5s old %6s new %6s tlogo %6s  err %6s %s" % (ch[4:], "fast" if key.startswith("fast") else "def",
              b["landing"], None if x is None else round(x, 1), tl, err, "" if err is None or -5 <= err <= 2 else "<<<"))
