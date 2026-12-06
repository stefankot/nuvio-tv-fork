#!/usr/bin/env python3
"""Pamięć kanałów v2 z programów zbioru deweloperskiego (holdout 2): plansze (bumpery) z OCR i flaga PROMO.

Odpowiednik nauki w tle w aplikacji. Dla każdego programu kanału (wyniki v1: okno −180…+480 s z wynikami
klatek, ocr.json z bumper_ocr.py, klatki .npy i pełne fragmenty z pamięci kanału):
  * przejście R→P (≥ 3 fragmenty R, potem ≥ 80 % P przez ~60 s) i czy w +60…+150 s za nim jest drugi
    blok R (≥ 2 sąsiednie fragmenty) → głos za PROMO_WITH_LOGO,
  * klatki z napisem ze słownika (REKLAMA, OGŁOSZENIE NADAWCY, …, ZA CHWILĘ) → plansza: dHash + wektor
    środka + rola z otoczenia (logo stabilne ≥ 60 s po planszy → AD_END; logo spada → AD_START;
    ZA CHWILĘ / PROMOCJA → PROMO_END).
Ocena programu używa tylko wpisów z INNYCH programów kanału (adprobe_v2.load_memory pomija okno ±3 h).
Prawda (ground truth) NIE jest tu używana.

Odsetek klatek uczących z logo (profil ALWAYS_ON_LOGO) – z wyników v2 bez pamięci (--v2-results).

Użycie: bumper_memory.py --selection holdout2_selection.json --results out_holdout2 --out pamiec_kanalow.json
          [--v2-results out_v2_h2_nomem]
"""
import argparse, datetime as dt, json, os, re, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import adskip_detect as ad  # noqa: E402


def tag(ch, epg):
    return re.sub(r"[^\w-]+", "_", ch).strip("_") + "_" + epg.replace("-", "").replace(" ", "_").replace(":", "") + "Z"


def first_r2p(L, offs):
    for b in range(3, len(L)):
        if L[b] and not any(L[b - 3:b]):
            after = L[b:b + 10]
            if len(after) >= 8 and sum(after) >= 0.8 * len(after):
                return b
    return None


def logo_after(L, j):
    nxt = L[j + 1:j + 10]
    if len(nxt) >= 5 and sum(nxt) >= 0.8 * len(nxt):
        return True
    if sum(not x for x in L[j + 1:j + 4]) >= 2:
        return False
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selection", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--v2-results", help="wyniki v2 bez pamięci (…/<tag>/wyniki_v2.json): odsetek klatek z logo programu")
    a = ap.parse_args()
    sel = json.load(open(a.selection))
    mem = {}
    stats = []
    for p in sel:
        slug = re.sub(r"[^\w-]+", "_", p["channel"]).strip("_")
        fd = os.path.join(a.results, slug + "_frames")
        f = os.path.join(a.results, tag(p["channel"], p["epg_start_utc"]), "wyniki.json")
        if not os.path.exists(f):
            continue
        w = json.load(open(f))
        thr = w["variants"]["warm/ncc/mainbest"]["thr"]
        win = w["window"]
        scores = [r["score"] for r in win]
        L = ad.hysteresis(scores, thr["enter"], thr["exit"])
        offs = [r["off"] for r in win]
        b = first_r2p(L, offs)
        second = None
        if b is not None:
            second = any(offs[b] + 60 <= offs[j] <= offs[b] + 150 and not L[j] and not L[j + 1]
                         for j in range(len(L) - 1))
        ocr = json.load(open(os.path.join(fd, "ocr.json"))) if os.path.exists(os.path.join(fd, "ocr.json")) else {}
        bumpers = []
        kidx = {r["key"]: j for j, r in enumerate(win)}
        full_kf = {}
        for k, text in ocr.items():
            word = ad.bumper_word(text)
            if not word:
                continue
            base = k.split("_full@")[0]
            if base not in kidx:
                continue
            j = kidx[base]
            la = logo_after(L, j)
            role = ad.bumper_role(word, None, la)
            if role is None:
                continue
            if "_full@" in k:
                ts = os.path.join(fd, base + "_full.ts")
                if ts not in full_kf:
                    full_kf[ts] = ad.keyframes_all(ts) if os.path.exists(ts) else []
                t = float(k.split("@")[1])
                kfs = full_kf[ts]
                if not kfs:
                    continue
                g = min(kfs, key=lambda x: abs(x[0] - t))[1]
                off = offs[j] + t
            else:
                npy = os.path.join(fd, base + ".npy")
                if not os.path.exists(npy):
                    continue
                g = np.load(npy).astype(np.float32)
                off = offs[j]
            bumpers.append({"hash": str(ad.dhash(g)), "vec": [round(float(x), 4) for x in ad.centre_vec(g)],
                            "role": role, "word": word, "src": k, "off": round(off, 1), "text": text[:60]})
        S = dt.datetime.strptime(p["epg_start_utc"], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()
        frac = None
        if a.v2_results:
            f2 = os.path.join(a.v2_results, tag(p["channel"], p["epg_start_utc"]), "wyniki_v2.json")
            if os.path.exists(f2):
                frac = json.load(open(f2))["profile"].get("always_frac")
        mem.setdefault(p["channel"], {"programmes": []})["programmes"].append(
            {"tag": tag(p["channel"], p["epg_start_utc"]), "S": S, "r2p": None if b is None else offs[b],
             "second_r": second, "always_frac": frac, "bumpers": bumpers})
        stats.append((p["channel"], p["epg_start_utc"], None if b is None else offs[b], second,
                      sorted({(x["word"], x["role"]) for x in bumpers})))
    json.dump(mem, open(a.out, "w"), ensure_ascii=False)
    for s in stats:
        print("%-24s %s R→P %-7s drugi R %-5s plansze %s" % (s[0].replace("PL: ", ""), s[1][5:], s[2], s[3], s[4]))


if __name__ == "__main__":
    main()
