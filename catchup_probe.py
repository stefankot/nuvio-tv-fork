#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test catch-upu IPTV pod wykrywanie reklam (fork Nuvio).

Uruchom na komputerze w tej samej sieci co telewizor, np.:

    python catchup_probe.py "http://.../playlist.m3u8" --epg "https://epg.team/1.1.xml.tar.gz" --frames

Sprawdza:
  1. jak dostawca podaje catch-up (rodzaj linku, HLS czy TS, czy lista jest od razu cała),
  2. jak szybko da się buforować (sekundy materiału na sekundę pobierania),
  3. czy można pobierać kilka fragmentów naraz i czy druga sesja nie wyrzuca pierwszej,
  4. czy działają zapytania o zakres bajtów (Range), jak często są klatki kluczowe,
  5. z --frames: zapisuje klatki z okolic początku programu i z jego środka, uczy się
     maski logo/oprawy kanału i pokazuje, gdzie wg niej kończą się reklamy.

Wymagania: Python 3.9+, ffmpeg i ffprobe w PATH. Do analizy logo: pip install numpy pillow
Skrypt łączy się tylko z Twoim dostawcą IPTV i serwerem EPG. Raport (catchup_report.json)
i to, co skrypt wypisuje, mają ukryte tokeny i hasła z linków.
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import gzip
import html
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass

try:  # wspólny detektor (adskip_detect.py obok tego skryptu; wymaga numpy)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import adskip_detect as ad
except Exception:
    ad = None
PROBE_BYTES = 700_000  # próbka czyta tylko początek fragmentu (pierwsza klatka kluczowa), potem zrywa połączenie
DEFAULT_UA = "VLC/3.0.0 LibVLC/3.0.0"  # tak jak fork (LIVE_TV_STREAM_HEADERS)
FORCE_HTTPS = False  # --force-https: linki http:// pobieraj przez https:// (np. gdy sieć przepuszcza tylko HTTPS)
DOWNLOADED = [0]
DL_LOCK = threading.Lock()

# ───────────────────────────── ukrywanie tokenów ─────────────────────────────
SECRETS = set()
SECRET_PARAMS = r"token|key|auth|sign|signature|password|pass|pwd|username|user|login|hash|wmsauthsign|session|sid|s|e|exp|expires|md5|st"


_SECRET_RE = [None, -1]   # skompilowany wzorzec i liczba sekretów, z której powstał
NOT_SECRET = re.compile(r"(ch|id|index|chunk|seg|segment|mono|video|audio|stream|live|hls|tracks?|\d{3,4}p)"
                        r"[\d_-]*", re.I)


def note_secrets(url):
    """Zapamiętuje fragmenty linku, które wyglądają na token/login, żeby ich nie wypisywać.
    Wywoływane tylko dla linku playlisty i wybranych kanałów (nie dla 55 000 pozycji)."""
    try:
        p = urllib.parse.urlsplit(url)
    except Exception:
        return
    m = XTREAM_LIVE.match(url.split("?")[0]) or re.match(r"^https?://[^/]+/timeshift/([^/]+)/([^/]+)/", url, re.I)
    if m:   # Xtream: login i hasło bez względu na długość
        SECRETS.update(x for x in (m.group(2) if m.re is XTREAM_LIVE else m.group(1),
                                   m.group(3) if m.re is XTREAM_LIVE else m.group(2))
                       if x and x.lower() not in ("live", "timeshift", "movie", "series"))
    for seg in p.path.split("/"):
        if re.fullmatch(r"[A-Za-z0-9_-]{6,}", seg) and re.search(r"\d", seg) and re.search(r"[A-Za-z]", seg) \
                and not NOT_SECRET.fullmatch(seg):
            SECRETS.add(seg)
    for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True):
        if not v:
            continue
        if (re.fullmatch(SECRET_PARAMS, k, re.I) and len(v) >= 4) or (len(v) >= 6 and not v.isdigit()):
            SECRETS.add(v)
    for x in (p.username, p.password):
        if x:
            SECRETS.add(x)


def redact(text):
    if not isinstance(text, str):
        return text
    if SECRETS and _SECRET_RE[1] != len(SECRETS):
        alt = "|".join(re.escape(x) for x in sorted(SECRETS, key=len, reverse=True))
        _SECRET_RE[0] = re.compile(r"(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9])" % alt)
        _SECRET_RE[1] = len(SECRETS)
    if _SECRET_RE[0] is not None:
        text = _SECRET_RE[0].sub("<UKRYTE>", text)
    return re.sub(r"([?&](?:%s)=)[^&\s\"']+" % SECRET_PARAMS, r"\1<UKRYTE>", text, flags=re.I)


def say(*parts):
    print(redact(" ".join(str(p) for p in parts)), flush=True)


# ───────────────────────────────── HTTP ─────────────────────────────────
class Resp:
    def __init__(self, url):
        self.status = None
        self.url = url
        self.headers = {}
        self.body = b""
        self.ttfb = None
        self.elapsed = None
        self.error = None

    @property
    def ok(self):
        return self.error is None and self.status is not None and 200 <= self.status < 300

    def brief(self):
        return {"status": self.status, "error": self.error, "bytes": len(self.body),
                "ttfb_s": round(self.ttfb, 3) if self.ttfb is not None else None,
                "time_s": round(self.elapsed, 3) if self.elapsed is not None else None}


def fetch(url, headers=None, timeout=20, max_bytes=None, seconds=None, rng=None, rate=None):
    if FORCE_HTTPS and url.lower().startswith("http://"):
        url = "https://" + url[7:]
    h = {"User-Agent": DEFAULT_UA}
    h.update(headers or {})
    if rng:
        h["Range"] = "bytes=%d-%d" % rng
    r = Resp(url)
    t0 = time.monotonic()
    try:
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            r.ttfb = time.monotonic() - t0
            r.status = getattr(resp, "status", None) or resp.getcode()
            r.url = resp.geturl()
            r.headers = {k.lower(): v for k, v in resp.headers.items()}
            chunks, n = [], 0
            while True:
                if max_bytes is not None and n >= max_bytes:
                    break
                if seconds is not None and time.monotonic() - t0 >= seconds:
                    break
                want = 65536 if max_bytes is None else min(65536, max_bytes - n)
                b = resp.read(want)
                if not b:
                    break
                chunks.append(b)
                n += len(b)
                if rate:  # czyta nie szybciej niż rate bajtów/s (jak odtwarzacz z pełnym buforem)
                    lag = n / rate - (time.monotonic() - t0)
                    if lag > 0:
                        time.sleep(lag)
            r.body = b"".join(chunks)
    except urllib.error.HTTPError as e:
        r.status = e.code
        r.ttfb = time.monotonic() - t0
        r.error = "HTTP %d" % e.code
        try:
            r.body = e.read(2048)
        except Exception:
            pass
    except Exception as e:  # timeout, reset, DNS...
        r.error = "%s: %s" % (type(e).__name__, e)
    r.elapsed = time.monotonic() - t0
    with DL_LOCK:
        DOWNLOADED[0] += len(r.body)
    return r


# ─────────────────────────────── playlista M3U ───────────────────────────────
ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')


def first_unquoted_comma(s):
    quoted = False
    for i, c in enumerate(s):
        if c == '"':
            quoted = not quoted
        elif c == "," and not quoted:
            return i
    return -1


