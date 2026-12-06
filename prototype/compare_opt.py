#!/usr/bin/env python3
"""Porównanie przed/po optymalizacji 6.12 na zapisanych danych 21 programów (bez sieci).

Czas rundy próbek: zmierzony u dostawcy 6.12 (par_bench.py, z serwera w chmurze, mediana z 24 rund na komórkę)
dla danej równoległości i sposobu czytania próbki. Pełne fragmenty granicy: --full-model measured (domyślnie):
fala N fragmentów naraz wg full_bench.py (6.12), dwa etapy (przedział granicy, potem dobrane wstecz),
fragmenty pobrane na zapas gotowe po (runda − 1) × runda_próbek + fala par; old: długość / 4,8 + 0,3 s.
--bandwidth Mb/s: ograniczenie łącza (sieć domowa).
„Przed” = kod z 5.12 (before_opt/), par=4, bez pobierania na zapas, próbka 700 KB.

Użycie: python3 -I compare_opt.py [--full-model measured|old] [--bandwidth 50]"""
import argparse, importlib.util, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
_ap = argparse.ArgumentParser()
_ap.add_argument("--full-model", choices=("measured", "old"), default="measured")
_ap.add_argument("--bandwidth", type=float)
_a = _ap.parse_args()
sys.argv = sys.argv[:1]
spec = importlib.util.spec_from_file_location("fs", os.path.join(HERE, "fail_sim.py"))
fs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fs)

ROUND = {(4, "700k"): 1.32, (4, "cut"): 1.07, (6, "700k"): 1.36, (6, "cut"): 1.11, (8, "700k"): 1.41, (8, "cut"): 1.17}
MODEL = 1.35   # model z 5.12 (1,2 s + 0,15 s), którego używała analiza

fs.new_rp.FULL_MODEL, fs.new_rp.BANDWIDTH = _a.full_model, _a.bandwidth
print("Model pełnych fragmentów: %s%s" % (_a.full_model, ", łącze %g Mb/s" % _a.bandwidth if _a.bandwidth else ""))
data = fs.new_rp.load(os.path.join(HERE, "..", "data", "adskip_data_21.json"))


def old_run(p, probe_s):
    """Kod sprzed optymalizacji (par=4, bez zapasu). Przy modelu measured czas pełnych fragmentów liczony
    tak samo jak dla nowego kodu: etap 1 = b−1, b; etap 2 = dobrane wstecz."""
    fs.old_rp.PROBE_S = probe_s
    r = fs.old_rp.run(p, 1)
    if fs.new_rp.FULL_MODEL == "measured" and r["frag"] is not None:
        grid = [w[0] for w in p["window"]]
        b = grid.index(r["frag"])
        _, _, nfull = fs.old_rp.boundary(p, grid, b - 1, b, p["thr"])
        r["est_s"] = round(fs.new_rp.est_time(r["rounds"], probe_s, 4, [2, nfull - 2], [[], []], p["segment_s"]), 1)
    return r


def summarize(name, fn):
    res = {"strojący": [], "odłożony": []}
    for p in data["programs"]:
        r = fn(p)
        ok, _ = fs.new_rp.verdict(p, r["landing"], r["state"])
        res[p["set"]].append((ok, r["probes"], r["rounds"], r["est_s"]))
    allr = res["strojący"] + res["odłożony"]
    est = [x[3] for x in allr]
    cell = lambda rs: "%d/%d" % (sum(x[0] for x in rs), len(rs))
    print("| %s | %s | %s | %s | %.1f | %.1f | %.1f–%.1f | %.2f | %d/21 |" % (
        name, cell(res["strojący"]), cell(res["odłożony"]), cell(allr), sum(x[1] for x in allr) / 21,
        sum(x[2] for x in allr) / 21, min(est), max(est), sum(est) / 21, sum(e <= 5.0 for e in est)))


print("| Konfiguracja | strojące | odłożone | razem | próbki śr. | rundy śr. | czas min–maks [s] | czas śr. [s] | ≤ 5 s |")
print("|---|---|---|---|---|---|---|---|---|")
summarize("Przed (5.12): par=4, 700 KB — model 1,35 s", lambda p: old_run(p, MODEL))
summarize("Przed (5.12): par=4, 700 KB — zmierzone 1,32 s", lambda p: old_run(p, ROUND[(4, "700k")]))
for par in (4, 6, 8):
    for mode in ("700k", "cut"):
        for spec_ in ((False, True) if (par, mode) == (4, "700k") else (True,)):
            name = "Po: par=%d, %s%s" % (par, "700 KB" if mode == "700k" else "cięcie TS",
                                         ", z zapasem" if spec_ else ", bez zapasu")
            summarize(name + " — zmierzone %.2f s" % ROUND[(par, mode)],
                      lambda p, par=par, mode=mode, s=spec_: fs.new_rp.run(p, par, s, probe_s=ROUND[(par, mode)]))
