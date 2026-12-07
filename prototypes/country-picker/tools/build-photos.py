#!/usr/bin/env python3
"""Country photos for the country-picker prototypes.

tools/photos.json holds one curated Wikimedia Commons photo per country (landmark, file, author, licence).
This script optionally downloads the originals (politely: one at a time, honouring Retry-After) and writes

  photos/XX.js                 1280x720 AVIF wrapped as  CP_PHOTO("XX", "data:image/avif;base64,...")
  shared/data/photos-meta.js   window.CP_PHOTO_META = { XX: { t: title, a: author, l: licence, u: file page } }

The photos are wrapped in JavaScript so that WebGL can use them even when a layout is opened straight from disk
(an <img> loaded from a file:// URL would taint the canvas).

  python3 tools/build-photos.py --raw /tmp/photos_raw --download   # fetch countries that have no photos/XX.js yet
  python3 tools/build-photos.py --raw /tmp/photos_raw --download --refresh   # fetch every photo again (new crop)
  python3 tools/build-photos.py --raw /tmp/photos_raw            # process what is already downloaded
  python3 tools/build-photos.py --raw /tmp/photos_raw --format webp   # WebP for viewers without AVIF (~35% larger)
"""
import argparse, base64, io, json, os, re, sys, time, urllib.error, urllib.request

from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'CountryPickerPrototype/1.0 (+https://www.mediawiki.org/wiki/API:Etiquette)'


def thumb_url(src, width, size):
    base = src.split('?')[0]
    if width <= size:
        return base
    m = re.match(r'(https://upload\.wikimedia\.org/wikipedia/[^/]+)/(.+)$', base)
    return f"{m.group(1)}/thumb/{m.group(2)}/{size}px-{base.rsplit('/', 1)[1]}"


def download(picks, raw, order):
    for code in order:
        out = os.path.join(raw, code + '.jpg')
        if os.path.exists(out) and os.path.getsize(out) > 10000:
            continue
        p = picks[code]
        url = thumb_url(p['source'], p['width'], 1280)
        for attempt in range(6):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                    open(out, 'wb').write(r.read())
                print(code, 'ok', flush=True)
                break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    wait = int(e.headers.get('retry-after') or 30) + 5
                    print(code, 'rate limited, waiting', wait, 's', flush=True)
                    time.sleep(wait)
                    continue
                print(code, 'HTTP', e.code, flush=True)
                break
            except Exception as e:  # network hiccup
                print(code, 'error', e, flush=True)
                time.sleep(10)
        time.sleep(4)


def crop_16x9(im, fx=0.5, fy=0.5, W=1280, H=720):
    im = ImageOps.exif_transpose(im).convert('RGB')
    w, h = im.size
    target = W / H
    if w / h > target:
        cw, ch = round(h * target), h
    else:
        cw, ch = w, round(w / target)
    x = min(max(0, round(fx * w - cw / 2)), w - cw)
    y = min(max(0, round(fy * h - ch / 2)), h - ch)
    return im.crop((x, y, x + cw, y + ch)).resize((W, H), Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--raw', required=True, help='directory with downloaded originals named XX.jpg')
    ap.add_argument('--download', action='store_true', help='fetch the photos that photos/ does not have yet')
    ap.add_argument('--refresh', action='store_true', help='with --download: fetch every photo again, e.g. after changing a crop')
    ap.add_argument('--format', choices=['avif', 'webp'], default='avif')
    ap.add_argument('--quality', type=int, default=None, help='default: AVIF 50 (~95 KB a photo, foliage and stone keep their detail), WebP 64 (~125 KB)')
    args = ap.parse_args()
    quality = args.quality or (50 if args.format == 'avif' else 64)
    picks = json.load(open(os.path.join(ROOT, 'tools', 'photos.json'), encoding='utf-8'))
    stats = open(os.path.join(ROOT, 'shared', 'data', 'iptv-stats.js'), encoding='utf-8').read()
    data = json.loads(stats[stats.index('{'):stats.rindex('}') + 1])
    rank = {c['c']: i for i, c in enumerate(data['countries'])}
    order = sorted((k for k, v in picks.items() if not v.get('skip')), key=lambda k: rank.get(k, 999))
    os.makedirs(args.raw, exist_ok=True)
    out_dir = os.path.join(ROOT, 'photos')
    if args.download:
        built = set() if args.refresh else {c for c in order if os.path.exists(os.path.join(out_dir, c + '.js'))}
        download(picks, args.raw, [c for c in order if c not in built])

    os.makedirs(out_dir, exist_ok=True)
    meta = {}
    total = 0
    for code in order:
        p = picks[code]
        src = os.path.join(args.raw, code + '.jpg')
        dst = os.path.join(out_dir, code + '.js')
        if not os.path.exists(src):
            if os.path.exists(dst):
                meta[code] = p
            continue
        fx, fy = p.get('focus', [0.5, 0.5])
        im = crop_16x9(Image.open(src), fx, fy)
        buf = io.BytesIO()
        if args.format == 'avif':
            im.save(buf, 'AVIF', quality=quality, speed=6)
        else:
            im.save(buf, 'WEBP', quality=quality, method=6)
        b64 = base64.b64encode(buf.getvalue()).decode('ascii')
        with open(dst, 'w', encoding='ascii') as f:
            f.write(f'CP_PHOTO("{code}","data:image/{args.format};base64,{b64}");\n')
        total += len(b64)
        meta[code] = p
    m = {k: {'t': v['title_pl'], 'a': v['artist'], 'l': v['license'], 'u': v['page']} for k, v in meta.items()}
    with open(os.path.join(ROOT, 'shared', 'data', 'photos-meta.js'), 'w', encoding='utf-8') as f:
        f.write('/* One photo per country from Wikimedia Commons: landmark (Polish name), author, licence, file page. Generated by tools/build-photos.py. */\n')
        f.write('window.CP_PHOTO_META = ' + json.dumps(m, ensure_ascii=False, separators=(',', ':'), sort_keys=True) + ';\n')
    print(f'{len(meta)} photos, {total / 1e6:.1f} MB written this run', file=sys.stderr)


if __name__ == '__main__':
    main()