def iter_m3u(lines, header):
    """Strumieniowe czytanie M3U: generator kanałów; `header` (dict) wypełnia się z #EXTM3U."""
    meta, extra = None, {}
    for raw in lines:
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "replace")
        line = raw.strip()
        if not line:
            continue
        up = line.upper()
        if up.startswith("#EXTM3U"):
            header.update(ATTR_RE.findall(line))
        elif up.startswith("#EXTINF"):
            i = first_unquoted_comma(line)
            attrs = dict(ATTR_RE.findall(line[:i] if i >= 0 else line))
            name = (line[i + 1:] if i >= 0 else "").strip() or attrs.get("tvg-name", "")
            meta = {"name": name, "attrs": attrs}
        elif line.upper().startswith("#EXTGRP:"):
            if meta is not None:   # grupa w osobnej linii (np. hls.gd: „#EXTGRP:2. Poland”)
                meta["attrs"].setdefault("group-title", line[8:].strip())
        elif line.startswith("#EXTVLCOPT:"):
            k, _, v = line[11:].partition("=")
            if k.lower() == "http-user-agent":
                extra["User-Agent"] = v.strip()
            elif k.lower() in ("http-referrer", "http-referer"):
                extra["Referer"] = v.strip()
        elif line.startswith("#"):
            continue
        elif meta is not None:
            url, hdr = line, dict(extra)
            if "|" in url:
                url, _, kodi = url.partition("|")
                for part in kodi.split("&"):
                    k, _, v = part.partition("=")
                    if k:
                        hdr[urllib.parse.unquote(k)] = urllib.parse.unquote(v)
            yield {"name": meta["name"], "attrs": meta["attrs"], "url": url.strip(), "headers": hdr}
            meta, extra = None, {}


def parse_m3u(text):
    header = {}
    chans = list(iter_m3u(text.splitlines(), header))
    return header, chans


PL_GROUP = re.compile(r"(pol(and|ska|ish)?\b|\bpl\b|polsk)", re.I)


def pick_score(ch, cu, nw):
    """Ranking kandydatów na kanał: dokładna nazwa, polska grupa/prefiks, tvg-id, dni catch-upu."""
    name_n = norm(ch["name"])
    sc = 100 if name_n == nw else 40 - min(30, len(name_n) - len(nw))
    if PL_GROUP.search(ch["attrs"].get("group-title", "")) or re.match(r"^\s*pl\s*[:|\-]", ch["name"], re.I):
        sc += 30
    if ch["attrs"].get("tvg-id"):
        sc += 5
    sc += min(14, (cu or {}).get("days") or 0)
    if re.search(r"\bhd\b", ch["name"], re.I):
        sc += 2
    return sc


def scan_playlist(url, wanted, keep=3):
    """Czyta playlistę linia po linii (55 000 kanałów nie trafia do pamięci). Zwraca nagłówek,
    statystyki i najlepszych kandydatów z catch-upem dla każdej szukanej nazwy."""
    if FORCE_HTTPS and url.lower().startswith("http://"):
        url = "https://" + url[7:]
    header, stats, hosts, examples = {}, {"channels": 0, "with_catchup": 0, "catchup_kinds": {}}, set(), []
    cands = {w: [] for w in wanted}
    norms = {w: norm(w) for w in wanted}
    req = urllib.request.Request(url, headers={"User-Agent": DEFAULT_UA})
    n_bytes = 0

    def lines(resp):
        nonlocal n_bytes
        for raw in resp:
            n_bytes += len(raw)
            yield raw
    with urllib.request.urlopen(req, timeout=120) as resp:
        for ch in iter_m3u(lines(resp), header):
            stats["channels"] += 1
            cu = catchup_of(ch["attrs"], header)
            if cu:
                stats["with_catchup"] += 1
                stats["catchup_kinds"][cu["kind"]] = stats["catchup_kinds"].get(cu["kind"], 0) + 1
            if len(hosts) < 50:
                hosts.add(urllib.parse.urlsplit(ch["url"]).netloc)
            if len(examples) < 3:
                examples.append(ch)
            if not cu:
                continue
            nn = norm(ch["name"])
            for w, nw in norms.items():
                if nw and (nn == nw or nw in nn):
                    lst = cands[w]
                    lst.append((pick_score(ch, cu, nw), stats["channels"], dict(ch, cu=cu)))
                    lst.sort(key=lambda x: (-x[0], x[1]))
                    del lst[keep:]
    with DL_LOCK:
        DOWNLOADED[0] += n_bytes
    stats["stream_hosts"] = sorted(hosts)[:10]
    return header, stats, examples, cands


def catchup_of(attrs, header):
    """Ten sam odczyt atrybutów co m3uCatchup() w LiveTvPlaylistParser.kt."""
    def v(n):
        x = attrs.get(n) or header.get(n)
        return x.strip() if x and x.strip() else None
    t = v("catchup") or v("catchup-type")
    t = t.lower() if t else None
    d = v("catchup-days") or v("tvg-rec") or v("timeshift")
    days = int(d) if d and d.isdigit() else None
    tpl = v("catchup-source")
    if t is None and (days or 0) <= 0:
        return None
    if t in ("disabled", "none", "0") or days == 0:
        return None
    if t in (None, "default", "1"):
        kind = "default" if tpl else "shift"
    elif t == "append":
        kind = "append"
    elif t in ("shift", "timeshift"):
        kind = "shift"
    elif t in ("flussonic", "flussonic-hls", "flussonic-ts", "fs"):
        kind = "flussonic"
    elif t in ("xc", "xtream"):
        kind = "xtream"
    elif tpl:
        kind = "default"
    else:
        return None
    if kind in ("default", "append") and not tpl:
        return None
    return {"kind": kind, "days": max(1, min(30, days or 1)), "template": tpl, "attr": t}


# ───────────────────── linki catch-up (jak LiveTvCatchupLinks.kt) ─────────────────────
XTREAM_LIVE = re.compile(r"^(https?://[^/]+)/(?:live/)?([^/]+)/([^/]+)/(\d+)(\.[A-Za-z0-9]+)?$", re.I)
FLUSSONIC = re.compile(r"^(https?://[^/]+)/([^?]*?)(?:/([^/?]*))?(\?.*)?$", re.I)
FORMATTED = re.compile(r"\$?\{(utc|start|utcend|end|lutc|now|timestamp):([^}]+)\}")
DIVIDED = re.compile(r"\$?\{(duration|offset):(\d+)\}")
PLAIN = re.compile(r"\$?\{(utc|start|utcend|end|lutc|now|timestamp|duration|offset|Y|m|d|H|M|S)\}")


def is_xtream_live(url):
    m = XTREAM_LIVE.match(url.split("?")[0])
    return bool(m) and url[len(m.group(1)):].lower().startswith("/live/")


