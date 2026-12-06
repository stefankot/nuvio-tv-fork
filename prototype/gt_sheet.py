#!/usr/bin/env python3
"""Arkusze do oznaczania prawdziwego startu programu NA ŚLEPO (bez wyników detektora).

overview: pierwsze klatki kolejnych fragmentów z pamięci klatek (out_holdout2/<kanał>_frames, kolorowe
          podglądy zapisane przy pobieraniu), podpisane tylko czasem względem EPG. Bez wyników, progów
          i bez zaznaczenia, co wybrał detektor.
dense:    pełne fragmenty pokrywające [OD, DO] (s względem EPG): klatki w kolorze co --step s (yadif),
          czas względem EPG w tej samej podstawie co detektor (od pierwszej klatki kluczowej fragmentu),
          oraz lista ciszy i czerni w tym przedziale.

Użycie:
  gt_sheet.py overview --channel "PL: TVN" --epg "2026-12-03 10:30" [--out out_holdout2] [--lo -150 --hi 330]
              [--fetch PLAYLIST.m3u8 --suffix _b]   # klatki spoza okna detektora: pobierz
  gt_sheet.py dense PLAYLIST.m3u8 --channel "PL: TVN" --epg "2026-12-03 10:30" --range 40:60 [--step 0.5]
Arkusze trafiają do out_holdout2/gt/. Tokeny z playlisty nie są zapisywane.
"""
import argparse, datetime as dt, glob, os, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import adskip_detect as ad  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def slug(ch):
    return re.sub(r"[^\w-]+", "_", ch).strip("_")


