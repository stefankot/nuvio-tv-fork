#!/usr/bin/env python3
"""Monte Carlo utraty próbek: kod przed optymalizacją (utracona próbka = 0,0 = reklama) kontra kod po
(None = nieznany; opcjonalnie jedno ponowienie, wtedy utrata = p²). Te same losowania dla obu wersji.

Użycie: python3 -I fail_sim.py [--rates 0.05,0.10] [--trials 200]
Dane: ../data/adskip_data_21.json; kod „przed”: before_opt/ (zamrożona kopia z 5.12)."""
import argparse, importlib.util, math, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")


def load(name, path, ad=None):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    if ad is not None:
        sys.modules["adskip_detect"] = ad          # replay.py robi „import adskip_detect as ad”
    spec.loader.exec_module(m)
    return m


old_ad = load("ad_old", os.path.join(HERE, "before_opt", "adskip_detect.py"))
old_rp = load("rp_old", os.path.join(HERE, "before_opt", "replay.py"), old_ad)
new_ad = load("ad_new", os.path.join(ROOT, "adskip_detect.py"))
new_rp = load("rp_new", os.path.join(ROOT, "replay.py"), new_ad)


def run_old(p, lost):
    """Stary planer (fine_gap=1, par=4, bez prefetchu); utracona próbka = 0,0."""
    grid = [w[0] for w in p["window"]]
    score = [w[1] for w in p["window"]]
    thr = p["thr"]
    pl = old_ad.StartPlanner(grid, thr["enter"], thr["exit"], M=0.0, lo=-120.0, hi=480.0)
    while True:
        wave = pl.next_wave()
        if not wave:
            break
        for i in wave:
            pl.feed(i, 0.0 if i in lost else score[i])
    b, state, why = pl.result
    if b is None:
        return 0.0, state, None
    land, why, _ = old_rp.boundary(p, grid, b - 1, b, thr)
    if land is None and why != "brak danych":
        land = round(grid[b] - 1.5, 1)
    return land, state, grid[b]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rates", default="0.05,0.10")
    ap.add_argument("--trials", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    data = new_rp.load(os.path.join(ROOT, "data", "adskip_data_21.json"))
    print("%-42s %8s %9s %10s %12s %12s %8s" % ("wariant", "poprawne", "ocenialne", "ucięte>2s", "fałsz.przew.",
                                                "brak przew.", "brak dan."))
    for rate in (float(x) for x in a.rates.split(",")):
        for name, kind, p_lost in (("przed: 0,0 = reklama", "old", rate), ("przed + 1 ponowienie", "old", rate * rate),
                                   ("po: None", "new", rate), ("po: None + 1 ponowienie", "new", rate * rate)):
            rng = random.Random(a.seed)
            n = ok = cut = fs = ns = nodata = 0
            n_p = 0
            for _ in range(a.trials):
                for p in data["programs"]:
                    lost = frozenset(i for i in range(len(p["window"])) if rng.random() < p_lost)
                    if kind == "old":
                        land, state, frag = run_old(p, lost)
                    else:
                        r = new_rp.run(p, 4, True, lost=lost)
                        land, state, frag = r["landing"], r["state"], r["frag"]
                    good, err = new_rp.verdict(p, land, state)
                    n += 1; ok += good
                    nodata += land is None
                    if p["gt"].get("expect") == "samo P":
                        n_p += 1; fs += land is not None and land > 0.5
                    else:
                        cut += err is not None and err > 2.0
                        ns += frag is None
            print("%-42s %7.1f%% %8.1f%% %9.2f%% %11.2f%% %11.2f%% %7.2f%%" % (
                "utrata %2.0f%%, %s" % (100 * rate, name), 100.0 * ok / n, 100.0 * ok / max(1, n - nodata),
                100.0 * cut / n, 100.0 * fs / n_p, 100.0 * ns / (n - n_p), 100.0 * nodata / n))
    print("\nocenialne: poprawne wśród przebiegów, które da się ocenić bez sieci (bez „brak dan.”).\n"
          "ucięte>2s: lądowanie > 2 s za prawdziwym startem (odsetek wszystkich przebiegów); fałsz.przew.: przewinięcie\n"
          "programu bez reklam (odsetek takich programów); brak przew.: brak przewinięcia mimo reklam; brak dan.: planer\n"
          "wskazał fragment, którego pełnych danych nie ma w zapisie (nie da się ocenić bez sieci).")


if __name__ == "__main__":
    main()
