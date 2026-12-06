#!/usr/bin/env python3
"""Sprawdza referencyjny detektor (adskip_detect.py) na złotych danych (fixtures/programmes/*.json) BEZ ffmpeg i sieci.

To wzorzec testów jednostkowych portu na Kotlin: każdy krok czyta wejścia z pliku i porównuje wynik z zapisanym.
  1. profil kanału z zapisanych wartości modelu (NEWS_BAR / ALWAYS_ON_LOGO / PROMO_WITH_LOGO / migotanie / pusta maska),
  2. planer (StartPlanner) dla par 4/6/8: fale (indeksy fragmentów), zamówienia „na zapas”, wynik, granica, pewność,
     rundy – łącznie z przełączeniem na maskę narożną po fali 1 „same R” (jak plan_v2 w prototype/adprobe_v2.py),
  3. lądowanie land_v2 na dokładnych wejściach z granicy (też wariant bez czerni: expected_no_black),
  4. złożenie wyniku końcowego (lądowanie, pewność HIGH/LOW, rundy) jak w adprobe_v2.main.

Użycie: python3 handoff_nuvio/tools/check_fixtures.py [handoff_nuvio/fixtures/programmes] [-v]
Kod wyjścia 0 = wszystko zgodne.
"""
import glob, json, math, os, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
import adskip_detect as ad  # noqa: E402

W = 384


def profile_decision(fx):
    """→ (nazwa profilu, news, always, flicker, końcowy stan bez planera albo None)."""
    pr, m = fx["profile"], fx["models"]
    warm = m["warm"]
    final = None
    mask = "ciepła 30"
    if not warm["usable"]:
        c = m.get("corner")
        if c and c["usable"]:
            mask = "narożna (pusta maska ciepła)"
        else:
            return pr["name"], False, False, False, mask, "samo P"
    news = mask == "ciepła 30" and (warm["mask_px"] > 1800 or warm["main_width"] > 0.5 * W)
    med = warm["thresholds"]["median"]
    ls = [x for x in warm["learn_scores"] if x is not None]
    frac = sum(x > 0.5 * med for x in ls) / len(ls) if ls else 0.0
    always = mask == "ciepła 30" and statistics.median(sorted([frac] + list(pr.get("always_frac_memory", [])))) > 0.92
    comps = warm["summary"]["components"]
    kept = warm["kept"]
    ps = [warm["learn_scores"][k] for k in kept] if kept else ls
    flicker = False
    if len(comps) > 10 and len(ps) > 3:
        mean = sum(ps) / len(ps)
        std = math.sqrt(sum((x - mean) ** 2 for x in ps) / len(ps))
        flicker = std / max(1e-6, statistics.median(ps)) > 0.35
    name = ad.ALWAYS if always else ad.NEWS if news else ad.PROMO if pr["promo"] else ad.STD
    if always and "AD_END" not in pr.get("bumper_roles", []):
        final = "samo P"
    return name, news, always, flicker, mask, final


def replay(fx, par):
    """Planer jak plan_v2 (adprobe_v2.py) na zapisanych wynikach klatek. → słownik do porównania."""
    runs = fx["planners"]["par%d" % par]
    first = runs[0]
    m = fx["models"]
    corner = m.get("corner")
    corner_first = fx["profile"]["mask"] != "ciepła 30"
    scores = (corner if corner_first else m["warm"])["scores"]
    kw = dict(first["kwargs"])
    grid = fx["grid"]

    def make(enter, exit_):
        return ad.StartPlanner(grid, enter, exit_, par=par, **kw)

    def score_of(sc, i):
        if str(i) not in sc:
            raise KeyError("planer pyta o fragment %d, którego wyniku nie ma w danych" % i)
        return sc[str(i)]

    pl = make(first["enter"], first["exit"])
    logs, spec, extra, switched = [{"waves": [], "spec": []}], {}, 0, False
    sc = scores
    while True:
        wave = pl.next_wave()
        logs[-1]["waves"].append(list(wave))
        if not wave:
            break
        if len(wave) < par:
            new = pl.speculative_boundary(par - len(wave), set(spec))
            logs[-1]["spec"].append(list(new))
            spec.update({i: pl.rounds for i in new})
        vals = [(i, score_of(sc, i)) for i in wave]
        for i, v in vals:
            pl.feed(i, v)
        if pl.rounds == 1 and not corner_first and not switched:
            ok = [v for _, v in vals if v is not None]
            if ok and all(v <= pl.exit for v in ok) and corner is not None and corner["usable"]:
                cv = [score_of(corner["scores"], i) for i, _ in vals]
                cv = [v for v in cv if v is not None]
                if cv and sum(v >= corner["thresholds"]["enter"] for v in cv) >= len(cv) / 2:
                    switched = True
                    extra = 1 + math.ceil(9 / par)
                    pl = make(corner["thresholds"]["enter"], corner["thresholds"]["exit"])
                    sc, spec = corner["scores"], {}
                    logs.append({"waves": [], "spec": []})
    extra_pre = math.ceil(9 / par) if corner_first else 0
    return pl, logs, spec, extra + extra_pre, switched


