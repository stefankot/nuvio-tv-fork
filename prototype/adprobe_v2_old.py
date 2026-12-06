#!/usr/bin/env python3
"""
Prototyp v2: wykrywanie reklam na starcie programu w catch-upie (tryb A, niezależne próbki).

Wnioski z pierwszego przebiegu (catchup_probe.py) i co tu zmieniono:
  * maska była uczona z jednego programu, więc łapała jego napisy (TVN: „DETEKTYWI”, Polsat:
    plakietka „premiera”). Teraz maska logo KANAŁU powstaje z klatek rozłożonych na całej
    3-godzinnej liście catch-upu, czyli z kilku programów;
  * filtr „długich linii” wycinał belkę informacyjną (TVN 24). Teraz wycinane są tylko linie
    przy krawędzi kadru (pasy letterbox);
  * półprzezroczyste logo na jasnym tle daje mało krawędzi (Polsat, niebo). Poza odsetkiem
    krawędzi liczona jest korelacja kształtu z wzorcem logo (niezależna od kontrastu);
  * próbka pobiera tylko początek fragmentu (domyślnie 700 KB) i zrywa połączenie: fragment
    zaczyna się od klatki kluczowej, a serwer nie obsługuje Range;
  * w oknie startu pobierana jest klatka z KAŻDEGO fragmentu (~6,5 s): to materiał do oceny
    i do symulacji planera (ile próbek naprawdę trzeba).

Użycie:
  adprobe.py PLAYLIST.m3u8 --channel "PL: TVN" --epg-start "2026-12-04 17:55" [--out DIR]
Link kanału z tokenem jest czytany z lokalnego pliku M3U; tokeny nie trafiają do wyników.
"""
import argparse, concurrent.futures as cf, datetime as dt, json, os, re, subprocess, sys, time
import urllib.request
import numpy as np
from PIL import Image, ImageDraw

UA = "VLC/3.0.0 LibVLC/3.0.0"
W, H, EDGE = 384, 216, 36.0


def red(s):
    return re.sub(r"token=[^&\s\"']+", "token=<UKRYTE>", s)


def channels(m3u):
    out, cur = {}, None
    for l in open(m3u, encoding="utf-8", errors="replace"):
        l = l.strip()
        if l.startswith("#EXTINF"):
            cur = l.rsplit(",", 1)[-1].strip()
        elif l and not l.startswith("#") and cur:
            out[cur] = l.replace("http://", "https://", 1)
            cur = None
    return out


def get(url, max_bytes=None, timeout=30, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            t0 = time.monotonic()
            with urllib.request.urlopen(req, timeout=timeout) as r:
                ttfb = time.monotonic() - t0
                data = r.read(max_bytes) if max_bytes else r.read()
            return data, ttfb, time.monotonic() - t0
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(1 + i)


def iso(s):
    return dt.datetime.fromisoformat(s.strip().replace("Z", "+00:00")).timestamp()


def media(url):
    body, _, _ = get(url, timeout=40)
    segs, dur, pdt = [], None, None
    for l in body.decode("utf-8", "replace").splitlines():
        l = l.strip()
        if l.startswith("#EXTINF:"):
            dur = float(l[8:].split(",")[0])
        elif l.startswith("#EXT-X-PROGRAM-DATE-TIME:"):
            pdt = iso(l.split(":", 1)[1])
        elif l and not l.startswith("#"):
            segs.append({"url": urllib.request.urljoin(url, l), "dur": dur, "wall": pdt})
            dur = pdt = None
    return segs


# ── pobieranie i dekodowanie ──────────────────────────────────────────────────────────────
def frame(seg, cache_dir, max_bytes):
    """Pierwsza klatka fragmentu → (szary 384×216, ścieżka jpg, koszt). Klatki są w pamięci podręcznej."""
    key = "%d" % round(seg["wall"] * 1000)
    jpg = os.path.join(cache_dir, key + ".jpg")
    cost = {"bytes": 0, "ttfb": 0.0, "time": 0.0, "decode": 0.0, "cached": True}
    if not os.path.exists(jpg):
        try:
            data, ttfb, tt = get(seg["url"], max_bytes=max_bytes)
        except Exception as e:
            return None, None, dict(cost, cached=False, error=str(e)[:80])
        ts = jpg[:-4] + ".ts"
        open(ts, "wb").write(data)
        t0 = time.monotonic()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", ts, "-frames:v", "1",
                        "-vf", "select='eq(pict_type,I)',yadif=mode=0:parity=-1:deint=1,scale=480:-2", jpg], capture_output=True)
        dec = time.monotonic() - t0
        os.remove(ts)
        cost = {"bytes": len(data), "ttfb": ttfb, "time": tt, "decode": dec, "cached": False}
        if not os.path.exists(jpg):
            return None, None, cost
    g = np.asarray(Image.open(jpg).convert("L").resize((W, H), Image.BILINEAR), dtype=np.float32)
    return g, jpg, cost


