"""Odtwarza planer startu i lądowanie bez sieci, na zapisanych danych 21 programów.

Użycie:
  python3 replay.py data/adskip_data_21.json [--par 4,6,8] [--no-spec] [--probe-s 1.35] [--only NAZWA] [--verbose]
                    [--planner KLUCZ=WART ...] [--land KLUCZ=WART ...]
  python3 replay.py data/adskip_data_21.json --fail-rate 0.10 --trials 200 [--retry]   # utrata próbek (Monte Carlo)
Dane: JSON z listą `programs` albo plik przeglądu .md z blokiem <!-- DATA-BEGIN --> … <!-- DATA-END -->.
Wymaga adskip_detect.py obok i numpy.

Co odtwarza: planer (z maską „warm”, 30 klatek) dla każdej równoległości z --par, z pobieraniem pełnych
fragmentów granicy na zapas w wolnych slotach fal (speculative_boundary), i lądowanie z land().
- Planer dostaje wynik pierwszej klatki kluczowej każdego fragmentu z okna −180…+480 s (pole `window`).
- Granica dostaje klatki kluczowe, ciszę i czerń z fragmentów pobranych w całości przez prawdziwy
  przebieg (pole `boundary_fragments`). Jeśli planer wskaże fragment spoza danych: „brak danych”.
Szacowany czas (--full-model measured, domyślnie od 6.12): rundy × probe_s, potem pełne fragmenty
nie pobrane na zapas falami po par, każda fala trwa FULL_ROUND[N] (zmierzone full_bench.py 6.12:
mediana fali N pełnych fragmentów naraz), w dwóch etapach (przedział granicy, potem fragmenty dobrane
wstecz po znalezieniu logo), a n fragmentów pobranych na zapas w rundzie r jest gotowych po
(r − 1) × probe_s + FULL_ROUND[n]; wynik = później z obu + 0,3 s (analiza granicy).
--bandwidth MB/s ogranicza łącze (sieć domowa): fala N pełnych fragmentów trwa co najmniej
N × 4,1 MB × 8 / Mb/s + 0,6 s (TTFB). --full-model old: dawny wzór ⌈reszta / par⌉ × seg / 4,8 + 0,3 s.
probe_s = 1,35 s: zmierzona próbka 700 KB (1,2 s, TTFB 0,64 s) + dekodowanie klatki I (0,15 s).
"""
import argparse, json, math, os, random, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adskip_detect as ad  # noqa: E402

LOOK_BACK = 15.0
PLANNER_KW, LAND_KW = {}, {}   # nadpisania parametrów StartPlanner i land() z wiersza poleceń
PROBE_S = 1.35
SPEED = 4.8                    # pełny fragment pobiera się 4,8× szybciej niż trwa (1 połączenie)
# Fala N pełnych fragmentów naraz [s], mediana 12 fal na N (full_bench.py, 6.12, serwer w chmurze, 163 Mb/s przy 8).
FULL_ROUND = {1: 1.38, 2: 1.38, 3: 1.43, 4: 1.50, 5: 1.55, 6: 1.57, 7: 1.57, 8: 1.57}
FULL_MB = 4.1                  # średni pełny fragment [MB]
FULL_MODEL = "measured"
BANDWIDTH = None               # Mb/s łącza; None = bez ograniczenia (jak w pomiarze)


def full_round(n):
    """Czas fali n pełnych fragmentów naraz [s]."""
    t = FULL_ROUND[min(max(n, 1), 8)]
    if BANDWIDTH:
        t = max(t, n * FULL_MB * 8 / BANDWIDTH + 0.6)
    return t