def check(fx, verbose=False):
    errs = []
    name, news, always, flicker, mask, final = profile_decision(fx)
    pr = fx["profile"]
    if (name, news, always, flicker, mask) != (pr["name"], pr["news"], pr["always"], pr["flicker"], pr["mask"]):
        errs.append("profil: %s ≠ zapis %s" % ((name, news, always, flicker, mask),
                                               (pr["name"], pr["news"], pr["always"], pr["flicker"], pr["mask"])))
    for lc in fx["land_calls"]:
        i, e = lc["inputs"], lc["expected"]
        land, t_logo, why, conf = ad.land_v2([tuple(x) for x in i["keyframes"]], i["enter"], i["exit"],
                                             [tuple(x) for x in i["silence"]], [tuple(x) for x in i["black"]],
                                             news=i["news"], cuts=[tuple(x) for x in i["cuts"]], ad_end=i["ad_end"])
        same = (why == e["why"] and conf == e["conf"] and
                ((land is None and e["landing"] is None) or (land is not None and e["landing"] is not None
                                                             and abs(land - e["landing"]) < 1e-9)))
        if not same:
            errs.append("land_v2 %s: %s ≠ %s" % (lc["boundary"], (land, why, conf), (e["landing"], e["why"], e["conf"])))
        nb = lc.get("expected_no_black")
        if nb is not None:                 # wariant uproszczony „bez czerni” (03, §5): black = []
            l2, _, why2, conf2 = ad.land_v2([tuple(x) for x in i["keyframes"]], i["enter"], i["exit"],
                                            [tuple(x) for x in i["silence"]], [], news=i["news"],
                                            cuts=[tuple(x) for x in i["cuts"]], ad_end=i["ad_end"])
            if not (why2 == nb["why"] and conf2 == nb["conf"] and ((l2 is None and nb["landing"] is None) or
                                                                   (l2 is not None and abs(l2 - nb["landing"]) < 1e-9))):
                errs.append("land_v2 bez czerni %s: %s ≠ %s" % (lc["boundary"], (l2, why2), (nb["landing"], nb["why"])))
    for par in (4, 6, 8):
        exp = fx["expected"]["par%d" % par]
        if final is not None or "par%d" % par not in fx["planners"]:
            if exp["state"] != "samo P" or exp["landing"] != 0.0:
                errs.append("par%d: bez planera oczekiwano „samo P”, zapis %s" % (par, exp["state"]))
            continue
        try:
            pl, logs, spec, extra, switched = replay(fx, par)
        except KeyError as e:
            errs.append("par%d: %s" % (par, e))
            continue
        rec = fx["planners"]["par%d" % par]
        for k, (mine, theirs) in enumerate(zip(logs, rec)):
            if mine["waves"] != theirs["waves"]:
                errs.append("par%d planer %d: fale %s ≠ %s" % (par, k, mine["waves"], theirs["waves"]))
            if mine["spec"] != [s["picked"] for s in theirs["spec"]]:
                errs.append("par%d planer %d: na zapas %s ≠ %s" % (par, k, mine["spec"], [s["picked"] for s in theirs["spec"]]))
        if len(logs) != len(rec):
            errs.append("par%d: liczba planerów %d ≠ %d" % (par, len(logs), len(rec)))
        b, state, why = pl.result
        rounds = pl.rounds + extra
        if state != exp["state"] or rounds != exp["rounds"] or switched != exp.get("corner_switch", False):
            errs.append("par%d: (stan, rundy, narożna) %s ≠ %s" % (par, (state, rounds, switched),
                                                                   (exp["state"], exp["rounds"], exp.get("corner_switch"))))
        if {str(i): r for i, r in spec.items()} != exp.get("spec", {}):
            errs.append("par%d: zapas %s ≠ %s" % (par, spec, exp.get("spec")))
        if b is None:
            land, conf = 0.0, "HIGH"
        else:
            lc = [x for x in fx["land_calls"] if x["boundary"] == list(pl.boundary)]
            if not lc:
                errs.append("par%d: brak danych granicy %s" % (par, pl.boundary))
                continue
            e = lc[-1 if switched else 0]["expected"]
            land = round(e["landing"], 1) if e["landing"] is not None else round(fx["grid"][b] - 2.0, 1)
            weak = switched or mask != "ciepła 30"
            conf = "LOW" if (pl.confidence == "LOW" or e["conf"] == "LOW" or weak) else "HIGH"
        if abs(land - exp["landing"]) > 0.051 or conf != exp["confidence"]:
            errs.append("par%d: (lądowanie, pewność) %s ≠ %s" % (par, (land, conf), (exp["landing"], exp["confidence"])))
    if verbose and errs:
        print(fx["id"], *errs, sep="\n  ")
    return errs


def main():
    d = next((x for x in sys.argv[1:] if not x.startswith("-")), os.path.join(HERE, "..", "fixtures", "programmes"))
    files = sorted(glob.glob(os.path.join(d, "*.json")))
    bad = 0
    for fpath in files:
        fx = json.load(open(fpath))
        errs = check(fx, "-v" in sys.argv)
        bad += bool(errs)
        if errs and "-v" not in sys.argv:
            print("%s: %d różnic (pierwsza: %s)" % (fx["id"], len(errs), errs[0]))
    print("programów %d, zgodnych %d, z różnicami %d" % (len(files), len(files) - bad, bad))
    return 1 if bad or not files else 0


if __name__ == "__main__":
    sys.exit(main())
