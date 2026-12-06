#!/usr/bin/env python3
"""
Prototyp v4: wykrywanie startu programu w catch-upie (tryb A) na prawdziwych danych.

Używa wspólnego detektora ../adskip_detect.py. Jedno uruchomienie na kanał/program:
  1. pobiera listę catch-upu (3 h od EPG−180 s) i klatki: gęsto (każdy fragment) od −180 do +480 s,
     30 klatek z całej listy (maska „z pamięci”, ciepły start), 16 z listy (zimny start) i bez
     --quick także 8 z programu oraz 8 z listy. Z fragmentu czyta tylko początek (domyślnie 700 KB,
     z --ts-cut tylko do końca pierwszej klatki kluczowej, średnio ~150 KB), bo serwer nie obsługuje
     Range. Nieudana próbka jest ponawiana raz, potem planer dostaje None;
  2. dla każdego zestawu uczącego i każdej równoległości (--par, --extra-par) symuluje planer fal
     próbek na gęstych klatkach: wynik, liczba próbek i rund, pełne fragmenty pobrane na zapas
     w wolnych slotach fali (speculative_boundary; --no-spec wyłącza);
  3. dla wyniku pobiera pełne fragmenty graniczne: wszystkie klatki kluczowe, cisza, czerń
     → dokładny punkt lądowania (bez wyniku z land(): fragment programu − 1,5 s);
  4. porównuje z prawdą (--gt), zapisuje wyniki.json, arkusz.jpg (okno startu) i granica.jpg.

Szacowany czas do wyniku (est_s): rundy × --probe-s + ⌈pełne fragmenty nie pobrane na zapas / par⌉
× długość fragmentu / --speed + 0,3 s (dekodowanie granicy).

Użycie:
  adprobe.py PLAYLIST.m3u8 --channel "PL: TVN" --epg-start "2026-12-04 16:55" --tz UTC --duration 65 \\
      [--gt ground_truth.json] [--out DIR] [--quick] [--par 4] [--extra-par 6,8] [--dump-keyframes 60:120]
Link kanału z tokenem jest czytany z lokalnego pliku M3U; tokeny nie trafiają do wyników.
"""
import argparse, concurrent.futures as cf, datetime as dt, json, math, os, re, sys, time
import urllib.parse, urllib.request
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import adskip_detect as ad  # noqa: E402
import ts_cut  # noqa: E402

UA = "VLC/3.0.0 LibVLC/3.0.0"
DEFAULT = "warm"


def vkey(lname, par, base_par):
    """Klucz wariantu w wyniki.json (zgodny ze starymi plikami: „warm/ncc/mainbest”)."""
    k = "%s/ncc/mainbest" % lname
    return k if par == base_par else "par%d:%s" % (par, k)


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


def get(url, max_bytes=None, timeout=30, tries=3, cut=False):
    """Pobranie z ponowieniami. cut=True: czytanie do końca pierwszej klatki kluczowej (ts_cut), najwyżej max_bytes."""
    for i in range(tries):
        try:
            t0 = time.monotonic()
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
                ttfb = time.monotonic() - t0
                if cut:
                    data = ts_cut.read_keyframe(r, cap=max_bytes or 700_000)
                else:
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

    def __init__(self, cache, max_bytes, cut=False):
        self.cache, self.max_bytes, self.cut, self.costs = cache, max_bytes, cut, []
        os.makedirs(cache, exist_ok=True)

    def key(self, seg):
        return "%d" % round(seg["wall"] * 1000)

    def get(self, seg):
        """Luma pierwszej klatki kluczowej albo None (błąd sieci lub dekodowania po jednym ponowieniu)."""
        base = os.path.join(self.cache, self.key(seg))
        if os.path.exists(base + ".npy"):
            return np.load(base + ".npy").astype(np.float32)
        try:
            data, ttfb, tt = get(seg["url"], max_bytes=self.max_bytes, tries=2, cut=self.cut)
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


