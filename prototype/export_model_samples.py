#!/usr/bin/env python3
"""Próbki obrazowe dla portu na Kotlin: klatki (luma 384×216, PNG bez strat) + oczekiwane wyniki modelu maski.

Dla kilku programów holdoutu 3 (po fixtures/programmes/*.json z export_fixtures.py) zapisuje:
  frames/<indeks>.png        pierwsze klatki kluczowe fragmentów: ciepła 30, narożna 9 (gdy liczona), próbki planera par 6;
  kf/<fragment>_<k>.png      wszystkie klatki kluczowe pełnych fragmentów granicy (keyframes_all);
  mask_warm.png / mask_corner.png   oczekiwana maska (255 = maska);
  expected.json              model (składowe, główna, stabilne, zachowane klatki, wyniki wstępne, progi, wyniki uczące),
                             wynik score() każdej klatki, cięcia (hard_cuts), dHash i wektor środka (początek + suma |v|),
                             dopasowanie do pamięci plansz kanału (BumperLibrary.match, role AD_END) i końce plansz.
Opcjonalnie --decode DIR: pełne fragmenty TS granicy + wycięty początek (ts_cut) z oczekiwanym wynikiem ffmpeg
(klatki kluczowe, cisza, czerń, przesunięcie startu) – do sprawdzenia dekodowania na Androidzie (TS tylko w paczce ZIP,
nie w publicznym repozytorium).

Użycie: export_model_samples.py --fixtures ../handoff_nuvio/fixtures/programmes --frames-root out_holdout3 \\
          --memory pamiec_kanalow.json --out ../handoff_nuvio/fixtures/model_samples [--decode DIR] TAG [TAG ...]
"""
import argparse, json, os, re, shutil, sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import adskip_detect as ad  # noqa: E402
import adprobe_v2 as v2  # noqa: E402
import ts_cut  # noqa: E402


def png(g, path):
    Image.fromarray(np.asarray(g).astype(np.uint8), "L").save(path, optimize=True)


