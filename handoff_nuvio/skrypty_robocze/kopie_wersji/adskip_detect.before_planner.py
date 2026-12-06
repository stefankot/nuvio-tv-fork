"""
Wspólny detektor oprawy kanału (prototyp silnika adskip-core). Używają go catchup_probe.py
i prototype/adprobe.py. Logika (uczenie maski, wynik, progi, reguły, planer) nie robi I/O;
osobno są pomocnicze funkcje dekodowania przez ffmpeg.

Najważniejsze decyzje (uzasadnienie w PROMPT.md, sekcja 4):
  * klatka: pierwsza klatka kluczowa fragmentu, przeplot usuwany yadif, skalowanie RAZ (area)
    prosto do 384×216 w skali szarości, bez pośredniego JPEG;
  * maska uczona dwuetapowo: wstępna (stałość ≥ 0,45) → odrzucenie klatek z dolnego klastra
    (reklamy) → końcowa (stałość ≥ 0,80) tylko z klatek programu;
  * pasy letterbox wycinane tylko, gdy obszar za linią jest naprawdę czarny;
  * maska dzielona na składowe spójne (logo, zegar, belka, piktogram wieku) oceniane osobno;
  * trzy cechy na składową: odsetek krawędzi z tolerancją 1 px, korelacja kształtu gradientu
    (niezależna od kontrastu) i zgodność orientacji gradientu (mod 180°);
  * progi względem mediany programu, z histerezą; Otsu tylko gdy dolna klasa jest naprawdę niska;
  * planer: wyszukiwanie od mediany przesunięcia M falami równoległych próbek, potwierdzenie
    60 s, minimalna długość bloku, trzy stany okna (samo P / R→P / samo R).
"""
import math
import json
import re
import subprocess

import numpy as np

W, H = 384, 216
EDGE = 36.0          # próg krawędzi przy ocenie
LEARN_EDGE = 24.0    # niższy próg przy nauce (półprzezroczyste logo, np. TV4)
WEAK = 8.0           # minimalny gradient, przy którym porównuje się orientację
VF_KEY = "select='eq(pict_type,I)',yadif=mode=0:parity=-1:deint=1"


# ───────────────────────────── dekodowanie (ffmpeg) ─────────────────────────────
def luma_keyframe(ts_path, preview_jpg=None, timeout=60):
    """Pierwsza klatka kluczowa fragmentu → luma H×W (float32) albo None."""
    cmd = ["ffmpeg", "-v", "error", "-y", "-skip_frame", "nokey", "-i", ts_path, "-map", "0:v:0",
           "-frames:v", "1", "-vf", VF_KEY + ",scale=%d:%d:flags=area,format=gray" % (W, H),
           "-f", "rawvideo", "pipe:1"]
    if preview_jpg:
        cmd += ["-map", "0:v:0", "-frames:v", "1", "-vf", VF_KEY + ",scale=480:-2", preview_jpg]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    except Exception:
        return None
    if len(r.stdout) < W * H:
        return None
    return np.frombuffer(r.stdout[:W * H], np.uint8).reshape(H, W).astype(np.float32)


def keyframes_all(ts_path, timeout=120):
    """Wszystkie klatki kluczowe pliku → [(czas_od_początku_pliku_s, luma)]."""
    pr = subprocess.run(["ffprobe", "-v", "error", "-skip_frame", "nokey", "-select_streams", "v:0",
                         "-show_entries", "frame=pts_time,pict_type", "-of", "csv=p=0", ts_path],
                        capture_output=True, text=True, timeout=timeout)
    times = []
    for line in pr.stdout.splitlines():
        parts = line.strip().split(",")
        if len(parts) >= 2 and parts[1].startswith("I"):
            try:
                times.append(float(parts[0]))
            except ValueError:
                pass
    r = subprocess.run(["ffmpeg", "-v", "error", "-skip_frame", "nokey", "-i", ts_path, "-map", "0:v:0",
                        "-vf", VF_KEY + ",scale=%d:%d:flags=area,format=gray" % (W, H), "-vsync", "0",
                        "-f", "rawvideo", "pipe:1"], capture_output=True, timeout=timeout)
    n = len(r.stdout) // (W * H)
    out = []
    t0 = times[0] if times else 0.0
    for k in range(min(n, len(times))):
        g = np.frombuffer(r.stdout[k * W * H:(k + 1) * W * H], np.uint8).reshape(H, W).astype(np.float32)
        out.append((times[k] - t0, g))
    return out


