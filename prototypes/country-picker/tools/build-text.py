#!/usr/bin/env python3
"""Short country descriptions for the country-picker prototypes, from the Polish Wikipedia.

For every country in shared/data/iptv-stats.js it finds the Polish article (through the English one's language
links), takes the introduction and keeps its first sentence or two, without parentheses, footnotes and the
"Name, official name –" opening. Writes

  shared/data/country-text.js   window.CP_TEXT = { XX: "…" }   (licence: CC BY-SA 4.0, attributed in the UI)

  python3 tools/build-text.py            # needs network access to *.wikipedia.org
"""
import json, os, re, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'CountryPickerPrototype/1.0 (+https://www.mediawiki.org/wiki/API:Etiquette)'

# English titles that are ambiguous or differ from the data's English names
EN_FIX = {'Georgia': 'Georgia (country)', 'Congo': 'Republic of the Congo', 'DR Congo': 'Democratic Republic of the Congo',
          'Ireland': 'Republic of Ireland', 'Macedonia': 'North Macedonia', 'Micronesia': 'Federated States of Micronesia'}
# leads that do not survive the automatic shortening
OVERRIDES = {
    'KZ': 'Państwo leżące częściowo w Azji i częściowo w Europie, powstałe w 1991 roku w wyniku rozpadu Związku Radzieckiego. '
          'Ma dostęp do największego jeziora świata – Morza Kaspijskiego.',
    'MY': 'Państwo w Azji Południowo-Wschodniej, na Półwyspie Malajskim i wyspie Borneo, ze stolicą w Kuala Lumpur.',
}
ABBR = set('''m.in. np. tzw. ok. tys. mln. mld. r. w. ang. niem. fr. franc. hiszp. port. chiń. jap. arab. łac. gr. serb. alb. pot.
trl. trb. upr. trad. właśc. j. św. pd. pn. wsch. zach. płd. płn. n.p.m. p.n.e. n.e. tj. itd. itp. pt. dr. prof. ur. zm. wł. hol.
ros. ukr. czes. słow. węg. rum. bułg. tur. pers. hebr. gruz. orm. azer. kaz. uzb. mong. kor. wiet. taj. khm. birm. hind. beng.
urdu. suahili. malaj. indon. fil. tag. sanskr. st. im. al. ul. pl. tzn. dot. jw. zob. por. b. ww. in. mn. wyst. kat. ks. śr. gen.
pow. km. proc. tys mln mld'''.split())


def get(url, tries=8):
    for a in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(int(e.headers.get('retry-after') or 6) + 2 + a * 2)
                continue
            raise
        except OSError:
            time.sleep(5)
    raise RuntimeError('failed ' + url)


def polish_titles(en_titles):
    out = {}
    for i in range(0, len(en_titles), 50):
        chunk = en_titles[i:i + 50]
        q = urllib.parse.urlencode({'action': 'query', 'format': 'json', 'formatversion': '2', 'redirects': '1', 'prop': 'langlinks',
                                    'lllang': 'pl', 'lllimit': 'max', 'titles': '|'.join(chunk)})
        d = get('https://en.wikipedia.org/w/api.php?' + q)['query']
        norm = {n['to']: n['from'] for n in d.get('normalized', [])}
        red = {r['to']: norm.get(r['from'], r['from']) for r in d.get('redirects', [])}
        for p in d['pages']:
            orig = red.get(p['title'], norm.get(p['title'], p['title']))
            out[orig] = (p.get('langlinks') or [{}])[0].get('title')
        time.sleep(3)
    return out