def fill(template, start, end, now):
    if "{" not in template:
        return template
    duration = end - start

    def epoch(n):
        return end if n in ("utcend", "end") else now if n in ("lutc", "now", "timestamp") else start

    def pattern(p, e):
        t = dt.datetime.fromtimestamp(e, dt.timezone.utc)
        m = {"Y": "%04d" % t.year, "m": "%02d" % t.month, "d": "%02d" % t.day,
             "H": "%02d" % t.hour, "M": "%02d" % t.minute, "S": "%02d" % t.second}
        return "".join(m.get(c, c) for c in p)

    out = FORMATTED.sub(lambda m: pattern(m.group(2), epoch(m.group(1))), template)
    out = DIVIDED.sub(lambda m: str((duration if m.group(1) == "duration" else now - start)
                                    // max(1, int(m.group(2)))), out)
    loc = dt.datetime.fromtimestamp(start)
    plain = {"duration": str(duration), "offset": str(now - start), "Y": "%04d" % loc.year,
             "m": "%02d" % loc.month, "d": "%02d" % loc.day, "H": "%02d" % loc.hour,
             "M": "%02d" % loc.minute, "S": "%02d" % loc.second}
    return PLAIN.sub(lambda m: plain.get(m.group(1)) or str(epoch(m.group(1))), out)


def xtream(live, start, duration, hls):
    m = XTREAM_LIVE.match(live.split("?")[0])
    if not m:
        return None
    ext = ".m3u8" if hls else (m.group(5) or ".ts")
    t = dt.datetime.fromtimestamp(start).strftime("%Y-%m-%d:%H-%M")
    return "%s/timeshift/%s/%s/%d/%s/%s%s" % (m.group(1), m.group(2), m.group(3),
                                              (duration + 59) // 60, t, m.group(4), ext)


def shift(live, start, now):
    return "%s%sutc=%d&lutc=%d" % (live, "&" if "?" in live else "?", start, now)


def flussonic(live, start, duration):
    m = FLUSSONIC.match(live)
    if not m or not m.group(2):
        return None
    host, stream, file, query = m.group(1), m.group(2), m.group(3) or "", m.group(4) or ""
    if not file or file.endswith(".m3u8"):
        base = (file[:-5] if file.endswith(".m3u8") else file) or "index"
        return "%s/%s/%s-%d-%d.m3u8%s" % (host, stream, base, start, duration, query)
    return "%s/%s/timeshift_abs-%d.ts%s" % (host, stream, start, query)


def catchup_link(live, cu, start, end, now, hls=False):
    if cu["kind"] in ("xtream", "shift") and is_xtream_live(live):
        start -= start % 60  # panel Xtream: pełne minuty, jak replayChannel()
    end = max(end, start + 60)
    k, tpl = cu["kind"], cu["template"]
    if k == "xtream":
        return xtream(live, start, end - start, hls), start
    if k == "append":
        return live + fill(tpl, start, end, now), start
    if k == "default":
        if re.match(r"https?://", tpl, re.I):
            return fill(tpl, start, end, now), start
        return live + fill(tpl, start, end, now), start
    if k == "shift":
        return ((xtream(live, start, end - start, hls) if is_xtream_live(live) else None)
                or shift(live, start, now)), start
    if k == "flussonic":
        return flussonic(live, start, end - start), start
    return None, start


# ──────────────────────────────────── EPG ────────────────────────────────────
def norm(name):
    n = name.lower()
    n = re.sub(r"\b(hd|fhd|uhd|4k|sd|pl|polska|hevc|h265|backup|\(pl\))\b", " ", n)
    return re.sub(r"[^a-z0-9ąćęłńóśźż]+", "", n)


def xmltv_time(s):
    s = (s or "").strip()
    m = re.match(r"(\d{14})\s*([+-]\d{4})?", s)
    if not m:
        return None
    t = dt.datetime.strptime(m.group(1), "%Y%m%d%H%M%S")
    if m.group(2):
        sign = 1 if m.group(2)[0] == "+" else -1
        off = dt.timedelta(hours=int(m.group(2)[1:3]), minutes=int(m.group(2)[3:5])) * sign
        return (t - off).replace(tzinfo=dt.timezone.utc).timestamp()
    return t.replace(tzinfo=dt.timezone.utc).timestamp()


def load_epg(url, tests):
    say("• Pobieram EPG…")
    r = fetch(url, timeout=180)
    if not r.ok or not r.body:
        say("  EPG niedostępne:", r.error or r.status)
        return {}
    data = r.body
    xml = None
    if data[:2] == b"\x1f\x8b":
        try:
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
                members = [m for m in tf.getmembers() if m.isfile()]
                members.sort(key=lambda m: (not m.name.lower().endswith(".xml"), -m.size))
                xml = tf.extractfile(members[0]).read()
        except tarfile.ReadError:
            xml = gzip.decompress(data)
    else:
        xml = data
    say("  EPG: %.1f MB po rozpakowaniu" % (len(xml) / 1e6))
    by_id, by_name = {}, {}
    for i, ch in enumerate(tests):
        if ch["attrs"].get("tvg-id"):
            by_id.setdefault(ch["attrs"]["tvg-id"], []).append(i)
        by_name.setdefault(norm(ch["attrs"].get("tvg-name") or ch["name"]), []).append(i)
    matched = {}  # epg id -> [(test index, "id"/"nazwa")]
    progs = {}
    for _, el in ET.iterparse(io.BytesIO(xml), events=("end",)):
        if el.tag == "channel":
            cid = el.get("id")
            for i in by_id.get(cid, []):
                matched.setdefault(cid, []).append((i, "tvg-id"))
            for d in el.findall("display-name"):
                for i in by_name.get(norm(d.text or ""), []):
                    matched.setdefault(cid, []).append((i, "nazwa"))
            el.clear()
        elif el.tag == "programme":
            cid = el.get("channel")
            if cid in matched or cid in by_id:
                start, stop = xmltv_time(el.get("start")), xmltv_time(el.get("stop"))
                title = (el.findtext("title") or "").strip()
                if start and stop and stop > start:
                    progs.setdefault(cid, []).append({"start": start, "stop": stop, "title": title})
            el.clear()
    for cid in by_id:
        for i in by_id[cid]:
            if (i, "tvg-id") not in matched.get(cid, []):
                matched.setdefault(cid, []).append((i, "tvg-id"))
    result = {}
    for kind in ("tvg-id", "nazwa"):
        for cid, items in matched.items():
            for i, k in items:
                if k == kind and i not in result and progs.get(cid):
                    result[i] = {"epg_id": cid, "match": k, "programmes": sorted(progs[cid], key=lambda p: p["start"])}
    return result


def pick_programme(progs, now, days, at=None):
    if not progs:
        return None
    if at is not None:
        inside = [p for p in progs if p["start"] <= at < p["stop"]]
        return inside[0] if inside else min(progs, key=lambda p: abs(p["start"] - at))
    target = now - 24 * 3600
    cands = [p for p in progs if 25 * 60 <= p["stop"] - p["start"] <= 150 * 60
             and p["start"] > now - days * 86400 + 3600 and p["stop"] < now - 600]
    if not cands:
        cands = [p for p in progs if p["stop"] < now - 600 and p["start"] > now - days * 86400 + 3600]
    return min(cands, key=lambda p: abs(p["start"] - target)) if cands else None


# ──────────────────────────────────── HLS ────────────────────────────────────
def attr_list(line):
    out = {}
    for m in re.finditer(r'([A-Z0-9-]+)=("[^"]*"|[^,]*)', line.split(":", 1)[1] if ":" in line else ""):
        out[m.group(1)] = m.group(2).strip('"')
    return out


def iso_time(s):
    s = s.strip().replace("Z", "+00:00")
    s = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", s)
    s = re.sub(r"(\.\d{1,6})\d*", r"\1", s)
    m = re.match(r"(.*\.)(\d{1,5})([+-].*)?$", s)
    if m:  # fromisoformat w 3.9 chce 3 lub 6 cyfr ułamka
        s = m.group(1) + m.group(2).ljust(6, "0") + (m.group(3) or "")
    try:
        t = dt.datetime.fromisoformat(s)
        if t.tzinfo is None:
            t = t.replace(tzinfo=dt.timezone.utc)
        return t.timestamp()
    except ValueError:
        return None


def parse_hls(text, base):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if any(l.startswith("#EXT-X-STREAM-INF") for l in lines):
        variants, pending = [], None
        for l in lines:
            if l.startswith("#EXT-X-STREAM-INF"):
                pending = attr_list(l)
            elif not l.startswith("#") and pending is not None:
                variants.append({"bandwidth": int(pending.get("BANDWIDTH", "0") or 0),
                                 "resolution": pending.get("RESOLUTION"), "codecs": pending.get("CODECS"),
                                 "url": urllib.parse.urljoin(base, l)})
                pending = None
        audio = sum(1 for l in lines if l.startswith("#EXT-X-MEDIA") and "TYPE=AUDIO" in l)
        return {"master": True, "variants": variants, "separate_audio": audio}
    segs, dur, pdt = [], None, None
    info = {"master": False, "target": None, "media_sequence": 0, "endlist": False, "type": None,
            "cue_out": 0, "cue_in": 0, "daterange": 0, "scte35": 0, "discontinuity": 0,
            "key": None, "init_map": False, "byterange": False, "pdt": False}
    for l in lines:
        if l.startswith("#EXT-X-TARGETDURATION:"):
            info["target"] = float(l.split(":", 1)[1] or 0)
        elif l.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            info["media_sequence"] = int(l.split(":", 1)[1] or 0)
        elif l.startswith("#EXT-X-PLAYLIST-TYPE:"):
            info["type"] = l.split(":", 1)[1]
        elif l == "#EXT-X-ENDLIST":
            info["endlist"] = True
        elif l.startswith("#EXTINF:"):
            try:
                dur = float(l[8:].split(",")[0])
            except ValueError:
                dur = None
        elif l.startswith("#EXT-X-PROGRAM-DATE-TIME:"):
            pdt = iso_time(l.split(":", 1)[1])
            info["pdt"] = True
        elif l.startswith("#EXT-X-CUE-OUT"):
            info["cue_out"] += 1
        elif l.startswith("#EXT-X-CUE-IN"):
            info["cue_in"] += 1
        elif l.startswith("#EXT-X-DATERANGE"):
            info["daterange"] += 1
            if "SCTE35" in l:
                info["scte35"] += 1
        elif l.startswith(("#EXT-X-SCTE35", "#EXT-OATCLS-SCTE35")):
            info["scte35"] += 1
        elif l == "#EXT-X-DISCONTINUITY":
            info["discontinuity"] += 1
        elif l.startswith("#EXT-X-KEY"):
            info["key"] = attr_list(l).get("METHOD")
        elif l.startswith("#EXT-X-MAP"):
            info["init_map"] = True
        elif l.startswith("#EXT-X-BYTERANGE"):
            info["byterange"] = True
        elif not l.startswith("#"):
            segs.append({"url": urllib.parse.urljoin(base, l), "dur": dur if dur else (info["target"] or 6.0),
                         "pdt": pdt})
            dur, pdt = None, None
    t, anchor = 0.0, None
    for s in segs:
        s["t"] = t
        if s["pdt"] is not None and anchor is None:
            anchor = s["pdt"] - t
        t += s["dur"]
    for s in segs:
        s["wall"] = (anchor + s["t"]) if anchor is not None else None
    info["segments"] = segs
    info["total_s"] = round(t, 1)
    return info


def load_media(url, headers):
    """Link catch-upu → (opis, lista mediów 'player', lista 'probe') lub błąd."""
    r = fetch(url, headers, max_bytes=65536, timeout=25)
    note_secrets(r.url)
    if not r.ok:
        return {"error": r.error or r.status, "request": r.brief()}, None, None
    body = r.body
    is_playlist = body.lstrip(b"\xef\xbb\xbf \r\n\t").startswith(b"#EXTM3U")
    if is_playlist and len(body) >= 65536:
        r = fetch(url, headers, max_bytes=8 << 20, timeout=25)
        body = r.body
    if not is_playlist:
        return {"format": "ts" if body[:1] == b"\x47" else "inne", "request": r.brief(),
                "content_type": r.headers.get("content-type")}, None, None
    p = parse_hls(body.decode("utf-8", "replace"), r.url)
    desc = {"format": "hls", "request": r.brief(), "redirected": r.url != url}
    if p["master"]:
        vs = sorted(p["variants"], key=lambda v: v["bandwidth"])
        desc["variants"] = [{k: v[k] for k in ("bandwidth", "resolution", "codecs")} for v in vs]
        desc["separate_audio"] = p["separate_audio"]
        if not vs:
            return desc, None, None
        out = []
        for v in (vs[-1], vs[0]) if len(vs) > 1 else (vs[0],):
            rr = fetch(v["url"], headers, max_bytes=8 << 20, timeout=25)
            note_secrets(rr.url)
            if not rr.ok:
                out.append(None)
                continue
            m = parse_hls(rr.body.decode("utf-8", "replace"), rr.url)
            m["playlist_url"], m["bandwidth"], m["resolution"] = rr.url, v["bandwidth"], v["resolution"]
            out.append(m)
        player = out[0]
        probe = out[1] if len(out) > 1 and out[1] else player
        return desc, player, probe
    p["playlist_url"], p["bandwidth"], p["resolution"] = r.url, None, None
    return desc, p, p


def media_summary(m):
    if not m:
        return None
    segs = m["segments"]
    durs = [s["dur"] for s in segs] or [0]
    return {"segments": len(segs), "listed_s": m["total_s"], "segment_s": round(sum(durs) / len(durs), 2),
            "target": m["target"], "endlist": m["endlist"], "playlist_type": m["type"],
            "program_date_time": m["pdt"], "encrypted": m["key"] not in (None, "NONE"),
            "init_map_fmp4": m["init_map"], "byterange": m["byterange"], "discontinuities": m["discontinuity"],
            "ad_markers": {"cue_out": m["cue_out"], "cue_in": m["cue_in"], "daterange": m["daterange"],
                           "scte35": m["scte35"]},
            "bandwidth": m["bandwidth"], "resolution": m["resolution"]}


# ─────────────────────────────── ffmpeg / ffprobe ───────────────────────────────
def have(tool):
    return shutil.which(tool) is not None


def ffprobe_segment(path):
    out = {}
    try:
        j = json.loads(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_type,codec_name,profile,width,height,r_frame_rate,field_order,sample_rate,channels:format=duration",
             "-of", "json", path], capture_output=True, text=True, timeout=60).stdout or "{}")
        out["streams"] = j.get("streams", [])
        out["duration_s"] = float(j.get("format", {}).get("duration", 0) or 0)
        pk = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                             "packet=pts_time,flags", "-of", "csv=p=0", path],
                            capture_output=True, text=True, timeout=60).stdout.split()
        times, first_key = [], None
        for i, line in enumerate(pk):
            parts = line.split(",")
            if len(parts) < 2 or parts[0] in ("", "N/A"):
                continue
            if i == 0:
                first_key = "K" in parts[1]
            if "K" in parts[1]:
                times.append(float(parts[0]))
        gaps = [round(b - a, 2) for a, b in zip(times, times[1:])]
        out["keyframes"] = len(times)
        out["keyframe_interval_s"] = round(sum(gaps) / len(gaps), 2) if gaps else None
        out["segment_starts_with_keyframe"] = first_key
    except Exception as e:
        out["error"] = str(e)
    return out