def silences(ts_path, noise_db=-45, min_s=0.2, timeout=120):
    """Cisza w dźwięku → [(start_s, koniec_s)] względem początku pliku."""
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", ts_path, "-map", "0:a:0?", "-af",
                        "silencedetect=n=%ddB:d=%s" % (noise_db, min_s), "-f", "null", "-"],
                       capture_output=True, text=True, timeout=timeout)
    return _pairs(r.stderr, r"silence_start: ([\d.]+)", r"silence_end: ([\d.]+)", _start_time(ts_path))


def blacks(ts_path, timeout=120):
    """Czarne klatki → [(start_s, koniec_s)] względem początku pliku."""
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", ts_path, "-map", "0:v:0", "-vf",
                        "scale=192:108,blackdetect=d=0.04:pic_th=0.92:pix_th=0.10", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=timeout)
    out = []
    t0 = _start_time(ts_path)
    for m in re.finditer(r"black_start:([\d.]+) black_end:([\d.]+)", r.stderr):
        out.append((float(m.group(1)) - t0, float(m.group(2)) - t0))
    return out


def _start_time(ts_path):
    """Przesunięcie (s) między początkiem pliku według ffmpeg a pierwszą klatką kluczową wideo.
    Filtry ffmpeg (silencedetect, blackdetect) podają czas od format.start_time (ffmpeg odejmuje je
    na wejściu), a keyframes_all liczy od pierwszej klatki kluczowej, więc od czasów z filtrów
    trzeba odjąć (pierwsza_klatka_kluczowa − format.start_time)."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey",
                            "-show_entries", "format=start_time:frame=pts_time", "-read_intervals", "%+5",
                            "-of", "json", ts_path], capture_output=True, text=True, timeout=30)
        j = json.loads(r.stdout)
        kf0 = float(j["frames"][0]["pts_time"])
        return max(0.0, kf0 - float(j["format"]["start_time"]))
    except Exception:
        return 0.0


def _pairs(text, a_re, b_re, t0):
    starts = [float(x) - t0 for x in re.findall(a_re, text)]
    ends = [float(x) - t0 for x in re.findall(b_re, text)]
    return [(s, ends[i] if i < len(ends) else s + 1.0) for i, s in enumerate(starts)]


# ───────────────────────────────── cechy obrazu ─────────────────────────────────
def gradients(g):
    gx = np.zeros_like(g)
    gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]
    gy[1:-1, :] = g[2:, :] - g[:-2, :]
    return gx, gy, np.abs(gx) + np.abs(gy)


def dilate(b):
    """Dylatacja 3×3 mapy logicznej (tolerancja przeplotu i przesunięć kodera o 1 px)."""
    d = b.copy()
    d[1:, :] |= b[:-1, :]
    d[:-1, :] |= b[1:, :]
    e = d.copy()
    e[:, 1:] |= d[:, :-1]
    e[:, :-1] |= d[:, 1:]
    return e


def components(mask, reach=2):
    """Składowe spójne; sąsiedztwo (2·reach+1)² skleja litery jednego logo."""
    lab = np.zeros(mask.shape, np.int32)
    n = 0
    hh, ww = mask.shape
    for y0, x0 in zip(*np.nonzero(mask)):
        if lab[y0, x0]:
            continue
        n += 1
        stack = [(y0, x0)]
        lab[y0, x0] = n
        while stack:
            y, x = stack.pop()
            for yy in range(max(0, y - reach), min(hh, y + reach + 1)):
                for xx in range(max(0, x - reach), min(ww, x + reach + 1)):
                    if mask[yy, xx] and not lab[yy, xx]:
                        lab[yy, xx] = n
                        stack.append((yy, xx))
    return lab, n


def otsu_split(values):
    """→ (próg, średnia dolnej klasy, średnia górnej klasy, liczność dolnej klasy)."""
    v = np.sort(np.asarray(values, float))
    best = (-1.0, float(np.median(v)) if len(v) else 0.0, 0.0, 0.0, 0)
    for i in range(1, len(v)):
        a, b = v[:i], v[i:]
        s = len(a) * len(b) * (a.mean() - b.mean()) ** 2
        if s > best[0]:
            best = (s, float((v[i - 1] + v[i]) / 2), float(a.mean()), float(b.mean()), i)
    return best[1:]


# ───────────────────────────────── maska kanału ─────────────────────────────────
class ChannelModel:
    """Maska oprawy kanału: składowe spójne trwałych krawędzi + wzorce gradientu.

    lumas: klatki uczące (luma H×W). Najlepiej z kilku różnych programów (pamięć kanału),
    wtedy napisy programu, plakietki „premiera” i piktogramy wieku odpadają same."""

    def __init__(self, lumas, pre_persist=0.45, keep_frac=0.6, persist=0.80, min_px=12):
        feats = [gradients(g) for g in lumas]
        E = np.stack([f[2] > LEARN_EDGE for f in feats])
        self.n_learn = len(lumas)
        # etap 1: maska wstępna i odrzucenie klatek z reklam
        m0 = self._clean(E.mean(0) >= pre_persist, lumas)
        if m0.sum() >= min_px:
            s0 = np.array([dilate(e)[m0].mean() for e in E])
            k = max(4, int(math.ceil(len(lumas) * keep_frac)))
            keep = np.argsort(-s0)[:k]
        else:
            s0 = np.zeros(len(lumas))
            keep = np.arange(len(lumas))
        self.pre_scores = [round(float(x), 3) for x in s0]
        self.kept = sorted(int(i) for i in keep)
        # etap 2: maska końcowa tylko z klatek programu
        Ek = E[keep]
        p = Ek.mean(0)
        self.persist_map = p
        m = self._clean(p >= persist, [lumas[i] for i in keep])
        lab, n = components(m)
        self.comps = []
        for i in range(1, n + 1):
            c = lab == i
            if c.sum() < min_px:
                continue
            ys, xs = np.nonzero(c)
            box = (max(0, ys.min() - 2), min(H, ys.max() + 3), max(0, xs.min() - 2), min(W, xs.max() + 3))
            y0, y1, x0, x1 = box
            mags = np.mean([feats[j][2][y0:y1, x0:x1] for j in keep], axis=0)
            c2 = np.sum([feats[j][2] * np.cos(2 * np.arctan2(feats[j][1], feats[j][0])) for j in keep], axis=0)
            s2 = np.sum([feats[j][2] * np.sin(2 * np.arctan2(feats[j][1], feats[j][0])) for j in keep], axis=0)
            # korelacja tylko na pikselach maski z marginesem 1 px: zmieniający się tekst belki
            # informacyjnej (TVN 24) nie wchodzi do porównania
            near = dilate(c)[y0:y1, x0:x1]
            self.comps.append({"mask": c, "box": box, "tmpl": mags, "px": int(c.sum()), "near": near,
                               "persist": float(p[c].mean()), "ori2": np.arctan2(s2, c2)})
        self.mask = np.zeros((H, W), bool)
        for c in self.comps:
            self.mask |= c["mask"]
        order = sorted(range(len(self.comps)), key=lambda i: -self.comps[i]["persist"] * self.comps[i]["px"])
        self.main = order[0] if order else None
        stable = [i for i in order if self.comps[i]["persist"] >= 0.9 and i != self.main]
        self.stable = stable[:3]

    @staticmethod
    def _clean(m, lumas):
        m = m.copy()
        m[:4, :] = m[-4:, :] = False
        m[:, :4] = m[:, -4:] = False
        med = np.median(np.stack(lumas), axis=0) if len(lumas) else np.zeros((H, W))
        for y in np.nonzero(m.mean(1) > 0.5)[0]:          # letterbox: tylko gdy za linią jest czarno
            beyond = med[:y, :] if y < H // 2 else med[y + 1:, :]
            if beyond.size and beyond.mean() < 15:
                m[y, :] = False
        for x in np.nonzero(m.mean(0) > 0.5)[0]:          # pillarbox
            beyond = med[:, :x] if x < W // 2 else med[:, x + 1:]
            if beyond.size and beyond.mean() < 15:
                m[:, x] = False
        return m

    def per_comp(self, g):
        """Cechy każdej składowej: edge (odsetek krawędzi, tolerancja 1 px), ncc (korelacja kształtu),
        ori (zgodność orientacji gradientu mod 180°, tolerancja 1 px)."""
        gx, gy, G = gradients(g)
        De = dilate(G > EDGE)
        cosd = np.cos(2 * np.arctan2(gy, gx))
        sind = np.sin(2 * np.arctan2(gy, gx))
        out = []
        for c in self.comps:
            m = c["mask"]
            y0, y1, x0, x1 = c["box"]
            mb = c["near"]
            a = G[y0:y1, x0:x1][mb]
            ncc = 0.0 if a.std() < 1e-3 else max(0.0, float(np.corrcoef(a, c["tmpl"][mb])[0, 1]))
            match = (G > WEAK) & ((cosd * np.cos(c["ori2"]) + sind * np.sin(c["ori2"])) > 0.707)
            out.append({"edge": float(De[m].mean()), "ncc": ncc, "ori": float(dilate(match)[m].mean())})
        return out

    def score(self, g, feature="ncc", combo="mainbest", pc=None):
        pc = pc if pc is not None else self.per_comp(g)
        if not pc:
            return 0.0
        v = np.array([x[feature] for x in pc])
        if combo == "mean":
            px = np.array([c["px"] for c in self.comps], float)
            return float((v * px).sum() / px.sum())
        if combo == "main":
            return float(v[self.main])
        return float(max([v[self.main]] + [v[i] for i in self.stable]))

    def summary(self):
        return {"mask_px": int(self.mask.sum()), "learn_frames": self.n_learn, "kept_frames": len(self.kept),
                "components": [{"px": c["px"], "persist": round(c["persist"], 2),
                                "box_y0y1x0x1": [int(v) for v in c["box"]]} for c in self.comps],
                "main": self.main, "stable": self.stable}


# ───────────────────────────────── progi i etykiety ─────────────────────────────────
def thresholds(learn_scores, programme_scores):
    """Progi z wyników klatek uczących. programme_scores = wyniki klatek uznanych za program."""
    med = float(np.median(programme_scores)) if len(programme_scores) else 0.0
    thr, ma, mb, na = otsu_split(learn_scores) if len(learn_scores) >= 2 else (0.45 * med, 0, 0, 0)
    otsu_ok = na >= 3 and ma < 0.25 and ma < 0.35 * mb
    return {"median": med, "single": thr if otsu_ok else 0.45 * med, "otsu_ok": bool(otsu_ok),
            "enter": 0.50 * med, "exit": 0.30 * med}


def hysteresis(scores, enter, exit_):
    """Etykiety P/R w kolejności czasu, z histerezą (wejście ≥ enter, zejście ≤ exit)."""
    out, state = [], None
    for s in scores:
        if state is None:
            state = s >= (enter + exit_) / 2
        elif state and s <= exit_:
            state = False
        elif not state and s >= enter:
            state = True
        out.append(state)
    return out


# ───────────────────────────────── planer startu ─────────────────────────────────
class StartPlanner:
    """Czysta maszyna stanów planera startu (bez I/O).

    grid: czasy początków fragmentów HLS względem startu z EPG (aplikacja zna je z listy).
    next_wave() → indeksy fragmentów do pobrania (do `par` naraz); feed(i, wynik) ← wynik pierwszej
    klatki kluczowej fragmentu i. result = (indeks pierwszego fragmentu programu albo None, stan, opis).

    Strategia: fala 1 = M−30, M, M+30, M+60 s (M = mediana przesunięcia kanału, na zimno 0).
    Odstęp 30 s, nie 90 s: zmierzone bloki reklam przed programem trwały 30–60 s, a poprzedni
    program i zapowiedzi też mają logo, więc krok 90 s potrafi przeskoczyć cały blok.
    Przejście R→P → wyszukiwanie wielosekcyjne (do `par` punktów naraz) do sąsiednich fragmentów,
    potwierdzenie pełnych 60 s za przejściem (≥ 80% P, bez dwóch R z rzędu) i sprawdzenie, że blok R
    trwał ≥ min_block. Bez przejścia: same R → skoki do przodu; same P → wstecz i do przodu
    (najwyżej do EPG+overrun). Trzy stany wyniku: „R→P” (przewiń), „samo P”, „samo R” (nie przewijaj)."""

    def __init__(self, grid, enter, exit_, M=0.0, par=4, step=30.0, confirm=60.0, lo=-180.0, hi=600.0,
                 overrun=180.0, min_block=20.0, max_probes=28, fine_gap=1):
        self.grid = list(grid)
        self.fine_gap = fine_gap      # przy przedziale ≤ fine_gap fragmentów koniec szukania: te fragmenty pobiera się w całości
        self.enter, self.exit, self.M, self.par, self.step = enter, exit_, M, par, step
        self.confirm, self.lo, self.hi, self.overrun = confirm, lo, hi, overrun
        self.min_block, self.max_probes = min_block, max_probes
        self.known = {}
        self.asked = set()
        self.rounds = 0
        self.result = None
        self.boundary = None
        self.rejected = set()

    def seg_of(self, t):
        if t < self.lo or t > self.hi or not self.grid or t < self.grid[0]:
            return None
        lo, hi = 0, len(self.grid) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.grid[mid] <= t:
                lo = mid
            else:
                hi = mid - 1
        return lo

    def feed(self, i, score):
        self.known[i] = score

    def _new(self, idx):
        out = []
        for i in idx:
            if i is not None and i not in self.known and i not in self.asked and i not in out:
                out.append(i)
        return out

    def next_wave(self):
        if self.result:
            return []
        if len(self.asked) >= self.max_probes:
            self.result = (None, "limit", "limit próbek – nie przewijam")
            return []
        wave = self._new(self._plan())[: self.par]
        if not wave and not self.result:
            labs = self._labels()[1]
            self.result = (None, "samo R" if labs and not any(labs) else "brak",
                           "nie znalazłem przejścia reklamy → program – nie przewijam")
        for i in wave:
            self.asked.add(i)
        if wave:
            self.rounds += 1
        return wave

    def _labels(self):
        ix = sorted(self.known)
        return ix, hysteresis([self.known[i] for i in ix], self.enter, self.exit)

    def _plan(self):
        g, M, st = self.grid, self.M, self.step
        so = self.seg_of
        if not self.known:
            return [so(M - st), so(M), so(M + st), so(M + 2 * st)]
        ix, L = self._labels()
        for k in range(len(ix) - 1):
            a, b = ix[k], ix[k + 1]
            if L[k] or not L[k + 1] or (a, b) in self.rejected:
                continue
            req = []
            for d in (st, 2 * st):                     # pełne 60 s za przejściem
                if not any(g[b] + d - 7 <= g[i] <= g[b] + d + 7 for i in ix):
                    req.append(so(g[b] + d))
            req = self._new(req)
            if not req:
                after = [(g[i], l) for i, l in zip(ix, L) if g[b] < g[i] <= g[b] + self.confirm + 7]
                labs = [True] + [l for _, l in after]
                two_r = any(not labs[j] and not labs[j + 1] for j in range(len(labs) - 1))
                short = not after or after[-1][0] < g[b] + self.confirm - 7
                if sum(labs) < 0.8 * len(labs) or two_r or short:
                    self.rejected.add((a, b))
                    continue
            if b - a > self.fine_gap:                  # zawężanie (do sąsiednich fragmentów przy fine_gap=1)
                n = max(1, self.par - len(req))
                pts = sorted({a + max(1, round((b - a) * (j + 1) / (n + 1))) for j in range(n)})
                return req + [p for p in pts if a < p < b]
            if req:
                return req
            j = k                                      # długość bloku R przed przejściem
            while j > 0 and not L[j - 1]:
                j -= 1
            r_first = ix[j]
            p_prev = ix[j - 1] if j > 0 else None
            if p_prev is not None and g[b] - g[r_first] < self.min_block:
                if r_first - p_prev > 1:
                    n = self.par
                    return sorted({p_prev + max(1, round((r_first - p_prev) * (q + 1) / (n + 1))) for q in range(n)})
                self.rejected.add((a, b))              # krótki spadek (jasna scena), nie blok reklam
                continue
            starts_p = bool(L[0])
            if starts_p and g[r_first] > self.overrun:
                self.result = (None, "samo P", "blok bez logo zaczyna się po EPG+%d s – to przerwa w programie" % self.overrun)
                return []
            self.result = (b, "P→R→P" if starts_p else "R→P", "przejście reklamy → program")
            self.boundary = (a, b)
            return []
        if not any(L):                                 # same R: skoki do przodu
            t = g[ix[-1]]
            return [so(t + st * 2 ** q) for q in range(self.par)]
        if all(L):                                     # same P: wstecz i do przodu
            t0, t1 = g[ix[0]], g[ix[-1]]
            req = self._new([so(t0 - st), so(t0 - 2 * st)] + ([so(t1 + st), so(t1 + 2 * st)] if t1 < self.overrun else []))
            if not req:
                self.result = (None, "samo P", "logo przez całe okno – program już trwa, nie przewijam")
            return req
        fr = next(i for i, l in zip(ix, L) if not l)   # P…R bez powrotu logo
        if L[0] and g[fr] > self.overrun:
            self.result = (None, "samo P", "logo znika dopiero po EPG+%d s – przerwa w programie" % self.overrun)
            return []
        t = g[ix[-1]]
        return [so(t + st * 2 ** q) for q in range(self.par)]


def land(keyframes, enter, exit_, silence=(), black=(), before=15.0, after=0.5, default_back=1.5):
    """Dokładny punkt startu w granicznym fragmencie.

    keyframes: [(czas, wynik)] rosnąco; silence/black: [(start, koniec)] w tej samej skali.
    t_logo = pierwsza klatka kluczowa z logo (≥ enter), po której logo już nie znika (> exit).
    Ląduje na końcu OSTATNIEJ ciszy/czerni w oknie [t_logo−before, t_logo+after]; bez nich 1,5 s przed
    t_logo (lepiej pokazać 2 s końcówki planszy niż uciąć początek dialogu).
    before = 15 s, a nie 3 s: czołówka programu bywa bez oprawy kanału (TVN 24 „Tak jest”: plansza
    „reklama” i czerń do +6,3 s, czołówka 12 s bez belki, belka od +18,5 s)."""
    t_logo = None
    for i, (t, s) in enumerate(keyframes):
        if s >= enter and all(x > exit_ for _, x in keyframes[i:]):
            t_logo = t
            break
    if t_logo is None:
        return None, None, "brak stabilnego logo w granicznym fragmencie"
    cands = [e for s, e in list(silence) + list(black) if e >= t_logo - before and s <= t_logo + after]
    if cands:
        x = max(min(e, t_logo + after) for e in cands)
        return max(x, t_logo - before), t_logo, "koniec ciszy/czerni"
    return t_logo - default_back, t_logo, "brak ciszy/czerni: %.1f s przed logo" % default_back