def intros(pl_titles):
    out = {}
    for i in range(0, len(pl_titles), 20):
        chunk = pl_titles[i:i + 20]
        q = urllib.parse.urlencode({'action': 'query', 'format': 'json', 'formatversion': '2', 'redirects': '1', 'prop': 'extracts',
                                    'exintro': '1', 'explaintext': '1', 'exlimit': '20', 'titles': '|'.join(chunk)})
        d = get('https://pl.wikipedia.org/w/api.php?' + q)['query']
        red = {r['to']: r['from'] for r in d.get('redirects', [])}
        for p in d['pages']:
            out[red.get(p['title'], p['title'])] = p.get('extract', '')
        time.sleep(3)
    return out


def strip_parens(s):
    prev = None
    while prev != s:  # innermost first, so nested parentheses go too
        prev = s
        s = re.sub(r'\([^()]*\)', '', s)
        s = re.sub(r'\[[^\[\]]*\]', '', s)
    s = s.replace('(', '').replace(')', '')
    s = re.sub(r'\s+', ' ', s)
    s = re.sub(r'\s+([,.;:])', r'\1', s)
    s = re.sub(r',\s*,', ',', s)
    s = re.sub(r'\s*;\s*–', ' –', s)
    return s.strip()


def sentences(s):
    res, start = [], 0
    for m in re.finditer(r'[.!?](?=\s+[A-ZĄĆĘŁŃÓŚŹŻ0-9„"])', s):
        words = s[start:m.end()].split()
        last = words[-1] if words else ''
        if last.lower() in ABBR or re.fullmatch(r'[A-ZĄĆĘŁŃÓŚŹŻ]\.', last) or re.fullmatch(r'[IVXLC]+\.', last) or re.fullmatch(r'\d+\.', last):
            continue
        res.append(s[start:m.end()].strip())
        start = m.end()
    if s[start:].strip():
        res.append(s[start:].strip())
    return res


def lead(text):
    paras = [p.strip() for p in (text or '').split('\n') if p.strip()]
    para, i = (paras[0] if paras else ''), 1
    while para and not para.rstrip().endswith(('.', '!', '?')) and i < len(paras):  # a sentence broken over paragraphs
        para += ' ' + paras[i]
        i += 1
    s = strip_parens(para)
    m = re.match(r'^[^–−—]{0,700}?\s[–−—]\s(.*)$', s)  # "Polska, Rzeczpospolita Polska – państwo…" → "Państwo…"
    if m:
        body = m.group(1).strip()
        s = body[0].upper() + body[1:]
    ss = sentences(s)
    if not ss:
        return ''
    out = ss[0]
    if len(out) < 140 and len(ss) > 1 and len(out) + 1 + len(ss[1]) <= 300:
        out += ' ' + ss[1]
    if len(out) > 330:
        cut = out[:330]
        out = cut[:cut.rfind(' ')].rstrip(',;:') + '…'
    return out


def main():
    src = open(os.path.join(ROOT, 'shared/data/iptv-stats.js'), encoding='utf-8').read()
    countries = json.loads(src[src.index('{'):src.rindex('}') + 1])['countries']
    en = [EN_FIX.get(c['en'], c['en']) for c in countries]
    pl = polish_titles(en)
    full = intros(sorted({t for t in pl.values() if t}))
    res = {}
    for c, t in zip(countries, en):
        res[c['c']] = OVERRIDES.get(c['c']) or lead(full.get(pl.get(t) or '', ''))
    empty = [k for k, v in res.items() if not v]
    with open(os.path.join(ROOT, 'shared/data/country-text.js'), 'w', encoding='utf-8') as f:
        f.write('/* Country descriptions: first sentences of the Polish Wikipedia articles (CC BY-SA 4.0). Generated by tools/build-text.py. */\n')
        f.write('window.CP_TEXT_SOURCE = "Wikipedia (pl) · CC BY-SA 4.0";\n')
        f.write('window.CP_TEXT = ' + json.dumps({k: v for k, v in res.items() if v}, ensure_ascii=False, indent=0) + ';\n')
    print(f'{len(res) - len(empty)} descriptions, missing: {" ".join(empty) or "none"}')


if __name__ == '__main__':
    main()
