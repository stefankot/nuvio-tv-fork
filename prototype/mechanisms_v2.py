#!/usr/bin/env python3
"""Wpływ poszczególnych mechanizmów v2 (#1–#6) na wynik: programy, w których mechanizm zadziałał (par 6),
v1 vs v2 na tych samych programach. Wejście: plik oceny eval_v2.py --json i katalog wyników v2.

Użycie: mechanisms_v2.py OCENA.json KATALOG_V2 [--md plik]
"""
import argparse, json, os, re


def tag(key):
    ch, epg = key.split("|")
    return re.sub(r"[^\w-]+", "_", ch).strip("_") + "_" + epg.replace("-", "").replace(" ", "_").replace(":", "") + "Z"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ocena")
    ap.add_argument("v2dir")
    ap.add_argument("--md")
    a = ap.parse_args()
    d = json.load(open(a.ocena))
    groups = {}
    for p in d["programs"]:
        w = json.load(open(os.path.join(a.v2dir, tag(p["key"]), "wyniki_v2.json")))
        prof, r = w["profile"], w["variants"]["par6"]
        bd = r.get("boundary") or {}
        cw = r.get("conf_why") or ""
        m = []
        if prof.get("mask", "").startswith("narożna") or r.get("corner_switch"):
            m.append("#1 maska narożna")
        if r.get("flicker"):
            m.append("#1 bramka migotania")
        m.append("#2 profil " + prof["name"])
        if prof.get("bumpers"):
            m.append("#2 kanał ma plansze w pamięci")
        if bd.get("board_ends"):
            m.append("#2 koniec planszy AD_END w granicy")
        if r.get("promo_skipped"):
            m.append("#2 PROMO: odrzucona pierwsza granica")
        if "PROMO: po odrzuceniu" in cw:
            m.append("#2 PROMO: powrót do pierwszej granicy (LOW)")
        if prof.get("news") in (True, "True"):   # w części wyników zapisane jako tekst
            m.append("#3 lądowanie NEWS_BAR")
        if bd and not bd.get("stage2"):
            m.append("#4 granica bez etapu 2 (tylko a…b)")
        if r.get("extended"):
            m.append("#5 okno przedłużone do +900 s")
        if "krótki blok" in cw:
            m.append("#6 krótki blok 10–15 s jako LOW")
        m.append("#6 pewność " + (r.get("confidence") or "–"))
        for k in m:
            x = groups.setdefault(k, [0, 0, 0, 0, 0])
            x[0] += 1
            x[1] += bool(p["v1_6"]["strict"])
            x[2] += bool(p["v2_6"]["strict"])
            x[3] += bool(p["v1_6"]["harm"])
            x[4] += bool(p["v2_6"]["harm"])
    L = ["| mechanizm (par 6) | programów | v1 ścisła | v2 ścisła | v1 szkodliwe | v2 szkodliwe |",
         "|---|---|---|---|---|---|"]
    for k in sorted(groups):
        n, o1, o2, h1, h2 = groups[k]
        L.append("| %s | %d | %d | %d | %d | %d |" % (k, n, o1, o2, h1, h2))
    txt = "\n".join(L) + "\n"
    print(txt)
    if a.md:
        open(a.md, "w").write(txt)


if __name__ == "__main__":
    main()