def est_time(rounds, probe_s, par, stages, spec_rounds, seg):
    """Czas do wyniku. stages: liczby pełnych fragmentów granicy pobieranych po zakończeniu szukania,
    po kolei (1: fragmenty przedziału granicy, 2: dobrane wstecz po znalezieniu logo);
    spec_rounds: dla każdego etapu pary (runda, ile fragmentów zamówiono w niej na zapas) dla użytych
    fragmentów pobranych na zapas: gotowe po (runda − 1) × probe_s + fala tylu fragmentów."""
    if FULL_MODEL == "old":
        rem = sum(stages)
        return rounds * probe_s + (math.ceil(rem / par) if rem else 0) * seg / SPEED + 0.3
    t = rounds * probe_s
    for rem, sr in zip(stages, spec_rounds):
        while rem > 0:
            n = min(par, rem)
            t += full_round(n)
            rem -= n
        t = max([t] + [(r - 1) * probe_s + full_round(n) for r, n in sr])
    return t + 0.3


def load(path):
    txt = open(path, encoding="utf-8").read()
    if path.endswith(".json"):
        return json.loads(txt)
    m = re.search(r"<!-- DATA-BEGIN -->\s*```json\n(.*?)\n```\s*<!-- DATA-END -->", txt, re.S)
    return json.loads(m.group(1))


def boundary(p, grid, ia, ib, thr):
    """Jak boundary() w prototype/adprobe.py, ale na zapisanych klatkach. → (lądowanie, powód, użyte fragmenty).
    Pełne fragmenty ia…ib (zwykle ia = ib − 1)."""
    have = {int(k): v for k, v in p["boundary_fragments"].items()}   # indeks okna → {kf, sil, blk}
    used = set(range(ia, ib + 1))

    def collect():
        kf, sil, blk = [], [], []
        for i in sorted(used):
            if i not in have:
                return None
            kf += [tuple(x) for x in have[i]["kf"]]
            sil += [tuple(x) for x in have[i]["sil"]]
            blk += [tuple(x) for x in have[i]["blk"]]
        kf.sort(key=lambda r: r[0])        # stabilnie po czasie: zdublowane PTS zostają w kolejności dekodowania
        return kf, sil, blk

    c = collect()
    if c is None:
        return None, "brak danych", used
    t_logo, idx = ad.find_logo(c[0], thr["enter"], thr["exit"], **{k: v for k, v in LAND_KW.items() if k == "max_dip"})
    if t_logo is not None:
        t_rise = ad.logo_rise(c[0], t_logo, thr["exit"], idx=idx)
        i = min(used)
        while i > 0 and grid[i] > t_rise - LOOK_BACK:
            i -= 1
            if i not in have and grid[i + 1] - (t_rise - LOOK_BACK) < 0.15:
                break   # czasy w danych są zaokrąglone do 0,1 s; prawdziwy przebieg tego fragmentu nie pobrał
            used.add(i)
        c = collect()
        if c is None:
            return None, "brak danych", used
    landing, t_logo, why = ad.land(c[0], thr["enter"], thr["exit"], c[1], c[2], **{"before": LOOK_BACK, **LAND_KW})
    return (None if landing is None else round(landing, 1)), why, used


def run(p, par=4, spec=True, lost=frozenset(), lost_as_zero=False, probe_s=None):
    """Planer + granica dla jednego programu. lost: indeksy próbek, które się nie udały
    (None dla planera; lost_as_zero=True odtwarza dawne zachowanie: 0,0 = reklama)."""
    probe_s = PROBE_S if probe_s is None else probe_s
    grid = [w[0] for w in p["window"]]
    score = [w[1] for w in p["window"]]
    thr = p["thr"]
    kw = {"M": 0.0, "lo": -120.0, "hi": 480.0, "par": par, **PLANNER_KW}
    pl = ad.StartPlanner(grid, thr["enter"], thr["exit"], **kw)
    fetched, spec_round = set(), {}
    while True:
        wave = pl.next_wave()
        if not wave:
            break
        if spec and len(wave) < pl.par:
            new = pl.speculative_boundary(pl.par - len(wave), fetched)
            fetched.update(new)
            spec_round.update({i: pl.rounds for i in new})
        for i in wave:
            pl.feed(i, (0.0 if lost_as_zero else None) if i in lost else score[i])
    b, state, why = pl.result
    out = {"state": state, "probes": len(pl.asked), "rounds": pl.rounds, "frag": None if b is None else grid[b],
           "spec": len(fetched), "full": 0}
    if b is None:
        out["landing"], out["why"], out["est_s"] = 0.0, why, round(pl.rounds * probe_s, 1)
        return out
    land, why, used = boundary(p, grid, pl.boundary[0], b, thr)
    if land is None and why != "brak danych":
        land = round(grid[b] - 1.5, 1)
    rem = len(used - fetched)
    full_rounds = math.ceil(rem / pl.par) if rem else 0
    out.update(landing=land, why=why, full=len(used), full_rounds=full_rounds, spec_wasted=len(fetched - used))
    st1 = set(range(pl.boundary[0], b + 1))
    stages = [len((used & st1) - fetched), len(used - st1 - fetched)]
    per_round = {}                       # runda → ile pełnych fragmentów zamówiono w niej na zapas
    for r in spec_round.values():
        per_round[r] = per_round.get(r, 0) + 1
    spec_r = [[(spec_round[i], per_round[spec_round[i]]) for i in used & st1 & fetched],
              [(spec_round[i], per_round[spec_round[i]]) for i in (used - st1) & fetched]]
    out["est_s"] = round(est_time(pl.rounds, probe_s, pl.par, stages, spec_r, p["segment_s"]), 1)
    return out


