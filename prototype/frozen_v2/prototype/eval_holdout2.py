#!/usr/bin/env python3
"""Ocena drugiego, niezależnego zbioru sprawdzającego (holdout 2): 96 programów z 36 kanałów, 3–5.12.2026.

Wyniki zamrożonego detektora (frozen_holdout2/, sha256 w holdout2_frozen.sha256) z out_holdout2/<tag>/wyniki.json
porównane z prawdą oznaczoną na ślepo (ground_truth_holdout2.json, klucz „kanał|start EPG UTC”).

Metryki:
  ścisła:     błąd lądowania −5…+2 s; dla „samo P” (zmiana programu bez reklam): brak przewijania albo lądowanie ≤ 0,5 s.
  łagodna:    jak ścisła, a dodatkowo poprawne lądowanie od ok_from do start + 2 s (np. plansza „za chwilę”, ident
              kanału tuż przed startem: nic z programu nie ginie), a dla „samo P” także trafienie w prawdziwą
              zmianę programu (−5…+2 s).
  przedział:  Wilson 95 %.
Rodzaje błędów: „ucina program” (lądowanie > start + 2 s: widz traci początek programu), „za wcześnie” (zostaje
reklama / poprzedni program), „przewinął bez reklam” (dla „samo P” przewinięcie gdzie indziej niż na zmianę programu).
Czas do wyniku: odtworzenie planera na zapisanych wynikach okna (sprawdzane z zapisem przebiegu) i model czasu
z replay.py (zmierzone 6.12: runda próbek z cięciem TS par 4/6/8 = 1,07/1,11/1,17 s, fala pełnych fragmentów
FULL_ROUND), opcjonalnie --bandwidth Mb/s.

Użycie: eval_holdout2.py [--out out_holdout2] [--bandwidth 100] [--md wynik.md] [--json wynik.json] [--list]
"""
import argparse, collections, json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import replay as rp  # noqa: E402
import adskip_detect as ad  # noqa: E402

ROUND = {4: 1.07, 6: 1.11, 8: 1.17}        # runda próbek z cięciem TS (par_bench.py 6.12)
VARIANTS = [("par6", 6, "warm/ncc/mainbest"), ("par4", 4, "par4:warm/ncc/mainbest"),
            ("par8", 8, "par8:warm/ncc/mainbest")]
LO, HI = -120.0, 480.0                      # okno szukania planera


def tag(ch, epg):
    return re.sub(r"[^\w-]+", "_", ch).strip("_") + "_" + epg.replace("-", "").replace(" ", "_").replace(":", "") + "Z"


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def grid_from_window(win, seg):
    """Siatka okna jak w adprobe (wszystkie fragmenty −180…+480), z None tam, gdzie próbka się nie udała
    (brak wiersza: dziura w czasach > 1,5 × długość fragmentu)."""
    grid, score = [], []
    for k, r in enumerate(win):
        if k:
            gap = r["off"] - win[k - 1]["off"]
            miss = int(round(gap / seg)) - 1 if gap > 1.5 * seg else 0
            for j in range(miss):
                grid.append(round(win[k - 1]["off"] + (j + 1) * gap / (miss + 1), 1))
                score.append(None)
        grid.append(r["off"])
        score.append(r["score"])
    return grid, score


def replay_time(w, v, par, probe_s, M=0.0):
    """Odtwarza planer (pobieranie na zapas jak w przebiegu) → (zgodne z zapisem?, czas [s], planer, zapas)."""
    grid, score = grid_from_window(w["window"], w["segment_s"])
    thr = v["thr"]
    pl = ad.StartPlanner(grid, thr["enter"], thr["exit"], M=M, lo=LO, hi=HI, par=par)
    fetched, spec_round = set(), {}
    while True:
        wave = pl.next_wave()
        if not wave:
            break
        if len(wave) < pl.par:
            new = pl.speculative_boundary(pl.par - len(wave), fetched)
            fetched.update(new)
            spec_round.update({i: pl.rounds for i in new})
        for i in wave:
            pl.feed(i, score[i])
    b, state, why = pl.result
    same = (state == v["state"] and pl.rounds == v["rounds"] and len(pl.asked) == v["probes"]
            and (b is None) == (v["seg_b"] is None) and (b is None or abs(grid[b] - v["start_seg_off"]) < 0.11))
    if b is None:
        return same, round(pl.rounds * probe_s, 2), pl, fetched
    used = set(v["boundary"]["used"]) if v.get("boundary") else set(range(pl.boundary[0], b + 1))
    st1 = set(range(pl.boundary[0], b + 1))
    stages = [len((used & st1) - fetched), len(used - st1 - fetched)]
    per_round = collections.Counter(spec_round.values())
    spec_r = [[(spec_round[i], per_round[spec_round[i]]) for i in used & st1 & fetched],
              [(spec_round[i], per_round[spec_round[i]]) for i in (used - st1) & fetched]]
    return same, round(rp.est_time(pl.rounds, probe_s, par, stages, spec_r, w["segment_s"]), 2), pl, fetched