def boundary(frames, segs, ia, ib, model, thr, S, out_jpg=None, look_back=15.0, extra=()):
    """Pełne fragmenty graniczne: klatki kluczowe, cisza, czerń → punkt lądowania (s względem EPG).
    Najpierw ia i ib (pojawienie się logo), potem tyle wcześniejszych, żeby objąć t_rise − look_back.
    Klatki sortowane stabilnie po samym czasie: przy zdublowanych PTS zostaje kolejność dekodowania."""
    rows, sil, blk, used = [], [], [], []

    def add(i):
        kf, si, bl = seg_analysis(frames.full(segs[i]))
        base = segs[i]["wall"] - S
        for t, g in kf:
            rows.append((base + t, model.score(g), g))
        sil.extend((base + x, base + y) for x, y in si)
        blk.extend((base + x, base + y) for x, y in bl)
        used.append(i)
    for i in sorted({ia, ib, *extra}):
        add(i)
    rows.sort(key=lambda r: r[0])
    kf0 = [(t, s) for t, s, _ in rows]
    t_logo, idx = ad.find_logo(kf0, thr["enter"], thr["exit"])
    if t_logo is not None:
        t_rise = ad.logo_rise(kf0, t_logo, thr["exit"], idx=idx)
        i = min(used)
        while i > 0 and segs[i]["wall"] - S > t_rise - look_back:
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
            "used": sorted(used),
            "silence": [[round(x, 1), round(y, 1)] for x, y in sil],
            "black": [[round(x, 1), round(y, 1)] for x, y in blk],
            "keyframes": [[round(t, 1), round(s, 3)] for t, s, _ in rows]}


