#!/usr/bin/env python3
"""Wybór drugiego, niezależnego zbioru sprawdzającego (holdout 2) według reguły ustalonej z góry.

Reguła (zapisana przed pobraniem czegokolwiek z tych programów):
  * kanały: 21 kanałów z poprzednich zbiorów (inne programy) + 15 nowych polskich kanałów z reklamami
    i catch-upem 7 dni (lista CHANNELS niżej, z typem kanału do raportu),
  * dni: 3, 4 i 5 grudnia 2026 (EPG z nagłówka playlisty, epg.team/3.1.xml.gz, obejmuje 3–6.12),
  * 3 pory startu (czas polski): rano 07:00–11:59, popołudnie 12:00–17:59, wieczór 18:00–22:59;
    kanał nr ci w porze s bierze dzień (ci + s) mod 3, więc 3 programy kanału są z 3 różnych dni,
  * program: długość z EPG 20–150 min, tytuł bez telezakupów / zakończenia programu, nie jeden
    z 21 programów poprzednich zbiorów; wybór losowy (ziarno stałe) spośród pasujących; gdy w danej
    porze i dniu nic nie pasuje: ta sama pora w kolejnym dniu,
  * 36 kanałów × 3 = 108 kandydatów; losowo (to samo ziarno) 12 kanałów oddaje jeden program → 96.
Wynik: holdout2_selection.json (kanał, start EPG w UTC, długość, tytuł, pora, typ kanału).

Użycie: holdout2_select.py EPG.xml.gz PLAYLIST.m3u8 [--seed 2026] [--out holdout2_selection.json]
Z playlisty czytane są tylko nazwy i tvg-id (bez adresów).
"""
import argparse, datetime as dt, gzip, html, json, random, re
from zoneinfo import ZoneInfo

PL = ZoneInfo("Europe/Warsaw")
OLD = [  # (kanał, typ) — 21 kanałów z poprzednich zbiorów
    ("PL: TVN", "ogólny"), ("PL: Polsat HD", "ogólny"), ("PL: TVN 24", "informacyjny"),
    ("PL: Polsat News HD", "informacyjny"), ("PL: TVP Info", "informacyjny"), ("PL: TV4 HD", "ogólny"),
    ("PL: TVP 1 HD", "ogólny"), ("PL: TVP 2 HD", "ogólny"), ("PL: TVN 7", "naziemny tematyczny"),
    ("PL: Polsat 2 HD", "płatny rozrywkowy"), ("PL: TV Puls", "ogólny"), ("PL: TV 6", "naziemny tematyczny"),
    ("PL: TTV", "naziemny tematyczny"), ("PL: Polsat Cafe HD", "płatny rozrywkowy"),
    ("PL: TVN Style", "płatny rozrywkowy"), ("PL: TVN Turbo", "płatny rozrywkowy"),
    ("PL: Stopklatka TV", "naziemny tematyczny"), ("PL: Nowa TV HD", "naziemny tematyczny"),
    ("PL: TV Republika", "informacyjny"), ("PL: wPolsce.pl HD", "informacyjny"), ("PL: TVN 24 BiS", "informacyjny")]
NEW = [  # (tvg-id, typ) — 15 nowych; nazwy z playlisty (jedna ma cyrylicę w nazwie, stąd tvg-id)
    ("ch2185", "naziemny tematyczny"),   # Metro HD
    ("ch2205", "naziemny tematyczny"),   # Zoom TV
    ("ch968", "naziemny tematyczny"),    # WP
    ("ch3724", "naziemny tematyczny"),   # Fokus TV HD
    ("ch939", "naziemny tematyczny"),    # Super Polsat HD
    ("ch947", "naziemny tematyczny"),    # TV Puls 2
    ("ch930", "płatny rozrywkowy"),      # Polsat Play HD
    ("ch962", "płatny rozrywkowy"),      # TVP Seriale
    ("ch859", "płatny rozrywkowy"),      # AXN
    ("ch879", "płatny rozrywkowy"),      # Comedy Central HD
    ("ch881", "płatny rozrywkowy"),      # Discovery HD
    ("ch941", "płatny rozrywkowy"),      # TLC HD
    ("ch953", "płatny rozrywkowy"),      # TVN Fabula
    ("ch932", "sportowy"),               # Polsat Sport 1 HD
    ("ch891", "sportowy"),               # Eurosport 1 HD
]
OLD_PROGS = {  # 21 programów poprzednich zbiorów (kanał, start EPG UTC)
    ("PL: TVN", "2026-12-04 16:55"), ("PL: Polsat HD", "2026-12-04 17:00"), ("PL: TVN 24", "2026-12-04 17:00"),
    ("PL: Polsat News HD", "2026-12-04 17:00"), ("PL: TVP Info", "2026-12-04 17:30"), ("PL: TV4 HD", "2026-12-04 17:00"),
    ("PL: TVP 1 HD", "2026-12-04 18:30"), ("PL: TVP 2 HD", "2026-12-05 12:05"), ("PL: TVN 7", "2026-12-04 18:00"),
    ("PL: Polsat 2 HD", "2026-12-05 12:00"), ("PL: TV Puls", "2026-12-04 19:00"), ("PL: TV 6", "2026-12-05 12:10"),
    ("PL: TTV", "2026-12-04 19:35"), ("PL: Polsat Cafe HD", "2026-12-05 12:00"), ("PL: TVN Style", "2026-12-04 19:50"),
    ("PL: TVN Turbo", "2026-12-05 12:45"), ("PL: Stopklatka TV", "2026-12-04 18:40"), ("PL: Nowa TV HD", "2026-12-05 13:00"),
    ("PL: TV Republika", "2026-12-04 19:45"), ("PL: wPolsce.pl HD", "2026-12-05 12:55"), ("PL: TVN 24 BiS", "2026-12-04 20:00")}
