#!/usr/bin/env python3
"""
Prototyp v3: wykrywanie startu programu w catch-upie (tryb A) na prawdziwych danych.

Używa wspólnego detektora ../adskip_detect.py. Jedno uruchomienie na kanał/program:
  1. pobiera listę catch-upu (3 h od EPG−180 s) i klatki: gęsto (każdy fragment) od −180 do +480 s,
     30 klatek z całej listy (maska „z pamięci”, ciepły start) i 8 klatek z programu (zimny start).
     Z fragmentu czyta tylko początek (domyślnie 700 KB) – serwer nie obsługuje Range;
  2. dla każdego wariantu (cecha × łączenie składowych × ciepły/zimny) symuluje planer fal próbek
     na gęstych klatkach i liczy: wynik, liczbę próbek, liczbę rund;
  3. dla wyniku dociąga dwa pełne fragmenty graniczne: wszystkie klatki kluczowe, cisza, czerń
     → dokładny punkt lądowania;
  4. porównuje z prawdą (--gt), zapisuje wyniki.json, arkusz.jpg (okno startu) i granica.jpg.

Użycie:
  adprobe.py PLAYLIST.m3u8 --channel "PL: TVN" --epg-start "2026-12-04 16:55" --tz UTC --duration 65 \\
      [--gt ground_truth.json] [--out DIR] [--dump-keyframes 60:120]
Link kanału z tokenem jest czytany z lokalnego pliku M3U; tokeny nie trafiają do wyników.
"""
import argparse, concurrent.futures as cf, datetime as dt, json, os, re, sys, time
import urllib.parse, urllib.request
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import adskip_detect as ad  # noqa: E402

UA = "VLC/3.0.0 LibVLC/3.0.0"
FEATURES = ("ncc", "ori", "edge")
COMBOS = ("mainbest", "main", "mean")
DEFAULT = ("warm", "ncc", "mainbest")


def channels(m3u):
    out, cur = {}, None
    for line in open(m3u, encoding="utf-8", errors="replace"):
        line = line.strip()
        if line.startswith("#EXTINF"):
            cur = line.rsplit(",", 1)[-1].strip()
        elif line and not line.startswith("#") and cur:
            out[cur] = line.replace("http://", "https://", 1)
            cur = None
    return out


def get(url, max_bytes=None, timeout=30, tries=3):
    for i in range(tries):
        try:
            t0 = time.monotonic()
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
                ttfb = time.monotonic() - t0
                data = r.read(max_bytes) if max_bytes else r.read()
            return data, ttfb, time.monotonic() - t0
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(1 + i)


def media(url):
    body, _, _ = get(url, timeout=40)
    segs, dur, pdt = [], None, None
    for line in body.decode("utf-8", "replace").splitlines():
        line = line.strip()
        if line.startswith("#EXTINF:"):
            dur = float(line[8:].split(",")[0])
        elif line.startswith("#EXT-X-PROGRAM-DATE-TIME:"):
            pdt = dt.datetime.fromisoformat(line.split(":", 1)[1].strip().replace("Z", "+00:00")).timestamp()
        elif line and not line.startswith("#"):
            segs.append({"url": urllib.parse.urljoin(url, line), "dur": dur, "wall": pdt})
            dur = pdt = None
    return [s for s in segs if s["wall"]]


class Frames:
    """Pamięć podręczna klatek: luma 384×216 (.npy) + podgląd (.jpg), klucz = czas ścienny w ms."""

    def __init__(self, cache, max_bytes):
        self.cache, self.max_bytes, self.costs = cache, max_bytes, []
        os.makedirs(cache, exist_ok=True)

    def key(self, seg):
        return "%d" % round(seg["wall"] * 1000)

    def get(self, seg):
        base = os.path.join(self.cache, self.key(seg))
        if os.path.exists(base + ".npy"):
            return np.load(base + ".npy").astype(np.float32)
        try:
            data, ttfb, tt = get(seg["url"], max_bytes=self.max_bytes)
        except Exception as e:
            self.costs.append({"error": str(e)[:60]})
            return None
        ts = base + ".ts"
        open(ts, "wb").write(data)
        t0 = time.monotonic()
        g = ad.luma_keyframe(ts, base + ".jpg")
        dec = time.monotonic() - t0
        os.remove(ts)
        self.costs.append({"bytes": len(data), "ttfb": ttfb, "time": tt, "decode": dec, "ok": g is not None})
        if g is None:
            return None
        np.save(base + ".npy", g.astype(np.uint8))
        return g

    def full(self, seg):
        path = os.path.join(self.cache, self.key(seg) + "_full.ts")
        if not os.path.exists(path):
            data, _, _ = get(seg["url"], timeout=60)
            open(path, "wb").write(data)
        return path


