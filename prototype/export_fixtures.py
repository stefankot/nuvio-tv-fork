#!/usr/bin/env python3
"""Złote dane testowe (fixtures) dla portu AdSkip v2.1 na Kotlin (Nuvio): offline powtórka adprobe_v2.py.

Dla każdego programu holdoutu 3 (pamięć klatek + segments.json bez adresów) uruchamia adprobe_v2.main() bez
sieci (lista fragmentów z segments.json, klatki .npy i pełne fragmenty _full.ts z pamięci) i nagrywa:
  * siatkę fragmentów (grid: początki fragmentów względem startu z EPG, s), zestawy klatek (ciepła 30, narożna 9),
  * model maski: podsumowanie, progi, wyniki klatek uczących, decyzję profilu (NEWS_BAR / ALWAYS_ON / PROMO / migotanie),
  * wyniki klatek (score) dla KAŻDEGO fragmentu okna −180…+900 s (maska ciepła i, gdy liczona, narożna),
  * planer dla par 4/6/8: kolejne fale (indeksy), zamówienia „na zapas”, wynik, granica (a, b), pewność, rundy,
  * granicę: dokładne wejścia land_v2 (klatki kluczowe [czas, wynik], cisza, czerń, cięcia, końce plansz,
    NEWS_BAR, progi) i jej wynik,
  * oczekiwany wynik końcowy (jak w wyniki_v2.json) i prawdę (ground truth) do testów akceptacyjnych.
Wynik powtórki jest porównywany z zapisanym przebiegiem v2.1 (--ref); różnice trafiają do raportu.

Użycie: export_fixtures.py --selection holdout3_selection.json --frames-root out_holdout3 --ref out_v21_h3 \\
          --memory pamiec_kanalow.json --gt ground_truth_holdout3.json --out ../handoff_nuvio/fixtures/programmes [--jobs 4]
Żadnych adresów ani tokenów: lista z segments.json ma tylko czasy, długości i klucze klatek.
"""
import argparse, concurrent.futures as cf, json, os, re, sys, tempfile, traceback

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))


def tag(ch, epg):
    return re.sub(r"[^\w-]+", "_", ch).strip("_") + "_" + epg.replace("-", "").replace(" ", "_").replace(":", "") + "Z"


def f(x, nd=6):
    return None if x is None else round(float(x), nd)


