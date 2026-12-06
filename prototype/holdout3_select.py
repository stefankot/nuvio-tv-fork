#!/usr/bin/env python3
"""Wybór trzeciego, niezależnego zbioru sprawdzającego (holdout 3) według reguły ustalonej z góry (6.12.2026, przed
pobraniem czegokolwiek z tych programów i przed uruchomieniem detektora v2 na nich).

Reguła:
  * kanały: 36 kanałów holdout 2 + 4 kanały z rodzin, które analiza v2 zalicza do licencji zagranicznej
    (Animal Planet HD i Investigation Discovery HD jak Discovery/TLC, AXN White jak AXN, Eurosport 2 HD jak
    Eurosport 1) → 40 kanałów, każdy z typem kanału i licencją (KRRiT / zagraniczna),
  * dni inne niż w holdout 2 (3–5.12): 1.12 (wtorek), 2.12 (środa), 6.12 (niedziela). 6.12 tylko rano, bo
    popołudnie i wieczór 6.12 w chwili wyboru jeszcze się nie skończyły; EPG archiwalne epg.team/7.1.xml.gz,
  * 3 pory startu (czas polski): rano 07:00–11:59, popołudnie 12:00–17:59, wieczór 18:00–22:59;
    kanał nr ci: rano w dniu [1.12, 2.12, 6.12][ci mod 3], popołudnie w [1.12, 2.12][(ci+1) mod 2],
    wieczór w [1.12, 2.12][ci mod 2]; gdy w danej porze i dniu nic nie pasuje: ta sama pora w drugim
    z dni 1–2.12,
  * program: długość z EPG 20–150 min, start o pełnej minucie, tytuł bez telezakupów / zakończenia programu;
    wybór losowy (ziarno stałe „2026-h3”) spośród pasujących,
  * 40 kanałów × 3 = 120 programów (bez odrzucania).
Wynik: holdout3_selection.json i holdout3_selection.sha256 (skrót zapisany przed pobraniem danych).

Użycie: holdout3_select.py EPG_7.1.xml.gz PLAYLIST.m3u8 [--seed 2026-h3] [--out holdout3_selection.json]
Z playlisty czytane są tylko nazwy i tvg-id (bez adresów).
"""
import argparse, datetime as dt, hashlib, json, random

from holdout2_select import OLD, NEW, SLOTS, EXCLUDE, PL, playlist, epg

EXTRA = [("ch858", "płatny rozrywkowy"),   # Animal Planet HD
         ("ch876", "płatny rozrywkowy"),   # Investigation Discovery HD
         ("ch861", "płatny rozrywkowy"),   # AXN White
         ("ch892", "sportowy")]            # Eurosport 2 HD
FOREIGN_IDS = {"ch859", "ch879", "ch881", "ch941", "ch891", "ch858", "ch876", "ch861", "ch892"}
D1, D2, D6 = dt.date(2026, 12, 1), dt.date(2026, 12, 2), dt.date(2026, 12, 6)


def days_for(ci, s):
    if s == 0:
        first = [D1, D2, D6][ci % 3]
    elif s == 1:
        first = [D1, D2][(ci + 1) % 2]
    else:
        first = [D1, D2][ci % 2]
    rest = [d for d in (D1, D2) if d != first]
    return [first] + rest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("epg")
    ap.add_argument("m3u")
    ap.add_argument("--seed", default="2026-h3")
    ap.add_argument("--out", default="holdout3_selection.json")
    a = ap.parse_args()
    names = playlist(a.m3u)
    by_name = {v: k for k, v in names.items()}
    chans = [(by_name[n], n, t) for n, t in OLD] + [(i, names[i], t) for i, t in NEW + EXTRA]
    progs = epg(a.epg, [c[0] for c in chans])
    sel = []
    for ci, (cid, name, typ) in enumerate(chans):
        for s, (slot, h0, h1) in enumerate(SLOTS):
            pick, used_day = None, None
            for k, day in enumerate(days_for(ci, s)):
                cand = []
                for t0, t1, title in progs[cid]:
                    loc = t0.astimezone(PL)
                    mins = (t1 - t0).total_seconds() / 60
                    utc = t0.astimezone(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
                    if (loc.date() == day and h0 <= loc.hour < h1 and 20 <= mins <= 150 and not EXCLUDE.search(title)
                            and t0.second == 0):
                        cand.append((utc, round(mins), title, loc.strftime("%d.%m %H:%M")))
                if cand:
                    pick = random.Random("%s:%s:%s" % (a.seed, name, slot)).choice(sorted(cand))
                    used_day = k
                    break
            if pick is None:
                print("brak programu:", name, slot)
                continue
            sel.append({"channel": name, "tvg_id": cid, "epg_start_utc": pick[0], "minutes": pick[1],
                        "title": pick[2], "local": pick[3], "slot": slot, "channel_type": typ,
                        "licence": "zagraniczna" if cid in FOREIGN_IDS else "KRRiT",
                        "channel_group": "holdout 2" if ci < len(OLD) + len(NEW) else "nowy (holdout 3)",
                        "day_fallback": used_day})
    txt = json.dumps(sel, ensure_ascii=False, indent=1)
    open(a.out, "w").write(txt)
    h = hashlib.sha256(txt.encode("utf-8")).hexdigest()
    open(a.out.replace(".json", ".sha256"), "w").write("%s  %s\n" % (h, a.out))
    print("programów: %d, kanałów: %d, licencja zagraniczna: %d, sha256 %s" % (
        len(sel), len({p["channel"] for p in sel}), sum(p["licence"] == "zagraniczna" for p in sel), h))


if __name__ == "__main__":
    main()
