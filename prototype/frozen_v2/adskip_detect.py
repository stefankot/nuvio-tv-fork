"""
Wspólny detektor oprawy kanału (prototyp silnika adskip-core). Używają go catchup_probe.py
i prototype/adprobe.py. Logika (uczenie maski, wynik, progi, reguły, planer) nie robi I/O;
osobno są pomocnicze funkcje dekodowania przez ffmpeg.

Najważniejsze decyzje (uzasadnienie w PROMPT.md, sekcja 4):
  * klatka: pierwsza klatka kluczowa fragmentu, bez usuwania przeplotu (6.12: yadif nic nie zmieniał
    w wynikach na 24 programach, a kosztował ~1/3 czasu dekodowania), skalowanie RAZ (area)
    prosto do 384×216 w skali szarości, bez pośredniego JPEG;
  * maska uczona dwuetapowo: wstępna (stałość ≥ 0,45) → odrzucenie klatek z dolnego klastra
    (reklamy) → końcowa (stałość ≥ 0,80) tylko z klatek programu;
  * pasy letterbox wycinane tylko, gdy obszar za linią jest naprawdę czarny;
  * maska dzielona na składowe spójne (logo, zegar, belka, piktogram wieku) oceniane osobno;
  * wynik klatki: korelacja kształtu gradientu (NCC, niezależna od kontrastu) liczona tylko w ramkach
    (ROI) głównej składowej i do 3 stabilnych („mainbest”), wzorzec znormalizowany przy nauce;
  * progi względem mediany programu (enter 0,5×, exit 0,3×), z histerezą od pierwszej jednoznacznej próbki;
  * planer: wyszukiwanie od mediany przesunięcia M falami równoległych próbek, potwierdzenie
    60 s, minimalna długość bloku, trzy stany okna (samo P / R→P / samo R); nieudana próbka
    (None) to stan „nieznany”, nie reklama.

Optymalizacja 6.12.2026 (analiza zewnętrzna, poprawki P1–P10): stan „nieznany” w planerze, indeks
klatki w logo_rise, histereza od jednoznacznej próbki, usunięte _fill/Otsu/cechy edge i ori,
wczesne odrzucenie kandydata, skalowanie z `par`, podpowiedź pełnych fragmentów granicy na zapas,
jedno wywołanie ffmpeg dla klatek kluczowych, odporne parowanie ciszy.
"""
import math
import json
import re
import subprocess

import numpy as np

W, H = 384, 216
EDGE = 36.0          # próg krawędzi przy ocenie
LEARN_EDGE = 24.0    # niższy próg przy nauce (półprzezroczyste logo, np. TV4)
# Bez yadif od 6.12 (eksperyment 2, SPRAWDZENIE_2026-12-06.md): 24/24 programów z tym samym lądowaniem
# i stanem, dekodowanie klatki 181 → 122 ms (mediana). Dawniej: ...,yadif=mode=0:parity=-1:deint=1
VF_KEY = "select='eq(pict_type,I)'"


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
    """Wszystkie klatki kluczowe pliku → [(czas_od_początku_pliku_s, luma)].
    Jedno wywołanie ffmpeg z filtrem showinfo: czasy i obrazy pochodzą z tego samego łańcucha
    filtrów, więc liczba klatek nie rozjeżdża się (wcześniej ffprobe bez yadif + ffmpeg z yadif,
    ryzyko na 1080i PAFF)."""
    vf = VF_KEY + ",scale=%d:%d:flags=area,format=gray,showinfo" % (W, H)
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-skip_frame", "nokey", "-i", ts_path,
                        "-map", "0:v:0", "-vf", vf, "-vsync", "0", "-f", "rawvideo", "pipe:1"],
                       capture_output=True, timeout=timeout)
    stderr = r.stderr.decode("utf-8", "replace")
    times = [float(x) for x in re.findall(r"pts_time:(-?[\d.]+)", stderr)]
    n = min(len(r.stdout) // (W * H), len(times))
    t0 = times[0] if times else 0.0
    return [(times[k] - t0, np.frombuffer(r.stdout[k * W * H:(k + 1) * W * H], np.uint8)
             .reshape(H, W).astype(np.float32)) for k in range(n)]


def silences(ts_path, noise_db=-45, min_s=0.2, timeout=120):
    """Cisza w dźwięku → [(start_s, koniec_s)] względem początku pliku."""
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", ts_path, "-map", "0:a:0?", "-af",
                        "silencedetect=n=%ddB:d=%s" % (noise_db, min_s), "-f", "null", "-"],
                       capture_output=True, text=True, timeout=timeout)
    return _pairs(r.stderr, r"silence_start: (-?[\d.]+)", r"silence_end: (-?[\d.]+)", _start_time(ts_path))


