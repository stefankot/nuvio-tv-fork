import json, glob, sys
sys.path.insert(0, "/home/user/catchup-test")
import adskip_detect as ad
gt = {**json.load(open("ground_truth.json")), **json.load(open("ground_truth_holdout.json"))}
def land_rise(kf, enter, exit_, sil, blk, before=15.0, after=0.5, default_back=1.5, near=3.0, strong=1.0, max_dip=6.0):
    x, t_logo, why = ad.land(kf, enter, exit_, sil, blk, before=before)
    if t_logo is None: return x
    i = [t for t, s in kf].index(t_logo)
    while i > 0 and kf[i - 1][1] > exit_: i -= 1
    t_rise = kf[i][0]
    c = [min(e, t_logo + after) for s, e in list(sil) + list(blk)
         if s <= t_logo + after and e >= t_rise - before and (e >= t_logo - near or e - s >= strong)]
    return max(c) if c else t_logo - default_back
n = 0
for f in sorted(glob.glob("out_fix/*Z/wyniki.json")):
    w = json.load(open(f)); ch = w["channel"]; g = gt.get(ch, {})
    for key, v in w["variants"].items():
        b = v.get("boundary")
        if not b: continue
        thr = v.get("thr") or w["variants"]["warm/ncc/mainbest"]["thr"]
        if key.startswith("fast:"): thr = w["variants"]["warm/ncc/mainbest"]["thr"]
        kf = [tuple(k) for k in b["keyframes"]]
        y = land_rise(kf, thr["enter"], thr["exit"], b["silence"], b["black"])
        y = None if y is None else round(y, 1)
        if y != b["landing"]:
            n += 1
            print("%-16s %-22s old %s new %s truth %s" % (ch[4:], key, b["landing"], y, g.get("start")))
print("changed:", n)