def judge(g, land, state):
    """→ (ścisła ok, łagodna ok, rodzaj wyniku, błąd [s] albo None)."""
    start = g["start"]
    skipped = not state.startswith("samo P") and land is not None and land > 0.5
    if g.get("expect") == "samo P":
        strict = not skipped
        if strict:
            return True, True, "ok (bez przewijania)", None
        err = round(land - start, 1)
        lo = min(start - 5.0, g.get("ok_from", start - 5.0))
        if lo <= land <= start + 2.0:
            return False, True, "przewinął na zmianę programu", err
        return False, False, ("ucina program" if land > start + 2.0 else "przewinął bez reklam"), err
    if land is None:
        return False, False, "brak lądowania", None
    err = round(land - start, 1)
    strict = -5.0 <= err <= 2.0
    lenient = strict or (g.get("ok_from") is not None and g["ok_from"] <= land <= start + 2.0)
    if strict:
        kind = "ok"
    elif lenient:
        kind = "ok łagodnie (plansza przed startem)"
    elif err > 2.0:
        kind = "ucina program"
    elif state.startswith(("samo", "brak", "limit")) or land == 0.0:
        kind = "nie przewinął (zostaje reklama/zapowiedzi)"
    else:
        kind = "za wcześnie (zostaje część reklam/zapowiedzi)"
    return strict, lenient, kind, err


def category(g):
    """Rodzaj przejścia (prawda) w kilku grupach."""
    k = g["kind"]
    if "poza oknem" in k:
        return "start poza oknem −120…+480 s"
    if g.get("expect") == "samo P":
        return "bez reklam (zmiana programu / ciągła transmisja)"
    if "zapowied" in k:
        return "tylko zapowiedzi kanału"
    return "reklamy przed startem"