def one(p, a):
    """Powtórka jednego programu w osobnym procesie (łatki modułów są globalne)."""
    import adskip_detect as ad
    import adprobe
    import adprobe_v2 as v2

    t = tag(p["channel"], p["epg_start_utc"])
    seg_file = os.path.join(a.frames_root, t, "segments.json")
    sj = json.load(open(seg_file))
    S = sj["S"]
    segs = [{"url": "offline://" + s["key"], "dur": s["dur"], "wall": s["wall"]} for s in sj["segments"]]
    frames_dir = os.path.join(a.frames_root, re.sub(r"[^\w-]+", "_", p["channel"]).strip("_") + "_frames")
    net = []

    def no_net(url, *args, **kw):
        net.append(url.split("//", 1)[-1][:20])
        raise IOError("offline")

    adprobe.channels = lambda m3u: {p["channel"]: "offline://live?x=1"}
    adprobe.media = lambda url: [dict(s) for s in segs]
    adprobe.get = no_net

    rec = {"planners": [], "models": [], "land": [], "cur": None}
    # oryginały raz na proces (proces robi kilka programów po kolei; łatki nie mogą się zagnieżdżać)
    orig = ad.__dict__.setdefault("_orig", {"planner": ad.StartPlanner, "model": ad.ChannelModel, "land": ad.land_v2,
                                            "rb": v2.run_boundary})
    Real = orig["planner"]

    class RecPlanner(Real):
        def __init__(self, grid, enter, exit_, **kw):
            super().__init__(grid, enter, exit_, **kw)
            self._log = {"par": kw.get("par"), "enter": enter, "exit": exit_,
                         "kwargs": {k: v for k, v in kw.items() if k != "par"}, "waves": [], "spec": []}
            rec["planners"].append(self)

        def next_wave(self):
            w = super().next_wave()
            self._log["waves"].append(list(w))
            return w

        def speculative_boundary(self, free_slots, already_fetched=(), max_gap=3):
            r = super().speculative_boundary(free_slots, already_fetched, max_gap)
            self._log["spec"].append({"after_wave": len(self._log["waves"]), "free_slots": free_slots,
                                      "already": sorted(already_fetched), "picked": list(r)})
            return r

    RealModel = orig["model"]

    class RecModel(RealModel):
        def __init__(self, lumas, **kw):
            super().__init__(lumas, **kw)
            rec["models"].append(("corner" if kw.get("region") is not None else "warm", self))

    real_land = orig["land"]

    def rec_land(keyframes, enter, exit_, silence=(), black=(), news=False, cuts=(), ad_end=(), **kw):
        out = real_land(keyframes, enter, exit_, silence, black, news=news, cuts=cuts, ad_end=ad_end, **kw)
        rec["land"].append({"boundary": rec["cur"], "inputs": {
            "keyframes": [[float(x), float(y)] for x, y in keyframes], "enter": float(enter), "exit": float(exit_),
            "silence": [[float(x), float(y)] for x, y in silence], "black": [[float(x), float(y)] for x, y in black],
            "news": bool(news), "cuts": [[float(x), float(y)] for x, y in cuts], "ad_end": [float(x) for x in ad_end]},
            "expected": {"landing": None if out[0] is None else float(out[0]),
                         "t_logo": None if out[1] is None else float(out[1]), "why": out[2], "conf": out[3]}})
        return out

    real_rb = orig["rb"]

    def rec_rb(fr, segs_, grid, S_, model, thr, a_, b_, news, flicker, lib, seg_s, fetched_before=()):
        rec["cur"] = [a_, b_]
        return real_rb(fr, segs_, grid, S_, model, thr, a_, b_, news, flicker, lib, seg_s, fetched_before)

    ad.StartPlanner, ad.ChannelModel, ad.land_v2, v2.run_boundary = RecPlanner, RecModel, rec_land, rec_rb

    tmp = tempfile.mkdtemp(prefix="fx_", dir=a.tmp)
    sys.argv = ["adprobe_v2.py", "offline.m3u", "--channel", p["channel"], "--epg-start", p["epg_start_utc"],
                "--duration", str(p["minutes"]), "--frames", frames_dir, "--out", tmp, "--memory", a.memory,
                "--extra-par", "4,8"]
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        v2.main()
    res = json.load(open(os.path.join(tmp, t, "wyniki_v2.json")))
    ref = json.load(open(os.path.join(a.ref, t, "wyniki_v2.json")))

    grid = [s["wall"] - S for s in segs]
    n = len(segs)
    win = [i for i, x in enumerate(grid) if -180.0 <= x <= 900.0]
    warm_idx = [int(k * (n - 1) / 29) for k in range(30)]
    c0, c1 = 600.0, min(2700.0, 0.9 * p["minutes"] * 60, grid[-1])
    corner_idx = sorted({min(range(n), key=lambda i: abs(grid[i] - (c0 + (c1 - c0) * k / 8))) for k in range(9)})

    def luma(i):
        path = os.path.join(frames_dir, "%d.npy" % round(segs[i]["wall"] * 1000))
        return np.load(path).astype(np.float32) if os.path.exists(path) else None

    asked = {i for pl in rec["planners"] for i in pl.asked}
    need = sorted(set(win) | set(warm_idx) | set(corner_idx) | asked)
    L = {i: luma(i) for i in need}
    models = {}
    for kind, m in rec["models"]:
        models.setdefault(kind, m)          # pierwszy model danego rodzaju (narożny bywa liczony ponownie – ten sam)

    def model_block(kind, m, idx):
        lum = [L[i] for i in idx if L[i] is not None]
        thr, ls = ad.model_thresholds(m, lum)
        return {"learn_idx": [i for i in idx if L[i] is not None], "summary": m.summary(), "kept": m.kept,
                "pre_scores": m.pre_scores, "learn_scores": [f(x) for x in ls],
                "thresholds": {k: f(v) for k, v in thr.items()}, "usable": ad.mask_usable(m, thr),
                "mask_px": int(m.mask.sum()), "main_width": ad.main_width(m),
                "active": [k for k, c in enumerate(m.comps) if any(c is x for x in m.active)],
                "scores": {str(i): (None if L[i] is None else f(m.score(L[i]))) for i in need}}

    mblocks = {}
    if "warm" in models:
        mblocks["warm"] = model_block("warm", models["warm"], warm_idx)
    if "corner" in models:
        mblocks["corner"] = model_block("corner", models["corner"], corner_idx)

    planners = {}
    for pl in rec["planners"]:
        lg = pl._log
        lg.update({"result": list(pl.result) if pl.result else None, "boundary": list(pl.boundary) if pl.boundary else None,
                   "confidence": pl.confidence, "conf_why": pl.conf_why, "rounds": pl.rounds, "asked": sorted(pl.asked),
                   "failed": sorted(pl.failed), "extended": pl.extended, "flicker": pl.flicker,
                   "promo_skipped": list(pl.promo_skipped), "rejected": sorted(pl.rejected), "k": pl.k, "seg": pl.seg,
                   "max_probes": pl.max_probes})
        lg["enter"], lg["exit"] = float(lg["enter"]), float(lg["exit"])
        planners.setdefault("par%d" % lg["par"], []).append(lg)

    def strip(v):
        keep = ("state", "why", "landing", "confidence", "conf_why", "rounds", "probes", "extended", "flicker",
                "promo_skipped", "corner_switch", "seg_b", "start_seg_off", "full_segments", "stages", "t", "spec", "thr")
        out = {k: v.get(k) for k in keep if k in v}
        if "boundary" in v:
            b = v["boundary"]
            out["boundary"] = {k: b.get(k) for k in ("landing", "t_logo", "why", "land_conf", "stage1", "stage2",
                                                     "stage2_why", "used", "full_segments", "board_ends")}
        return out

    diffs = []
    for k in ("par4", "par6", "par8"):
        x, y = res["variants"].get(k, {}), ref["variants"].get(k, {})
        for fld in ("state", "seg_b", "landing", "confidence", "rounds", "probes", "t", "full_segments"):
            if x.get(fld) != y.get(fld):
                diffs.append("%s.%s: powtórka %s ≠ zapis %s" % (k, fld, x.get(fld), y.get(fld)))
    gt = json.load(open(a.gt)).get("%s|%s" % (p["channel"], p["epg_start_utc"]))
    fx = {"id": t, "set": "holdout3 (ślepy zbiór sprawdzający, 1/2/6.12.2026)", "channel": p["channel"],
          "epg_start_utc": p["epg_start_utc"], "duration_min": p["minutes"], "licence": p.get("licence"),
          "title": p.get("title"),
          "segment_s": res["segment_s"], "grid": [f(x, 3) for x in grid], "window_idx": win,
          "warm_idx": warm_idx, "corner_idx": corner_idx,
          "frame_keys": {str(i): "%d" % round(segs[i]["wall"] * 1000) for i in need},
          "missing_frames": [i for i in need if L[i] is None],
          "profile": {k: ({"True": True, "False": False}.get(v, v) if isinstance(v, str) else v)
                      for k, v in res["profile"].items()}, "models": mblocks, "planners": planners, "land_calls": rec["land"],
          "expected": {k: strip(v) for k, v in res["variants"].items()},
          "truth": gt, "replay_vs_recorded_run": diffs, "network_attempts": len(net)}
    return t, fx, diffs, len(net)


