#!/usr/bin/env python3
"""Programy, w których v2 różni się od v1 (par 6): czy to samo przejście (seg_b), a inne lądowanie,
czy inne / nowe / brak przejścia; + lepiej, − gorzej, = bez zmiany oceny.

Lepiej = v2 ściśle dobrze, a v1 nie, albo v1 szkodził, a v2 nie; gorzej odwrotnie.
Użycie: roznice_v1_v2.py OCENA.json KATALOG_V1 KATALOG_V2 (OCENA z eval_v2.py --json)
"""
import json, os, re, sys
from collections import Counter


def tag(key):
    ch, epg = key.split("|")
    return re.sub(r"[^\w-]+", "_", ch).strip("_") + "_" + epg.replace("-", "").replace(" ", "_").replace(":", "") + "Z"


def main():
    ocena, v1dir, v2dir = sys.argv[1:4]
    d = json.load(open(ocena))
    C, rows = Counter(), []
    for p in d["programs"]:
        a, b = p["v1_6"], p["v2_6"]
        if a["strict"] == b["strict"] and a["harm"] == b["harm"] and abs((a["land"] or 0) - (b["land"] or 0)) < 0.6:
            continue
        t = tag(p["key"])
        w1 = json.load(open(os.path.join(v1dir, t, "wyniki.json")))["variants"]["warm/ncc/mainbest"]
        w2 = json.load(open(os.path.join(v2dir, t, "wyniki_v2.json")))["variants"]["par6"]
        sb1, sb2 = w1.get("seg_b"), w2.get("seg_b")
        if sb1 == sb2 and sb1 is not None:
            cause = "to samo przejście, inne lądowanie"
        elif sb2 is None and sb1 is not None:
            cause = "v2 bez przejścia"
        elif sb1 is None and sb2 is not None:
            cause = "v2 nowe przejście"
        else:
            cause = "inne przejście"
        better = (b["strict"] and not a["strict"]) or (a["harm"] and not b["harm"])
        worse = (a["strict"] and not b["strict"]) or (b["harm"] and not a["harm"])
        mark = "+" if better and not worse else "-" if worse and not better else "="
        C[(cause, mark)] += 1
        bd1, bd2 = w1.get("boundary") or {}, w2.get("boundary") or {}
        rows.append((mark, cause, p["key"].replace("PL: ", ""), p["g"]["start"], a["land"], a["kind"], b["land"],
                     b["kind"], b.get("conf"), p["profile"], bd1.get("used"), bd1.get("why"), bd2.get("used"),
                     bd2.get("why")))
    for r in sorted(rows):
        print(" | ".join(str(x) for x in r))
    print()
    for k, v in sorted(C.items()):
        print("%-36s %s %d" % (k[0], k[1], v))


if __name__ == "__main__":
    main()
