#!/usr/bin/env python3
"""Ocena AdSkip v2 względem v1 na zbiorze z prawdą (holdout 2 = zbiór deweloperski, holdout 3 = sprawdzający).

v1: wyniki zamrożonego detektora (<v1>/<tag>/wyniki.json, wariant par6/par4/par8, czas z eval_holdout2.replay_time).
v2: <v2>/<tag>/wyniki_v2.json (adprobe_v2.py), czas z modelu replay.py (opcjonalnie --bandwidth).
Metryki jak w eval_holdout2.py (ścisła −5…+2 s; „samo P” bez przewijania), a dodatkowo:
  * szkodliwe = lądowanie > 0,5 s i > start + 2 s (widz traci początek programu),
  * pewność v2 (#6): „auto” = przewijamy tylko HIGH, LOW → przycisk „Pomiń reklamy →” (bez skutku, dopóki widz
    nie kliknie): poprawne auto, szkodliwe auto; LOW poprawne (przycisk we właściwym miejscu) osobno,
  * podział: licencja (KRRiT / zagraniczna), profil v2, przyczyna błędu v1 (holdout2_causes, tylko holdout 2).

Użycie: eval_v2.py --selection holdout2_selection.json --gt ground_truth_holdout2.json --v1 out_holdout2 --v2 out_v2_h2
          [--bandwidth 50] [--md wynik.md] [--json wynik.json]
"""
import argparse, collections, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import replay as rp  # noqa: E402
from eval_holdout2 import tag, wilson, judge, replay_time, ROUND, outside  # noqa: E402

FOREIGN = {"PL: AXN", "PL: Comedy Сentral HD", "PL: Discovery HD", "PL: TLC HD", "PL: Eurosport 1 HD",
           "PL: Animal Planet HD", "PL: Investigation Discovery HD", "PL: AXN White", "PL: Eurosport 2 HD"}
V1KEY = {6: "warm/ncc/mainbest", 4: "par4:warm/ncc/mainbest", 8: "par8:warm/ncc/mainbest"}


def v2_time(r, seg_s):
    """Czas v2 z zapisanych rund i etapów pełnych fragmentów (model replay.py, łącze rp.BANDWIDTH)."""
    par = r["par"]
    if "stages" not in r:
        return round(r["rounds"] * ROUND[par], 2)
    spec = {int(k): v for k, v in (r.get("spec") or {}).items()}
    per = collections.Counter(spec.values())
    st1, st2 = set(r["boundary"]["stage1"]), set(r["boundary"]["stage2"])
    spec_r = [[(spec[i], per[spec[i]]) for i in st1 & set(spec)], [(spec[i], per[spec[i]]) for i in st2 & set(spec)]]
    return round(rp.est_time(r["rounds"], ROUND[par], par, r["stages"], spec_r, seg_s), 2)


def harmful(g, land, state):
    return land is not None and land > 0.5 and land > g["start"] + 2.0 and not (state or "").startswith("samo P")