def blacks(ts_path, timeout=120):
    """Czarne klatki → [(start_s, koniec_s)] względem początku pliku."""
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", ts_path, "-map", "0:v:0", "-vf",
                        "scale=192:108,blackdetect=d=0.04:pic_th=0.92:pix_th=0.10", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=timeout)
    out = []
    t0 = _start_time(ts_path)
    for m in re.finditer(r"black_start:(-?[\d.]+) black_end:(-?[\d.]+)", r.stderr):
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
    """Sekwencyjne parowanie zdarzeń start/koniec: osierocony koniec (bez startu) jest pomijany,
    start bez końca dostaje 1 s. Wcześniej pary szły po indeksach i jeden osierocony koniec
    przesuwał wszystkie dalsze pary."""
    out, cur = [], None
    for m in re.finditer("(?:%s)|(?:%s)" % (a_re, b_re), text):
        if m.group(1) is not None:
            if cur is not None:
                out.append((cur, cur + 1.0))
            cur = float(m.group(1)) - t0
        elif cur is not None:
            out.append((cur, float(m.group(2)) - t0))
            cur = None
    if cur is not None:
        out.append((cur, cur + 1.0))
    return out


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


# ───────────────────────────────── maska kanału ─────────────────────────────────
class ChannelModel:
    """Maska oprawy kanału: składowe spójne trwałych krawędzi + wzorce gradientu.

    lumas: klatki uczące (luma H×W). Najlepiej z kilku różnych programów (pamięć kanału),
    wtedy napisy programu, plakietki „premiera” i piktogramy wieku odpadają same."""

    def __init__(self, lumas, pre_persist=0.45, keep_frac=0.6, persist=0.80, min_px=12, region=None):
        """region: mapa logiczna H×W, poza którą maski nie ma (v2: zapasowa maska narożna)."""
        G_all = np.stack([gradients(g)[2] for g in lumas])
        E = G_all > LEARN_EDGE
        if region is not None:
            E = E & region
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
            mags = G_all[keep, y0:y1, x0:x1].mean(axis=0)
            # korelacja tylko na pikselach maski z marginesem 1 px: zmieniający się tekst belki
            # informacyjnej (TVN 24) nie wchodzi do porównania. Wzorzec znormalizowany raz, przy nauce.
            near = dilate(c[y0:y1, x0:x1])
            t = mags[near]
            t_zm = t - t.mean()
            self.comps.append({"mask": c, "box": box, "px": int(c.sum()), "near": near,
                               "persist": float(p[c].mean()), "t_zm": t_zm, "t_norm": float(np.linalg.norm(t_zm))})
        self.mask = np.zeros((H, W), bool)
        for c in self.comps:
            self.mask |= c["mask"]
        order = sorted(range(len(self.comps)), key=lambda i: -self.comps[i]["persist"] * self.comps[i]["px"])
        self.main = order[0] if order else None
        stable = [i for i in order if self.comps[i]["persist"] >= 0.9 and i != self.main]
        self.stable = stable[:3]
        # oceniane są tylko składowe „mainbest”: główna + do 3 stabilnych
        self.active = ([self.comps[self.main]] + [self.comps[i] for i in self.stable]) if self.main is not None else []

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

    def score(self, g):
        """Wynik klatki (ncc, „mainbest”): największa korelacja kształtu gradientu wśród aktywnych
        składowych (główna + do 3 stabilnych), wartości ujemne → 0. Gradient liczony tylko w ramkach
        (ROI) aktywnych składowych, wzorzec znormalizowany przy nauce; wynik jak przy pełnoekranowym
        gradiencie i np.corrcoef, ale ~20× szybciej."""
        best = 0.0
        for c in self.active:
            y0, y1, x0, x1 = c["box"]
            gx = np.zeros((y1 - y0, x1 - x0), np.float32)
            gy = np.zeros((y1 - y0, x1 - x0), np.float32)
            cs, ce = max(1, x0) - x0, min(W - 1, x1) - x0
            rs, re_ = max(1, y0) - y0, min(H - 1, y1) - y0
            gx[:, cs:ce] = g[y0:y1, x0 + cs + 1:x0 + ce + 1] - g[y0:y1, x0 + cs - 1:x0 + ce - 1]
            gy[rs:re_, :] = g[y0 + rs + 1:y0 + re_ + 1, x0:x1] - g[y0 + rs - 1:y0 + re_ - 1, x0:x1]
            a = (np.abs(gx) + np.abs(gy))[c["near"]]
            a_zm = a - a.mean()
            a_norm = float(np.linalg.norm(a_zm))
            if a_norm > 1e-3 * math.sqrt(len(a)) and c["t_norm"] > 0.0:
                best = max(best, float(np.dot(a_zm, c["t_zm"]) / (a_norm * c["t_norm"])))
        return best

    def summary(self):
        return {"mask_px": int(self.mask.sum()), "learn_frames": self.n_learn, "kept_frames": len(self.kept),
                "components": [{"px": c["px"], "persist": round(c["persist"], 2),
                                "box_y0y1x0x1": [int(v) for v in c["box"]]} for c in self.comps],
                "main": self.main, "stable": self.stable}


# ───────────────────────────────── progi i etykiety ─────────────────────────────────
def thresholds(learn_scores, programme_scores):
    """Progi z wyników klatek uczących. programme_scores = wyniki klatek uznanych za program."""
    med = float(np.median(programme_scores)) if len(programme_scores) else 0.0
    return {"median": med, "enter": 0.50 * med, "exit": 0.30 * med}


