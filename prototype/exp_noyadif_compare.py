#!/usr/bin/env python3
"""Doświadczenie 2 analizy: dekodowanie klatek bez yadif (exp_noyadif/, jedyna zmiana: VF_KEY bez yadif) kontra
zamrożony kod (frozen_holdout2/, z yadif) na losowej próbce 24 programów holdout 2 (exp_noyadif_selection.json,
ziarno „2026:noyadif”). Wariant par6. Skuteczność względem ground_truth_holdout2.json, czas dekodowania klatki
z probe_cost.avg_decode_s.

Użycie: exp_noyadif_compare.py [--md wynik.md]"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv, _argv = sys.argv[:1], sys.argv
import eval_holdout2 as ev  # noqa: E402
sys.argv = _argv

ap = argparse.ArgumentParser()
ap.add_argument("--md")
a = ap.parse_args()
sel = json.load(open(os.path.join(HERE, "exp_noyadif_selection.json")))
gt = json.load(open(os.path.join(HERE, "ground_truth_holdout2.json")))
lines = []
P = lambda s="": (lines.append(s), print(s))
P("| program | prawda | z yadif: ląd | bez yadif: ląd | z yadif | bez yadif | dekod. z / bez [ms] |")
P("|---|---|---|---|---|---|---|")
tot = {"y": 0, "n": 0, "same": 0, "cnt": 0, "dy": [], "dn": []}
for p in sel:
    key = "%s|%s" % (p["channel"], p["epg_start_utc"])
    t = ev.tag(p["channel"], p["epg_start_utc"])
    fy = os.path.join(HERE, "out_holdout2", t, "wyniki.json")
    fn = os.path.join(HERE, "out_noyadif", t, "wyniki.json")
    if not (os.path.exists(fy) and os.path.exists(fn)):
        P("| %s | brak wyniku | | | | | |" % key)
        continue
    wy, wn = json.load(open(fy)), json.load(open(fn))
    vy, vn = wy["variants"]["warm/ncc/mainbest"], wn["variants"]["warm/ncc/mainbest"]
    g = gt[key]
    sy, _, ky, _ = ev.judge(g, vy["landing"], vy["state"])
    sn, _, kn, _ = ev.judge(g, vn["landing"], vn["state"])
    dy, dn = wy["probe_cost"]["avg_decode_s"], wn["probe_cost"]["avg_decode_s"]
    tot["y"] += sy
    tot["n"] += sn
    tot["cnt"] += 1
    tot["same"] += vy["landing"] == vn["landing"] and vy["state"] == vn["state"]
    if dy and dn:
        tot["dy"].append(dy)
        tot["dn"].append(dn)
    P("| %s | %s | %s (%s) | %s (%s) | %s | %s | %s / %s |" % (
        key, g["start"], vy["landing"], vy["state"], vn["landing"], vn["state"], "ok" if sy else ky, "ok" if sn else kn,
        round(1000 * dy) if dy else "–", round(1000 * dn) if dn else "–"))
P()
n = tot["cnt"]
P("Z yadif: %d/%d poprawnie; bez yadif: %d/%d; ten sam wynik (lądowanie i stan): %d/%d." % (tot["y"], n, tot["n"], n,
                                                                                          tot["same"], n))
if tot["dy"]:
    P("Średni czas dekodowania klatki (z próbek pobranych w danym przebiegu): z yadif %.0f ms, bez yadif %.0f ms." % (
        1000 * sum(tot["dy"]) / len(tot["dy"]), 1000 * sum(tot["dn"]) / len(tot["dn"])))
if a.md:
    open(a.md, "w").write("\n".join(lines) + "\n")
