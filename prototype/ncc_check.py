"""Czy ROI-NCC (nowy ChannelModel.score) daje te same wyniki co stary per_comp/np.corrcoef i ile szybciej?
Na zapisanych klatkach (.npy) z katalogów *_frames. Użycie: python3 -I ncc_check.py [out_fix]"""
import glob, importlib.util, os, sys, time
import numpy as np

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

old = load("ad_old", os.path.join(os.path.dirname(os.path.abspath(__file__)), "before_opt", "adskip_detect.py"))
new = load("ad_new", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "adskip_detect.py"))
P = sys.argv[1] if len(sys.argv) > 1 else "out_fix"
tot_old = tot_new = 0.0; nsc = 0; worst = 0.0
init_old = init_new = 0.0; mem_old = mem_new = 0


def mem(m):
    """Bajty tablic trzymanych w składowych modelu (bez mapy stałości używanej tylko do podglądu)."""
    return sum(v.nbytes for c in m.comps for v in c.values() if isinstance(v, np.ndarray))
for d in sorted(glob.glob(os.path.join(P, "*_frames"))):
    files = sorted(f for f in glob.glob(os.path.join(d, "*.npy")))
    frames = [np.load(f).astype(np.float32) for f in files]
    learn = [frames[int(k * (len(frames) - 1) / 29)] for k in range(30)]
    t0 = time.perf_counter(); mo = old.ChannelModel(learn); t1 = time.perf_counter()
    mn = new.ChannelModel(learn); t2 = time.perf_counter()
    init_old += t1 - t0; init_new += t2 - t1; mem_old += mem(mo); mem_new += mem(mn)
    assert (mo.mask == mn.mask).all() and mo.main == mn.main and mo.stable == mn.stable
    t0 = time.perf_counter(); so = [mo.score(g) for g in frames]; t1 = time.perf_counter()
    sn = [mn.score(g) for g in frames]; t2 = time.perf_counter()
    dd = float(np.max(np.abs(np.array(so) - np.array(sn))))
    worst = max(worst, dd); tot_old += t1 - t0; tot_new += t2 - t1; nsc += len(frames)
    print("%-26s klatek %4d składowe %2d aktywne %d  maks |Δwynik| %.2e" % (os.path.basename(d), len(frames), len(mo.comps), len(mn.active), dd))
print("razem %d klatek: maks |Δ| %.2e; score() stary %.2f ms, nowy %.2f ms (%.1f×)" % (
    nsc, worst, 1000 * tot_old / nsc, 1000 * tot_new / nsc, tot_old / tot_new))
print("nauka maski: stary %.2f s, nowy %.2f s na kanał; pamięć składowych: stary %.0f KB, nowy %.0f KB na kanał (%.1f×)" % (
    init_old / 21, init_new / 21, mem_old / 21 / 1024, mem_new / 21 / 1024, mem_old / max(1, mem_new)))