# ── cechy obrazu ─────────────────────────────────────────────────────────────────────────
def grad(g):
    gx = np.zeros_like(g)
    gy = np.zeros_like(g)
    gx[:, 1:-1] = np.abs(g[:, 2:] - g[:, :-2])
    gy[1:-1, :] = np.abs(g[2:, :] - g[:-2, :])
    return gx + gy


def components(mask, reach=2):
    lab = np.zeros(mask.shape, np.int32)
    n = 0
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys, xs):
        if lab[y0, x0]:
            continue
        n += 1
        stack = [(y0, x0)]
        lab[y0, x0] = n
        while stack:
            y, x = stack.pop()
            for dy in range(-reach, reach + 1):     # sąsiedztwo 5×5 skleja litery logo
                for dx in range(-reach, reach + 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < H and 0 <= xx < W and mask[yy, xx] and not lab[yy, xx]:
                        lab[yy, xx] = n
                        stack.append((yy, xx))
    return lab, n


class Model:
    """Maska logo kanału: składowe spójne trwałych krawędzi + wzorzec gradientu każdej składowej."""

    def __init__(self, grads, persist=0.6, min_px=12, learn_edge=24.0):
        # niższy próg niż przy ocenie: półprzezroczyste logo (TV4) ma słabe krawędzie
        E = np.stack([g > learn_edge for g in grads])
        p = E.mean(0)
        m = p >= persist
        m[:4, :] = m[-4:, :] = False
        m[:, :4] = m[:, -4:] = False
        band = np.zeros(H, bool)
        band[: int(H * 0.15)] = band[-int(H * 0.15):] = True
        m[band & (m.mean(1) > 0.85), :] = False          # tylko krawędzie pasów letterbox
        lab, n = components(m)
        self.comps = []
        self.learn_edge = learn_edge
        for i in range(1, n + 1):
            c = lab == i
            if c.sum() < min_px:
                continue
            ys, xs = np.nonzero(c)
            box = (max(0, ys.min() - 2), min(H, ys.max() + 3), max(0, xs.min() - 2), min(W, xs.max() + 3))
            on = [k for k in range(len(grads)) if E[k][c].mean() >= 0.6]
            if len(on) < 3:
                continue
            tmpl = np.mean([grads[k][box[0]:box[1], box[2]:box[3]] for k in on], axis=0)
            self.comps.append({"mask": c, "box": box, "tmpl": tmpl, "px": int(c.sum()),
                               "persist": float(p[c].mean())})
        self.mask = np.zeros((H, W), bool)
        for c in self.comps:
            self.mask |= c["mask"]

    def per_comp(self, g):
        """Korelacja kształtu każdej składowej z jej wzorcem (lista, kolejność jak self.comps)."""
        G = grad(g)
        out = []
        for c in self.comps:
            y0, y1, x0, x1 = c["box"]
            a = G[y0:y1, x0:x1].ravel()
            out.append(0.0 if a.std() < 1e-3 else max(0.0, float(np.corrcoef(a, c["tmpl"].ravel())[0, 1])))
        return out

    def features(self, g):
        """→ (odsetek krawędzi w masce, korelacja kształtu), obie ważone liczbą pikseli składowej."""
        G = grad(g)
        tot = sum(c["px"] for c in self.comps) or 1
        ef = ncc = 0.0
        for c in self.comps:
            ef += c["px"] * float((G[c["mask"]] > self.learn_edge).mean())
            y0, y1, x0, x1 = c["box"]
            a = G[y0:y1, x0:x1].ravel()
            b = c["tmpl"].ravel()
            if a.std() < 1e-3:
                r = 0.0
            else:
                r = float(np.corrcoef(a, b)[0, 1])
            ncc += c["px"] * max(0.0, r)
        return ef / tot, ncc / tot


def otsu(v):
    v = np.sort(np.asarray(v, float))
    best, thr = -1, float(np.median(v))
    for i in range(1, len(v)):
        a, b = v[:i], v[i:]
        s = len(a) * len(b) * (a.mean() - b.mean()) ** 2
        if s > best:
            best, thr = s, (v[i - 1] + v[i]) / 2
    return thr


# ── planer (symulacja na gęstych klatkach) ────────────────────────────────────────────────
def plan(rows, thr, coarse_every=3, confirm_s=60, scan_from=-60, scan_to=480, overrun_s=180):
    """Symulacja planera na gęstych klatkach (liczą się tylko klatki, które planer by pobrał).

    1. Próbki co coarse_every-ty fragment (~20 s) od EPG+scan_from do EPG+scan_to.
    2. Wygładzenie: pojedyncze R między P to pudło (jasne tło), pojedyncze P między R to
       przypadkowe trafienie w reklamie.
    3. Jeśli skan zaczyna się w bloku R: start = pierwsze przejście R→P, po którym logo trwa
       ≥ confirm_s.
       Jeśli skan zaczyna się w P (poprzedni program, zapowiedzi, albo nasz program bez reklam):
       start = koniec pierwszego bloku R, który zaczyna się przed EPG+overrun_s i po którym logo
       trwa ≥ confirm_s; bez takiego bloku start = EPG (nic nie przewijamy).
    4. Granica R→P zawężana binarnie do jednego fragmentu (~6,5 s).
    Zwraca (przesunięcie startu względem EPG albo None, liczba próbek, opis)."""
    idx = [i for i, r in enumerate(rows) if scan_from <= r["off"] <= scan_to]
    coarse = idx[::coarse_every]
    if len(coarse) < 3:
        return None, len(coarse), "za mało klatek"
    raw = [rows[i]["score"] >= thr for i in coarse]
    L = raw[:]
    for j in range(1, len(L) - 1):
        if raw[j - 1] == raw[j + 1] != raw[j]:
            L[j] = raw[j - 1]
    t = [rows[i]["off"] for i in coarse]
    probes = set()

    def used_until(tt):
        for j, i in enumerate(coarse):
            if t[j] <= tt:
                probes.add(i)

    def lasting(j):                                      # P od j trwa ≥ confirm_s
        k = j
        while k + 1 < len(L) and L[k + 1]:
            k += 1
        return t[k] - t[j] >= confirm_s or k == len(L) - 1 and t[k] - t[j] >= confirm_s / 2

    def refine(j):                                       # j = pierwsza grubsza próbka P po bloku R
        jr = j - 1
        while jr > 0 and raw[jr]:
            jr -= 1
        lo, hi = coarse[jr], coarse[j]
        while hi - lo > 1:
            mid = (lo + hi) // 2
            probes.add(mid)
            if rows[mid]["score"] >= thr:
                hi = mid
            else:
                lo = mid
        return rows[hi]["off"]

    for j in range(1, len(L)):
        if L[j] and not L[j - 1] and lasting(j):
            if L[0]:                                     # skan zaczął się w P
                rs = j - 1
                while rs > 0 and not L[rs - 1]:
                    rs -= 1
                if t[rs] > overrun_s:
                    break
                why = "po bloku bez logo; przed nim logo (poprzedni program lub zapowiedzi)"
            else:
                why = "przejście reklamy → program"
            used_until(t[j] + confirm_s)
            return refine(j), len(probes), why
    used_until(overrun_s + confirm_s)
    if L[0]:
        return None, len(probes), "logo od początku, brak bloku reklam: start = EPG"
    return None, len(probes), "nie znaleziono trwałego logo"


def sheet(rows, cache, out, thr, cols=10, w=240):
    ims = [(r, Image.open(os.path.join(cache, r["file"]))) for r in rows]
    h = int(w * 9 / 16)
    sh = Image.new("RGB", (cols * w, ((len(ims) + cols - 1) // cols) * (h + 16)), "black")
    d = ImageDraw.Draw(sh)
    for i, (r, im) in enumerate(ims):
        x, y = (i % cols) * w, (i // cols) * (h + 16)
        sh.paste(im.resize((w, h)), (x, y + 16))
        col = "lime" if r["score"] >= thr else "red"
        d.text((x + 3, y + 2), "%+.0f s  %.2f" % (r["off"], r["score"]), fill=col)
    sh.save(out, quality=78)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("m3u")
    ap.add_argument("--channel", required=True)
    ap.add_argument("--epg-start", required=True, help="start programu z EPG, czas lokalny 'RRRR-MM-DD GG:MM'")
    ap.add_argument("--tz", default="Europe/Warsaw")
    ap.add_argument("--before", type=int, default=180)
    ap.add_argument("--after", type=int, default=480)
    ap.add_argument("--learn", type=int, default=30)
    ap.add_argument("--bytes", type=int, default=700_000)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default="adprobe_out")
    a = ap.parse_args()
    from zoneinfo import ZoneInfo
    S = dt.datetime.strptime(a.epg_start, "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(a.tz)).timestamp()
    live = channels(a.m3u)[a.channel]
    url = "%s&utc=%d&lutc=%d" % (live, int(S) - a.before, int(time.time()))
    segs = [s for s in media(url) if s["wall"]]
    tag = re.sub(r"[^\w-]+", "_", a.channel).strip("_") + "_" + \
        dt.datetime.fromtimestamp(S, ZoneInfo(a.tz)).strftime("%Y%m%d_%H%M")
    out = os.path.join(a.out, tag)
    cache = os.path.join(a.out, re.sub(r"[^\w-]+", "_", a.channel).strip("_") + "_frames")
    os.makedirs(out, exist_ok=True)
    os.makedirs(cache, exist_ok=True)
    win = [s for s in segs if S - a.before <= s["wall"] <= S + a.after]
    k = a.learn
    learn = [segs[int(i * (len(segs) - 1) / (k - 1))] for i in range(k)]   # cała lista ≈ kilka programów
    t0 = time.monotonic()
    with cf.ThreadPoolExecutor(a.workers) as ex:
        lr = list(ex.map(lambda s: frame(s, cache, a.bytes), learn))
        wr = list(ex.map(lambda s: frame(s, cache, a.bytes), win))
    wall = time.monotonic() - t0
    costs = [c for _, _, c in lr + wr if not c["cached"]]
    lgr = [grad(g) for g, _, _ in lr if g is not None]
    model = Model(lgr)
    Image.fromarray((model.mask * 255).astype("uint8")).resize((W * 2, H * 2)).save(os.path.join(out, "maska_kanalu.png"))

    def sc(g):
        # wynik = korelacja kształtu: odsetek krawędzi myli się, gdy reklama ma własne logo
        # w tym samym rogu (Polsat: „agata” 0,48 vs korelacja 0,01)
        ef, nc = model.features(g)
        return ef, nc, nc

    learn_s = [sc(g) for g, _, _ in lr if g is not None]
    thr = otsu([s[2] for s in learn_s])
    rows = []
    for s, (g, jpg, _) in zip(win, wr):
        if g is None:
            continue
        ef, nc, v = sc(g)
        rows.append({"off": round(s["wall"] - S, 1), "edge": round(ef, 3), "ncc": round(nc, 3),
                     "score": round(v, 3), "file": os.path.basename(jpg)})
    start, nprobe, why = plan(rows, thr)
    sheet(rows, cache, os.path.join(out, "arkusz.jpg"), thr)
    with open(os.path.join(out, "timeline.csv"), "w") as f:
        f.write("offset_s,edge,ncc,score,label,file\n")
        for r in rows:
            f.write("%s,%s,%s,%s,%s,%s\n" % (r["off"], r["edge"], r["ncc"], r["score"],
                                             "P" if r["score"] >= thr else "R", r["file"]))
    res = {"channel": a.channel, "epg_start": a.epg_start, "segments_in_list": len(segs),
           "list_span_min": round((segs[-1]["wall"] - segs[0]["wall"]) / 60, 1) if segs else None,
           "mask_px": int(model.mask.sum()),
           "mask_components": [{"px": c["px"], "box_yyxx": [int(v) for v in c["box"]]} for c in model.comps],
           "threshold": round(thr, 3), "learn_scores": [round(s[2], 3) for s in learn_s],
           "learn_files": [os.path.basename(j) for _, j, _ in lr if j], "cache_dir": os.path.abspath(cache),
           "planner": {"start_off_s": start, "probes": nprobe, "why": why},
           "probe_cost": {"n": len(costs), "wall_s": round(wall, 1),
                          "avg_kb": round(sum(c["bytes"] for c in costs) / max(1, len(costs)) / 1024),
                          "avg_ttfb_s": round(sum(c["ttfb"] for c in costs) / max(1, len(costs)), 3),
                          "avg_time_s": round(sum(c["time"] for c in costs) / max(1, len(costs)), 3),
                          "avg_decode_s": round(sum(c["decode"] for c in costs) / max(1, len(costs)), 3),
                          "failures": sum(1 for g, _, _ in lr + wr if g is None)},
           "window": rows}
    json.dump(res, open(os.path.join(out, "wynik.json"), "w"), ensure_ascii=False, indent=1)
    print(red(json.dumps({k: v for k, v in res.items() if k not in ("window", "learn_scores", "learn_files")}, ensure_ascii=False)))
    for r in rows:
        print("%+7.1f  e=%.2f n=%.2f  %s %s" % (r["off"], r["edge"], r["ncc"],
                                                 "P" if r["score"] >= thr else "R", "█" * int(r["score"] * 30)))


if __name__ == "__main__":
    sys.exit(main())