def pct(k, n):
    return "%d/%d (%.1f %%)" % (k, n, 100.0 * k / n) if n else "0/0"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selection", required=True)
    ap.add_argument("--gt", required=True)
    ap.add_argument("--v1")
    ap.add_argument("--v2", required=True)
    ap.add_argument("--bandwidth", type=float)
    ap.add_argument("--md")
    ap.add_argument("--json")
    ap.add_argument("--causes", action="store_true", help="podział według przyczyn błędów v1 (holdout 2)")
    a = ap.parse_args()
    rp.FULL_MODEL, rp.BANDWIDTH = "measured", a.bandwidth
    sel = json.load(open(os.path.join(HERE, a.selection)))
    gt = json.load(open(os.path.join(HERE, a.gt)))
    CAUSE = {}
    if a.causes:
        from holdout2_causes import CAUSE
    lines = []
    P = lambda s="": (lines.append(s), print(s))
    recs, missing = [], []
    for p in sel:
        key = "%s|%s" % (p["channel"], p["epg_start_utc"])
        t = tag(p["channel"], p["epg_start_utc"])
        f2 = os.path.join(HERE, a.v2, t, "wyniki_v2.json")
        f1 = os.path.join(HERE, a.v1, t, "wyniki.json") if a.v1 else None
        if key not in gt or not os.path.exists(f2) or (f1 and not os.path.exists(f1)):
            missing.append(key)
            continue
        g = gt[key]
        w2 = json.load(open(f2))
        rec = {"key": key, "p": p, "g": g, "lic": "zagraniczna" if p["channel"] in FOREIGN else "KRRiT",
               "cause": CAUSE.get(key, "")[:1] or "-", "profile": w2["profile"]["name"]}
        for par in (6, 4, 8):
            r = w2["variants"]["par%d" % par]
            s, l, kind, err = judge(g, r["landing"], r["state"])
            low = r.get("confidence") == "LOW"
            auto_land = 0.0 if low else r["landing"]
            auto_state = "samo P (LOW → przycisk)" if low else r["state"]
            sa, _, kinda, _ = judge(g, auto_land, auto_state)
            rec["v2_%d" % par] = {"strict": s, "lenient": l, "kind": kind, "err": err, "land": r["landing"],
                                  "state": r["state"], "conf": r.get("confidence"), "low": low,
                                  "harm": harmful(g, r["landing"], r["state"]), "auto_ok": sa,
                                  "auto_harm": (not low) and harmful(g, r["landing"], r["state"]),
                                  "t": v2_time(r, w2["segment_s"]), "rounds": r["rounds"],
                                  "full": r.get("full_segments", 0), "why": r.get("why"),
                                  "conf_why": r.get("conf_why", ""), "extended": r.get("extended"),
                                  "flicker": r.get("flicker"), "promo_skipped": r.get("promo_skipped"),
                                  "land_why": (r.get("boundary") or {}).get("why")}
            if f1:
                w1 = json.load(open(f1))
                v = w1["variants"][V1KEY[par]]
                s1, l1, k1, e1 = judge(g, v["landing"], v["state"])
                _, t1, _, _ = replay_time(w1, v, par, ROUND[par])
                rec["v1_%d" % par] = {"strict": s1, "lenient": l1, "kind": k1, "err": e1, "land": v["landing"],
                                      "state": v["state"], "harm": harmful(g, v["landing"], v["state"]), "t": t1,
                                      "full": (v.get("boundary") or {}).get("full_segments", 0)}
        recs.append(rec)
    n = len(recs)
    bw = ("łącze %g Mb/s" % a.bandwidth) if a.bandwidth else "bez ograniczenia łącza (pomiar z chmury)"
    P("## v2 vs v1: %d programów (%s)" % (n, bw))
    if missing:
        P()
        P("Poza oceną (brak wyniku albo etykiety): %s" % ", ".join(missing))
    P()

    def stats(rs, k):
        nn = len(rs)
        ks = sum(r[k]["strict"] for r in rs)
        kl = sum(r[k]["lenient"] for r in rs)
        hm = sum(r[k]["harm"] for r in rs)
        ts = sorted(r[k]["t"] for r in rs)
        med = (ts[nn // 2] if nn % 2 else (ts[nn // 2 - 1] + ts[nn // 2]) / 2) if nn else float("nan")
        p90 = ts[min(nn - 1, int(math.ceil(0.9 * nn)) - 1)] if nn else float("nan")
        return nn, ks, kl, hm, ts, med, p90

    P("| Wersja | n | ścisła | 95 % CI | łagodna | szkodliwe | czas śr. | mediana | p90 | ≤ 5 s | pełne fragm. śr. |")
    P("|---|---|---|---|---|---|---|---|---|---|---|")
    summary = {}
    for par in (6, 4, 8):
        for ver in ("v1", "v2"):
            k = "%s_%d" % (ver, par)
            if k not in recs[0]:
                continue
            nn, ks, kl, hm, ts, med, p90 = stats(recs, k)
            pp, lo, hi = wilson(ks, nn)
            full = sum(r[k]["full"] for r in recs) / nn
            P("| %s par%d | %d | %s | %.1f–%.1f %% | %s | %s | %.2f s | %.2f s | %.2f s | %d/%d | %.2f |" % (
                ver, par, nn, pct(ks, nn), 100 * lo, 100 * hi, pct(kl, nn), pct(hm, nn), sum(ts) / nn, med, p90,
                sum(t <= 5.0 for t in ts), nn, full))
            summary[k] = {"n": nn, "strict": ks, "lenient": kl, "harm": hm, "mean_t": round(sum(ts) / nn, 2),
                          "median_t": round(med, 2), "p90_t": round(p90, 2), "le5": sum(t <= 5.0 for t in ts),
                          "ci": [round(100 * lo, 1), round(100 * hi, 1)], "full_mean": round(full, 2)}
    P()
    P("### v2 par6: pewność HIGH/LOW (#6)")
    P()
    k = "v2_6"
    hi_ = [r for r in recs if not r[k]["low"]]
    lo_ = [r for r in recs if r[k]["low"]]
    auto_ok = sum(r[k]["auto_ok"] for r in recs)
    auto_harm = sum(r[k]["auto_harm"] for r in recs)
    P("- HIGH (przewija sam, z „Cofnij”): %d programów, poprawnie %s, szkodliwie %s" % (
        len(hi_), pct(sum(r[k]["strict"] for r in hi_), len(hi_)), pct(sum(r[k]["harm"] for r in hi_), len(hi_))))
    P("- LOW (przycisk „Pomiń reklamy →”): %d programów; przycisk prowadzi we właściwe miejsce w %s, w głąb programu w %s" % (
        len(lo_), pct(sum(r[k]["strict"] for r in lo_), len(lo_)), pct(sum(r[k]["harm"] for r in lo_), len(lo_))))
    P("- tryb „auto tylko HIGH” (LOW = bez przewijania): poprawnie %s, szkodliwie %s" % (pct(auto_ok, n), pct(auto_harm, n)))
    summary["v2_6_conf"] = {"high": len(hi_), "high_ok": sum(r[k]["strict"] for r in hi_),
                            "high_harm": sum(r[k]["harm"] for r in hi_), "low": len(lo_),
                            "low_ok": sum(r[k]["strict"] for r in lo_), "low_harm": sum(r[k]["harm"] for r in lo_),
                            "auto_ok": auto_ok, "auto_harm": auto_harm}
    P()

    def breakdown(title, fn):
        P("### par6 według: %s" % title)
        P()
        P("| %s | n | v1 ścisła | v2 ścisła | v1 szkodliwe | v2 szkodliwe | v1 czas | v2 czas |" % title)
        P("|---|---|---|---|---|---|---|---|")
        grp = collections.OrderedDict()
        for r in sorted(recs, key=lambda r: str(fn(r))):
            grp.setdefault(fn(r), []).append(r)
        for g, rs in grp.items():
            nn = len(rs)
            v1 = "v1_6" in rs[0]
            P("| %s | %d | %s | %s | %s | %d | %s | %.2f s |" % (
                g, nn, pct(sum(r["v1_6"]["strict"] for r in rs), nn) if v1 else "–",
                pct(sum(r["v2_6"]["strict"] for r in rs), nn), sum(r["v1_6"]["harm"] for r in rs) if v1 else "–",
                sum(r["v2_6"]["harm"] for r in rs),
                ("%.2f s" % (sum(r["v1_6"]["t"] for r in rs) / nn)) if v1 else "–", sum(r["v2_6"]["t"] for r in rs) / nn))
        P()
    breakdown("licencja", lambda r: r["lic"])
    breakdown("profil v2", lambda r: r["profile"])
    breakdown("typ kanału", lambda r: r["p"]["channel_type"])
    breakdown("pora", lambda r: r["p"]["slot"])
    if a.causes:
        breakdown("przyczyna błędu v1 (− = v1 poprawnie)", lambda r: r["cause"])
    if "v1_6" in recs[0]:
        P("### Zmiany wyniku v1 → v2 (par6)")
        P()
        P("| program | prawda | v1 ląd | v1 wynik | v2 ląd | v2 wynik | v2 pewność | v2 profil | uwagi v2 |")
        P("|---|---|---|---|---|---|---|---|---|")
        for r in recs:
            x, y = r["v1_6"], r["v2_6"]
            if x["strict"] != y["strict"] or x["harm"] != y["harm"] or abs((x["land"] or 0) - (y["land"] or 0)) > 0.05:
                note = "; ".join(s for s in (y["land_why"] or y["why"], y["conf_why"],
                                             "okno +900" if y["extended"] else "", "migotanie" if y["flicker"] else "",
                                             ("zapowiedzi pominięte %s" % y["promo_skipped"]) if y["promo_skipped"] else "") if s)
                P("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    r["key"].replace("PL: ", ""), r["g"]["start"], x["land"], x["kind"], y["land"], y["kind"],
                    y["conf"], r["profile"], note))
        P()
    P("### v2 par6: programy z błędem")
    P()
    P("| program | prawda | v2 ląd | stan | wynik | pewność | profil | uwagi |")
    P("|---|---|---|---|---|---|---|---|")
    for r in recs:
        y = r["v2_6"]
        if not y["strict"]:
            P("| %s | %s | %s | %s | %s | %s | %s | %s |" % (r["key"].replace("PL: ", ""), r["g"]["start"], y["land"], y["state"],
                                                        y["kind"], y["conf"], r["profile"], y["land_why"] or y["why"]))
    if a.md:
        open(a.md, "w").write("\n".join(lines) + "\n")
    if a.json:
        json.dump({"summary": summary, "missing": missing,
                   "programs": [{k: v for k, v in r.items() if k != "p"} | {"title": r["p"]["title"]} for r in recs]},
                  open(a.json, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