def media_duration(path):
    try:
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                     "-of", "csv=p=0", path], capture_output=True, text=True,
                                    timeout=60).stdout.strip() or 0)
    except Exception:
        return 0.0


def first_frame(ts_path, jpg_path):
    t0 = time.monotonic()
    # -skip_frame nokey + select I: bez klatek B/P z poprzedniej GOP (TVP Info: kaszana z bloków)
    ok = subprocess.run(["ffmpeg", "-v", "error", "-y", "-skip_frame", "nokey", "-i", ts_path, "-frames:v", "1",
                         "-vf", "select='eq(pict_type,I)',yadif=mode=0:parity=-1:deint=1,scale=640:-2", jpg_path],
                        capture_output=True, timeout=60).returncode == 0 and os.path.exists(jpg_path)
    return ok, time.monotonic() - t0


# ──────────────────────────────── testy sieci ────────────────────────────────
def sequential_test(segs, headers, n, save_to=None):
    rows, saved = [], None
    for i, s in enumerate(segs[:n]):
        r = fetch(s["url"], headers, timeout=30)
        rows.append({**r.brief(), "content_s": s["dur"]})
        if i == 0 and r.ok and save_to:
            with open(save_to, "wb") as f:
                f.write(r.body)
            saved = save_to
    ok = [x for x in rows if x["status"] in (200, 206) and not x["error"]]
    wall = sum(x["time_s"] for x in ok) or 1e-9
    content = sum(x["content_s"] for x in ok)
    byts = sum(x["bytes"] for x in ok)
    return {"requests": len(rows), "ok": len(ok),
            "speed_x_realtime": round(content / wall, 2) if ok else None,
            "throughput_mbps": round(byts * 8 / wall / 1e6, 2) if ok else None,
            "stream_mbps": round(byts * 8 / content / 1e6, 2) if content else None,
            "median_ttfb_s": round(sorted(x["ttfb_s"] for x in ok)[len(ok) // 2], 3) if ok else None,
            "errors": [x["error"] or x["status"] for x in rows if x not in ok]}, saved


def parallel_test(segs, headers, workers, picks):
    t0 = time.monotonic()
    with cf.ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(lambda s: (s, fetch(s["url"], headers, timeout=30)), picks))
    wall = time.monotonic() - t0
    ok = [(s, r) for s, r in results if r.ok]
    return {"workers": workers, "requests": len(results), "ok": len(ok),
            "speed_x_realtime": round(sum(s["dur"] for s, _ in ok) / wall, 2) if ok else 0,
            "throughput_mbps": round(sum(len(r.body) for _, r in ok) * 8 / wall / 1e6, 2) if ok else 0,
            "slowest_s": round(max((r.elapsed or 0) for _, r in results), 2),
            "errors": sorted({str(r.error or r.status) for _, r in results if not r.ok})}


def spread(segs, count, lo=0.1, hi=0.95):
    if not segs:
        return []
    idx = sorted({min(len(segs) - 1, int(len(segs) * (lo + (hi - lo) * k / max(1, count - 1))))
                  for k in range(count)})
    return [segs[i] for i in idx]


def session_test(ch, cu, prog, player, other, headers, seconds, preroll):
    """A gra catch-up; po 12 s B otwiera ten sam kanał 20 min dalej, po 26 s C otwiera kanał na żywo."""
    log, lock, stop = [], threading.Lock(), threading.Event()
    t0 = time.monotonic()

    def rec(who, what, r):
        status, error = (r.get("status"), r.get("error")) if isinstance(r, dict) else (r.status, r.error)
        with lock:
            log.append({"t": round(time.monotonic() - t0, 1), "who": who, "what": what,
                        "status": status, "error": error})

    def player_loop():
        # Jak odtwarzacz: pobiera do 50 s zapasu, potem tyle, ile ubywa przy oglądaniu.
        segs, i, last_pl, ahead = player["segments"], 0, time.monotonic(), 0.0
        while not stop.is_set() and time.monotonic() - t0 < seconds and segs:
            if ahead - (time.monotonic() - t0) > 50:
                time.sleep(0.5)
                continue
            s = segs[min(i, len(segs) - 1)]
            rec("A", "fragment", fetch(s["url"], headers, timeout=30))
            ahead += s["dur"]
            i += 1
            if time.monotonic() - last_pl > 10:
                rec("A", "lista", fetch(player["playlist_url"], headers, max_bytes=8 << 20))
                last_pl = time.monotonic()

    def second_session():
        time.sleep(12)
        now = int(time.time())
        url, _ = catchup_link(ch["url"], cu, int(prog["start"]) + 20 * 60, int(prog["stop"]), now,
                              hls=is_xtream_live(ch["url"]))
        note_secrets(url or "")
        d, pl, pr = load_media(url, headers)
        rec("B", "nowy catch-up (+20 min)", d.get("request") or {"error": d.get("error")})
        m = pr or pl
        for s in (m["segments"][:2] if m else []):
            rec("B", "fragment", fetch(s["url"], headers, timeout=30))

    def live_session():
        time.sleep(26)
        target = other or ch
        d, pl, pr = load_media(target["url"], target["headers"] or headers)
        rec("C", "na żywo: lista/strumień", d.get("request") or {"error": d.get("error")})
        m = pr or pl
        if m and m["segments"]:
            for s in m["segments"][-2:]:
                rec("C", "na żywo: fragment", fetch(s["url"], target["headers"] or headers, timeout=30))
        else:
            rec("C", "na żywo (TS, 4 s)", fetch(target["url"], target["headers"] or headers, seconds=4))

    threads = [threading.Thread(target=f, daemon=True) for f in (player_loop, second_session, live_session)]
    for th in threads:
        th.start()
    threads[0].join(seconds + 30)
    stop.set()
    for th in threads[1:]:
        th.join(60)

    def errs(who, a, b):
        return sum(1 for x in log if x["who"] == who and a <= x["t"] < b and (x["error"] or not x["status"]
                                                                               or x["status"] >= 400))

    def count(who, a, b):
        return sum(1 for x in log if x["who"] == who and a <= x["t"] < b)
    return {"A_before_B": [errs("A", 0, 12), count("A", 0, 12)],
            "A_with_B": [errs("A", 12, 26), count("A", 12, 26)],
            "A_with_C": [errs("A", 26, 1e9), count("A", 26, 1e9)],
            "B_errors": [errs("B", 0, 1e9), count("B", 0, 1e9)],
            "C_errors": [errs("C", 0, 1e9), count("C", 0, 1e9)],
            "log": log}


def progressive_test(url, headers, workdir):
    """Catch-up jako jeden strumień TS: prędkość i druga sesja w trakcie."""
    out = {}
    path = os.path.join(workdir, "progressive.ts")
    r = fetch(url, headers, seconds=15, timeout=20)
    with open(path, "wb") as f:
        f.write(r.body)
    content = media_duration(path) if have("ffprobe") else 0
    out["sequential"] = {**r.brief(), "content_s": round(content, 1),
                         "speed_x_realtime": round(content / r.elapsed, 2) if content and r.elapsed else None}
    if have("ffprobe"):
        out["probe"] = ffprobe_segment(path)
    os.remove(path)
    return out


def progressive_sessions(url_a, url_b, live, headers, byte_rate):
    """A czyta strumień TS (tempem ~2× strumienia) 24 s; po 8 s B otwiera inny moment, po 16 s C kanał na żywo."""
    out = {}

    def a():
        out["A"] = fetch(url_a, headers, seconds=24, timeout=20, rate=byte_rate)

    def b():
        time.sleep(8)
        out["B"] = fetch(url_b, headers, seconds=5, timeout=20, rate=byte_rate)

    def c():
        time.sleep(16)
        out["C"] = fetch(live["url"], live["headers"] or headers, seconds=4, timeout=20, max_bytes=4 << 20)
    ths = [threading.Thread(target=f, daemon=True) for f in (a, b, c)]
    for t in ths:
        t.start()
    for t in ths:
        t.join(60)
    ra = out.get("A")
    res = {k: v.brief() for k, v in out.items()}
    ended = bool(ra) and (ra.error is not None or (ra.elapsed or 0) < 22)
    # Urwany przed startem B: to nie wyrzucenie przez drugą sesję, tylko krótki/niestabilny strumień.
    res["A_ended_early"] = ended and (ra.elapsed or 0) >= 8
    res["A_inconclusive"] = ended and (ra.elapsed or 0) < 8
    return res


# ───────────────────────────── klatki i maska logo ─────────────────────────────
def collect_frames(name, probe, prog, start, outdir, headers, step, window, learn_n, workers):
    """Klatki: okno startu co `step` s oraz klatki uczące. Gdy lista sięga dalej niż program
    (tu: 3 h), klatki uczące są rozłożone na całej liście, czyli na kilku programach: maska
    kanału nie łapie wtedy napisów jednego programu, plakietek „premiera” ani piktogramów wieku."""
    segs = probe["segments"]
    S, E = prog["start"], prog["stop"]
    for s in segs:
        s["abs"] = s["wall"] if s["wall"] is not None else start + s["t"]
        s["off"] = s["abs"] - S

    def nearest(off):
        return min(segs, key=lambda s: abs(s["off"] - off))
    win, seen = [], set()
    t = -(S - start)
    while t <= window:
        s = nearest(t)
        if id(s) not in seen and abs(s["off"] - t) <= max(step, s["dur"]):
            seen.add(id(s))
            win.append(s)
        t += step
    span0, span1 = segs[0]["off"], segs[-1]["off"]
    whole_list = span1 - span0 >= 1.5 * (E - S)
    learn = []
    for k in range(learn_n):
        if whole_list:
            off = span0 + (span1 - span0) * k / max(1, learn_n - 1)
        else:
            off = (E - S) * (0.25 + 0.65 * k / max(1, learn_n - 1))
        s = nearest(off)
        if id(s) not in seen:
            seen.add(id(s))
            learn.append(s)
    os.makedirs(outdir, exist_ok=True)
    cost = []

    def grab(item):
        kind, s = item
        sign = "+" if s["off"] >= 0 else "-"
        a = abs(int(round(s["off"])))
        base = "%s_%s%02d-%02d" % (kind, sign, a // 60, a % 60)
        ts = os.path.join(outdir, base + ".ts")
        jpg = os.path.join(outdir, base + ".jpg")
        r = fetch(s["url"], headers, timeout=30, max_bytes=PROBE_BYTES)   # tylko początek fragmentu
        if not r.ok:
            return kind, s, None, None, r.brief(), 0
        with open(ts, "wb") as f:
            f.write(r.body)
        t0 = time.monotonic()
        luma = None
        if ad is not None:
            luma = ad.luma_keyframe(ts, jpg)
            ok = luma is not None
        else:
            ok, _ = first_frame(ts, jpg)
        dec = time.monotonic() - t0
        os.remove(ts)
        return kind, s, (jpg if ok else None), luma, r.brief(), dec
    items = [("start", s) for s in win] + [("ucz", s) for s in learn]
    with cf.ThreadPoolExecutor(max(1, workers)) as ex:
        res = list(ex.map(grab, items))
    frames = {"start": [], "ucz": [], "whole_list": whole_list}
    for kind, s, jpg, luma, brief, dec in res:
        cost.append({"bytes": brief["bytes"], "time_s": brief["time_s"], "ttfb_s": brief["ttfb_s"],
                     "decode_s": round(dec, 3), "ok": bool(jpg)})
        if jpg:
            frames[kind].append((s["off"], jpg, luma))
    frames["start"].sort(key=lambda x: x[0])
    okc = [c for c in cost if c["ok"]]
    summary = {"probes": len(cost), "ok": len(okc), "bytes_per_probe_limit": PROBE_BYTES,
               "avg_kb": round(sum(c["bytes"] for c in okc) / len(okc) / 1024) if okc else None,
               "avg_ttfb_s": round(sum(c["ttfb_s"] or 0 for c in okc) / len(okc), 3) if okc else None,
               "avg_download_s": round(sum(c["time_s"] for c in okc) / len(okc), 2) if okc else None,
               "avg_decode_s": round(sum(c["decode_s"] for c in okc) / len(okc), 3) if okc else None}
    say("  Klatki: %d z okna startu, %d uczących (%s) → %s" % (
        len(frames["start"]), len(frames["ucz"]), "cała lista, kilka programów" if whole_list else "25–90% programu", outdir))
    say("  Koszt jednej próbki (początek fragmentu): %s KB, TTFB %s s, pobranie %s s, dekodowanie %s s" % (
        summary["avg_kb"], summary["avg_ttfb_s"], summary["avg_download_s"], summary["avg_decode_s"]))
    return frames, summary


def analyse_logo(frames, outdir, step):
    """Wspólny detektor (adskip_detect.py): maska dwuetapowa, składowe, korelacja kształtu,
    histereza, planer z regułą 60 s i trzema stanami okna."""
    if ad is None:
        say("  (analiza logo pominięta: brak numpy/pillow albo adskip_detect.py obok skryptu)")
        return {"skipped": "brak numpy/pillow/adskip_detect"}
    import numpy as np
    from PIL import Image
    learn = [x[2] for x in frames["ucz"] if x[2] is not None]
    win = [x for x in frames["start"] if x[2] is not None]
    if len(learn) < 6 or len(win) < 4:
        return {"skipped": "za mało klatek"}
    model = ad.ChannelModel(learn)
    Image.fromarray((model.mask * 255).astype("uint8")).resize((ad.W * 2, ad.H * 2)).save(os.path.join(outdir, "maska.png"))
    Image.fromarray((np.clip(model.persist_map, 0, 1) * 255).astype("uint8")).resize((ad.W * 2, ad.H * 2)).save(
        os.path.join(outdir, "stalosc.png"))
    if not model.comps:
        say("  Maska: brak stałych elementów oprawy (0 składowych) – kanał bez logo w tych klatkach?")
        return {"model": model.summary()}
    ls = [model.score(g) for g in learn]
    thr = ad.thresholds(ls, [ls[k] for k in model.kept])
    timeline = [(off, round(model.score(g), 3), jpg) for off, jpg, g in win]
    labels = ad.hysteresis([s for _, s, _ in timeline], thr["enter"], thr["exit"])
    grid = [off for off, _, _ in timeline]
    pl = ad.StartPlanner(grid, thr["enter"], thr["exit"], M=0, par=4, lo=max(grid[0], -120.0), hi=grid[-1])
    while True:
        wave = pl.next_wave()
        if not wave:
            break
        for i in wave:
            pl.feed(i, timeline[i][1])
    b, state, why = pl.result
    with open(os.path.join(outdir, "timeline.csv"), "w", encoding="utf-8") as f:
        f.write("offset_s,score,label,file\n")
        for (off, sc, p), lab in zip(timeline, labels):
            f.write("%d,%.3f,%s,%s\n" % (off, sc, "P" if lab else "R", os.path.basename(p)))
    summ = model.summary()
    say("  Maska: %d px w %d składowych (główna: %s px), z %d/%d klatek uczących uznanych za program" % (
        summ["mask_px"], len(summ["components"]), summ["components"][model.main]["px"], summ["kept_frames"],
        summ["learn_frames"]))
    say("  Progi: mediana programu %.2f, wejście %.2f, zejście %.2f" % (thr["median"], thr["enter"], thr["exit"]))
    say("  Oś czasu względem startu z EPG (P = oprawa kanału, R = brak):")
    for (off, sc, _), lab in zip(timeline, labels):
        sign = "+" if off >= 0 else "-"
        a = abs(int(round(off)))
        say("     %s%02d:%02d  %.2f  %s %s" % (sign, a // 60, a % 60, sc, "P" if lab else "R", "█" * int(sc * 30)))
    if b is not None:
        say("  ⇒ %s: program zaczyna się między %+d s a %+d s względem EPG" % (state, grid[b - 1], grid[b]))
    else:
        say("  ⇒ %s: %s" % (state, why))
    return {"model": summ, "thresholds": thr, "learn_scores": [round(x, 3) for x in ls],
            "timeline": [[int(off), sc, "P" if lab else "R"] for (off, sc, _), lab in zip(timeline, labels)],
            "planner": {"state": state, "why": why, "probes": len(pl.asked), "rounds": pl.rounds,
                        "programme_start_between_s": [grid[b - 1], grid[b]] if b is not None else None}}


# ───────────────────────────────── decyzja ─────────────────────────────────
def recommend(ch):
    m = ch.get("media", {})
    seq = (ch.get("sequential") or {}).get("speed_x_realtime") or \
          ((ch.get("progressive") or {}).get("sequential") or {}).get("speed_x_realtime")
    par = [p for p in ch.get("parallel", []) if p["ok"] == p["requests"]]
    par_ok = max([p["workers"] for p in par], default=1)
    sess = ch.get("sessions") or {}
    kicks = bool(sess) and (sess["A_with_B"][0] > 0 or sess["A_with_C"][0] > 0)
    second_ok = (not sess) or (sess["B_errors"][0] == 0 and not kicks)   # brak testu sesji ≠ porażka
    whole = m.get("endlist") or (m.get("listed_s", 0) >= 0.9 * ch.get("requested_s", 1))
    live_like = m.get("format") == "hls" and not whole
    lines = []
    if m.get("format") == "ts":
        mode = "C"
        lines.append("Catch-up przychodzi jako jeden strumień TS: brak listy fragmentów, każda próbka to nowy link "
                     "od danej sekundy (utc=); bufor do przodu w trakcie odtwarzania można pożyczyć z trybu B.")
    elif live_like:
        mode = "C"
        lines.append("Lista catch-upu nie jest od razu cała (rośnie w czasie rzeczywistym): nie da się buforować daleko do przodu.")
    elif par_ok >= 2 and second_ok and (seq or 0) >= 2:
        mode = "A"
        lines.append("Cała lista od razu, szybkie pobieranie i kilka zapytań naraz bez wyrzucania sesji.")
    else:
        mode = "B"
        lines.append("Cała lista od razu, ale pobieranie równoległe lub druga sesja sprawiają problemy.")
    if seq is not None:
        lines.append("Buforowanie: %.1f× szybciej niż odtwarzanie." % seq)
    rg = ch.get("range") or {}
    if rg.get("status") == 206:
        lines.append("Range działa: próbka może pobrać tylko początek fragmentu (pierwszą klatkę kluczową).")
    elif rg:
        lines.append("Range nie działa: próbka czyta tylko początek fragmentu (~%d KB) i zrywa połączenie."
                     % (PROBE_BYTES // 1024))
    if not sess and m.get("format") == "hls":
        lines.append("Test kilku sesji pominięty (--no-sessions): tryb zakłada, że druga sesja nie przerywa pierwszej.")
    kf = (ch.get("segment_probe") or {}).get("keyframe_interval_s")
    if kf:
        lines.append("Klatka kluczowa co %.1f s, fragment ~%.1f s." % (kf, m.get("segment_s") or 0))
    ps = (ch.get("progressive") or {}).get("sessions") or {}
    if ps.get("A_ended_early"):
        kicks = True
    if kicks:
        lines.append("UWAGA: druga sesja przerwała pierwszą (błędy A po starcie B/C).")
    return mode, lines


MODES = {
    "A": "A – niezależne próbki: osobne zapytania o pojedyncze fragmenty (najniższa jakość), równolegle, "
         "wyszukiwanie binarne granic jeszcze przed/tuż po starcie odtwarzania.",
    "B": "B – analiza danych odtwarzacza: duży bufor do przodu dla catch-upu, kopia klatek kluczowych i dźwięku "
         "z tego, co ExoPlayer i tak pobiera; próbki poza buforem tylko sekwencyjnie, między zapytaniami odtwarzacza.",
    "C": "C – skoki przez nowe linki: każda próbka to nowy link catch-upu od danej sekundy (utc=…); "
         "na starcie krótkie wyszukiwanie przed odtworzeniem, w trakcie wykrycie przerwy na bieżąco i skok dalej.",
}


# ──────────────────────────────────── main ────────────────────────────────────
def main():
    global DEFAULT_UA, FORCE_HTTPS
    ap = argparse.ArgumentParser(description="Test catch-upu IPTV pod wykrywanie reklam")
    ap.add_argument("playlist", help="link do playlisty M3U")
    ap.add_argument("--epg", help="link do EPG (XMLTV, .xml / .gz / .tar.gz)")
    ap.add_argument("--channels", default="TVN,Polsat,TVN24",
                    help="nazwy kanałów do testu, po przecinku (domyślnie: TVN,Polsat,TVN24)")
    ap.add_argument("--at", help="zamiast automatu: programy trwające o tej godzinie, np. '2026-12-04 20:00' (czas lokalny)")
    ap.add_argument("--preroll", type=int, default=180, help="ile sekund przed startem z EPG zacząć (180)")
    ap.add_argument("--max-parallel", type=int, default=4, help="najwięcej równoległych zapytań w teście (4)")
    ap.add_argument("--frames", action="store_true", help="zapisz klatki i przeanalizuj maskę logo")
    ap.add_argument("--frames-step", type=int, default=20, help="co ile sekund klatka w oknie startu (20)")
    ap.add_argument("--frames-window", type=int, default=600, help="do ilu sekund po starcie z EPG (600)")
    ap.add_argument("--learn", type=int, default=24, help="ile klatek uczących maskę kanału (24)")
    ap.add_argument("--session-seconds", type=int, default=45, help="długość testu kilku sesji (45)")
    ap.add_argument("--no-sessions", action="store_true", help="pomiń test kilku sesji naraz")
    ap.add_argument("--user-agent", default=DEFAULT_UA)
    ap.add_argument("--force-https", action="store_true", help="pobieraj linki http:// przez https://")
    ap.add_argument("--out", default="catchup_test", help="folder na raport i klatki")
    ap.add_argument("--max-mb", type=int, default=900, help="limit pobranych danych w MB (900)")
    a = ap.parse_args()
    DEFAULT_UA = a.user_agent
    FORCE_HTTPS = a.force_https
    os.makedirs(a.out, exist_ok=True)
    note_secrets(a.playlist)
    report = {"generated": dt.datetime.now().isoformat(timespec="seconds"), "channels": []}
    if not have("ffmpeg") or not have("ffprobe"):
        say("UWAGA: brak ffmpeg/ffprobe w PATH – pominę klatki kluczowe i klatki obrazu.")

    say("• Pobieram playlistę (strumieniowo)…")
    wanted = [w.strip() for w in a.channels.split(",") if w.strip()]
    try:
        header, stats, examples, cands = scan_playlist(a.playlist, wanted)
    except Exception as e:
        say("Nie udało się pobrać playlisty:", "%s: %s" % (type(e).__name__, e))
        return 1
    for c in examples:
        note_secrets(c["url"])
    report["playlist"] = {**stats, "header": {k: v for k, v in header.items() if "catchup" in k or "tvg" in k},
                          "examples": [{"name": c["name"], "url": c["url"], "attrs": c["attrs"]} for c in examples]}
    say("  Kanały: %d, z catch-upem: %d, rodzaje: %s" % (stats["channels"], stats["with_catchup"], stats["catchup_kinds"]))

    tests, used = [], set()
    for w in wanted:
        best = next(((sc, i, c) for sc, i, c in cands[w] if i not in used), None)
        if best:
            sc, i, c = best
            used.add(i)
            note_secrets(c["url"])
            if c["attrs"].get("catchup-source"):
                note_secrets(c["attrs"]["catchup-source"])
            tests.append({"i": i, **c})
            others = [x[2]["name"] for x in cands[w] if x[1] != i]
            say("  %s → %s (grupa: %s)%s" % (w, c["name"], c["attrs"].get("group-title", "-"),
                                          ("; inne: " + ", ".join(others)) if others else ""))
        else:
            say("  Nie znalazłem kanału z catch-upem dla:", w)
    if not tests:
        say("Brak kanałów do testu. Podaj --channels z nazwami z playlisty.")
        path = os.path.join(a.out, "catchup_report.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(redact(json.dumps(report, ensure_ascii=False, indent=1, default=str)))
        say("Raport (sama playlista):", path)
        return 1

    epg = load_epg(a.epg, tests) if a.epg else {}
    at = None
    if a.at:
        at = dt.datetime.strptime(a.at, "%Y-%m-%d %H:%M").timestamp()
    workdir = os.path.join(a.out, "_tmp")
    os.makedirs(workdir, exist_ok=True)

    for n, ch in enumerate(tests):
        if DOWNLOADED[0] > a.max_mb * 1e6:
            say("Limit danych osiągnięty – kończę.")
            break
        say("\n══ %s ══" % ch["name"])
        cu = ch["cu"]
        res = {"name": ch["name"], "catchup": {k: cu[k] for k in ("kind", "days", "attr", "template")},
               "live_url": ch["url"]}
        now = int(time.time())
        e = epg.get(n)
        prog = pick_programme(e["programmes"], now, cu["days"], at) if e else None
        if prog:
            res["epg"] = {"id": e["epg_id"], "match": e["match"], "title": prog["title"],
                          "start": dt.datetime.fromtimestamp(prog["start"]).isoformat(timespec="minutes"),
                          "minutes": round((prog["stop"] - prog["start"]) / 60)}
            say("  Program: %s, %s (%d min), EPG dopasowane po: %s" % (
                html.unescape(html.unescape(prog["title"])), res["epg"]["start"], res["epg"]["minutes"], e["match"]))
        else:
            base = (at or now - 24 * 3600)
            base -= base % 3600
            prog = {"start": base, "stop": base + 3600, "title": "(bez EPG)"}
            res["epg"] = None
            say("  Brak EPG dla kanału – biorę pełną godzinę sprzed doby.")
        url, start = catchup_link(ch["url"], cu, int(prog["start"]) - a.preroll, int(prog["stop"]), now,
                                  hls=is_xtream_live(ch["url"]))
        note_secrets(url or "")
        res["catchup_url"] = url
        res["requested_s"] = int(prog["stop"]) - start
        if not url:
            say("  Nie umiem zbudować linku catch-upu dla tego kanału.")
            report["channels"].append(res)
            continue
        say("  Link:", url)
        headers = ch["headers"] or {}
        desc, player, probe = load_media(url, headers)
        res["media"] = {**desc, **(media_summary(player) or {})}
        res["probe_variant"] = media_summary(probe) if probe is not player else "ta sama"
        if desc.get("format") != "hls" or not player:
            say("  Format:", desc.get("format"), desc.get("error", ""))
            if desc.get("format") == "ts":
                res["progressive"] = progressive_test(url, headers, workdir)
                pg = res["progressive"]
                say("  Strumień TS: %s× czasu rzeczywistego" % pg["sequential"].get("speed_x_realtime"))
                kf = (pg.get("probe") or {}).get("keyframe_interval_s")
                if kf:
                    say("  Klatka kluczowa co %s s" % kf)
                content = pg["sequential"].get("content_s") or 0
                if not a.no_sessions and content > 0:
                    byte_rate = 2 * pg["sequential"]["bytes"] / content
                    url_b, _ = catchup_link(ch["url"], cu, int(prog["start"]) + 20 * 60, int(prog["stop"]), now,
                                            hls=is_xtream_live(ch["url"]))
                    note_secrets(url_b or "")
                    other = next((t for t in tests if t is not ch), ch)
                    say("  Test kilku sesji (24 s)…")
                    pg["sessions"] = progressive_sessions(url, url_b, other, headers, byte_rate)
                    ps = pg["sessions"]
                    say("  A urwane po starcie B/C: %s%s; B: %s; C: %s" % (
                        ps["A_ended_early"], " (A skończyło się przed B – wynik niepewny)" if ps["A_inconclusive"] else "",
                        ps.get("B", {}).get("status"), ps.get("C", {}).get("status")))
            mode, lines = recommend(res)
            res["recommendation"] = {"mode": mode, "why": lines}
            report["channels"].append(res)
            continue
        mm = res["media"]
        say("  HLS: %d fragmentów po ~%.1f s, na liście %.0f s z żądanych %d s, ENDLIST=%s, PDT=%s, znaczniki reklam=%s" % (
            mm["segments"], mm["segment_s"], mm["listed_s"], res["requested_s"], mm["endlist"],
            mm["program_date_time"], mm["ad_markers"]))
        if desc.get("variants"):
            say("  Warianty:", ", ".join("%s %.1f Mb/s" % (v["resolution"], v["bandwidth"] / 1e6) for v in desc["variants"]))
        if player["segments"] and player["segments"][0]["wall"] is not None:
            res["pdt_offset_s"] = round(player["segments"][0]["wall"] - start, 1)
            say("  Pierwszy fragment wg PDT: %+.1f s względem żądanego startu" % res["pdt_offset_s"])
            if abs(res["pdt_offset_s"]) >= 600:
                say("  UWAGA: przesunięcie %+.0f min – szablon catch-upu ({Y}{m}{d}{H}, Xtream) albo serwer używa "
                    "innej strefy czasowej niż ten komputer (czas lokalny vs UTC)." % (res["pdt_offset_s"] / 60))
        if not player["endlist"]:
            time.sleep(8)
            again = load_media(url, headers)[1]
            if again:
                res["refetch_after_8s"] = {
                    "segments_before": len(player["segments"]), "segments_after": len(again["segments"]),
                    "first_changed": bool(again["segments"]) and bool(player["segments"])
                    and again["segments"][0]["url"] != player["segments"][0]["url"],
                    "last_changed": bool(again["segments"]) and bool(player["segments"])
                    and again["segments"][-1]["url"] != player["segments"][-1]["url"]}
                say("  Lista po 8 s:", res["refetch_after_8s"])

        seg_file = os.path.join(workdir, "seg0.ts")
        res["sequential"], saved = sequential_test(player["segments"], headers, 6, seg_file)
        say("  Po kolei (6 fragmentów, jakość odtwarzania): %s× czasu rzeczywistego, %s Mb/s łącza, strumień %s Mb/s, TTFB %s s" % (
            res["sequential"]["speed_x_realtime"], res["sequential"]["throughput_mbps"],
            res["sequential"]["stream_mbps"], res["sequential"]["median_ttfb_s"]))
        if probe is not player and probe["segments"]:
            res["sequential_probe_variant"], _ = sequential_test(probe["segments"], headers, 3)
            say("  Najniższa jakość (3 fragmenty): %s× czasu rzeczywistego, strumień %s Mb/s" % (
                res["sequential_probe_variant"]["speed_x_realtime"], res["sequential_probe_variant"]["stream_mbps"]))
        if player["segments"]:
            rr = fetch(player["segments"][0]["url"], headers, rng=(0, 262143), max_bytes=262144)
            res["range"] = {"status": rr.status, "bytes": len(rr.body),
                            "accept_ranges": rr.headers.get("accept-ranges")}
            say("  Range na fragmencie: HTTP %s (%d B)" % (rr.status, len(rr.body)))
        if saved and have("ffprobe"):
            res["segment_probe"] = ffprobe_segment(saved)
            sp = res["segment_probe"]
            v = next((s for s in sp.get("streams", []) if s.get("codec_type") == "video"), {})
            au = [s for s in sp.get("streams", []) if s.get("codec_type") == "audio"]
            say("  Wideo: %s %sx%s %s %s; klatka kluczowa co %s s; fragment zaczyna się od klatki kluczowej: %s; audio: %s" % (
                v.get("codec_name"), v.get("width"), v.get("height"), v.get("r_frame_rate"), v.get("field_order", ""),
                sp.get("keyframe_interval_s"), sp.get("segment_starts_with_keyframe"),
                ", ".join("%s %sch" % (x.get("codec_name"), x.get("channels")) for x in au) or "osobno/brak"))
            os.remove(saved)

        res["parallel"] = []
        rest = player["segments"][6:]
        for w in (2, 4, 8):
            if w > a.max_parallel or len(rest) < w:
                break
            time.sleep(2)
            p = parallel_test(rest, headers, w, spread(rest, w * 2, 0.1 + 0.05 * w, 0.95))
            res["parallel"].append(p)
            say("  Równolegle ×%d: %d/%d OK, %s× czasu rzeczywistego, %s Mb/s, najwolniejsze %s s %s" % (
                w, p["ok"], p["requests"], p["speed_x_realtime"], p["throughput_mbps"], p["slowest_s"],
                ("błędy: %s" % p["errors"]) if p["errors"] else ""))
            if p["ok"] < p["requests"]:
                break

        if not a.no_sessions:
            other = next((t for t in tests if t is not ch), None)
            say("  Test kilku sesji (%d s)…" % a.session_seconds)
            res["sessions"] = session_test(ch, cu, prog, player, other, headers, a.session_seconds, a.preroll)
            s = res["sessions"]
            say("  Sesja A (odtwarzanie) błędy/zapytania: przed B %s, z B %s, z C %s; B: %s; C: %s" % (
                s["A_before_B"], s["A_with_B"], s["A_with_C"], s["B_errors"], s["C_errors"]))

        if a.frames and have("ffmpeg") and probe and probe["segments"]:
            fdir = os.path.join(a.out, "klatki_" + re.sub(r"[^\w-]+", "_", ch["name"]).strip("_"))
            par_ok = max([p["workers"] for p in res["parallel"] if p["ok"] == p["requests"]], default=1)
            frames, cost = collect_frames(ch["name"], probe, prog, start, fdir, headers,
                                          a.frames_step, a.frames_window, a.learn, min(par_ok, 3))
            res["probe_cost"] = cost
            res["logo"] = analyse_logo(frames, fdir, a.frames_step)

        mode, lines = recommend(res)
        res["recommendation"] = {"mode": mode, "why": lines}
        report["channels"].append(res)

    shutil.rmtree(workdir, ignore_errors=True)
    report["downloaded_mb"] = round(DOWNLOADED[0] / 1e6, 1)
    path = os.path.join(a.out, "catchup_report.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write(redact(json.dumps(report, ensure_ascii=False, indent=1, default=str)))
    say("\n══ Podsumowanie ══")
    for ch in report["channels"]:
        rec = ch.get("recommendation")
        if rec:
            say("%s → tryb %s" % (ch["name"], MODES[rec["mode"]]))
            for line in rec["why"]:
                say("   - " + line)
    say("\nPobrano łącznie %.0f MB. Raport: %s" % (report["downloaded_mb"], path))
    say("Wyślij mi catchup_report.json (tokeny są ukryte) i – jeśli użyłeś --frames – maska.png oraz timeline.csv.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
