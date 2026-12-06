"""Odtwarza planer startu i lądowanie bez sieci, na danych zapisanych w REVIEW.md (Część VIII).

Użycie:  python3 replay.py REVIEW.md [--only NAZWA] [--verbose] [--planner KLUCZ=WART ...] [--land KLUCZ=WART ...]
Przykład: python3 replay.py REVIEW.md --planner min_block=10 --planner par=8 --land max_dip=4
Wymaga adskip_detect.py obok i numpy (wypakuj pliki z REVIEW.md poleceniem z Części VII).

Co odtwarza: wariant domyślny (fine_gap=1) i szybszy (fine_gap=3) z pełną maską („warm”, 30 klatek).
- Planer dostaje wynik pierwszej klatki kluczowej każdego fragmentu z okna −180…+480 s (pole `window`).
- Granica dostaje wszystkie klatki kluczowe, ciszę i czerń z fragmentów, które pobrał prawdziwy przebieg
  (pole `boundary_fragments`). Jeśli zmieniony planer wskaże fragment, którego nie ma w danych,
  wynik to „brak danych” i trzeba prawdziwego przebiegu (prototype/adprobe.py z dostępem do playlisty).
Czego nie odtwarza: uczenia maski i wyników klatek (to wymaga obrazów), zimnego startu (16 klatek).
"""
import argparse, json, math, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adskip_detect as ad  # noqa: E402

LOOK_BACK = 15.0
PLANNER_KW, LAND_KW = {}, {}   # nadpisania parametrów StartPlanner i land() z wiersza poleceń
PROBE_S = 1.2 + 0.15        # zmierzona próbka: ~700 KB w 1,2 s (TTFB 0,64 s) + dekodowanie klatki I
SPEED = 4.8                 # pełny fragment pobiera się 4,8× szybciej niż trwa (1 połączenie)


def load(md_path):
    txt = open(md_path, encoding="utf-8").read()
    m = re.search(r"<!-- DATA-BEGIN -->\s*```json\n(.*?)\n```\s*<!-- DATA-END -->", txt, re.S)
    return json.loads(m.group(1))


def frag_of(grid, seg, t):
    """Indeks fragmentu zawierającego czas t (s względem EPG)."""
    for i, g in enumerate(grid):
        nxt = grid[i + 1] if i + 1 < len(grid) else g + seg
        if g - 0.05 <= t < nxt - 0.05:
            return i
    return None


def boundary(p, grid, ia, ib, thr, extra=()):
    """Jak boundary() w prototype/adprobe.py, ale na zapisanych klatkach."""
    have = {int(k): v for k, v in p["boundary_fragments"].items()}   # indeks okna → {kf, sil, blk}
    used = set()

    def collect():
        kf, sil, blk = [], [], []
        for i in sorted(used):
            if i not in have:
                return None
            kf += [tuple(x) for x in have[i]["kf"]]
            sil += [tuple(x) for x in have[i]["sil"]]
            blk += [tuple(x) for x in have[i]["blk"]]
        kf.sort()
        return kf, sil, blk

    used.update({ia, ib, *extra})
    c = collect()
    if c is None:
        return None, "brak danych", len(used)
    _, t_logo, _ = ad.land(c[0], thr["enter"], thr["exit"], **LAND_KW)
    if t_logo is not None:
        t_rise = ad.logo_rise(c[0], t_logo, thr["exit"])
        i = ia
        while i > 0 and grid[i] > t_rise - LOOK_BACK:
            i -= 1
            if i not in have and grid[i + 1] - (t_rise - LOOK_BACK) < 0.15:
                break   # czasy w danych są zaokrąglone do 0,1 s; prawdziwy przebieg tego fragmentu nie pobrał
            used.add(i)
        c = collect()
        if c is None:
            return None, "brak danych", len(used)
    landing, t_logo, why = ad.land(c[0], thr["enter"], thr["exit"], c[1], c[2], **{"before": LOOK_BACK, **LAND_KW})
    return (None if landing is None else round(landing, 1)), why, len(used)


