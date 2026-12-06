#!/usr/bin/env python3
"""
AdSkip v2 na prawdziwych danych: profilowany detektor z leniwą granicą (analiza zewnętrzna „AdSkip v2”, 6.12.2026).

Jedno uruchomienie = jeden program. Kolejność jak w aplikacji:
  1. lista catch-upu (3 h od EPG−180 s), maska ciepła z 30 klatek listy (pamięć kanału), progi;
  2. #1 strażnik maski: brak aktywnych składowych albo mediana < 0,15 → zapasowa maska narożna z 9 klatek
     programu (+10…+45 min; koszt ⌈9/par⌉ rund); nadal pusta → „samo P” bez szukania;
  3. profil: NEWS_BAR (maska > 1800 px albo główna składowa > 0,5 W), ALWAYS_ON_LOGO (> 92 % klatek uczących
     z logo; bez nauczonych plansz → „samo P” od razu, 0 rund), PROMO_WITH_LOGO (pamięć kanału: drugi blok R
     w +60…+150 s za przejściem albo plansza zapowiedzi), bramka migotania (> 10 składowych i rozrzut wyników
     albo ≥ 3 osobne P→R→P w próbkach);
  4. planer (StartPlanner) z przedłużeniem okna 480 → 900 s (#5), sprawdzeniem zapowiedzi (PROMO; gdy dalszej
     granicy brak – pierwsza odrzucona jako LOW) i 3 punktami potwierdzenia przy migotaniu; po fali 1 „same R” –
     próba maski narożnej; [zamrożone v2 / --short-low: także bloki 10–15 s jako LOW];
  5. granica: pełne fragmenty a…b, potem wstecz do t_rise − 15 s jak w v1 (NEWS_BAR: do 25 s przed wjazdem
     belki); przy migotaniu i logo przy końcu b – także b+1 (stabilność);
     [zamrożone v2 / --lazy-boundary: leniwa granica #4 – wstecz tylko dla NEWS_BAR albo gdy logo jest
     w pierwszych 3 s fragmentu a i w a…b nie ma ciszy/czerni/cięcia];
  Wersja: v2.1 (6.12, po ślepym holdoucie 3). Zamrożone v2 sprzed holdoutu 3: frozen_v2/ + frozen_v2.sha256.
  6. lądowanie land_v2 (#3): NEWS_BAR → plansza / cięcie + cisza / −8 s; inne → v1 z default_back 2,0 s;
     plansza AD_END z pamięci kanału → koniec planszy;
  7. pewność (#6): HIGH = czyste R→P z potwierdzeniem 60 s albo plansza AD_END; LOW = blok 10–15 s, NEWS_BAR
     bez planszy, pojedyncze R w oknie potwierdzenia albo w +60…+150 s (PROMO).
Czas do wyniku: model z replay.py (runda próbek par 4/6/8 = 1,07/1,11/1,17 s, fala pełnych fragmentów FULL_ROUND).

Pamięć kanału (plansze z OCR, flaga PROMO) pochodzi z INNYCH programów tego kanału (--memory, plik z
bumper_memory.py); program oceniany nie uczy się sam na sobie.

Użycie: adprobe_v2.py PLAYLIST.m3u8 --channel "PL: TVN" --epg-start "2026-12-04 16:55" --duration 65 \\
          --frames out_holdout2/PL_TVN_frames --out out_v2 [--memory pamiec.json] [--par 6 --extra-par 4,8]
Tokeny z playlisty nie trafiają do wyników.
"""
import argparse, datetime as dt, json, math, os, re, sys, time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import adskip_detect as ad  # noqa: E402
import adprobe  # noqa: E402
import replay as rp  # noqa: E402

ROUND = {4: 1.07, 6: 1.11, 8: 1.17}
LO, HI, HI_EXT = -120.0, 480.0, 900.0
# v2.1 (po holdoucie 3, 6.12): domyślnie wycofane dwie zmiany v2, które na ślepym holdoucie 3 szkodziły
# (zamrożone v2 = frozen_v2/; jego zachowanie przywracają --lazy-boundary --short-low):
LOOK_BACK_ALWAYS = True     # granica jak w v1: zawsze pełne fragmenty do t_rise − 15 s (leniwa #4: 9 z 14 pogorszeń)
SHORT_LOW = False           # blok 10…15 s odrzucany jak w v1 (v2: przyjęty jako LOW; holdout 3: 1 trafny, 3 szkodliwe na 6)