def plan(grid, scores, thr, M, lo, hi, par, spec=True):
    """Planer na gotowych wynikach okna (scores: indeks → wynik albo None = nieudana próbka).
    Zwraca planer i zbiór pełnych fragmentów pobranych na zapas w wolnych slotach fal."""
    pl = ad.StartPlanner(grid, thr["enter"], thr["exit"], M=M, lo=lo, hi=hi, par=par)
    fetched = set()
    while True:
        wave = pl.next_wave()
        if not wave:
            break
        if spec and len(wave) < par:
            fetched.update(pl.speculative_boundary(par - len(wave), fetched))
        for i in wave:
            pl.feed(i, scores.get(i))
    return pl, fetched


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
    ap.add_argument("--bytes", type=int, default=700_000, help="najwięcej bajtów próbki")
    ap.add_argument("--ts-cut", action="store_true", help="czytaj próbkę tylko do końca pierwszej klatki kluczowej")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--M", type=float, default=0.0, help="mediana przesunięcia startu kanału (na zimno 0)")
    ap.add_argument("--gt", help="ground_truth.json")
    ap.add_argument("--dump-keyframes", help="OD:DO (s względem EPG): zapisz klatki kluczowe pełnych fragmentów")
    ap.add_argument("--out", default="adprobe_out")
    ap.add_argument("--quick", action="store_true",
                    help="tylko maska ciepła (30 klatek) i zimna z 16 klatek listy (stałość 0,85)")
    ap.add_argument("--par", type=int, default=4, help="zapytania naraz w planerze (wariant główny)")
    ap.add_argument("--extra-par", default="", help="dodatkowe równoległości dla maski ciepłej, np. 6,8")
    ap.add_argument("--no-spec", action="store_true", help="bez pobierania pełnych fragmentów granicy na zapas")
    ap.add_argument("--probe-s", type=float, default=1.35, help="czas jednej rundy próbek (s) do est_s")
    ap.add_argument("--speed", type=float, default=4.8, help="pełny fragment pobiera się tyle × szybciej niż trwa")
    a = ap.parse_args()
    from zoneinfo import ZoneInfo
    S = dt.datetime.strptime(a.epg_start, "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(a.tz)).timestamp()
    live = channels(a.m3u)[a.channel]
    segs = media("%s&utc=%d&lutc=%d" % (live, int(S) - a.before, int(time.time())))
    slug = re.sub(r"[^\w-]+", "_", a.channel).strip("_")
    out = os.path.join(a.out, slug + "_" + dt.datetime.fromtimestamp(S, ZoneInfo("UTC")).strftime("%Y%m%d_%H%MZ"))
    os.makedirs(out, exist_ok=True)
    fr = Frames(os.path.join(a.out, slug + "_frames"), a.bytes, cut=a.ts_cut)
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
    seg_s = float(np.median([s["dur"] for s in segs]))
    pars = [a.par] + [int(x) for x in a.extra_par.split(",") if x.strip() and int(x) != a.par]

    results, scores = {}, {}
    for lname, model in models.items():
        lidx = [i for i in learn_sets[lname] if got[i] is not None]
        ls = [model.score(got[i]) for i in lidx]
        thr = ad.thresholds(ls, [ls[k] for k in model.kept])
        sc = {i: model.score(got[i]) for i in win}          # brak klucza = nieudana próbka → None
        scores[lname] = sc
        for par in (pars if lname == DEFAULT else [a.par]):
            pl, fetched = plan(grid, sc, thr, a.M, -a.plan_before, a.after, par, spec=not a.no_spec)
            b, state, why = pl.result
            r = {"start_seg_off": None if b is None else round(grid[b], 1), "seg_b": b, "state": state,
                 "why": why, "probes": len(pl.asked), "rounds": pl.rounds, "par": par,
                 "failed": sorted(pl.failed), "spec_fetched": sorted(fetched),
                 "thr": {k: round(v, 3) for k, v in thr.items()}}
            if b is None:
                r["landing"], r["full_rounds"] = 0.0, 0
                r["est_s"] = round(pl.rounds * a.probe_s, 1)
            else:
                jpg = os.path.join(out, "granica.jpg") if (lname, par) == (DEFAULT, a.par) else None
                ia = pl.boundary[0]                 # zwykle b − 1; szerzej, gdy próbki pomiędzy się nie udały
                r["boundary"] = boundary(fr, segs, ia, b, model, thr, S, jpg, extra=range(ia, b + 1))
                land = r["boundary"]["landing"]
                r["landing"] = land if land is not None else round(grid[b] - 1.5, 1)
                rem = len(set(r["boundary"]["used"]) - fetched)
                r["full_rounds"] = math.ceil(rem / par) if rem else 0
                r["spec_wasted"] = len(fetched - set(r["boundary"]["used"]))
                r["est_s"] = round(pl.rounds * a.probe_s + r["full_rounds"] * seg_s / a.speed + 0.3, 1)
            results[vkey(lname, par, a.par)] = r

    thr = results[vkey(DEFAULT, a.par, a.par)]["thr"]
    rows = [{"off": round(grid[i], 1), "key": fr.key(segs[i]), "score": round(scores[DEFAULT][i], 3)} for i in win]
    sheet(rows, fr.cache, os.path.join(out, "arkusz.jpg"), thr)
    Image.fromarray((models["warm"].mask * 255).astype("uint8")).resize((768, 432)).save(os.path.join(out, "maska_kanalu.png"))
    costs = [c for c in fr.costs if c.get("ok") is not None]
    if gt is not None:
        for r in results.values():
            r["error_s"] = round(r["landing"] - (gt.get("start") or 0.0), 1)
    res = {"channel": a.channel, "epg_start": a.epg_start, "tz": a.tz, "duration_min": a.duration,
           "segments_in_list": n, "segment_s": round(seg_s, 2),
           "time_model": {"probe_s": a.probe_s, "speed": a.speed, "spec": not a.no_spec},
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
        print("  %-26s %-6s frag %6s  ląd %6s  błąd %6s  prób %2d rund %d  pełne %d (na zapas %d)  czas≈ %4.1f s  "
              "in %.2f out %.2f med %.2f" % (
                  key, r["state"], r["start_seg_off"], r["landing"], r.get("error_s"), r["probes"], r["rounds"],
                  (r.get("boundary") or {}).get("full_segments", 0), len(r["spec_fetched"]), r["est_s"],
                  r["thr"]["enter"], r["thr"]["exit"], r["thr"]["median"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