def run(p, fine_gap, par=4):
    """Planer + granica dla jednego programu. Zwraca stan, lądowanie, próbki, rundy i szacowany czas."""
    grid = [w[0] for w in p["window"]]
    score = [w[1] for w in p["window"]]
    thr = p["thr"]
    kw = {"M": 0.0, "lo": -120.0, "hi": 480.0, "fine_gap": fine_gap, "par": par, **PLANNER_KW}
    pl = ad.StartPlanner(grid, thr["enter"], thr["exit"], **kw)
    while True:
        wave = pl.next_wave()
        if not wave:
            break
        for i in wave:
            pl.feed(i, score[i])
    b, state, why = pl.result
    out = {"state": state, "probes": len(pl.asked), "rounds": pl.rounds, "frag": None if b is None else grid[b]}
    if b is None:
        out["landing"], out["why"], out["est_s"] = 0.0, why, round(pl.rounds * PROBE_S, 1)
        return out
    if fine_gap == 1:
        land, why, nfull = boundary(p, grid, b - 1, b, thr)
        if land is None and why != "brak danych":
            land = round(grid[b] - 1.5, 1)
    else:
        ia = pl.boundary[0] if pl.boundary else b - 1
        land, why, nfull = boundary(p, grid, ia, b, thr, extra=range(ia, b + 1))
    out["landing"], out["why"] = land, why
    out["est_s"] = round(pl.rounds * PROBE_S + math.ceil(nfull / 4) * p["segment_s"] / SPEED + 0.3, 1)
    return out


def verdict(p, land, state):
    gt = p["gt"]
    if gt.get("expect") == "samo P":
        return state.startswith("samo P") or (land is not None and land <= 0.5), None
    if land is None or gt.get("start") is None:
        return False, None
    err = round(land - gt["start"], 1)
    return -5.0 <= err <= 2.0, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("md")
    ap.add_argument("--only")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--planner", action="append", default=[], help="parametr StartPlanner, np. min_block=10")
    ap.add_argument("--land", action="append", default=[], help="parametr land(), np. max_dip=4")
    a = ap.parse_args()
    for src, dst in ((a.planner, PLANNER_KW), (a.land, LAND_KW)):
        for kv in src:
            k, v = kv.split("=", 1)
            dst[k] = float(v) if "." in v or k not in ("par", "fine_gap", "max_probes") else int(v)
    data = load(a.md)
    tot = {}
    print("%-16s %-8s %-5s %7s %7s %6s %4s %3s %3s %6s  %s" % ("kanał", "zbiór", "war.", "ląd", "prawda", "błąd", "ok",
                                                          "pr", "rd", "czas≈", "zgodne z zapisem"))
    for p in data["programs"]:
        if a.only and a.only not in p["channel"]:
            continue
        for name, fg in (("dom", 1), ("szyb", 3)):
            r = run(p, fg)
            ok, err = verdict(p, r["landing"], r["state"])
            rec = p["recorded"]["default" if fg == 1 else "fast"]
            same = (r["landing"] == rec["landing"] and r["probes"] == rec["probes"] and r["rounds"] == rec["rounds"])
            # czas≈ (tryb A, 4 zapytania naraz): rundy × 1,35 s + ⌈pełne fragmenty / 4⌉ × seg / 4,8 + 0,3 s
            print("%-16s %-8s %-5s %7s %7s %6s %4s %3d %3d %6s  %s" % (
                p["channel"][4:20], p["set"], name, r["landing"], p["gt"].get("start"), err, "tak" if ok else "NIE",
                r["probes"], r["rounds"], r["est_s"], "tak" if same else "NIE (zapis: %s)" % rec))
            if a.verbose:
                print("      ", r["state"], r["frag"], r["why"])
            t = tot.setdefault((p["set"], name), [0, 0, 0, 0, []])
            t[0] += ok; t[1] += 1; t[2] += r["probes"]; t[3] += r["rounds"]; t[4].append(r["est_s"])
    print()
    for (s, name), (ok, n, pr, rd, est) in sorted(tot.items()):
        print("%-8s %-5s %2d/%2d = %3.0f%%   średnio %.1f próbki, %.1f rundy, czas≈ %.1f–%.1f s (średnio %.1f)" % (
            s, name, ok, n, 100.0 * ok / n, pr / n, rd / n, min(est), max(est), sum(est) / n))
    allk = {}
    for (s, name), v in sorted(tot.items()):
        a2 = allk.setdefault(name, [0, 0])
        a2[0] += v[0]; a2[1] += v[1]
    for name, (ok, n) in allk.items():
        print("razem    %-5s %2d/%2d = %3.0f%%" % (name, ok, n, 100.0 * ok / n))


if __name__ == "__main__":
    main()
