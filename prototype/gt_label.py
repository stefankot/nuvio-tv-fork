#!/usr/bin/env python3
"""Zapis jednej etykiety prawdy do ground_truth_holdout2.json (klucz „kanał|start EPG UTC”).
Użycie: gt_label.py "PL: TVN|2026-12-03 10:30" START|null "rodzaj" "opis" [--expect "samo P"] [--uncertain S]"""
import argparse, json, os
ap = argparse.ArgumentParser()
ap.add_argument("key"); ap.add_argument("start"); ap.add_argument("kind"); ap.add_argument("note")
ap.add_argument("--expect"); ap.add_argument("--uncertain", type=float, help="niepewność startu ± s")
ap.add_argument("--ok-from", type=float, help="łagodnie: lądowanie od tej chwili (np. początek planszy 'za chwilę') też bez utraty treści")
ap.add_argument("--file", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "ground_truth_holdout2.json"))
a = ap.parse_args()
d = json.load(open(a.file)) if os.path.exists(a.file) else {}
e = {"start": None if a.start == "null" else float(a.start), "kind": a.kind, "note": a.note}
if a.expect:
    e["expect"] = a.expect
if a.ok_from is not None:
    e["ok_from"] = a.ok_from
if a.uncertain is not None:
    e["uncertain_s"] = a.uncertain
d[a.key] = e
json.dump(d, open(a.file, "w"), ensure_ascii=False, indent=1)
print(len(d), "etykiet;", a.key, e)