def load_memory(path, channel, S):
    """Pamięć kanału bez programu ocenianego: plansze (BumperLibrary) i flaga PROMO."""
    lib, promo, why, fracs = ad.BumperLibrary(), False, "", []
    if not path or not os.path.exists(path):
        return lib, promo, "brak pamięci", fracs
    mem = json.load(open(path)).get(channel)
    if not mem:
        return lib, promo, "brak pamięci kanału", fracs
    votes, n = 0, 0
    for prog in mem["programmes"]:
        if abs(prog["S"] - S) < 3 * 3600:            # ten sam program (albo nakładające się okno) – pomijamy
            continue
        if prog.get("always_frac") is not None:
            fracs.append(prog["always_frac"])
        if prog.get("r2p") is not None:
            n += 1
            votes += bool(prog.get("second_r"))
        for e in prog.get("bumpers", []):
            lib.entries.append({"hash": int(e["hash"]), "vec": np.array(e["vec"], np.float32), "role": e["role"],
                                "word": e["word"], "src": e["src"], "n": 1})
    promo_bumper = any(e["role"] == "PROMO_END" for e in lib.entries)
    promo = (n > 0 and votes >= 1 and votes / n >= 0.5) or promo_bumper
    why = "drugi blok R w +60…+150 s w %d/%d programach%s" % (votes, n, ", plansza zapowiedzi" if promo_bumper else "")
    return lib, promo, why, fracs


def board_ends(rows, lib):
    """Końce plansz AD_END w klatkach kluczowych granicy: pierwsza klatka po ostatniej pasującej w ciągu."""
    ends, run = [], False
    for k, (t, s, g) in enumerate(rows):
        m = lib.match(g, roles={"AD_END"}) is not None
        if run and not m:
            ends.append(t)
        run = m
    if run and rows:
        ends.append(rows[-1][0] + 0.5)
    return ends


def run_boundary(fr, segs, grid, S, model, thr, a, b, news, flicker, lib, seg_s, fetched_before=()):
    """Granica (v2.1: wstecz do t_rise − 15 s; --lazy-boundary: leniwa #4) → słownik wyniku (lądowanie, pewność, etapy pełnych fragmentów)."""
    rows, sil, blk, used = [], [], [], []

    def add(i):
        kf, si, bl = adprobe.seg_analysis(fr.full(segs[i]))
        base = segs[i]["wall"] - S
        for t, g in kf:
            rows.append((base + t, model.score(g), g))
        sil.extend((base + x, base + y) for x, y in si)
        blk.extend((base + x, base + y) for x, y in bl)
        used.append(i)

    st1 = list(range(a, b + 1))
    for i in st1:
        add(i)
    rows.sort(key=lambda r: r[0])
    kf0 = [(t, s) for t, s, _ in rows]
    t_logo, idx = ad.find_logo(kf0, thr["enter"], thr["exit"])
    st2 = []
    why2 = ""
    if t_logo is not None:
        t_rise = ad.logo_rise(kf0, t_logo, thr["exit"], idx=idx)
        span0, span1 = grid[a], grid[b] + seg_s
        cuts = ad.hard_cuts([(t, g) for t, _, g in rows])
        quiet = not any(span0 <= e <= span1 for _, e in sil + blk) and not cuts
        back = None
        if news:
            back, why2 = 25.0, "NEWS_BAR: 25 s przed belką"
        elif LOOK_BACK_ALWAYS:
            back, why2 = 15.0, "15 s przed logo (jak v1)"
        elif t_logo - grid[a] < 3.0 and quiet:
            back, why2 = 15.0, "logo w pierwszych 3 s fragmentu a, bez ciszy/czerni/cięcia"
        if back is not None:
            i = min(used)
            while i > 0 and segs[i]["wall"] - S > t_rise - back:
                i -= 1
                add(i)
                st2.append(i)
        if flicker and t_logo > grid[b] + seg_s - 1.5 and b + 1 < len(segs):
            add(b + 1)
            st2.append(b + 1)
            why2 += "; migotanie: stabilność na b+1"
        rows.sort(key=lambda r: r[0])
    kfs = [(t, s) for t, s, _ in rows]
    cuts = ad.hard_cuts([(t, g) for t, _, g in rows])
    ends = board_ends(rows, lib) if lib.entries else []
    landing, t_logo, why, conf = ad.land_v2(kfs, thr["enter"], thr["exit"], sil, blk, news=news, cuts=cuts,
                                            ad_end=ends)
    return {"landing": None if landing is None else round(landing, 1),
            "t_logo": None if t_logo is None else round(t_logo, 1), "why": why, "land_conf": conf,
            "stage1": st1, "stage2": st2, "stage2_why": why2, "used": sorted(used), "full_segments": len(used),
            "board_ends": [round(x, 1) for x in ends], "cuts": [[round(t, 1), round(c, 2)] for t, c in cuts],
            "silence": [[round(x, 1), round(y, 1)] for x, y in sil], "black": [[round(x, 1), round(y, 1)] for x, y in blk],
            "keyframes": [[round(t, 1), round(s, 3)] for t, s in kfs]}