def model_expect(m, thr, ls):
    return {"summary": m.summary(), "kept": m.kept, "pre_scores": m.pre_scores, "learn_scores": [round(x, 6) for x in ls],
            "thresholds": {k: round(v, 6) for k, v in thr.items()}, "mask_px": int(m.mask.sum()),
            "active": [k for k, c in enumerate(m.comps) if any(c is x for x in m.active)],
            "usable": ad.mask_usable(m, thr), "news_bar": bool(ad.is_news_bar(m)), "flicker_static": bool(ad.flicker_static(m, ls))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixtures", required=True)
    ap.add_argument("--frames-root", required=True)
    ap.add_argument("--memory", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--decode")
    ap.add_argument("tags", nargs="+")
    a = ap.parse_args()
    for t in a.tags:
        fx = json.load(open(os.path.join(a.fixtures, t + ".json")))
        slug = re.sub(r"[^\w-]+", "_", fx["channel"]).strip("_")
        fdir = os.path.join(a.frames_root, slug + "_frames")
        out = os.path.join(a.out, t)
        shutil.rmtree(out, ignore_errors=True)
        os.makedirs(os.path.join(out, "frames"))
        os.makedirs(os.path.join(out, "kf"))
        keys = fx["frame_keys"]

        def luma(i):
            p = os.path.join(fdir, keys[str(i)] + ".npy")
            return np.load(p).astype(np.float32) if os.path.exists(p) else None

        par6 = fx["planners"].get("par6", [])
        asked = sorted({i for pl in par6 for i in pl["asked"]})
        corner_used = "corner" in fx["models"]
        idx = sorted(set(fx["warm_idx"]) | (set(fx["corner_idx"]) if corner_used else set()) | set(asked))
        L = {i: luma(i) for i in idx}
        for i, g in L.items():
            if g is not None:
                png(g, os.path.join(out, "frames", "%d.png" % i))
        warm_l = [L[i] for i in fx["warm_idx"] if L[i] is not None]
        wm = ad.ChannelModel(warm_l)
        wthr, wls = ad.model_thresholds(wm, warm_l)
        png(wm.mask.astype(np.uint8) * 255, os.path.join(out, "mask_warm.png"))
        exp = {"id": t, "channel": fx["channel"], "epg_start_utc": fx["epg_start_utc"], "W": ad.W, "H": ad.H,
               "warm": dict(model_expect(wm, wthr, wls), learn_idx=[i for i in fx["warm_idx"] if L[i] is not None]),
               "frame_scores_warm": {str(i): (None if L[i] is None else round(wm.score(L[i]), 6)) for i in idx}}
        cm = None
        if corner_used:
            cl = [L[i] for i in fx["corner_idx"] if L[i] is not None]
            cm = ad.corner_model(cl)
            cthr, cls = ad.model_thresholds(cm, cl)
            png(cm.mask.astype(np.uint8) * 255, os.path.join(out, "mask_corner.png"))
            exp["corner"] = dict(model_expect(cm, cthr, cls), learn_idx=[i for i in fx["corner_idx"] if L[i] is not None])
            exp["frame_scores_corner"] = {str(i): (None if L[i] is None else round(cm.score(L[i]), 6)) for i in idx}
        # granica (par 6): klatki kluczowe pełnych fragmentów, wynik modelu użytego przez planer, cięcia, plansze
        e6 = fx["expected"]["par6"]
        bd = e6.get("boundary")
        if bd:
            mdl = cm if e6.get("corner_switch") or fx["profile"]["mask"] != "ciepła 30" else wm
            S = None
            segs = json.load(open(os.path.join(a.frames_root, t, "segments.json")))
            S = segs["S"]
            lib, _, _, _ = v2.load_memory(a.memory, fx["channel"], S)
            rows, per_seg = [], {}
            for i in bd["used"]:
                ts = os.path.join(fdir, keys.get(str(i), "%d" % round(segs["segments"][i]["wall"] * 1000)) + "_full.ts")
                kf = ad.keyframes_all(ts)
                base = segs["segments"][i]["wall"] - S
                per_seg[i] = {"offset": round(base, 3), "keyframe_times": [round(x, 4) for x, _ in kf]}
                if a.decode:
                    per_seg[i]["silence"] = [[round(x, 4), round(y, 4)] for x, y in ad.silences(ts)]
                    per_seg[i]["black"] = [[round(x, 4), round(y, 4)] for x, y in ad.blacks(ts)]
                    per_seg[i]["start_shift"] = round(ad._start_time(ts), 4)
                for k, (tt, g) in enumerate(kf):
                    name = "%d_%02d.png" % (i, k)
                    png(g, os.path.join(out, "kf", name))
                    m = lib.match(g, roles={"AD_END"}) if lib.entries else None
                    v = ad.centre_vec(g)
                    rows.append({"file": "kf/" + name, "t": round(base + tt, 4), "score": round(mdl.score(g), 6),
                                 "dhash": "%016x" % ad.dhash(g), "centre_vec_head": [round(float(x), 6) for x in v[:8]],
                                 "centre_vec_l1": round(float(np.abs(v).sum()), 4),
                                 "ad_end_match": None if m is None else {"word": m["word"], "src": m["src"]}})
            rows.sort(key=lambda r: r["t"])
            frames = [(r["t"], np.asarray(Image.open(os.path.join(out, r["file"])), np.float32)) for r in rows]
            cuts = ad.hard_cuts(frames)
            ends = v2.board_ends([(r["t"], r["score"], g) for r, (_, g) in zip(rows, frames)], lib) if lib.entries else []
            exp["boundary"] = {"used_segments": bd["used"], "model": "corner" if mdl is cm else "warm",
                               "segments": per_seg, "keyframes": rows,
                               "hard_cuts": [[round(x, 4), round(c, 6)] for x, c in cuts],
                               "board_ends": [round(x, 4) for x in ends],
                               "bumper_library_entries": len(lib.entries),
                               "expected_landing": bd["landing"], "expected_why": bd["why"]}
            if a.decode:
                d = os.path.join(a.decode, t)
                os.makedirs(d, exist_ok=True)
                # fragment z największą liczbą zdarzeń ciszy/czerni (test dźwięku i czerni), przy remisie – ostatni (b)
                i0 = max(bd["used"], key=lambda i: (len(per_seg[i]["silence"]) + len(per_seg[i]["black"]), i))
                ts = os.path.join(fdir, keys.get(str(i0), "%d" % round(segs["segments"][i0]["wall"] * 1000)) + "_full.ts")
                shutil.copy2(ts, os.path.join(d, "segment_%d_full.ts" % i0))
                data = open(ts, "rb").read()
                n = ts_cut.cut_length(data)
                cut = data[:n] if n else data[:700_000]
                open(os.path.join(d, "segment_%d_cut.ts" % i0), "wb").write(cut)
                g = ad.luma_keyframe(os.path.join(d, "segment_%d_cut.ts" % i0))
                if g is not None:
                    png(g, os.path.join(d, "segment_%d_cut_luma.png" % i0))
                json.dump({"full": "segment_%d_full.ts" % i0, "cut": "segment_%d_cut.ts" % i0,
                           "cut_bytes": len(cut), "full_bytes": len(data), "cut_decodes": g is not None,
                           "cut_luma": "segment_%d_cut_luma.png" % i0 if g is not None else None,
                           "analysis": per_seg[i0],
                           "note": "luma z ffmpeg: -skip_frame nokey, select I, scale=384:216:flags=area, format=gray; "
                                   "cisza silencedetect n=-45dB d=0.2; czerń scale=192:108,blackdetect d=0.04 pic_th=0.92 "
                                   "pix_th=0.10; czasy względem pierwszej klatki kluczowej (start_shift odjęte)"},
                          open(os.path.join(d, "expected.json"), "w"), ensure_ascii=False, indent=1)
        json.dump(exp, open(os.path.join(out, "expected.json"), "w"), ensure_ascii=False, indent=1,
                  default=lambda o: o.item() if hasattr(o, "item") else str(o))
        n_png = sum(len(fs) for _, _, fs in os.walk(out))
        print(t, "plików", n_png)


if __name__ == "__main__":
    main()
