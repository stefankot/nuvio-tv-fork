#!/usr/bin/env python3
"""Deterministyczne testy StartPlanner, land() i ChannelModel na syntetycznych danych odwzorowujących
przypadki z 4–5.12.2026 oraz testy regresji poprawek z 6.12 (P1–P9 z analizy zewnętrznej).
Uruchom: python3 -I test_adskip.py (bez sieci, bez ffmpeg)."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import adskip_detect as ad  # noqa: E402

SEG = 6.5
GRID = [round(-180 + SEG * i, 2) for i in range(int(800 / SEG))]
ENTER, EXIT = 0.5, 0.3


def run(score_at, par=4, M=0.0, fail=(), spec=False):
    """score_at(t) → wynik pierwszej klatki kluczowej fragmentu zaczynającego się w t.
    fail: indeksy fragmentów, których próbka się nie udaje (planer dostaje None)."""
    pl = ad.StartPlanner(GRID, ENTER, EXIT, M=M, par=par)
    pl.spec = set()
    while True:
        w = pl.next_wave()
        if not w:
            break
        if spec and len(w) < par:
            pl.spec.update(pl.speculative_boundary(par - len(w), pl.spec))
        for i in w:
            pl.feed(i, None if i in fail else score_at(GRID[i]))
    b, state, why = pl.result
    return (None if b is None else GRID[b]), state, pl


def blocks(*rs, dips=()):
    """Wynik 1,0 poza blokami R [a, b); 0,0 w blokach; pojedyncze ciemne sceny w `dips`."""
    def f(t):
        if any(abs(t - d) < 0.1 for d in dips):
            return 0.1
        return 0.0 if any(a <= t < b for a, b in rs) else 1.0
    return f


def check(name, cond, info=""):
    print("%-58s %s %s" % (name, "OK " if cond else "BŁĄD", info))
    return cond


ok = True
# TV4 5.12: pojedynczy spot przy −26 s, blok +1…+17,7 s (3 fragmenty), krok 30 s go przeskakiwał
t4 = [g for g in GRID if -27 < g < -20]
tv4 = blocks((t4[0], t4[0] + SEG), (0.5, 17.7))
PARS = (1, 4, 6, 8)
for par in PARS:
    s, st, _ = run(tv4, par)
    ok &= check("TV4: blok 17 s po EPG znaleziony (par=%d)" % par, s is not None and 17.7 <= s <= 17.7 + SEG, (s, st))
# Polsat 5.12: blok +36…+57 s i pojedyncza ciemna scena programu przy ~+102 s
d = [g for g in GRID if 100 < g < 107][0]
pol = blocks((-30, 0), (36, 57), dips=(d,))
for par in PARS:
    s, st, _ = run(pol, par)
    ok &= check("Polsat: ciemna scena w oknie potwierdzenia (par=%d)" % par, s is not None and 55 <= s <= 64, (s, st))
# TVP Info 5.12: logo przez całe okno, jedna ciemna klatka przy −167 s → samo P
d2 = [g for g in GRID if -170 < g < -160][0]
for par in PARS:
    s, st, _ = run(blocks(dips=(d2, d2 - 60, 40.0)), par)
    ok &= check("TVP Info: brak bloku → samo P (par=%d)" % par, s is None and st == "samo P", (s, st))
# Blok tuż przed oknem: −150…−125 s (poprzedni program) → nie przewijaj
for par in PARS:
    s, st, _ = run(blocks((-150, -125)), par)
    ok &= check("blok przed EPG−120 s → nie przewijaj (par=%d)" % par, s is None, (s, st))
# TVN 5.12: napisy z logo, reklamy +50…+99 s
for par in PARS:
    s, st, _ = run(blocks((50, 99.4)), par)
    ok &= check("TVN: P→R→P (par=%d)" % par, s is not None and 99 <= s <= 106 and st == "P→R→P", (s, st))
# Przerwa w programie po EPG+180 s → samo P
for par in PARS:
    s, st, _ = run(blocks((240, 400)), par)
    ok &= check("blok po EPG+180 s → samo P, przerwa w programie (par=%d)" % par, s is None, (s, st))

# ── regresja P1: nieudana próbka (None) to „nieznany”, nie reklama ──
# Program bez reklam, trzy sąsiednie próbki nie przychodzą (timeout). Jako 0,0 dawały „blok R” ≥ 15 s.
m0 = max(i for i, g in enumerate(GRID) if g <= 0)     # fragment z EPG (jak seg_of(M=0))
k = 3
lost = {m0, m0 + k, m0 + 2 * k, m0 + 1, m0 + 2, m0 + k + 1, m0 + k + 2}
for par in PARS:
    s, st, pl = run(blocks(), par, fail=lost)
    ok &= check("P1: utracone próbki w programie → samo P (par=%d)" % par, s is None and st == "samo P", (s, st))
for lost in ({m0 + 2 * k}, {m0 + k}):            # próbka za blokiem / jedyna próbka w bloku
    for par in PARS:
        s, st, pl = run(tv4, par, fail=lost)
        ok &= check("P1: utracone %s → blok znaleziony (par=%d)" % (sorted(lost), par),
                    s is not None and 17.7 <= s <= 17.7 + SEG, (s, st, sorted(pl.failed)))
# długości bloku nie da się sprawdzić (fragment przed blokiem nieudany) → bez przewijania, nie „brak” w pół drogi
for par in PARS:
    s, st, pl = run(tv4, par, fail={m0 + 1, m0 + k})
    ok &= check("P1: utracone %s → blok albo bez przewijania (par=%d)" % (sorted({m0 + 1, m0 + k}), par),
                (s is not None and 17.7 <= s <= 17.7 + SEG) or s is None, (s, st, len(pl.asked)))
# zawężanie niemożliwe (fragment pomiędzy nieudany) → granica (a, b) szersza niż 1 fragment
s, st, pl = run(tv4, 4, fail={m0 + k + 1})
ok &= check("P1: nieudany fragment przy granicy → przedział a…b do pełnego pobrania",
            s is not None and pl.boundary[1] - pl.boundary[0] >= 1 and GRID[pl.boundary[0]] < 17.7 <= s, (s, pl.boundary))
# ── regresja P4: par=1 bez ZeroDivisionError, P6: limit próbek rośnie z par ──
ok &= check("P6: max_probes = max(28, 5·par+8)", [ad.StartPlanner(GRID, ENTER, EXIT, par=p).max_probes for p in PARS]
            == [28, 28, 38, 48])
# ── regresja P6: skoki „same R” nie wychodzą poza hi ──
for par in (4, 8):
    s, st, pl = run(blocks((-500, 2000)), par)
    hi_i = pl.seg_of(pl.hi)
    ok &= check("P6: same R, wszystkie próbki ≤ hi (par=%d)" % par, s is None and max(pl.asked) <= hi_i,
                (st, max(GRID[i] for i in pl.asked)))
# ── P8: pełne fragmenty granicy na zapas trafiają w granicę ──
s, st, pl = run(tv4, 4, spec=True)
b = GRID.index(s)
ok &= check("P8: na zapas pobrane b i b−1", {b, b - 1} <= pl.spec, (b, sorted(pl.spec)))
# ── regresja P3: histereza od pierwszej jednoznacznej próbki ──
ok &= check("P3: niejednoznaczna próbka na lewym brzegu nie tworzy R",
            ad.hysteresis([0.36, 0.9, 0.9, 0.2, 0.4, 0.6], ENTER, EXIT) == [True, True, True, False, False, True])
ok &= check("P3: same niejednoznaczne → próg w połowie", ad.hysteresis([0.42, 0.45], ENTER, EXIT) == [True, True]
            and ad.hysteresis([], ENTER, EXIT) == [])
# ── regresja P9: parowanie ciszy (ujemny start, osierocony koniec, start bez końca) ──
txt = ("[silencedetect] silence_end: 0.5 | silence_duration: 0.5\n[silencedetect] silence_start: -0.015\n"
       "[silencedetect] silence_end: 0.4\n[silencedetect] silence_start: 2.0\n[silencedetect] silence_end: 3.0\n"
       "[silencedetect] silence_start: 5.0\n")
pairs = ad._pairs(txt, r"silence_start: (-?[\d.]+)", r"silence_end: (-?[\d.]+)", 0.0)
ok &= check("P9: _pairs sekwencyjnie", pairs == [(-0.015, 0.4), (2.0, 3.0), (5.0, 6.0)], pairs)

# land(): TVN 24 — czerń 4,3 s kończy się 13,5 s przed logo (czołówka bez belki)
kf = [(t / 2, 0.0) for t in range(0, 38)] + [(19.5 + t / 2, 0.9) for t in range(0, 20)]
x, tl, why = ad.land(kf, ENTER, EXIT, silence=[(1.4, 5.6)], black=[(1.7, 6.0)])
ok &= check("land TVN 24: koniec długiej czerni 13,5 s przed logo", abs(x - 6.0) < 0.01, (x, tl, why))
# land(): TV4 — krótka cisza między spotami 12 s przed logo → ignoruj, 1,5 s przed logo
kf = [(t / 2, 0.0) for t in range(0, 38)] + [(19.6 + t / 2, 0.9) for t in range(0, 20)]
x, tl, why = ad.land(kf, ENTER, EXIT, silence=[(7.2, 7.6)])
ok &= check("land TV4: krótka cisza między spotami ignorowana", abs(x - 18.1) < 0.01, (x, tl, why))
# land(): Polsat News — krótka cisza 2,3 s przed logo → koniec ciszy
x, tl, why = ad.land([(15.0, 0.0), (18.2, 0.0), (19.3, 0.53), (20.1, 0.53)], ENTER, EXIT, silence=[(16.8, 17.0)])
ok &= check("land Polsat News: krótka cisza tuż przed logo", abs(x - 17.0) < 0.01, (x, tl, why))
# land(): Nowa TV 5.12 — czołówka z logo od +45,9 s, dwa błyski bez logo (0,5 s i 0,9 s) przy +53,6 i +56,2 s
kf = [(36.9, 0.0), (39.0, 0.02), (42.9, 0.21), (44.8, 0.01), (45.9, 0.81), (48.0, 0.97), (49.0, 0.50),
      (51.9, 0.97), (53.6, 0.25), (54.1, 0.73), (55.2, 0.60), (56.2, 0.0), (57.1, 0.97), (60.5, 0.91)]
x, tl, why = ad.land(kf, 0.49, 0.30, silence=[(37.6, 37.9)])
ok &= check("land Nowa TV: krótkie błyski bez logo nie przesuwają startu", tl == 45.9 and abs(x - 44.4) < 0.01,
            (x, tl, why))
# land(): zniknięcie logo > 6 s (np. dalsze reklamy) dalej przesuwa start za nie
kf = [(0.0, 0.9), (2.0, 0.9), (4.0, 0.0), (8.0, 0.0), (11.0, 0.9), (13.0, 0.9)]
x, tl, why = ad.land(kf, ENTER, EXIT)
ok &= check("land: przerwa w logo 7 s → start po niej", tl == 11.0, (x, tl, why))
# land(): TVN 24 z maską z 16 klatek — belka wjeżdża 0,30 → 0,40, t_logo 21,5 s; czerń kończy się 15,5 s
# wcześniej, ale tylko 12,5 s przed początkiem narastania belki (18,5 s) → koniec czerni
kf = [(t / 2, 0.0) for t in range(0, 37)] + [(18.5, 0.30), (19.5, 0.35), (20.5, 0.37), (21.5, 0.40), (22.5, 0.42)]
x, tl, why = ad.land(kf, 0.378, 0.227, silence=[(1.4, 5.6)], black=[(1.7, 6.0)])
ok &= check("land TVN 24 (zimna maska): okno liczone od narastania belki", tl == 21.5 and abs(x - 6.0) < 0.01,
            (x, tl, why))
# ── regresja P2: zdublowane PTS (TVP 1: 39,2 s z wynikami 0,16 i 0,72) ──
kf = [(37.1, 0.40), (38.2, 0.45), (39.2, 0.161), (39.2, 0.721), (40.2, 0.80), (41.2, 0.82)]
tl, idx = ad.find_logo(kf, ENTER, EXIT)
ok &= check("P2: logo_rise z indeksem klatki przy zdublowanym PTS",
            (tl, idx) == (39.2, 3) and ad.logo_rise(kf, tl, EXIT, idx=idx) == 39.2, (tl, idx))
x, tl, why = ad.land(kf, ENTER, EXIT, black=[(19.0, 23.0)])   # stary kod: t_rise 37,1 → ląd 23,0
ok &= check("P2: czerń 16 s przed logo poza oknem t_rise − 15 s", abs(x - 37.7) < 0.01, (x, tl, why))

# ── P7: ROI-NCC = korelacja Pearsona na pełnoekranowym gradiencie (stara metoda) ──
rng = np.random.default_rng(7)
H, W = ad.H, ad.W
logo = np.zeros((H, W), np.float32)
logo[14:34, 330:372] = 200.0
logo[20:28, 340:362] = 40.0                       # „litery” w logo
frames = [np.clip(rng.normal(90, 35, (H, W)).astype(np.float32) + logo * (rng.random() > 0.3), 0, 255)
          for _ in range(30)]
m = ad.ChannelModel(frames)
ok_n = m.main is not None
worst = 0.0
for g in frames[:10] + [np.clip(rng.normal(90, 35, (H, W)), 0, 255).astype(np.float32)]:
    G = ad.gradients(g)[2]
    ref = 0.0
    for c in m.active:
        y0, y1, x0, x1 = c["box"]
        a = G[y0:y1, x0:x1][c["near"]]
        if a.std() >= 1e-3:
            tm = np.mean([ad.gradients(f)[2][y0:y1, x0:x1] for f in (frames[i] for i in m.kept)], axis=0)[c["near"]]
            ref = max(ref, float(np.corrcoef(a, tm)[0, 1]))
    worst = max(worst, abs(ref - m.score(g)))
ok &= check("P7: ROI-NCC równe pełnoekranowej korelacji", ok_n and worst < 1e-4, "maks |Δ| %.1e" % worst)



# v2 (6.12 wieczór): PROMO_WITH_LOGO. Drugi blok R w +60…+150 s za pierwszą granicą odrzuca ją jako zapowiedzi.
def run_kw(score_at, par=6, **kw):
    pl = ad.StartPlanner(GRID, ENTER, EXIT, par=par, **kw)
    while True:
        w = pl.next_wave()
        if not w:
            break
        for i in w:
            pl.feed(i, score_at(GRID[i]))
    b = pl.result[0]
    return (None if b is None else GRID[b]), pl


b1 = min(g for g in GRID if g >= 20)
# drugi blok R ma 2 fragmenty (13 s < min_block): jego własna granica odpada → powrót do pierwszej jako LOW
promo_short = blocks((-60, 20), (90, 103))
s, pl = run_kw(promo_short, promo=True, promo_range=(60.0, 150.0))
ok &= check("v2 PROMO: brak dalszej granicy → pierwsza jako LOW", s == b1 and pl.confidence == "LOW"
            and bool(pl.promo_skipped), (s, pl.confidence, pl.result[1]))
s, pl = run_kw(promo_short)
ok &= check("v2 PROMO: bez profilu PROMO ta sama granica, HIGH", s == b1 and pl.confidence == "HIGH", (s, pl.confidence))
# drugi blok R długi (≥ 15 s): pierwsza granica = zapowiedzi, start programu po drugim bloku
s, pl = run_kw(blocks((-60, 20), (90, 120)), promo=True, promo_range=(60.0, 150.0))
ok &= check("v2 PROMO: długi drugi blok → granica za nim", s is not None and 120 <= s <= 120 + SEG, (s, pl.confidence))

print("\nWSZYSTKO OK" if ok else "\nSĄ BŁĘDY")
sys.exit(0 if ok else 1)