def plan_v2(grid, score_of, thr, par, profile, corner=None):
    """Planer v2 z pobieraniem na zapas; corner() → (model, progi, wynik_klatki) albo None: maska narożna do próby
    po fali 1 „same R” (wywoływana leniwie).
    → (planer, zapas {indeks: runda}, dodatkowe rundy, użyta maska narożna?)"""
    def make(t):
        return ad.StartPlanner(grid, t["enter"], t["exit"], lo=LO, hi=HI, par=par, hi_ext=HI_EXT,
                               min_block_low=10.0 if SHORT_LOW else None, promo=profile["promo"], flicker=profile["flicker"], flicker_n=3)
    pl = make(thr)
    spec, extra, switched = {}, 0, False
    sc = score_of
    while True:
        wave = pl.next_wave()
        if not wave:
            break
        if len(wave) < par:
            new = pl.speculative_boundary(par - len(wave), set(spec))
            spec.update({i: pl.rounds for i in new})
        vals = [(i, sc(i)) for i in wave]
        for i, v in vals:
            pl.feed(i, v)
        if pl.rounds == 1 and corner is not None and not switched:
            ok = [v for _, v in vals if v is not None]
            if ok and all(v <= pl.exit for v in ok) and corner() is not None:   # fala 1: same R
                cm, cthr, csc = corner()
                cv = [csc(i) for i, _ in vals]
                cv = [v for v in cv if v is not None]
                if cv and sum(v >= cthr["enter"] for v in cv) >= len(cv) / 2:
                    switched = True
                    extra = 1 + math.ceil(9 / par)             # fala 1 + pobranie 9 klatek programu
                    pl, sc, spec = make(cthr), csc, {}
                    thr.update(cthr)
    return pl, spec, extra, switched


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("m3u")
    ap.add_argument("--channel", required=True)
    ap.add_argument("--epg-start", required=True, help="RRRR-MM-DD GG:MM w UTC")
    ap.add_argument("--duration", type=float, default=60)
    ap.add_argument("--frames", required=True, help="katalog pamięci klatek kanału")
    ap.add_argument("--out", required=True)
    ap.add_argument("--memory", help="pamięć kanałów (bumper_memory.py)")
    ap.add_argument("--par", type=int, default=6)
    ap.add_argument("--extra-par", default="4,8")
    ap.add_argument("--bandwidth", type=float, default=None)
    ap.add_argument("--no-always-skip", action="store_true", help="wyłącz ALWAYS_ON → samo P (do porównań)")
    ap.add_argument("--lazy-boundary", action="store_true", help="zamrożone v2: leniwa granica #4 (1 etap)")
    ap.add_argument("--short-low", action="store_true", help="zamrożone v2: blok 10…15 s przyjęty jako LOW")
    a = ap.parse_args()
    global LOOK_BACK_ALWAYS, SHORT_LOW
    LOOK_BACK_ALWAYS, SHORT_LOW = not a.lazy_boundary, a.short_low
    S = dt.datetime.strptime(a.epg_start, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()
    live = adprobe.channels(a.m3u)[a.channel]
    segs = adprobe.media("%s&utc=%d&lutc=%d" % (live, int(S) - 180, int(time.time())))
    grid = [s["wall"] - S for s in segs]
    n = len(segs)
    seg_s = float(np.median([s["dur"] for s in segs]))
    tag = re.sub(r"[^\w-]+", "_", a.channel).strip("_") + "_" + a.epg_start.replace("-", "").replace(" ", "_").replace(":", "") + "Z"
    out = os.path.join(a.out, tag)
    os.makedirs(out, exist_ok=True)
    fr = adprobe.Frames(a.frames, 700_000, cut=True)
    cache = {}

    def luma(i):
        if i not in cache:
            cache[i] = fr.get(segs[i]) if 0 <= i < n else None
        return cache[i]

    warm_idx = [int(k * (n - 1) / 29) for k in range(30)]
    c0, c1 = 600.0, min(2700.0, 0.9 * a.duration * 60, grid[-1])
    corner_idx = sorted({min(range(n), key=lambda i: abs(grid[i] - (c0 + (c1 - c0) * k / 8))) for k in range(9)})
    warm = [luma(i) for i in warm_idx]
    warm = [g for g in warm if g is not None]
    model = ad.ChannelModel(warm)
    thr, ls = ad.model_thresholds(model, warm)
    lib, promo, promo_why, mem_fracs = load_memory(a.memory, a.channel, S)

    def corner():
        lum = [g for g in (luma(i) for i in corner_idx) if g is not None]
        cm = ad.corner_model(lum)
        cthr, _ = ad.model_thresholds(cm, lum) if cm.active else ({"median": 0.0, "enter": 0.0, "exit": 0.0}, [])
        return cm, cthr

    prof = {"name": ad.STD, "news": False, "always": False, "promo": promo, "flicker": False,
            "mask_px": int(model.mask.sum()), "components": len(model.comps), "median": round(thr["median"], 3),
            "always_frac": round(ad.always_on_frac(ls, thr), 3), "promo_why": promo_why,
            "bumpers": len(lib.entries), "bumper_roles": lib.roles(), "mask": "ciepła 30"}
    pre_rounds = 0
    final = None
    if not ad.mask_usable(model, thr):
        cm, cthr = corner()
        prof["corner_px"], prof["corner_median"] = int(cm.mask.sum()), round(cthr["median"], 3)
        pre_rounds = None                                   # liczone per par: ⌈9/par⌉
        if ad.mask_usable(cm, cthr):
            model, thr, prof["mask"] = cm, cthr, "narożna (pusta maska ciepła)"
        else:
            final = ("samo P", "pusta maska ciepła i narożna – nie przewijam")
    if final is None:
        prof["news"] = prof["mask"] == "ciepła 30" and ad.is_news_bar(model)
        # ALWAYS_ON_LOGO to profil z pamięci kanału: mediana odsetka klatek z logo z tego programu i z programów
        # z pamięci (inne dni); bez pamięci – sam ten program (TVP Seriale 4.12: 30 klatek bez trafienia w reklamy)
        fr_all = sorted([ad.always_on_frac(ls, thr)] + list(mem_fracs))
        prof["always_frac_memory"] = [round(x, 3) for x in mem_fracs]
        prof["always"] = prof["mask"] == "ciepła 30" and float(np.median(fr_all)) > 0.92
        prof["flicker"] = ad.flicker_static(model, ls)
        prof["name"] = (ad.ALWAYS if prof["always"] else ad.NEWS if prof["news"] else ad.PROMO if promo else ad.STD)
        if prof["always"] and not a.no_always_skip and not any(e["role"] == "AD_END" for e in lib.entries):
            final = ("samo P", "ALWAYS_ON_LOGO bez nauczonej planszy – nie przewijam (nauka w tle)")

    pars = [a.par] + [int(x) for x in a.extra_par.split(",") if x.strip() and int(x) != a.par]
    results = {}
    bcache = {}
    for par in pars:
        r = {"par": par, "profile": prof["name"]}
        extra_pre = math.ceil(9 / par) if pre_rounds is None else 0
        if final is not None:
            r.update({"state": final[0], "why": final[1], "landing": 0.0, "confidence": "HIGH", "rounds": extra_pre,
                      "probes": 0, "t": round(extra_pre * ROUND[par], 2), "full_segments": 0})
            results["par%d" % par] = r
            continue
        sc = lambda i: (None if luma(i) is None else model.score(luma(i)))
        cor = None
        if prof["mask"] == "ciepła 30":
            def cor():                                     # leniwie: tylko gdy fala 1 to same R
                if "corner" not in bcache:
                    cm, cthr = corner()
                    bcache["corner"] = ((cm, cthr, (lambda i: None if luma(i) is None else cm.score(luma(i))))
                                        if ad.mask_usable(cm, cthr) else None)
                return bcache["corner"]
        thr_run = dict(thr)
        pl, spec, extra, switched = plan_v2(grid, sc, thr_run, par, prof, corner=cor)
        b, state, why = pl.result
        rounds = pl.rounds + extra + extra_pre
        r.update({"state": state, "why": why, "rounds": rounds, "probes": len(pl.asked), "extended": pl.extended,
                  "flicker": pl.flicker, "promo_skipped": [round(grid[x], 1) for x in pl.promo_skipped],
                  "corner_switch": switched, "seg_b": b, "start_seg_off": None if b is None else round(grid[b], 1),
                  "thr": {k: round(v, 3) for k, v in thr_run.items()}, "spec": {str(i): rr for i, rr in spec.items()}})
        if b is None:
            r.update({"landing": 0.0, "confidence": "HIGH", "full_segments": 0,
                      "t": round(rounds * ROUND[par], 2)})
        else:
            key = (pl.boundary, switched)
            if key not in bcache:
                mdl = model if not switched else cor()[0]
                bcache[key] = run_boundary(fr, segs, grid, S, mdl, thr_run, pl.boundary[0], b, prof["news"],
                                           pl.flicker, lib, seg_s)
            bd = bcache[key]
            land = bd["landing"] if bd["landing"] is not None else round(grid[b] - 2.0, 1)
            weak = switched or prof["mask"] != "ciepła 30"      # zapasowa maska narożna: słabszy model → LOW
            conf = "LOW" if (pl.confidence == "LOW" or bd["land_conf"] == "LOW" or weak) else "HIGH"
            whyc = "; ".join(x for x in (pl.conf_why, ("lądowanie: " + bd["why"]) if bd["land_conf"] == "LOW" else "",
                                         "maska narożna" if weak else "") if x)
            st1, st2 = set(bd["stage1"]), set(bd["stage2"])
            stages = [len(st1 - set(spec)), len(st2 - set(spec))]
            per_round = {}
            for i, rr in spec.items():
                per_round[rr] = per_round.get(rr, 0) + 1
            spec_r = [[(spec[i], per_round[spec[i]]) for i in st1 & set(spec)],
                      [(spec[i], per_round[spec[i]]) for i in st2 & set(spec)]]
            rp.FULL_MODEL, rp.BANDWIDTH = "measured", a.bandwidth
            t = rp.est_time(rounds, ROUND[par], par, stages, spec_r, seg_s)
            r.update({"landing": land, "confidence": conf, "conf_why": whyc, "boundary": bd,
                      "full_segments": bd["full_segments"], "stages": stages, "t": round(t, 2)})
        results["par%d" % par] = r
    res = {"channel": a.channel, "epg_start_utc": a.epg_start, "duration_min": a.duration, "segment_s": round(seg_s, 2),
           "segments_in_list": n, "profile": prof, "model": model.summary(), "variants": results,
           "window": [{"off": round(grid[i], 1), "key": fr.key(segs[i]),
                       "score": None if cache.get(i) is None else round(model.score(cache[i]), 3)}
                      for i in sorted(cache) if -180 <= grid[i] <= HI_EXT]}
    json.dump(res, open(os.path.join(out, "wyniki_v2.json"), "w"), ensure_ascii=False, indent=1, default=str)
    v = results["par%d" % a.par]
    print("══ %s %s  profil %s  stan %s  ląd %s  pewność %s  rundy %d  czas %.2f s" % (
        a.channel, a.epg_start, prof["name"], v["state"], v["landing"], v["confidence"], v["rounds"], v["t"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