def verdict(p, land, state):
    """(poprawny?, błąd w s). Poprawny: błąd −5…+2 s albo brak przewijania tam, gdzie nie ma reklam."""
    gt = p["gt"]
    if gt.get("expect") == "samo P":
        return state.startswith("samo P") or (land is not None and land <= 0.5), None
    if land is None or gt.get("start") is None:
        return False, None
    err = round(land - gt["start"], 1)
    return -5.0 <= err <= 2.0, err


def table(data, pars, spec, only=None, verbose=False, probe_s=None):
    tot = {}
    print("%-16s %-8s %-4s %7s %7s %6s %4s %3s %3s %5s %6s  %s" % ("kanał", "zbiór", "par", "ląd", "prawda", "błąd", "ok",
                                                             "pr", "rd", "pełne", "czas≈", "zgodne z zapisem (par=4)"))
    for p in data["programs"]:
        if only and only not in p["channel"]:
            continue
        for par in pars:
            r = run(p, par, spec, probe_s=probe_s)
            ok, err = verdict(p, r["landing"], r["state"])
            rec = p["recorded"]["default"]
            same = r["landing"] == rec["landing"] and r["probes"] == rec["probes"] and r["rounds"] == rec["rounds"]
            same_land = r["landing"] == rec["landing"]
            note = "tak" if same else ("lądowanie tak; próbki %d→%d, rundy %d→%d" % (
                rec["probes"], r["probes"], rec["rounds"], r["rounds"]) if same_land else "NIE (zapis: %s)" % rec)
            print("%-16s %-8s %-4d %7s %7s %6s %4s %3d %3d %2d/%-2d %6s  %s" % (
                p["channel"][4:20], p["set"], par, r["landing"], p["gt"].get("start"), err, "tak" if ok else "NIE",
                r["probes"], r["rounds"], r["full"], r["spec"], r["est_s"], note if par == 4 else ""))
            if verbose:
                print("      ", r["state"], r["frag"], r["why"])
            t = tot.setdefault((par, p["set"]), [0, 0, 0, 0, []])
            t[0] += ok; t[1] += 1; t[2] += r["probes"]; t[3] += r["rounds"]; t[4].append(r["est_s"])
    print()
    for par in pars:
        allk = [0, 0, []]
        for s in ("strojący", "odłożony"):
            if (par, s) not in tot:
                continue
            ok, n, pr, rd, est = tot[(par, s)]
            allk[0] += ok; allk[1] += n; allk[2] += est
            print("par=%d %-8s %2d/%2d = %3.0f%%   średnio %.1f próbki, %.1f rundy, czas≈ %.1f–%.1f s (średnio %.1f)" % (
                par, s, ok, n, 100.0 * ok / n, pr / n, rd / n, min(est), max(est), sum(est) / n))
        if allk[1]:
            est = allk[2]
            print("par=%d razem    %2d/%2d = %3.0f%%   czas≈ %.1f–%.1f s (średnio %.1f), ≤ 5,0 s: %d/%d" % (
                par, allk[0], allk[1], 100.0 * allk[0] / allk[1], min(est), max(est), sum(est) / len(est),
                sum(1 for x in est if x <= 5.0), len(est)))