DAYS = [dt.date(2026, 12, 3), dt.date(2026, 12, 4), dt.date(2026, 12, 5)]
SLOTS = [("rano", 7, 12), ("popołudnie", 12, 18), ("wieczór", 18, 23)]
EXCLUDE = re.compile(r"telezakup|zakończenie programu|top ?shop|mango|telesklep|tv okazje|teleshopping", re.I)


def playlist(m3u):
    out = {}
    for line in open(m3u, encoding="utf-8", errors="replace"):
        if line.startswith("#EXTINF"):
            m = re.search(r'tvg-id="([^"]+)"', line)
            if m:
                out[m.group(1)] = line.rsplit(",", 1)[-1].strip()
    return out


def epg(path, ids):
    progs = {i: [] for i in ids}
    rx = re.compile(r'<programme channel="([^"]+)" start="(\d{14}) ([+-]\d{4})" stop="(\d{14}) ([+-]\d{4})">\s*'
                    r'<title[^>]*>([^<]*)</title>', re.S)
    text = gzip.open(path, "rt", encoding="utf-8").read()
    for m in rx.finditer(text):
        cid = m.group(1)
        if cid not in progs:
            continue
        t0 = dt.datetime.strptime(m.group(2) + m.group(3), "%Y%m%d%H%M%S%z")
        t1 = dt.datetime.strptime(m.group(4) + m.group(5), "%Y%m%d%H%M%S%z")
        progs[cid].append((t0, t1, html.unescape(html.unescape(m.group(6))).strip()))
    return progs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("epg")
    ap.add_argument("m3u")
    ap.add_argument("--seed", default="2026")
    ap.add_argument("--out", default="holdout2_selection.json")
    a = ap.parse_args()
    names = playlist(a.m3u)
    by_name = {v: k for k, v in names.items()}
    chans = [(by_name[n], n, t) for n, t in OLD] + [(i, names[i], t) for i, t in NEW]
    progs = epg(a.epg, [c[0] for c in chans])
    sel = []
    for ci, (cid, name, typ) in enumerate(chans):
        for s, (slot, h0, h1) in enumerate(SLOTS):
            pick = None
            for k in range(3):
                day = DAYS[(ci + s + k) % 3]
                cand = []
                for t0, t1, title in progs[cid]:
                    loc = t0.astimezone(PL)
                    mins = (t1 - t0).total_seconds() / 60
                    utc = t0.astimezone(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
                    if (loc.date() == day and h0 <= loc.hour < h1 and 20 <= mins <= 150 and not EXCLUDE.search(title)
                            and (name, utc) not in OLD_PROGS and t0.second == 0):
                        cand.append((utc, round(mins), title, loc.strftime("%d.%m %H:%M")))
                if cand:
                    pick = random.Random("%s:%s:%s" % (a.seed, name, slot)).choice(sorted(cand))
                    fallback = k
                    break
            if pick is None:
                print("brak programu:", name, slot)
                continue
            sel.append({"channel": name, "epg_start_utc": pick[0], "minutes": pick[1], "title": pick[2],
                        "local": pick[3], "slot": slot, "channel_type": typ, "new_channel": ci >= len(OLD),
                        "day_fallback": fallback})
    rng = random.Random("%s:drop" % a.seed)
    drop_ch = set(rng.sample([c[1] for c in chans], 12))
    out = []
    for name in [c[1] for c in chans]:
        mine = [p for p in sel if p["channel"] == name]
        if name in drop_ch and len(mine) > 2:
            mine.remove(rng.choice(mine))
        out.extend(mine)
    json.dump(out, open(a.out, "w"), ensure_ascii=False, indent=1)
    print("programów: %d, kanałów: %d" % (len(out), len({p["channel"] for p in out})))


if __name__ == "__main__":
    main()