def epg_ts(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()


def tag(ch, epg):
    return slug(ch) + "_" + epg.replace("-", "").replace(" ", "_").replace(":", "") + "Z"


def overview(a):
    S = epg_ts(a.epg)
    cache = os.path.join(HERE, a.out, slug(a.channel) + "_frames")
    if a.fetch:                      # brakujące klatki (np. poza oknem detektora −180…+480 s): pobierz
        from adprobe import channels, media, Frames
        import concurrent.futures as cf, time
        live = channels(a.fetch)[a.channel]
        segs = media("%s&utc=%d&lutc=%d" % (live, int(S + min(a.lo, -150)) - 30, int(time.time())))
        fr = Frames(cache, 700_000, cut=True)
        need = [s for s in segs if a.lo <= s["wall"] - S <= a.hi]
        with cf.ThreadPoolExecutor(6) as ex:
            list(ex.map(fr.get, need))
    items = []
    for jpg in glob.glob(os.path.join(cache, "*.jpg")):
        k = os.path.basename(jpg)[:-4]
        if not k.isdigit():
            continue
        off = int(k) / 1000 - S
        if a.lo <= off <= a.hi:
            items.append((off, jpg))
    items.sort()
    cols, w, h = a.cols, a.w, a.w * 9 // 16
    sh = Image.new("RGB", (cols * w, ((len(items) + cols - 1) // cols) * (h + 14)), "black")
    d = ImageDraw.Draw(sh)
    for k, (off, jpg) in enumerate(items):
        x, y = (k % cols) * w, (k // cols) * (h + 14)
        sh.paste(Image.open(jpg).convert("RGB").resize((w - 2, h)), (x, y + 14))
        d.text((x + 3, y + 1), "%+.1f" % off, fill="yellow")
    os.makedirs(os.path.join(HERE, a.out, "gt"), exist_ok=True)
    path = os.path.join(HERE, a.out, "gt", tag(a.channel, a.epg) + "_overview%s.jpg" % a.suffix)
    sh.save(path, quality=80)
    print(path, "klatek:", len(items))


def frames_rgb(ts, step, w, h):
    """Klatki w kolorze co `step` s: [(czas od pierwszej klatki kluczowej, obraz)]."""
    vf = "yadif,showinfo,select='isnan(prev_selected_t)+gte(t-prev_selected_t\\,%s)',scale=%d:%d,showinfo" % (
        step - 0.01, w, h)
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", ts, "-map", "0:v:0", "-vf", vf, "-vsync", "0",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"], capture_output=True, timeout=180)
    err = r.stderr.decode("utf-8", "replace")
    # dwa showinfo: pierwszy widzi wszystkie klatki (szukamy pierwszej kluczowej), drugi tylko wybrane
    lines = [ln for ln in err.splitlines() if "Parsed_showinfo" in ln and "pts_time:" in ln]
    first = [ln for ln in lines if "Parsed_showinfo_1" in ln]
    sel = [ln for ln in lines if "Parsed_showinfo_4" in ln]
    key0 = next((float(re.search(r"pts_time:(-?[\d.]+)", ln).group(1)) for ln in first if "iskey:1" in ln), None)
    if key0 is None and first:
        key0 = float(re.search(r"pts_time:(-?[\d.]+)", first[0]).group(1))
    times = [float(re.search(r"pts_time:(-?[\d.]+)", ln).group(1)) - key0 for ln in sel]
    n = min(len(times), len(r.stdout) // (w * h * 3))
    return [(times[k], np.frombuffer(r.stdout[k * w * h * 3:(k + 1) * w * h * 3], np.uint8).reshape(h, w, 3))
            for k in range(n)]


def dense(a):
    from adprobe import channels, media, Frames
    import time
    S = epg_ts(a.epg)
    t1, t2 = (float(x) for x in a.range.split(":"))
    live = channels(a.m3u)[a.channel]
    segs = media("%s&utc=%d&lutc=%d" % (live, int(S + min(t1, -150)) - 30, int(time.time())))
    fr = Frames(os.path.join(HERE, a.out, slug(a.channel) + "_frames"), 700_000)
    idx = [i for i, s in enumerate(segs) if s["wall"] - S + s["dur"] > t1 and s["wall"] - S < t2]
    rows, sil, blk = [], [], []
    for i in idx:
        p = fr.full(segs[i])
        base = segs[i]["wall"] - S
        for t, img in frames_rgb(p, a.step, a.w, a.w * 9 // 16):
            if t1 - 0.01 <= base + t <= t2 + 0.01:
                rows.append((base + t, img))
        sil += [(base + x, base + y) for x, y in ad.silences(p)]
        blk += [(base + x, base + y) for x, y in ad.blacks(p)]
    rows.sort(key=lambda r: r[0])
    cols, w, h = a.cols, a.w, a.w * 9 // 16
    sh = Image.new("RGB", (cols * w, ((len(rows) + cols - 1) // cols) * (h + 14)), "black")
    d = ImageDraw.Draw(sh)
    for k, (t, img) in enumerate(rows):
        x, y = (k % cols) * w, (k // cols) * (h + 14)
        sh.paste(Image.fromarray(img).resize((w - 2, h)), (x, y + 14))
        d.text((x + 3, y + 1), "%+.1f" % t, fill="yellow")
    os.makedirs(os.path.join(HERE, a.out, "gt"), exist_ok=True)
    path = os.path.join(HERE, a.out, "gt", tag(a.channel, a.epg) + "_dense_%g_%g.jpg" % (t1, t2))
    sh.save(path, quality=82)
    print(path, "klatek:", len(rows), "fragmenty od:", ["%+.1f" % (segs[i]["wall"] - S) for i in idx])
    print("cisza:", ["%+.1f…%+.1f" % s for s in sil if s[1] >= t1 - 3 and s[0] <= t2 + 3])
    print("czerń:", ["%+.1f…%+.1f" % b for b in blk if b[1] >= t1 - 3 and b[0] <= t2 + 3])


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    o = sub.add_parser("overview")
    o.add_argument("--channel", required=True)
    o.add_argument("--epg", required=True, help="start EPG UTC 'RRRR-MM-DD GG:MM'")
    o.add_argument("--out", default="out_holdout2")
    o.add_argument("--lo", type=float, default=-150)
    o.add_argument("--hi", type=float, default=330)
    o.add_argument("--cols", type=int, default=8)
    o.add_argument("--w", type=int, default=200)
    o.add_argument("--fetch", metavar="PLAYLIST", help="pobierz brakujące klatki z tego M3U")
    o.add_argument("--suffix", default="")
    d = sub.add_parser("dense")
    d.add_argument("m3u")
    d.add_argument("--channel", required=True)
    d.add_argument("--epg", required=True)
    d.add_argument("--range", required=True, help="OD:DO w s względem EPG")
    d.add_argument("--step", type=float, default=0.5)
    d.add_argument("--out", default="out_holdout2")
    d.add_argument("--cols", type=int, default=6)
    d.add_argument("--w", type=int, default=264)
    a = ap.parse_args()
    overview(a) if a.mode == "overview" else dense(a)


if __name__ == "__main__":
    main()