def monte_carlo(data, pars, spec, rate, trials, retry, as_zero, seed):
    """Losowa utrata próbek okna (niezależnie, z prawdopodobieństwem rate; z --retry: rate²)."""
    p_lost = rate * rate if retry else rate
    rng = random.Random(seed)
    for par in pars:
        n = ok = cut = false_skip = no_skip_ads = 0
        n_onlyp = 0
        for _ in range(trials):
            for p in data["programs"]:
                lost = frozenset(i for i in range(len(p["window"])) if rng.random() < p_lost)
                r = run(p, par, spec, lost=lost, lost_as_zero=as_zero)
                good, err = verdict(p, r["landing"], r["state"])
                n += 1; ok += good
                if p["gt"].get("expect") == "samo P":
                    n_onlyp += 1
                    false_skip += r["landing"] is not None and r["landing"] > 0.5
                else:
                    cut += err is not None and err > 2.0
                    no_skip_ads += r["frag"] is None
        print("par=%d utrata %.0f%%%s%s: poprawne %.1f%%, ucięcia > 2 s %.2f%% wszystkich, fałszywe przewinięcia "
              "programów bez reklam %.2f%%, bez przewinięcia mimo reklam %.2f%%  (%d przebiegów)" % (
                  par, 100 * rate, " + 1 ponowienie" if retry else "", " [jako 0,0 = R]" if as_zero else " [None]",
                  100.0 * ok / n, 100.0 * cut / n, 100.0 * false_skip / max(1, n_onlyp),
                  100.0 * no_skip_ads / max(1, n - n_onlyp), n))


def main():
    global PROBE_S, FULL_MODEL, BANDWIDTH
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("--only")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--par", default="4", help="równoległości, np. 4,6,8")
    ap.add_argument("--no-spec", action="store_true", help="bez pobierania pełnych fragmentów granicy na zapas")
    ap.add_argument("--probe-s", type=float, default=PROBE_S, help="czas rundy próbek; model cięcia TS: 0,94")
    ap.add_argument("--planner", action="append", default=[], help="parametr StartPlanner, np. min_block=10")
    ap.add_argument("--land", action="append", default=[], help="parametr land(), np. max_dip=4")
    ap.add_argument("--fail-rate", type=float, help="Monte Carlo: odsetek nieudanych próbek okna")
    ap.add_argument("--trials", type=int, default=200)
    ap.add_argument("--retry", action="store_true", help="Monte Carlo: jedno ponowienie (utrata = rate²)")
    ap.add_argument("--as-zero", action="store_true", help="Monte Carlo: utracona próbka jako 0,0 (dawne zachowanie)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--full-model", choices=("measured", "old"), default="measured",
                    help="czas pełnych fragmentów: zmierzony przy N naraz (6.12) albo dawny seg/4,8")
    ap.add_argument("--bandwidth", type=float, help="łącze w Mb/s (sieć domowa); domyślnie bez ograniczenia")
    a = ap.parse_args()
    PROBE_S, FULL_MODEL, BANDWIDTH = a.probe_s, a.full_model, a.bandwidth
    for src, dst in ((a.planner, PLANNER_KW), (a.land, LAND_KW)):
        for kv in src:
            k, v = kv.split("=", 1)
            dst[k] = float(v) if "." in v or k not in ("par", "max_probes") else int(v)
    data = load(a.data)
    pars = [int(x) for x in a.par.split(",")]
    if a.fail_rate is not None:
        monte_carlo(data, pars, not a.no_spec, a.fail_rate, a.trials, a.retry, a.as_zero, a.seed)
    else:
        table(data, pars, not a.no_spec, a.only, a.verbose)


if __name__ == "__main__":
    main()