def outside(g):
    s = g["start"]
    return s < LO or s > HI


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out_holdout2")
    ap.add_argument("--gt", default="ground_truth_holdout2.json")
    ap.add_argument("--selection", default="holdout2_selection.json")
    ap.add_argument("--bandwidth", type=float)
    ap.add_argument("--md")
    ap.add_argument("--json")
    ap.add_argument("--list", action="store_true", help="tabela wszystkich programów (wariant główny)")
    a = ap.parse_args()
    rp.FULL_MODEL, rp.BANDWIDTH = "measured", a.bandwidth
    sel = json.load(open(os.path.join(HERE, a.selection)))
    gt = json.load(open(os.path.join(HERE, a.gt)))
    lines = []
    P = lambda s="": (lines.append(s), print(s))

    recs, missing = [], []
    for p in sel:
        key = "%s|%s" % (p["channel"], p["epg_start_utc"])
        f = os.path.join(HERE, a.out, tag(p["channel"], p["epg_start_utc"]), "wyniki.json")
        if key not in gt or not os.path.exists(f):
            missing.append((key, "brak wyniki.json" if not os.path.exists(f) else "brak etykiety"))
            continue
        w = json.load(open(f))
        g = gt[key]
        r = {"key": key, "p": p, "g": g, "out": outside(g)}
        for name, par, vk in VARIANTS:
            v = w["variants"][vk]
            s, l, kind, err = judge(g, v["landing"], v["state"])
            same, t, _, _ = replay_time(w, v, par, ROUND[par])
            r[name] = {"strict": s, "lenient": l, "kind": kind, "err": err, "land": v["landing"], "state": v["state"],
                       "probes": v["probes"], "rounds": v["rounds"], "t": t, "replay_same": same,
                       "full": (v.get("boundary") or {}).get("full_segments", 0), "failed": len(v["failed"])}
        recs.append(r)

    P("## Holdout 2: %d programów z oceną, %d z %d kanałów nowych" % (
        len(recs), sum(r["p"]["new_channel"] for r in recs), len({r["p"]["channel"] for r in recs})))
    P()
    for k, why in missing:
        P("- poza oceną: %s (%s)" % (k, why))
    P()
    bw = (", łącze %g Mb/s" % a.bandwidth) if a.bandwidth else ", bez ograniczenia łącza (jak w pomiarze z chmury)"
    P("### Skuteczność i czas (model czasu: zmierzony 6.12%s)" % bw)
    P()
    P("| Wariant | zbiór | n | ścisła | 95 % CI | łagodna | 95 % CI | ucina program | czas śr. | mediana | p90 | ≤ 5 s | odtworzenie = zapis |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    summary = {}
    for name, par, _ in VARIANTS:
        for subset, rs in (("wszystkie", recs), ("start w oknie", [r for r in recs if not r["out"]])):
            n = len(rs)
            ks, kl = sum(r[name]["strict"] for r in rs), sum(r[name]["lenient"] for r in rs)
            ps, l1, h1 = wilson(ks, n)
            pl_, l2, h2 = wilson(kl, n)
            cut = sum(r[name]["kind"] == "ucina program" for r in rs)
            ts = sorted(r[name]["t"] for r in rs)
            p90 = ts[min(len(ts) - 1, int(math.ceil(0.9 * len(ts))) - 1)]
            same = sum(r[name]["replay_same"] for r in rs)
            P("| %s (cięcie TS, runda %.2f s) | %s | %d | %d (%.1f %%) | %.1f–%.1f %% | %d (%.1f %%) | %.1f–%.1f %% | %d | %.2f s | %.2f s | %.2f s | %d/%d | %d/%d |" % (
                name, ROUND[par], subset, n, ks, 100 * ps, 100 * l1, 100 * h1, kl, 100 * pl_, 100 * l2, 100 * h2,
                cut, sum(ts) / n, ts[n // 2] if n % 2 else (ts[n // 2 - 1] + ts[n // 2]) / 2, p90,
                sum(t <= 5.0 for t in ts), n, same, n))
            summary["%s/%s" % (name, subset)] = {"n": n, "strict": ks, "lenient": kl, "cut": cut,
                                                 "mean_t": round(sum(ts) / n, 2), "le5": sum(t <= 5.0 for t in ts)}
    P()

    def breakdown(title, fn, name="par6"):
        P("### Wariant %s według: %s" % (name, title))
        P()
        P("| %s | n | ścisła | łagodna | ucina program | czas śr. |" % title)
        P("|---|---|---|---|---|---|")
        groups = collections.OrderedDict()
        for r in sorted(recs, key=lambda r: str(fn(r))):
            groups.setdefault(fn(r), []).append(r)
        for k, rs in groups.items():
            n = len(rs)
            ks, kl = sum(r[name]["strict"] for r in rs), sum(r[name]["lenient"] for r in rs)
            P("| %s | %d | %d (%.0f %%) | %d (%.0f %%) | %d | %.2f s |" % (
                k, n, ks, 100 * ks / n, kl, 100 * kl / n, sum(r[name]["kind"] == "ucina program" for r in rs),
                sum(r[name]["t"] for r in rs) / n))
        P()

    breakdown("typ kanału", lambda r: r["p"]["channel_type"])
    breakdown("kanał nowy / ze starych zbiorów", lambda r: "nowy kanał" if r["p"]["new_channel"] else "kanał ze starych zbiorów")
    breakdown("pora", lambda r: r["p"]["slot"])
    breakdown("dzień (EPG, czas polski)", lambda r: r["p"]["local"][:5])
    breakdown("rodzaj przejścia (prawda)", lambda r: category(r["g"]))

    P("### Skutek dla widza (względem odtwarzania od startu z EPG bez tej funkcji)")
    P()
    P("| Wariant | poprawnie | bez szkody (nie przewinął albo zostaje część reklam) | szkodliwie (przewinął w głąb programu) |")
    P("|---|---|---|---|")
    for name, _, _ in VARIANTS:
        harm = [r for r in recs if not r[name]["strict"] and r[name]["land"] is not None
                and r[name]["land"] > 0.5 and r[name]["land"] > r["g"]["start"] + 2.0]
        ok = sum(r[name]["strict"] for r in recs)
        P("| %s | %d (%.1f %%) | %d (%.1f %%) | %d (%.1f %%): %s |" % (
            name, ok, 100 * ok / len(recs), len(recs) - ok - len(harm), 100 * (len(recs) - ok - len(harm)) / len(recs),
            len(harm), 100 * len(harm) / len(recs), ", ".join("%s %+.0f s" % (r["key"].split("|")[0].replace("PL: ", ""),
                                                                               r[name]["land"] - r["g"]["start"]) for r in harm)))
    P()
    P("### Rodzaje wyników (wariant par6)")
    P()
    c = collections.Counter(r["par6"]["kind"] for r in recs)
    for k, n in c.most_common():
        P("- %s: %d" % (k, n))
    P()
    P("### Programy z błędem (wariant par6, ścisła)")
    P()
    P("| program | tytuł | prawda | rodzaj | lądowanie | stan | błąd | wynik |")
    P("|---|---|---|---|---|---|---|---|")
    for r in recs:
        v = r["par6"]
        if not v["strict"]:
            P("| %s | %s | %s%s | %s | %s | %s | %s | %s |" % (
                r["key"], r["p"]["title"][:40], r["g"]["start"], " (samo P)" if r["g"].get("expect") else "",
                r["g"]["kind"], v["land"], v["state"], v["err"], v["kind"]))
    P()
    if a.list:
        P("### Wszystkie programy (par6)")
        P()
        P("| program | prawda | ląd | błąd | wynik | próbki | rundy | pełne | czas |")
        P("|---|---|---|---|---|---|---|---|---|")
        for r in recs:
            v = r["par6"]
            P("| %s | %s | %s | %s | %s | %d | %d | %d | %.2f |" % (r["key"], r["g"]["start"], v["land"], v["err"],
                                                              v["kind"], v["probes"], v["rounds"], v["full"], v["t"]))
    if a.md:
        open(a.md, "w").write("\n".join(lines) + "\n")
    if a.json:
        json.dump({"summary": summary, "missing": missing,
                   "programs": [{"key": r["key"], "title": r["p"]["title"], "channel_type": r["p"]["channel_type"],
                                 "slot": r["p"]["slot"], "new_channel": r["p"]["new_channel"], "gt": r["g"],
                                 **{n: r[n] for n, _, _ in VARIANTS}} for r in recs]},
                  open(a.json, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
