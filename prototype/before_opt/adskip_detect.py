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
    """Czysta maszyna stanów planera startu (bez I/O), liczona w indeksach fragmentów HLS.

    grid: czasy początków fragmentów względem startu z EPG (aplikacja zna je z listy).
    next_wave() → indeksy fragmentów do pobrania (do `par` naraz); feed(i, wynik) ← wynik pierwszej
    klatki kluczowej fragmentu i. result = (indeks pierwszego fragmentu programu albo None, stan, opis).

    Krok próbkowania k = round(step / długość_fragmentu) fragmentów (step = 20 s → co 3. fragment przy
    6,2–6,6 s). Blok reklam ≥ 20 s zawiera ≥ 3 początki fragmentów, więc próbka co 3. fragment zawsze go
    trafia. Krok 30 s (i tym bardziej 90 s) przeskoczył 5.12 blok +1…+20 s na TV4.
    Fala 1 = m−k, m, m+k, m+2k (m = fragment z medianą przesunięcia kanału M; na zimno M = 0).
    Przejście R→P → zawężanie do sąsiednich fragmentów, potwierdzenie pełnych `confirm` s za przejściem
    (≥ 80% P, bez dwóch R z rzędu; przy jednym R na kilka próbek planer najpierw zagęszcza okno, bo
    pojedyncza ciemna scena programu przy 4 próbkach daje 75%) i sprawdzenie, że blok R ma ≥ min_block s (liczone od pierwszego
    fragmentu R do pierwszego fragmentu P, czyli ≥ 3 fragmenty R z rzędu). Pojedyncza ciemna klatka
    programu nie jest blokiem: jeśli przed blokiem nie ma jeszcze próbki, planer ją dobiera.
    Bez przejścia: same R → skoki do przodu; same P → wstecz (najwyżej do `lo`) i do przodu (najwyżej
    do EPG+overrun). Trzy stany wyniku: „R→P”/„P→R→P” (przewiń), „samo P”, „samo R” (nie przewijaj).
    lo = −120 s: przejście 2,5 min przed EPG (TVP Info 5.12) to koniec poprzedniego programu."""

    def __init__(self, grid, enter, exit_, M=0.0, par=4, step=20.0, confirm=60.0, lo=-120.0, hi=600.0,
                 overrun=180.0, min_block=15.0, max_probes=28, fine_gap=1):
        self.grid = list(grid)
        diffs = sorted(y - x for x, y in zip(self.grid, self.grid[1:]))
        self.seg = diffs[len(diffs) // 2] if diffs else 6.4
        self.k = max(1, int(round(step / self.seg)))
        self.fine_gap = fine_gap      # przy przedziale ≤ fine_gap fragmentów koniec szukania: te fragmenty pobiera się w całości
        self.enter, self.exit, self.M, self.par = enter, exit_, M, par
        self.confirm, self.lo, self.hi, self.overrun = confirm, lo, hi, overrun
        self.min_block, self.max_probes = min_block, max_probes
        self.known = {}
        self.asked = set()
        self.rounds = 0
        self.result = None
        self.boundary = None
        self.rejected = set()

    def seg_of(self, t):
        """Fragment zawierający czas t (None poza [lo, hi] i poza listą)."""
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

    def _ok(self, i):
        return i is not None and 0 <= i < len(self.grid) and self.grid[i] + self.seg > self.lo and self.grid[i] <= self.hi

    def feed(self, i, score):
        self.known[i] = score

    def _new(self, idx):
        out = []
        for i in idx:
            if self._ok(i) and i not in self.known and i not in self.asked and i not in out:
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

    def _fill(self, b, t_end, ix):
        """Fragmenty w (b, t_end] bez znanej próbki w odległości ≤ 1 fragmentu, rozłożone równo (do `par`)."""
        e = self.seg_of(t_end)
        if e is None:
            e = len(self.grid) - 1
        known = set(ix)
        free = [i for i in range(b + 1, e + 1) if not ({i - 1, i, i + 1} & known)]
        if len(free) <= self.par:
            return free
        return [free[round(j * (len(free) - 1) / (self.par - 1))] for j in range(self.par)]

    def _labels(self):
        ix = sorted(self.known)
        return ix, hysteresis([self.known[i] for i in ix], self.enter, self.exit)

    def _plan(self):
        g, k, so = self.grid, self.k, self.seg_of
        if not self.known:
            m = so(self.M)
            if m is None:
                m = so(0.0) or 0
            return [m + j * k for j in range(-1, max(4, self.par) - 1)]   # par=4: m−k…m+2k; par=8: m−k…m+6k
        ix, L = self._labels()
        for n in range(len(ix) - 1):
            a, b = ix[n], ix[n + 1]
            if L[n] or not L[n + 1] or (a, b) in self.rejected:
                continue
            req = []
            for d in (self.confirm / 2, self.confirm):           # pełne `confirm` s za przejściem
                if not any(g[b] + d - 7 <= g[i] <= g[b] + d + 7 for i in ix):
                    req.append(so(g[b] + d))
            # każda próbka R w oknie potwierdzenia: sprawdź sąsiednie fragmenty („dwa R z rzędu” = sąsiednie
            # fragmenty, nie sąsiednie próbki; przy rzadkich próbkach 3-fragmentowy blok wyglądał jak 1 R)
            rs = [i for i, l in zip(ix, L) if g[b] < g[i] <= g[b] + self.confirm + 7 and not l]
            req = self._new(req + [j for i in rs for j in (i - 1, i + 1) if j > b])
            if not req:
                after = [(g[i], l) for i, l in zip(ix, L) if g[b] < g[i] <= g[b] + self.confirm + 7]
                labs = [True] + [l for _, l in after]
                two_r = any(not labs[j] and not labs[j + 1] for j in range(len(labs) - 1))
                short = not after or after[-1][0] < g[b] + self.confirm - 7
                if sum(labs) < 0.8 * len(labs) and not two_r and not short:
                    fill = self._new(self._fill(b, g[b] + self.confirm, ix))
                    if fill:                           # mało próbek (np. 1 R na 4): zagęść okno, zanim odrzucisz
                        return fill
                if sum(labs) < 0.8 * len(labs) or two_r or short:
                    self.rejected.add((a, b))
                    continue
            if b - a > self.fine_gap:                  # zawężanie (do sąsiednich fragmentów przy fine_gap=1)
                q = max(1, self.par - len(req))
                pts = sorted({a + max(1, round((b - a) * (j + 1) / (q + 1))) for j in range(q)})
                return req + [p for p in pts if a < p < b]
            if req:
                return req
            j = n                                      # długość bloku R przed przejściem
            while j > 0 and not L[j - 1]:
                j -= 1
            r_first = ix[j]
            p_prev = ix[j - 1] if j > 0 else None
            if g[b] - g[r_first] < self.min_block:
                if p_prev is None:                     # brak próbki przed blokiem: sprawdź fragment,
                    chk = self._new([so(g[b] - self.min_block - 0.5)])   # który musiałby być jeszcze w bloku
                    if chk:
                        return chk
                    self.rejected.add((a, b))          # krawędź okna – nie da się potwierdzić bloku
                    continue
                if r_first - p_prev > 1:
                    q = self.par
                    return sorted({p_prev + max(1, round((r_first - p_prev) * (u + 1) / (q + 1))) for u in range(q)})
                self.rejected.add((a, b))              # krótki spadek (ciemna/jasna scena), nie blok reklam
                continue
            starts_p = bool(L[0])
            if starts_p and g[r_first] > self.overrun:
                self.result = (None, "samo P", "blok bez logo zaczyna się po EPG+%d s – to przerwa w programie" % self.overrun)
                return []
            self.result = (b, "P→R→P" if starts_p else "R→P", "przejście reklamy → program")
            self.boundary = (a, b)
            return []
        if not any(L):                                 # same R: skoki do przodu
            return [ix[-1] + k * 2 ** q for q in range(self.par)]
        if all(L):                                     # same P: wstecz i do przodu
            i0, i1 = ix[0], ix[-1]
            req = self._new([i0 - k, i0 - 2 * k] + ([i1 + k, i1 + 2 * k] if g[i1] < self.overrun else []))
            if not req:
                self.result = (None, "samo P", "logo przez całe okno – program już trwa, nie przewijam")
            return req
        fr = next(i for i, l in zip(ix, L) if not l)   # P…R bez powrotu logo
        if L[0] and g[fr] > self.overrun:
            self.result = (None, "samo P", "logo znika dopiero po EPG+%d s – przerwa w programie" % self.overrun)
            return []
        return [ix[-1] + k * 2 ** q for q in range(self.par)]


def _only_dips(kf, exit_, max_dip):
    """Czy po pojawieniu się logo każde jego zniknięcie (ciąg klatek ≤ exit) trwa ≤ max_dip s.
    Długość = od pierwszej klatki bez logo do następnej z logo; ciąg na końcu okna liczy się do
    ostatniej klatki + 1 s (dłuższe przerwy za granicą wyklucza potwierdzenie planera)."""
    j = 0
    while j < len(kf):
        if kf[j][1] > exit_:
            j += 1
            continue
        k = j
        while k < len(kf) and kf[k][1] <= exit_:
            k += 1
        end = kf[k][0] if k < len(kf) else kf[-1][0] + 1.0
        if end - kf[j][0] > max_dip:
            return False
        j = k
    return True


def logo_rise(keyframes, t_logo, exit_):
    """Początek narastania logo: najwcześniejsza klatka przed t_logo, od której do t_logo wszystkie
    klatki są > exit. Belka TVN 24 wjeżdża ~3 s (wyniki 0,30 → 0,40), a przy masce z 16 klatek t_logo
    wypada 2 s później niż przy pełnej; okno `before` liczone od t_logo gubiło wtedy czarną planszę."""
    ts = [t for t, _ in keyframes]
    i = ts.index(t_logo)
    while i > 0 and keyframes[i - 1][1] > exit_:
        i -= 1
    return keyframes[i][0]


def land(keyframes, enter, exit_, silence=(), black=(), before=15.0, after=0.5, default_back=1.5,
         near=3.0, strong=1.0, max_dip=6.0):
    """Dokładny punkt startu w granicznym fragmencie.

    keyframes: [(czas, wynik)] rosnąco; silence/black: [(start, koniec)] w tej samej skali.
    t_logo = pierwsza klatka kluczowa z logo (≥ enter), po której logo znika najwyżej na max_dip s
    naraz. Sprawdzian 5.12 (Nowa TV, Polsat Cafe, TVP 2): jasne błyski i jasna czołówka chowają logo
    na 1–5 s; reguła „logo już nigdy nie znika” przesuwała start o 2–10 s w głąb czołówki.
    Koszt: TVP 1 4.12 ląduje zaraz po planszy „Reklama”, 20 s przed czołówką Wiadomości, bo studio
    i spot wizerunkowy TVP mają logo (strona bezpieczna: widz ogląda autopromocję kanału).
    Kandydaci: koniec ciszy/czerni
      - w [t_logo − near, t_logo + after] dowolnej długości,
      - w [t_rise − before, t_logo − near) tylko trwającej ≥ strong s, t_rise = logo_rise()
        (plansza „reklama”, czerń kończąca blok), bo krótka cisza 0,2–0,5 s to zwykle przerwa MIĘDZY spotami (TV4 5.12: cisza
        0,4 s 12 s przed logo, wylądowałoby w środku reklam).
    Ląduje na końcu OSTATNIEGO kandydata; bez kandydatów 1,5 s przed t_logo (lepiej pokazać 2 s
    końcówki planszy niż uciąć początek dialogu).
    before = 15 s, a nie 3 s: czołówka programu bywa bez oprawy kanału (TVN 24 „Tak jest”: plansza
    „reklama” i czerń do +6,0 s (4,3 s), czołówka 12 s bez belki, belka od +18,5 s)."""
    t_logo = None
    for i, (t, s) in enumerate(keyframes):
        if s >= enter and _only_dips(keyframes[i:], exit_, max_dip):
            t_logo = t
            break
    if t_logo is None:
        return None, None, "brak stabilnego logo w granicznym fragmencie"
    t_rise = logo_rise(keyframes, t_logo, exit_)
    cands = []
    for s, e in list(silence) + list(black):
        if s > t_logo + after or e < t_rise - before:
            continue
        if e >= t_logo - near or e - s >= strong:
            cands.append(e)
    if cands:
        x = max(min(e, t_logo + after) for e in cands)
        return max(x, t_rise - before), t_logo, "koniec ciszy/czerni"
    return t_logo - default_back, t_logo, "brak ciszy/czerni: %.1f s przed logo" % default_back
