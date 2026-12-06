import datetime as dt, os, re, sys, time
sys.path.insert(0, "/home/user/catchup-test/prototype")
import adprobe as P
ad = P.ad
name, hm, fg = sys.argv[2], sys.argv[3], int(sys.argv[4])
chans = P.channels(sys.argv[1])
S = dt.datetime.strptime("2026-12-04 " + hm, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()
segs = P.media("%s&utc=%d&lutc=%d" % (chans[name], int(S) - 180, int(time.time())))
fr = P.Frames(os.path.join("out", re.sub(r"[^\w-]+", "_", name).strip("_") + "_frames"), 700_000)
grid = [s["wall"] - S for s in segs]; n = len(segs)
idx = [int(k * (n - 1) / 29) for k in range(30)]
m = ad.ChannelModel([x for x in (fr.get(segs[i]) for i in idx) if x is not None])
ls = [m.score(fr.get(segs[i])) for i in idx]
thr = ad.thresholds(ls, [ls[k] for k in m.kept])
pl = ad.StartPlanner(grid, thr["enter"], thr["exit"], lo=-120, hi=480, fine_gap=fg, par=int(sys.argv[5]) if len(sys.argv) > 5 else 4)
print("k", pl.k, "seg", round(pl.seg, 2), "enter", round(thr["enter"], 2), "exit", round(thr["exit"], 2))
while True:
    w = pl.next_wave()
    if not w: break
    for i in w: pl.feed(i, m.score(fr.get(segs[i])))
    ix, L = pl._labels()
    print("wave", [round(grid[i], 1) for i in w], "|", " ".join("%+.0f%s" % (grid[i], "P" if l else "R") for i, l in zip(ix, L)), "| rej", [(round(grid[a]), round(grid[b])) for a, b in pl.rejected])
print(pl.result, pl.boundary)