_SEG = {}


def seg_analysis(path):
    """Klatki kluczowe, cisza i czerń pełnego fragmentu (liczone raz na fragment)."""
    if path not in _SEG:
        _SEG[path] = (ad.keyframes_all(path), ad.silences(path), ad.blacks(path))
    return _SEG[path]


def boundary(frames, segs, ia, ib, model, feat, combo, thr, S, out_jpg=None, look_back=15.0, extra=()):
    """Pełne fragmenty graniczne: klatki kluczowe, cisza, czerń → punkt lądowania (s względem EPG).
    Najpierw ia i ib (pojawienie się logo), potem tyle wcześniejszych, żeby objąć t_logo − look_back."""
    rows, sil, blk, used = [], [], [], []

    def add(i):
        kf, si, bl = seg_analysis(frames.full(segs[i]))
        base = segs[i]["wall"] - S
        for t, g in kf:
            rows.append((base + t, model.score(g, feat, combo), g))
        sil.extend((base + x, base + y) for x, y in si)
        blk.extend((base + x, base + y) for x, y in bl)
        used.append(i)
    for i in sorted({ia, ib, *extra}):
        add(i)
    rows.sort(key=lambda r: r[0])
    _, t_logo, _ = ad.land([(t, s) for t, s, _ in rows], thr["enter"], thr["exit"])
    if t_logo is not None:
        i = ia
        while i > 0 and segs[i]["wall"] - S > t_logo - look_back:
            i -= 1
            add(i)
        rows.sort(key=lambda r: r[0])
    landing, t_logo, why = ad.land([(t, s) for t, s, _ in rows], thr["enter"], thr["exit"], sil, blk, before=look_back)
    if out_jpg and rows:
        w, h = 240, 135
        sh = Image.new("RGB", (min(len(rows), 7) * w, ((len(rows) + 6) // 7) * (h + 16)), "black")
        d = ImageDraw.Draw(sh)
        for k, (t, s, g) in enumerate(rows):
            x, y = (k % 7) * w, (k // 7) * (h + 16)
            sh.paste(Image.fromarray(g.astype(np.uint8)).resize((w, h)), (x, y + 16))
            d.text((x + 3, y + 2), "%+.1f s  %.2f" % (t, s), fill="lime" if s >= thr["enter"] else "red")
        sh.save(out_jpg, quality=80)
    return {"landing": None if landing is None else round(landing, 1),
            "t_logo": None if t_logo is None else round(t_logo, 1), "why": why, "full_segments": len(used),
            "silence": [[round(x, 1), round(y, 1)] for x, y in sil],
            "black": [[round(x, 1), round(y, 1)] for x, y in blk],
            "keyframes": [[round(t, 1), round(s, 3)] for t, s, _ in rows]}


def sheet(rows, cache, out, thr, cols=10, w=240):
    h = 135
    sh = Image.new("RGB", (cols * w, ((len(rows) + cols - 1) // cols) * (h + 16)), "black")
    d = ImageDraw.Draw(sh)
    for k, r in enumerate(rows):
        x, y = (k % cols) * w, (k // cols) * (h + 16)
        jpg = os.path.join(cache, r["key"] + ".jpg")
        if os.path.exists(jpg):
            sh.paste(Image.open(jpg).resize((w, h)), (x, y + 16))
        d.text((x + 3, y + 2), "%+.0f s  %.2f" % (r["off"], r["score"]),
               fill="lime" if r["score"] >= thr["enter"] else ("red" if r["score"] <= thr["exit"] else "yellow"))
    sh.save(out, quality=78)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("m3u")
    ap.add_argument("--channel", required=True)
    ap.add_argument("--epg-start", required=True, help="start programu z EPG 'RRRR-MM-DD GG:MM' w strefie --tz")
    ap.add_argument("--tz", default="Europe/Warsaw")
    ap.add_argument("--duration", type=float, default=60, help="długość programu z EPG w minutach")
    ap.add_argument("--before", type=int, default=180)
    ap.add_argument("--after", type=int, default=480)
    ap.add_argument("--plan-before", type=int, default=120, help="planer nie szuka startu wcześniej niż EPG − tyle s")
    ap.add_argument("--bytes", type=int, default=700_000)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--M", type=float, default=0.0, help="mediana przesunięcia startu kanału (na zimno 0)")
    ap.add_argument("--gt", help="ground_truth.json")
    ap.add_argument("--dump-keyframes", help="OD:DO (s względem EPG): zapisz klatki kluczowe pełnych fragmentów")
    ap.add_argument("--out", default="adprobe_out")
    ap.add_argument("--quick", action="store_true",
                    help="tylko wariant domyślny, szybszy i zimny z 16 klatek listy (stałość 0,85)")
    a = ap.parse_args()
    from zoneinfo import ZoneInfo
    S = dt.datetime.strptime(a.epg_start, "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(a.tz)).timestamp()
    live = channels(a.m3u)[a.channel]
    segs = media("%s&utc=%d&lutc=%d" % (live, int(S) - a.before, int(time.time())))
    slug = re.sub(r"[^\w-]+", "_", a.channel).strip("_")
    out = os.path.join(a.out, slug + "_" + dt.datetime.fromtimestamp(S, ZoneInfo("UTC")).strftime("%Y%m%d_%H%MZ"))
    os.makedirs(out, exist_ok=True)
    fr = Frames(os.path.join(a.out, slug + "_frames"), a.bytes)
    grid = [s["wall"] - S for s in segs]

    if a.dump_keyframes:
        lo, hi = (float(x) for x in a.dump_keyframes.split(":"))
        idx = [i for i, t in enumerate(grid) if lo - 7 <= t <= hi]
        rows = []
        for i in idx:
            for t, g in ad.keyframes_all(fr.full(segs[i])):
                rows.append((grid[i] + t, g))
        w, h = 320, 180
        sh = Image.new("RGB", (6 * w, ((len(rows) + 5) // 6) * (h + 16)), "black")
        d = ImageDraw.Draw(sh)
        for k, (t, g) in enumerate(rows):
            x, y = (k % 6) * w, (k // 6) * (h + 16)
            sh.paste(Image.fromarray(g.astype(np.uint8)).resize((w, h)), (x, y + 16))
            d.text((x + 3, y + 2), "%+.1f s" % t, fill="yellow")
        path = os.path.join(out, "klatki_kluczowe_%d_%d.jpg" % (lo, hi))
        sh.save(path, quality=82)
        print(path)
        return 0

    win = [i for i, t in enumerate(grid) if -a.before <= t <= a.after]
    n = len(segs)
    warm_idx = [int(k * (n - 1) / 29) for k in range(30)]
    d0, d1 = 0.25 * a.duration * 60, 0.9 * min(a.duration * 60, grid[-1])
    cold_idx = sorted({min(range(n), key=lambda i: abs(grid[i] - (d0 + (d1 - d0) * k / 7))) for k in range(8)})
    list8_idx = [int(k * (n - 1) / 7) for k in range(8)]
    list16_idx = [int(k * (n - 1) / 15) for k in range(16)]
    if a.quick:
        need = sorted(set(win) | set(warm_idx) | set(list16_idx))
    else:
        need = sorted(set(win) | set(warm_idx) | set(cold_idx) | set(list8_idx))
    t0 = time.monotonic()
    with cf.ThreadPoolExecutor(a.workers) as ex:
        got = dict(zip(need, ex.map(lambda i: fr.get(segs[i]), need)))
    wall = time.monotonic() - t0
    if a.quick:
        learn_sets = {"warm": warm_idx, "list16": list16_idx}
    else:
        learn_sets = {"warm": warm_idx, "cold": cold_idx, "list8": list8_idx}
    persist = {"list16": 0.85}
    models = {k: ad.ChannelModel([got[i] for i in v if got[i] is not None], persist=persist.get(k, 0.80))
              for k, v in learn_sets.items()}
    win = [i for i in win if got[i] is not None]
    gt = (json.load(open(a.gt)).get(a.channel) if a.gt and os.path.exists(a.gt) else None)

    results, cache_pc = {}, {}
    for lname, model in models.items():
        lidx = [i for i in learn_sets[lname] if got[i] is not None]
        pcs = {i: model.per_comp(got[i]) for i in set(win) | set(lidx)}
        cache_pc[lname] = pcs
        for feat in (("ncc",) if a.quick else FEATURES):
            for combo in (("mainbest",) if a.quick else COMBOS):
                ls = [model.score(None, feat, combo, pcs[i]) for i in lidx]
                prog = [ls[k] for k in model.kept]
                thr = ad.thresholds(ls, prog)
                pl = ad.StartPlanner(grid, thr["enter"], thr["exit"], M=a.M, lo=-a.plan_before, hi=a.after)
                while True:
                    wave = pl.next_wave()
                    if not wave:
                        break
                    for i in wave:
                        pl.feed(i, model.score(None, feat, combo, pcs[i]) if i in pcs else 0.0)
                b, state, why = pl.result
                results["%s/%s/%s" % (lname, feat, combo)] = {
                    "start_seg_off": None if b is None else round(grid[b], 1), "seg_b": b, "state": state,
                    "why": why, "probes": len(pl.asked), "rounds": pl.rounds,
                    "thr": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in thr.items()}}

    # wariant szybszy: przy przedziale ≤ 3 fragmentów bez dalszego zawężania, pełne pobranie tych fragmentów
    lname, feat, combo = DEFAULT
    m0 = models[lname]
    pcs = cache_pc[lname]
    thr0 = results["/".join(DEFAULT)]["thr"]
    pl = ad.StartPlanner(grid, thr0["enter"], thr0["exit"], M=a.M, lo=-a.plan_before, hi=a.after, fine_gap=3)
    while True:
        wave = pl.next_wave()
        if not wave:
            break
        for i in wave:
            pl.feed(i, m0.score(None, feat, combo, pcs[i]) if i in pcs else 0.0)
    b, state, why = pl.result
    fast = {"start_seg_off": None if b is None else round(grid[b], 1), "seg_b": b, "state": state, "why": why,
            "probes": len(pl.asked), "rounds": pl.rounds, "thr": thr0,
            "seg_a": pl.boundary[0] if pl.boundary else None}

    bnd = {}
    for key, r in results.items():
        if r["seg_b"] is None:
            r["landing"] = 0.0
            continue
        lname, feat, combo = key.split("/")
        bkey = (key, r["seg_b"])
        jpg = os.path.join(out, "granica.jpg") if key == "/".join(DEFAULT) else None
        bnd[bkey] = boundary(fr, segs, r["seg_b"] - 1, r["seg_b"], models[lname], feat, combo, r["thr"], S, jpg)
        r["boundary"] = bnd[bkey]
        r["landing"] = bnd[bkey]["landing"] if bnd[bkey]["landing"] is not None else round(r["start_seg_off"] - 1.5, 1)

    lname, feat, combo = DEFAULT
    if fast["seg_b"] is not None:
        ia = fast["seg_a"]
        fast["boundary"] = boundary(fr, segs, ia, fast["seg_b"], m0, feat, combo, thr0, S,
                                    extra=range(ia, fast["seg_b"] + 1))
        fast["landing"] = fast["boundary"]["landing"]
    else:
        fast["landing"] = 0.0
    results["fast:" + "/".join(DEFAULT)] = fast
    lname, feat, combo = DEFAULT
    m = models[lname]
    thr = results["/".join(DEFAULT)]["thr"]
    rows = [{"off": round(grid[i], 1), "key": fr.key(segs[i]),
             "score": round(m.score(None, feat, combo, cache_pc[lname][i]), 3)} for i in win]
    sheet(rows, fr.cache, os.path.join(out, "arkusz.jpg"), thr)
    Image.fromarray((models["warm"].mask * 255).astype("uint8")).resize((768, 432)).save(os.path.join(out, "maska_kanalu.png"))
    costs = [c for c in fr.costs if c.get("ok") is not None]
    if gt is not None:
        for r in results.values():
            r["error_s"] = round(r["landing"] - (gt.get("start") or 0.0), 1)
    res = {"channel": a.channel, "epg_start": a.epg_start, "tz": a.tz, "duration_min": a.duration,
           "segments_in_list": n, "segment_s": round(float(np.median([s["dur"] for s in segs])), 2),
           "ground_truth": gt, "models": {k: m.summary() for k, m in models.items()},
           "probe_cost": {"new_probes": len(costs), "wall_s": round(wall, 1),
                          "avg_kb": round(float(np.mean([c["bytes"] for c in costs])) / 1024) if costs else None,
                          "avg_ttfb_s": round(float(np.mean([c["ttfb"] for c in costs])), 3) if costs else None,
                          "avg_time_s": round(float(np.mean([c["time"] for c in costs])), 3) if costs else None,
                          "avg_decode_s": round(float(np.mean([c["decode"] for c in costs])), 3) if costs else None,
                          "failures": sum(1 for c in costs if not c["ok"])},
           "variants": results, "window": rows}
    json.dump(res, open(os.path.join(out, "wyniki.json"), "w"), ensure_ascii=False, indent=1, default=str)
    print("══ %s  EPG %s  prawda: %s" % (a.channel, a.epg_start, gt))
    print("  maska ciepła: %d px, składowe %d, główna %s, stabilne %s; zimna: %d px; koszt %s" % (
        models["warm"].mask.sum(), len(models["warm"].comps), models["warm"].main, models["warm"].stable,
        (models["cold"] if "cold" in models else models["list16"]).mask.sum(), res["probe_cost"]))
    for key, r in results.items():
        print("  %-20s %-6s frag %6s  ląd %6s  błąd %6s  prób %2d rund %d  in %.2f out %.2f med %.2f otsu %s" % (
            key, r["state"], r["start_seg_off"], r["landing"], r.get("error_s"), r["probes"], r["rounds"],
            r["thr"]["enter"], r["thr"]["exit"], r["thr"]["median"], r["thr"]["otsu_ok"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