def hysteresis(scores, enter, exit_):
    """Etykiety P/R w kolejności czasu, z histerezą (wejście ≥ enter, zejście ≤ exit).
    Stan początkowy z pierwszej jednoznacznej próbki (≥ enter albo ≤ exit): pojedyncza próbka
    pomiędzy progami na lewym brzegu nie tworzy już fałszywego R przed P (Polsat Cafe, par=6)."""
    init = None
    for s in scores:
        if s >= enter or s <= exit_:
            init = s >= enter
            break
    if init is None:
        init = bool(scores) and scores[0] >= (enter + exit_) / 2
    out, state = [], init
    for s in scores:
        if state and s <= exit_:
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
    (≥ 80% P, bez dwóch sąsiednich fragmentów R; każda próbka R w oknie dostaje sprawdzenie obu
    sąsiadów, bo pojedyncza ciemna scena programu przy 4 próbkach daje 75%; dwa sąsiednie R w oknie
    odrzucają kandydata od razu) i sprawdzenie, że blok R ma ≥ min_block s (liczone od pierwszego
    fragmentu R do pierwszego fragmentu P, czyli ≥ 3 fragmenty R z rzędu). Pojedyncza ciemna klatka
    programu nie jest blokiem: jeśli przed blokiem nie ma jeszcze próbki, planer ją dobiera.
    Bez przejścia: same R → skoki do przodu (do `hi`); same P → wstecz (najwyżej do `lo`) i do przodu
    (najwyżej do EPG+overrun), razem do `par` próbek. Trzy stany wyniku: „R→P”/„P→R→P” (przewiń),
    „samo P”, „samo R” (nie przewijaj). Odrzucony kandydat jest pamiętany po fragmencie b.
    feed(i, None) = próbka nieudana: fragment wypada z planu, nie liczy się jako R.
    lo = −120 s: przejście 2,5 min przed EPG (TVP Info 5.12) to koniec poprzedniego programu.
    Koniec szukania: przedział R→P zawężony do sąsiednich fragmentów, boundary = (a, b); fragmenty a…b
    (i wcześniejsze, jeśli logo wjeżdża wolno) pobiera się w całości do land(). Przy nieudanych próbkach
    pomiędzy a i b przedział bywa szerszy niż 1 fragment."""

    def __init__(self, grid, enter, exit_, M=0.0, par=4, step=20.0, confirm=60.0, lo=-120.0, hi=600.0,
                 overrun=180.0, min_block=15.0, max_probes=None, confirm_at=None, min_block_low=None,
                 hi_ext=None, promo=False, promo_range=(60.0, 150.0), flicker=False, flicker_n=None):
        """v2 (wszystkie domyślnie wyłączone, wtedy zachowanie jak v1):
        confirm_at: punkty potwierdzenia [s za przejściem] zamiast (confirm/2, confirm);
        min_block_low: blok krótszy niż min_block, ale ≥ min_block_low, jest przyjmowany z pewnością LOW;
        hi_ext: leniwe przedłużenie okna w prawo (rekomendacja #5), gdy ostatnia próbka przy `hi` to wciąż R;
        promo: profil PROMO_WITH_LOGO (#2) – po przejściu R→P sprawdź +60…+150 s; blok R tam = to były
        zapowiedzi z logo, szukaj dalej;
        flicker: bramka migotania (#1) od początku; flicker_n: tyle osobnych P→R→P włącza ją w trakcie."""
        self.grid = list(grid)
        diffs = sorted(y - x for x, y in zip(self.grid, self.grid[1:]))
        self.seg = diffs[len(diffs) // 2] if diffs else 6.4
        self.k = max(1, int(round(step / self.seg)))
        self.enter, self.exit, self.M, self.par = enter, exit_, M, par
        self.confirm, self.lo, self.hi, self.overrun = confirm, lo, hi, overrun
        self.min_block = min_block
        # limit próbek rośnie z równoległością (stałe 28 przy par=8 kończyło TTV „limitem”)
        self.max_probes = max_probes if max_probes is not None else max(28, 5 * par + 8)
        self.known = {}
        self.failed = set()           # fragmenty, których nie udało się pobrać/zdekodować (stan „nieznany”)
        self.asked = set()
        self.rounds = 0
        self.result = None
        self.boundary = None
        self.rejected = set()
        self.confirm_at = tuple(confirm_at) if confirm_at else (confirm / 2, confirm)
        self.min_block_low = min_block_low
        self.hi_ext, self.extended = hi_ext, False
        self.promo, self.promo_range, self.promo_ok, self.promo_skipped = promo, promo_range, set(), []
        self.promo_pairs = {}         # b → (a, stan): granice odrzucone jako „zapowiedzi z logo”
        self.flicker, self.flicker_n = False, flicker_n
        if flicker:
            self._set_flicker()
        self.confidence, self.conf_why = None, ""

    def _set_flicker(self):
        """Bramka migotania: 3 punkty potwierdzenia (+15, +30, +60 s), blok ≥ 30 s, bez bloków LOW."""
        self.flicker = True
        self.confirm_at = (15.0, 30.0, 60.0)
        self.min_block = max(self.min_block, 30.0)
        self.min_block_low = None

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
        return (i is not None and 0 <= i < len(self.grid) and i not in self.failed
                and self.grid[i] + self.seg > self.lo and self.grid[i] <= self.hi)

    def feed(self, i, score):
        """score = wynik pierwszej klatki kluczowej albo None, gdy pobranie/dekodowanie się nie udało.
        None NIE jest reklamą: fragment wypada z planu i nie udaje bloku R."""
        if score is None:
            self.failed.add(i)
        else:
            self.known[i] = score

    def _new(self, idx):
        """Fragmenty jeszcze nie pytane. Zamiast nieudanego fragmentu – obaj sąsiedzi: przy kroku k = 3
        każdy blok 3 fragmentów nadal zawiera próbkę (sam None zostawiał dziurę 2k i gubił blok)."""
        out = []
        for i in idx:
            for j in ((i - 1, i + 1) if i in self.failed else (i,)):
                if self._ok(j) and j not in self.known and j not in self.asked and j not in out:
                    out.append(j)
        return out

    def _needs_ext(self):
        """#5: ostatnia próbka przy `hi` to wciąż R, a blok zaczął się przed EPG+overrun (albo wszystko R)."""
        if not self.hi_ext or self.extended or not self.known:
            return False
        ix, L = self._labels()
        if L[-1]:
            return False
        hi_i = self.seg_of(self.hi)
        if hi_i is None or ix[-1] < hi_i - self.k:
            return False
        j = len(L) - 1
        while j > 0 and not L[j - 1]:
            j -= 1
        return j == 0 or self.grid[ix[j]] <= self.overrun

    def _extend(self):
        self.extended = True
        self.hi = self.hi_ext
        self.max_probes += 2 * self.par

    def next_wave(self):
        wave = self._next_wave()
        if not wave and self.result and self.result[0] is None and self.promo_skipped:
            self._promo_fallback()
        return wave

    def _promo_fallback(self):
        """PROMO_WITH_LOGO bez drugiej granicy: blok R w +60…+150 s był przerwą wewnątrz programu
        (np. plansza sponsora), nie końcem zapowiedzi. Zamiast „nie przewijam” – pierwsza odrzucona
        granica z pewnością LOW (przycisk zamiast automatu)."""
        b = self.promo_skipped[0]
        a, state = self.promo_pairs[b]
        prev = self.result
        self.result = (b, state, "przejście reklamy → program (PROMO: dalszej granicy brak – pierwsza)")
        self.boundary = (a, b)
        self.confidence = "LOW"
        self.conf_why = "PROMO: po odrzuceniu pierwszej granicy %s (%s)" % (prev[1], prev[2])

    def _next_wave(self):
        if self.result:
            return []
        if len(self.asked) >= self.max_probes:
            if self._needs_ext():
                self._extend()
            else:
                self.result = (None, "limit", "limit próbek – nie przewijam")
                return []
        wave = self._new(self._plan())[: self.par]
        if not wave and not self.result and self._needs_ext():
            self._extend()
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

    def _jump(self, last_i):
        """Skoki do przodu k·2^q, ale tylko do `hi`; wolne sloty przy dużym `par` rozkładają się
        równo do `hi` (wcześniej przy par=8 połowa próbek wypadała poza okno, do +2458 s)."""
        hi_i = self.seg_of(self.hi)
        if hi_i is None:
            hi_i = len(self.grid) - 1
        rem = hi_i - last_i
        if rem <= 0:
            return []
        pts = [last_i + self.k * 2 ** q for q in range(self.par) if last_i + self.k * 2 ** q <= hi_i]
        if len(pts) < self.par:
            for q in range(1, self.par + 1):
                p = last_i + max(1, round(rem * q / self.par))
                if p <= hi_i and p not in pts:
                    pts.append(p)
        return sorted(pts)

    def speculative_boundary(self, free_slots, already_fetched=(), max_gap=3):
        """Pełne fragmenty granicy do pobrania „na zapas” w wolnych slotach bieżącej fali
        (gdy len(wave) < par i jest już wąski kandydat R→P, przedział ≤ max_gap fragmentów):
        b, b−1, … do a−2. Jeśli kandydat zostanie odrzucony, kosztuje to transfer (~4 MB na fragment), nie czas:
        przy 6–8 naraz średnio 1 zbędny pełny fragment na program."""
        if free_slots <= 0 or not self.known or self.result:
            return []
        ix, L = self._labels()
        for n in range(len(ix) - 1):
            a, b = ix[n], ix[n + 1]
            if L[n] or not L[n + 1] or b in self.rejected:
                continue
            if b - a <= max_gap:
                cands = range(b, max(-1, a - 3), -1)
                return [c for c in cands if 0 <= c < len(self.grid) and c not in already_fetched][:free_slots]
        return []

    def _labels(self):
        ix = sorted(self.known)
        return ix, hysteresis([self.known[i] for i in ix], self.enter, self.exit)

    def _flicker_count(self, L):
        """Liczba osobnych P→R→P (ciąg R z P po obu stronach) w etykietach próbek."""
        n, j = 0, 0
        while j < len(L):
            if L[j]:
                j += 1
                continue
            k = j
            while k < len(L) and not L[k]:
                k += 1
            if j > 0 and k < len(L):
                n += 1
            j = k
        return n

    def _plan(self):
        g, k, so = self.grid, self.k, self.seg_of
        if not self.known:
            m = so(self.M)
            if m is None:
                m = so(0.0) or 0
            return [m + j * k for j in range(-1, max(4, self.par) - 1)]   # par=4: m−k…m+2k; par=8: m−k…m+6k
        ix, L = self._labels()
        if self.flicker_n and not self.flicker and self._flicker_count(L) >= self.flicker_n:
            self._set_flicker()
        lab = dict(zip(ix, L))
        for n in range(len(ix) - 1):
            a, b = ix[n], ix[n + 1]
            if L[n] or not L[n + 1] or b in self.rejected:
                continue
            cmax = max(self.confirm_at)
            win = [(i, l) for i, l in zip(ix, L) if g[b] < g[i] <= g[b] + cmax + 7]
            # wczesne odrzucenie: w oknie potwierdzenia są już dwa sąsiednie fragmenty R
            if any(not win[j][1] and not win[j + 1][1] and win[j + 1][0] - win[j][0] == 1
                   for j in range(len(win) - 1)):
                self.rejected.add(b)
                continue
            req = []
            for d in self.confirm_at:                          # punkty potwierdzenia za przejściem
                tol = min(7.0, d / 3)
                if not any(g[b] + d - tol <= g[i] <= g[b] + d + tol for i in ix):
                    req.append(so(g[b] + d))
            # każda próbka R w oknie potwierdzenia: sprawdź sąsiednie fragmenty („dwa R z rzędu” = sąsiednie
            # fragmenty, nie sąsiednie próbki; przy rzadkich próbkach 3-fragmentowy blok wyglądał jak 1 R)
            rs = [i for i, l in win if not l]
            req = self._new(req + [j for i in rs for j in (i - 1, i + 1) if j > b])
            clean = True
            if not req:
                labs = [True] + [l for _, l in win]
                clean = all(labs)
                two_r = any(not labs[j] and not labs[j + 1] for j in range(len(labs) - 1))
                short = not win or g[win[-1][0]] < g[b] + cmax - 7
                if sum(labs) < 0.8 * len(labs) or two_r or short:
                    self.rejected.add(b)
                    continue
            # zawężanie do sąsiednich fragmentów; gdy wszystkie fragmenty pomiędzy są nieudane, przedział
            # (a, b) zostaje: granicę rozstrzygają pełne fragmenty a…b (pobierane z ponawianiem)
            inner = [i for i in range(a + 1, b) if i not in self.failed]
            if b - a > 1 and inner:
                q = max(1, self.par - len(req))
                pts = sorted({a + max(1, round((b - a) * (j + 1) / (q + 1))) for j in range(q)})
                return self._new(req + [p for p in pts if a < p < b]) or [inner[len(inner) // 2]]
            if req:
                return req
            j = n                                      # długość bloku R przed przejściem
            while j > 0 and not L[j - 1]:
                j -= 1
            r_first = ix[j]
            p_prev = ix[j - 1] if j > 0 else None
            low = []
            if g[b] - g[r_first] < self.min_block:
                if p_prev is None:                     # brak próbki przed blokiem: sprawdź fragment,
                    chk = self._new([so(g[b] - self.min_block - 0.5)])   # który musiałby być jeszcze w bloku
                    if chk:
                        return chk
                    self.rejected.add(b)               # krawędź okna – nie da się potwierdzić bloku
                    continue
                if r_first - p_prev > 1:
                    q = self.par
                    pts = self._new(sorted({p_prev + max(1, round((r_first - p_prev) * (u + 1) / (q + 1)))
                                            for u in range(q)}))
                    if pts:
                        return pts
                # krótki spadek (ciemna/jasna scena), nie blok reklam; albo długości bloku nie da się
                # sprawdzić (fragmenty przed blokiem nieudane) – wtedy bezpieczniej nie przewijać.
                # v2: blok min_block_low…min_block s (zwykle 2 fragmenty) przyjęty z pewnością LOW
                if (self.min_block_low is None or g[b] - g[r_first] < self.min_block_low
                        or r_first - p_prev > 1):
                    self.rejected.add(b)
                    continue
                low.append("krótki blok %.0f s" % (g[b] - g[r_first]))
            starts_p = bool(L[0])
            if starts_p and g[r_first] > self.overrun:
                self.result = (None, "samo P", "blok bez logo zaczyna się po EPG+%d s – to przerwa w programie" % self.overrun)
                return []
            if self.promo and b not in self.promo_ok:
                # PROMO_WITH_LOGO: czy w +60…+150 s za przejściem jest jeszcze blok R (≥ 2 sąsiednie fragmenty)?
                r0, r1 = self.promo_range
                rng = [i for i in range(b + 1, len(g)) if g[b] + r0 <= g[i] <= g[b] + r1 and self._ok(i)]
                req = self._new(rng[::k])
                if req:
                    return req
                lab = dict(zip(*self._labels()))
                rs = [i for i in rng if i in lab and not lab[i]]
                req = self._new([j for i in rs for j in (i - 1, i + 1)])
                if req:
                    return req
                if any(i + 1 in lab and not lab[i + 1] for i in rs):
                    self.promo_skipped.append(b)
                    self.promo_pairs[b] = (a, "P→R→P" if starts_p else "R→P")
                    self.rejected.add(b)               # pierwsze przejście = zapowiedzi z logo; szukaj dalej
                    continue
                self.promo_ok.add(b)
                if rs:
                    low.append("pojedyncze R w +60…+150 s (możliwe zapowiedzi)")
            if not clean:
                low.append("w oknie potwierdzenia pojedyncze R")
            self.result = (b, "P→R→P" if starts_p else "R→P", "przejście reklamy → program")
            self.boundary = (a, b)
            self.confidence = "LOW" if low else "HIGH"
            self.conf_why = "; ".join(low)
            return []
        if not any(L):                                 # same R: skoki do przodu
            return self._jump(ix[-1])
        if all(L):                                     # same P: wstecz i do przodu, do `par` próbek
            i0, i1 = ix[0], ix[-1]                     # (gdy lewa strona doszła do `lo`, sloty idą w prawo)
            left, p = [], i0 - k
            while self._ok(p) and len(left) < self.par:
                left.append(p)
                p -= k
            right, p = [], i1 + k
            while self._ok(p) and g[p] <= self.overrun and len(right) < self.par:
                right.append(p)
                p += k
            comb = []
            for j in range(self.par):
                comb += right[j:j + 1] + left[j:j + 1]
            req = self._new(comb)
            if not req:
                self.result = (None, "samo P", "logo przez całe okno – program już trwa, nie przewijam")
            return req
        fr = next(i for i, l in zip(ix, L) if not l)   # P…R bez powrotu logo
        if L[0] and g[fr] > self.overrun:
            self.result = (None, "samo P", "logo znika dopiero po EPG+%d s – przerwa w programie" % self.overrun)
            return []
        return self._jump(ix[-1])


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


def logo_rise(keyframes, t_logo, exit_, idx=None):
    """Początek narastania logo: najwcześniejsza klatka przed t_logo, od której do t_logo wszystkie
    klatki są > exit. Belka TVN 24 wjeżdża ~3 s (wyniki 0,30 → 0,40), a przy masce z 16 klatek t_logo
    wypada 2 s później niż przy pełnej; okno `before` liczone od t_logo gubiło wtedy czarną planszę.
    idx = indeks klatki t_logo z find_logo(). Bez niego brana jest pierwsza klatka o czasie t_logo, a przy
    zdublowanych PTS (TVP 1: 39,2 s z wynikami 0,16 i 0,72) to bywa zła klatka i t_rise cofa się za daleko."""
    if idx is None:
        ts = [t for t, _ in keyframes]
        idx = ts.index(t_logo)
    i = idx
    while i > 0 and keyframes[i - 1][1] > exit_:
        i -= 1
    return keyframes[i][0]


def find_logo(keyframes, enter, exit_, max_dip=6.0):
    """(t_logo, indeks) pierwszej klatki z logo (≥ enter), po której logo znika najwyżej na max_dip s
    naraz; (None, None), gdy takiej nie ma. keyframes: [(czas, wynik)] posortowane STABILNIE po czasie."""
    for i, (t, s) in enumerate(keyframes):
        if s >= enter and _only_dips(keyframes[i:], exit_, max_dip):
            return t, i
    return None, None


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
    t_logo, t_idx = find_logo(keyframes, enter, exit_, max_dip)
    if t_logo is None:
        return None, None, "brak stabilnego logo w granicznym fragmencie"
    t_rise = logo_rise(keyframes, t_logo, exit_, idx=t_idx)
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


# ═════════════════════════════ v2 (analiza zewnętrzna „AdSkip v2”, 6.12.2026) ═════════════════════════════
# Profilowany detektor: strażnik pustej maski + maska narożna (#1), bramka migotania (#1), profile kanału
# STD_LOGO / PROMO_WITH_LOGO / ALWAYS_ON_LOGO / NEWS_BAR (#2, #3), plansze (bumpery) uczone OCR w tle (#2),
# leniwa granica (#4), przedłużenie okna do +900 s (#5, w StartPlanner), pewność HIGH/LOW (#6).
STD, PROMO, ALWAYS, NEWS = "STD_LOGO", "PROMO_WITH_LOGO", "ALWAYS_ON_LOGO", "NEWS_BAR"


def corner_region(fw=0.20, fh=0.20):
    """4 narożniki 0,20 W × 0,20 H (tam stoją logo kanałów i znaczki transmisji)."""
    r = np.zeros((H, W), bool)
    cw, ch = int(round(W * fw)), int(round(H * fh))
    r[:ch, :cw] = r[:ch, -cw:] = r[-ch:, :cw] = r[-ch:, -cw:] = True
    return r


def corner_model(lumas):
    """Zapasowa maska narożna z 8–10 klatek bieżącego programu (+10…+45 min od EPG), min_px = 8."""
    return ChannelModel(lumas, region=corner_region(), min_px=8)


def model_thresholds(model, lumas):
    """Progi jak w adprobe: wyniki klatek uczących, mediana z klatek zachowanych jako program."""
    ls = [model.score(g) for g in lumas]
    return thresholds(ls, [ls[k] for k in model.kept] if model.kept else ls), ls


def mask_usable(model, thr, min_median=0.15):
    """#1 strażnik pustej/słabej maski: bez aktywnych składowych albo mediana < 0,15 → nie ma czym szukać."""
    return bool(model.active) and thr["median"] >= min_median


def main_width(model):
    if model.main is None:
        return 0
    y0, y1, x0, x1 = model.comps[model.main]["box"]
    return x1 - x0


def is_news_bar(model):
    """#3: belka informacyjna – maska > 1800 px albo główna składowa szersza niż 0,5 W."""
    return int(model.mask.sum()) > 1800 or main_width(model) > 0.5 * W


def always_on_frac(learn_scores, thr):
    """Odsetek klatek uczących (30 z 3 h) z wynikiem > 0,5 × mediana (= próg enter)."""
    ls = list(learn_scores)
    return sum(x > 0.5 * thr["median"] for x in ls) / len(ls) if ls else 0.0


def is_always_on(learn_scores, thr, frac=0.92):
    """#2 ALWAYS_ON_LOGO: > 92 % klatek uczących z logo (jak Comskip logo_percentile 0,92): logo także na reklamach."""
    return always_on_frac(learn_scores, thr) > frac


def flicker_static(model, learn_scores, n_comps=10, cv=0.35):
    """#1 bramka migotania (statyczna): > 10 rozproszonych składowych i duży rozrzut wyników klatek programu."""
    if len(model.comps) <= n_comps:
        return False
    ps = np.array([learn_scores[k] for k in model.kept] if model.kept else learn_scores, float)
    return len(ps) > 3 and float(np.std(ps)) / max(1e-6, float(np.median(ps))) > cv


# ─────────────────────────── plansze (bumpery): dHash + NCC środka ───────────────────────────
def _box(g, rows, cols):
    """Średnie w blokach (rows × cols) – skalowanie „area” bez zależności od PIL."""
    hh, ww = g.shape
    ys = np.linspace(0, hh, rows + 1).astype(int)
    xs = np.linspace(0, ww, cols + 1).astype(int)
    return np.array([[g[ys[r]:ys[r + 1], xs[c]:xs[c + 1]].mean() for c in range(cols)] for r in range(rows)])


def dhash(g):
    """64-bitowy dHash: obraz 9×8, bit = jaśniejszy od prawego sąsiada."""
    s = _box(np.asarray(g, np.float32), 8, 9)
    bits = (s[:, :-1] > s[:, 1:]).flatten()
    return int(sum(1 << i for i, b in enumerate(bits) if b))


def hamming(a, b):
    return bin(a ^ b).count("1")


def centre_vec(g):
    """Środek kadru (50 % × 50 %) 27×48, wyzerowana średnia, norma 1 (do NCC)."""
    c = np.asarray(g, np.float32)[H // 4: 3 * H // 4, W // 4: 3 * W // 4]
    v = _box(c, 27, 48).flatten()
    v = v - v.mean()
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-6 else v


BUMPER_WORDS = [  # słownik plansz (rekomendacja #2) → rola wstępna
    (re.compile(r"rekla", re.I), "REKLAMA"),
    (re.compile(r"og[łl]oszeni\w*\s+nadawc|nadawcy", re.I), "OGLOSZENIE_NADAWCY"),
    (re.compile(r"og[łl]oszeni\w*\s+spo[łl]", re.I), "OGLOSZENIE_SPOLECZNE"),
    (re.compile(r"program\w*\s+promocyj|autopromo", re.I), "PROMOCJA"),
    (re.compile(r"informator", re.I), "INFORMATOR"),
    (re.compile(r"ostrze[żz]", re.I), "OSTRZEZENIE"),
    (re.compile(r"za\s+chwil", re.I), "ZA_CHWILE"),
]


def bumper_word(text):
    for rx, w in BUMPER_WORDS:
        if rx.search(text or ""):
            return w
    return None


class BumperLibrary:
    """Pamięć plansz kanału: wpis = dHash + wektor środka + rola (AD_START, AD_END, PROMO_END) + słowo."""

    def __init__(self, entries=()):
        self.entries = list(entries)

    def add(self, g, role, word, src=""):
        h, v = dhash(g), centre_vec(g)
        for e in self.entries:                           # bez duplikatów tej samej planszy
            if hamming(e["hash"], h) <= 6 and float(np.dot(e["vec"], v)) >= 0.9 and e["role"] == role:
                e["n"] += 1
                return e
        e = {"hash": h, "vec": v, "role": role, "word": word, "src": src, "n": 1}
        self.entries.append(e)
        return e

    def match(self, g, max_ham=10, min_ncc=0.80, roles=None):
        """Najlepiej pasujący wpis albo None (Hamming ≤ 10 i NCC środka ≥ 0,80)."""
        if not self.entries:
            return None
        h, v = dhash(g), centre_vec(g)
        best = None
        for e in self.entries:
            if roles and e["role"] not in roles:
                continue
            d = hamming(e["hash"], h)
            if d > max_ham:
                continue
            c = float(np.dot(e["vec"], v))
            if c >= min_ncc and (best is None or c > best[1]):
                best = (e, c)
        return best[0] if best else None

    def roles(self):
        return sorted({e["role"] for e in self.entries})


def bumper_role(word, logo_before, logo_after):
    """Rola planszy z otoczenia (reguła „ogłoszenie nadawcy” z #2): po planszy spada logo → AD_START;
    po planszy logo stabilne (≥ 60 s) → AD_END (twardy punkt lądowania); ZA_CHWILĘ/PROMOCJA → PROMO_END."""
    if word in ("ZA_CHWILE", "PROMOCJA"):
        return "PROMO_END"
    if logo_after is True:
        return "AD_END"
    if logo_after is False:
        return "AD_START"
    return None


# ─────────────────────────── cięcia sceny (histogram luminancji, χ²) ───────────────────────────
def hist32(g):
    h = np.histogram(np.asarray(g), bins=32, range=(0, 256))[0].astype(np.float64)
    return h / max(1.0, h.sum())


def chi2(h1, h2):
    s = h1 + h2
    m = s > 0
    return float((((h1 - h2) ** 2)[m] / s[m]).sum())


def hard_cuts(frames, thr=0.25):
    """frames: [(czas, luma)] rosnąco → [(czas klatki po cięciu, χ²)] dla par sąsiednich klatek kluczowych."""
    out = []
    hs = [(t, hist32(g)) for t, g in frames]
    for (t0, h0), (t1, h1) in zip(hs, hs[1:]):
        c = chi2(h0, h1)
        if c >= thr:
            out.append((t1, c))
    return out


# ─────────────────────────────────── lądowanie v2 ───────────────────────────────────
def land_v2(keyframes, enter, exit_, silence=(), black=(), news=False, cuts=(), ad_end=(), before=15.0,
            after=0.5, default_back=2.0, near=3.0, strong=1.0, max_dip=6.0, news_before=25.0):
    """→ (lądowanie, t_logo, powód, pewność).

    Zwykłe kanały: land() z v1, default_back 2,0 s zamiast 1,5 s (#3: TV Puls 2 +2,3 → +1,8 s).
    NEWS_BAR (#3), przed t_rise najwyżej news_before = 25 s:
      P1: koniec planszy „REKLAMA” (ad_end: czasy końca dopasowanych plansz AD_END) w [t_rise − 25, t_rise] → HIGH;
      P2: najpóźniejszy koniec ciszy ≥ 0,25 s w [t_rise − 22, t_rise − 2] z twardym cięciem sceny (χ²
          histogramu luminancji sąsiednich klatek kluczowych) ±2 s → LOW (belka bez planszy);
      P3: t_rise − 8 s → LOW.
    Plansza AD_END także na zwykłych kanałach: koniec planszy w [t_rise − before, t_logo + after] → HIGH."""
    t_logo, t_idx = find_logo(keyframes, enter, exit_, max_dip)
    if t_logo is None:
        return None, None, "brak stabilnego logo w granicznym fragmencie", "LOW"
    t_rise = logo_rise(keyframes, t_logo, exit_, idx=t_idx)
    if news:
        p1 = [e for e in ad_end if t_rise - news_before <= e <= t_rise + after]
        if p1:
            return max(p1), t_logo, "NEWS_BAR: koniec planszy reklama", "HIGH"
        # koniec ciszy ≥ 0,25 s (wejście dźwięku) z twardym cięciem obrazu ±2 s (klatki kluczowe co 0,5–2 s,
        # cięcie widać dopiero na następnej klatce kluczowej: TVN 24 3.12 cisza do 28,0 s, cięcie na 29,5 s)
        sil = [(s, e) for s, e in silence if e - s >= 0.25]
        p2 = [e for _, e in sil if t_rise - 22.0 <= e <= t_rise - 2.0
              and any(abs(e - c) <= 2.0 for c, _ in cuts)]
        if p2:
            return max(p2), t_logo, "NEWS_BAR: cięcie sceny + koniec ciszy", "LOW"
        return t_rise - 8.0, t_logo, "NEWS_BAR: 8 s przed wjazdem belki", "LOW"
    p1 = [e for e in ad_end if t_rise - before <= e <= t_logo + after]
    if p1:
        return max(p1), t_logo, "koniec planszy reklama", "HIGH"
    landing, t_logo2, why = land(keyframes, enter, exit_, silence, black, before=before, after=after,
                                 default_back=default_back, near=near, strong=strong, max_dip=max_dip)
    return landing, t_logo2, why, None
