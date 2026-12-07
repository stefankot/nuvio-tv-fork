#!/usr/bin/env python3
"""okno_w_nagraniu.py NAGRANIE.mp4 [x0 y0 x1 y1] — szuka sekund, w których w wycinku ekranu (960×540) coś się pojawia.
Domyślny wycinek: prawy górny róg (tam aplikacja pokazuje przypomnienie). Wypisuje sekundy z dużą zmianą względem mediany.
Wymaga ffmpeg. Użycie w audycie UX IPTV (S24b/S24c).
Uwaga: nad ruchomym obrazem (wideo pod okienkiem) zmiany klatek zagłuszają małe okienko — w S24b nie wykrył go.
Pewniej: arkusz klatek `ffmpeg -vf "fps=1,crop=540:110:420:0,scale=270:55,tile=10x18"` i ocena wzrokiem."""
import subprocess, sys, statistics
src = sys.argv[1]
x0, y0, x1, y1 = (int(v) for v in sys.argv[2:6]) if len(sys.argv) >= 6 else (420, 30, 960, 110)
w, h = (x1 - x0) // 4, (y1 - y0) // 4
cmd = ["ffmpeg", "-v", "error", "-i", src, "-vf", f"fps=2,scale=960:540,crop={x1-x0}:{y1-y0}:{x0}:{y0},scale={w}:{h}",
       "-f", "rawvideo", "-pix_fmt", "gray", "-"]
raw = subprocess.run(cmd, capture_output=True, check=True).stdout
n = w * h
frames = [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]
if not frames:
    sys.exit("brak klatek")
med = bytes(int(statistics.median(f[p] for f in frames)) for p in range(n))
diffs = [sum(abs(a - b) for a, b in zip(f, med)) / n for f in frames]
base = statistics.median(diffs)
print(f"klatek: {len(frames)} (2/s), mediana różnicy {base:.1f}")
hits = [(i / 2, d) for i, d in enumerate(diffs) if d > max(12, base * 3)]
for t, d in hits:
    print(f"  {int(t // 60):02d}:{t % 60:04.1f} od startu nagrania — zmiana {d:.0f}")
if not hits:
    print("  bez wyraźnych zmian w wycinku")