def worker(args):
    p, a = args
    try:
        t, fx, diffs, nn = one(p, a)
        json.dump(fx, open(os.path.join(a.out, t + ".json"), "w"), ensure_ascii=False, separators=(",", ":"),
                  default=lambda o: o.item() if hasattr(o, "item") else str(o))
        return t, diffs, nn, None
    except Exception:
        return tag(p["channel"], p["epg_start_utc"]), [], 0, traceback.format_exc()[-800:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selection", required=True)
    ap.add_argument("--frames-root", required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--memory", required=True)
    ap.add_argument("--gt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", default="")
    ap.add_argument("--tmp", default=tempfile.gettempdir())
    a = ap.parse_args()
    for k in ("selection", "frames_root", "ref", "memory", "gt", "out"):
        setattr(a, k, os.path.abspath(getattr(a, k)))
    os.makedirs(a.out, exist_ok=True)
    sel = json.load(open(a.selection))
    if a.only:
        sel = [p for p in sel if tag(p["channel"], p["epg_start_utc"]) in a.only.split(",")]
    report = []
    with cf.ProcessPoolExecutor(a.jobs) as ex:
        for t, diffs, nn, err in ex.map(worker, [(p, a) for p in sel]):
            line = "%s  %s%s%s" % (t, "BŁĄD " + err if err else "ok", ("  RÓŻNICE: " + "; ".join(diffs)) if diffs else "",
                                   ("  sieć: %d prób" % nn) if nn else "")
            print(line, flush=True)
            report.append({"id": t, "error": err, "diffs": diffs, "network_attempts": nn})
    json.dump(report, open(os.path.join(a.out, "..", "export_report.json"), "w"), ensure_ascii=False, indent=1)
    print("programów %d, błędów %d, z różnicami %d" % (len(report), sum(1 for r in report if r["error"]),
                                                       sum(1 for r in report if r["diffs"])))


if __name__ == "__main__":
    main()
