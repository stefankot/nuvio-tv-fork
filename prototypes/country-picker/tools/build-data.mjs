#!/usr/bin/env node
// Builds shared/data/iptv-stats.js — per-country channel statistics for the country picker prototypes.
//
// Sources (all public GitHub lists):
//   iptv-org/api (gh-pages)   channels.json, streams.json, categories.json, countries.json, feeds.json, blocklist.json
//   Free-TV/IPTV              playlist.m3u8 (second, hand-curated list; counted per country group)
//   nvkelso/natural-earth-vector  ne_50m_admin_0_countries.geojson (label points, population)
//   mledoze/countries         countries.json (capital, area, languages, currencies, subregion)
//
// Usage:
//   node tools/build-data.mjs --cache <dir-with-the-files-above>   (offline, from a download folder)
//   node tools/build-data.mjs                                    (downloads everything from GitHub)
//
// "Playable" channel = iptv-org channel that has at least one stream, is not NSFW, not closed and not blocklisted.

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..');
const args = process.argv.slice(2);
const cacheDir = args.includes('--cache') ? args[args.indexOf('--cache') + 1] : null;

const RAW = 'https://raw.githubusercontent.com';
const SOURCES = {
  'channels.json': `${RAW}/iptv-org/api/gh-pages/channels.json`,
  'streams.json': `${RAW}/iptv-org/api/gh-pages/streams.json`,
  'categories.json': `${RAW}/iptv-org/api/gh-pages/categories.json`,
  'countries.json': `${RAW}/iptv-org/api/gh-pages/countries.json`,
  'feeds.json': `${RAW}/iptv-org/api/gh-pages/feeds.json`,
  'blocklist.json': `${RAW}/iptv-org/api/gh-pages/blocklist.json`,
  'freetv.m3u8': `${RAW}/Free-TV/IPTV/master/playlist.m3u8`,
  'ne_50m.geojson': `${RAW}/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson`,
  'mledoze.json': `${RAW}/mledoze/countries/master/countries.json`,
};

async function load(name) {
  if (cacheDir) return fs.readFileSync(path.join(cacheDir, name), 'utf8');
  const res = await fetch(SOURCES[name]);
  if (!res.ok) throw new Error(`${name}: HTTP ${res.status}`);
  return res.text();
}
const json = async (n) => JSON.parse(await load(n));

const [channels, streams, categories, ioCountries, feeds, blocklist, freetv, ne, mledoze] = await Promise.all([
  json('channels.json'), json('streams.json'), json('categories.json'), json('countries.json'),
  json('feeds.json'), json('blocklist.json'), load('freetv.m3u8'), json('ne_50m.geojson'), json('mledoze.json'),
]);

const PL = (type) => new Intl.DisplayNames(['pl'], { type });
const regionPl = PL('region'), langPl = PL('language'), curPl = PL('currency');

// iptv-org uses "UK" for the United Kingdom; everything visual uses ISO 3166 "GB".
const toIso = (c) => (c === 'UK' ? 'GB' : c);

// Language names: Intl gives Polish names; codes it cannot name are dropped, regional variants folded.
const LANG_FOLD = { bar: 'de', gsw: 'de', nno: 'no', nob: 'no', nb: 'no', nn: 'no', cnr: 'sr-ME', mak: 'mk' /* Macedonian channels tagged as Makasar */ };
const LANG_NAME_FIX = { 'serbski (Czarnogóra)': 'czarnogórski', 'norweski (bokmål)': 'norweski', 'norweski (nynorsk)': 'norweski' };
const langName = (code) => {
  const c = LANG_FOLD[code] ?? code;
  let name;
  try { name = langPl.of(c); } catch { return null; }
  if (!name || name.toLowerCase() === c.toLowerCase() || /^[a-z]{2,3}$/.test(name)) return null;
  return LANG_NAME_FIX[name] ?? name;
};
// A few countries where the source data's first languages or currency would mislead.
const LANG_OVERRIDES = { ZW: ['angielski', 'szona', 'ndebele północny'], IN: ['hindi', 'angielski'], PH: ['filipiński', 'angielski'], NZ: ['angielski', 'maoryjski'] };
const CURRENCY_OVERRIDES = { ZW: 'złoto Zimbabwe (ZWG)', PS: 'nowy szekel izraelski (ILS)', EH: 'dirham marokański (MAD)' };

const NAME_OVERRIDES = { HK: 'Hongkong', MO: 'Makau', CI: 'Wybrzeże Kości Słoniowej', CD: 'DR Konga', CG: 'Kongo', PS: 'Palestyna', US: 'Stany Zjednoczone', GB: 'Wielka Brytania', KP: 'Korea Północna', KR: 'Korea Południowa', XK: 'Kosowo', VA: 'Watykan', BA: 'Bośnia i Hercegowina' };
const CATEGORY_PL = {
  auto: 'Motoryzacja', animation: 'Animacja', business: 'Biznes', classic: 'Klasyka', comedy: 'Komedia', cooking: 'Kulinaria',
  culture: 'Kultura', documentary: 'Dokument', education: 'Edukacja', entertainment: 'Rozrywka', family: 'Rodzina', general: 'Ogólne',
  interactive: 'Interaktywne', kids: 'Dzieci', legislative: 'Parlament', lifestyle: 'Styl życia', movies: 'Filmy', music: 'Muzyka',
  news: 'Wiadomości', outdoor: 'Outdoor', public: 'Publiczne', relax: 'Relaks', religious: 'Religia', series: 'Seriale', science: 'Nauka',
  shop: 'Zakupy', sports: 'Sport', travel: 'Podróże', weather: 'Pogoda', woman: 'Dla kobiet', other: 'Inne',
};
const SUBREGION_PL = {
  'Central Europe': 'Europa Środkowa', 'Eastern Europe': 'Europa Wschodnia', 'Western Europe': 'Europa Zachodnia', 'Northern Europe': 'Europa Północna',
  'Southern Europe': 'Europa Południowa', 'Southeast Europe': 'Europa Południowo-Wschodnia', 'North America': 'Ameryka Północna', 'Northern America': 'Ameryka Północna',
  'Central America': 'Ameryka Środkowa', 'Caribbean': 'Karaiby', 'South America': 'Ameryka Południowa', 'Eastern Asia': 'Azja Wschodnia',
  'South-Eastern Asia': 'Azja Południowo-Wschodnia', 'Southern Asia': 'Azja Południowa', 'Western Asia': 'Bliski Wschód', 'Central Asia': 'Azja Środkowa',
  'Northern Africa': 'Afryka Północna', 'Western Africa': 'Afryka Zachodnia', 'Eastern Africa': 'Afryka Wschodnia', 'Middle Africa': 'Afryka Środkowa',
  'Southern Africa': 'Afryka Południowa', 'Australia and New Zealand': 'Australia i Oceania', 'Melanesia': 'Oceania', 'Micronesia': 'Oceania', 'Polynesia': 'Oceania',
};
const CAPITAL_PL = {
  PL: 'Warszawa', DE: 'Berlin', FR: 'Paryż', IT: 'Rzym', ES: 'Madryt', PT: 'Lizbona', GB: 'Londyn', IE: 'Dublin', NL: 'Amsterdam', BE: 'Bruksela',
  LU: 'Luksemburg', CH: 'Berno', AT: 'Wiedeń', CZ: 'Praga', SK: 'Bratysława', HU: 'Budapeszt', RO: 'Bukareszt', BG: 'Sofia', GR: 'Ateny', TR: 'Ankara',
  UA: 'Kijów', BY: 'Mińsk', RU: 'Moskwa', LT: 'Wilno', LV: 'Ryga', EE: 'Tallinn', FI: 'Helsinki', SE: 'Sztokholm', NO: 'Oslo', DK: 'Kopenhaga',
  IS: 'Reykjavík', HR: 'Zagrzeb', SI: 'Lublana', RS: 'Belgrad', BA: 'Sarajewo', ME: 'Podgorica', MK: 'Skopje', AL: 'Tirana', XK: 'Prisztina',
  MD: 'Kiszyniów', CY: 'Nikozja', MT: 'Valletta', GE: 'Tbilisi', AM: 'Erywań', AZ: 'Baku', KZ: 'Astana', UZ: 'Taszkent', TM: 'Aszchabad',
  KG: 'Biszkek', TJ: 'Duszanbe', MN: 'Ułan Bator', CN: 'Pekin', JP: 'Tokio', KR: 'Seul', KP: 'Pjongjang', TW: 'Tajpej', VN: 'Hanoi',
  TH: 'Bangkok', KH: 'Phnom Penh', LA: 'Wientian', MM: 'Naypyidaw', MY: 'Kuala Lumpur', SG: 'Singapur', ID: 'Dżakarta', PH: 'Manila',
  IN: 'Nowe Delhi', PK: 'Islamabad', BD: 'Dhaka', LK: 'Kolombo', NP: 'Katmandu', AF: 'Kabul', IR: 'Teheran', IQ: 'Bagdad', SY: 'Damaszek',
  LB: 'Bejrut', JO: 'Amman', IL: 'Jerozolima', SA: 'Rijad', AE: 'Abu Zabi', QA: 'Doha', KW: 'Kuwejt', BH: 'Manama', OM: 'Maskat', YE: 'Sana',
  EG: 'Kair', LY: 'Trypolis', TN: 'Tunis', DZ: 'Algier', MA: 'Rabat', SD: 'Chartum', ET: 'Addis Abeba', KE: 'Nairobi', UG: 'Kampala',
  TZ: 'Dodoma', RW: 'Kigali', NG: 'Abudża', GH: 'Akra', CI: 'Jamusukro', SN: 'Dakar', CM: 'Jaunde', CD: 'Kinszasa', AO: 'Luanda',
  ZA: 'Pretoria', ZW: 'Harare', ZM: 'Lusaka', MZ: 'Maputo', NA: 'Windhuk', BW: 'Gaborone', MG: 'Antananarywa', SO: 'Mogadiszu',
  US: 'Waszyngton', CA: 'Ottawa', MX: 'Meksyk', GT: 'Gwatemala', HN: 'Tegucigalpa', SV: 'San Salvador', NI: 'Managua', CR: 'San José',
  PA: 'Panama', CU: 'Hawana', DO: 'Santo Domingo', HT: 'Port-au-Prince', JM: 'Kingston', PR: 'San Juan', TT: 'Port of Spain', BS: 'Nassau',
  CO: 'Bogota', VE: 'Caracas', EC: 'Quito', PE: 'Lima', BO: 'La Paz', CL: 'Santiago', AR: 'Buenos Aires', UY: 'Montevideo', PY: 'Asunción',
  BR: 'Brasília', AU: 'Canberra', NZ: 'Wellington', FJ: 'Suva', AD: 'Andora', MC: 'Monako', SM: 'San Marino', LI: 'Vaduz', VA: 'Watykan',
};
// Free-TV group titles that are not plain English country names.
const FREETV_ALIAS = { UK: 'GB', USA: 'US', Korea: 'KR', '日本 / Japan': 'JP', Trinidad: 'TT', 'Czech Republic': 'CZ', Macau: 'MO', 'Hong Kong': 'HK', 'North Korea': 'KP', Russia: 'RU', Iran: 'IR', Turkey: 'TR', Vietnam: 'VN', Taiwan: 'TW', Syria: 'SY', Moldova: 'MD', Bolivia: 'BO', Venezuela: 'VE', Tanzania: 'TZ', Laos: 'LA' };

// ---------- iptv-org ----------
const blocked = new Set(blocklist.map((b) => b.channel));
const streamsBy = new Map();
for (const s of streams) {
  if (!s.channel) continue;
  if (!streamsBy.has(s.channel)) streamsBy.set(s.channel, []);
  streamsBy.get(s.channel).push(s);
}
const langsBy = new Map();
for (const f of feeds) {
  if (!f.languages?.length) continue;
  const set = langsBy.get(f.channel) ?? new Set();
  f.languages.forEach((l) => set.add(l));
  langsBy.set(f.channel, set);
}
const isHd = (q) => q && parseInt(q, 10) >= 720;

const byCountry = new Map();
for (const ch of channels) {
  if (ch.is_nsfw || ch.closed || blocked.has(ch.id) || ch.categories?.includes('xxx')) continue;
  const iso = toIso(ch.country);
  const entry = byCountry.get(iso) ?? { io: ch.country.toLowerCase(), db: 0, ch: 0, st: 0, hd: 0, cats: new Map(), langs: new Map() };
  entry.db++;
  const st = streamsBy.get(ch.id);
  if (st) {
    entry.ch++;
    entry.st += st.length;
    const hd = st.some((s) => isHd(s.quality));
    if (hd) entry.hd++;
    const cats = ch.categories?.length ? ch.categories : ['other'];
    for (const c of cats) {
      const list = entry.cats.get(c) ?? [];
      list.push({ name: ch.name, score: (hd ? 100 : 0) + st.length * 3 + (ch.website ? 1 : 0) });
      entry.cats.set(c, list);
    }
    for (const l of langsBy.get(ch.id) ?? []) entry.langs.set(l, (entry.langs.get(l) ?? 0) + 1);
  }
  byCountry.set(iso, entry);
}

// ---------- Free-TV ----------
const enNameToIso = new Map();
for (const c of ioCountries) enNameToIso.set(c.name.toLowerCase(), toIso(c.code));
for (const m of mledoze) enNameToIso.set(m.name.common.toLowerCase(), m.cca2);
const freeTv = new Map();
for (const m of freetv.matchAll(/group-title="([^"]+)"/g)) {
  const g = m[1].trim();
  const iso = FREETV_ALIAS[g] ?? enNameToIso.get(g.toLowerCase());
  if (iso) freeTv.set(iso, (freeTv.get(iso) ?? 0) + 1);
}

// ---------- geography & facts ----------
const neBy = new Map();
for (const f of ne.features) {
  const p = f.properties;
  const iso = p.ISO_A2_EH !== '-99' ? p.ISO_A2_EH : p.ISO_A2;
  if (!iso || iso === '-99' || neBy.has(iso)) continue;
  neBy.set(iso, p);
}
const mlBy = new Map(mledoze.map((m) => [m.cca2, m]));
const flagOf = (iso) => [...iso].map((ch) => String.fromCodePoint(0x1f1e6 + ch.charCodeAt(0) - 65)).join('');

const out = [];
for (const [iso, e] of byCountry) {
  if (!e.ch) continue;
  const n = neBy.get(iso), m = mlBy.get(iso);
  const lat = n?.LABEL_Y ?? m?.latlng?.[0], lng = n?.LABEL_X ?? m?.latlng?.[1];
  if (lat == null || lng == null) { console.warn('no position for', iso); continue; }
  const cats = [...e.cats.entries()]
    .map(([id, list]) => [id, list.length, list.sort((a, b) => b.score - a.score || a.name.localeCompare(b.name)).slice(0, 8).map((x) => x.name)])
    .sort((a, b) => b[1] - a[1]);
  // TV languages by number of channels, then the official ones ordered by how much television uses them
  const tvFreq = new Map();
  for (const [l, k] of e.langs) { const nm = langName(l); if (nm) tvFreq.set(nm, (tvFreq.get(nm) ?? 0) + k); }
  const tvTotal = [...tvFreq.values()].reduce((a, b) => a + b, 0);
  // a language must carry a few channels to count (single mislabelled channels are noise)
  const langs = [...tvFreq.entries()].sort((a, b) => b[1] - a[1]).filter(([, k], i) => i === 0 || k >= Math.max(2, tvTotal * 0.04)).slice(0, 3).map(([nm]) => nm);
  const official = [...new Set(Object.keys(m?.languages ?? {}).map(langName).filter(Boolean))];
  official.sort((a, b) => (tvFreq.get(b) ?? 0) - (tvFreq.get(a) ?? 0));
  const officialLangs = LANG_OVERRIDES[iso] ?? official.slice(0, 3);
  const currencies = CURRENCY_OVERRIDES[iso] ? [CURRENCY_OVERRIDES[iso]] : m ? Object.keys(m.currencies ?? {}).slice(0, 1).map((c) => { try { return `${curPl.of(c)} (${c})`; } catch { return c; } }) : [];
  let name = NAME_OVERRIDES[iso] ?? regionPl.of(iso);
  out.push({
    c: iso, io: e.io, n: name, en: m?.name?.common ?? n?.NAME ?? iso, flag: flagOf(iso),
    lat: +(+lat).toFixed(3), lng: +(+lng).toFixed(3),
    ch: e.ch, db: e.db, st: e.st, hd: e.hd, ft: freeTv.get(iso) ?? 0,
    cat: cats,
    reg: SUBREGION_PL[m?.subregion] ?? SUBREGION_PL[n?.SUBREGION] ?? '',
    cap: CAPITAL_PL[iso] ?? m?.capital?.[0] ?? '',
    pop: n?.POP_EST ? Math.round(n.POP_EST) : null,
    area: m?.area ?? null,
    lang: officialLangs.length ? officialLangs : langs,
    tvLang: langs,
    cur: currencies[0] ?? '',
  });
}
out.sort((a, b) => b.ch - a.ch);

const totals = { countries: out.length, channels: out.reduce((s, c) => s + c.ch, 0), streams: out.reduce((s, c) => s + c.st, 0), database: out.reduce((s, c) => s + c.db, 0), freeTv: [...freeTv.values()].reduce((a, b) => a + b, 0) };
const cats = categories.filter((c) => c.id !== 'xxx').map((c) => ({ id: c.id, pl: CATEGORY_PL[c.id] ?? c.name, en: c.name }));
cats.push({ id: 'other', pl: CATEGORY_PL.other, en: 'Other' });

const payload = {
  generated: new Date().toISOString().slice(0, 10),
  sources: [
    { name: 'iptv-org', url: 'https://github.com/iptv-org/iptv', note: 'channels.json + streams.json (iptv-org/api)' },
    { name: 'Free-TV/IPTV', url: 'https://github.com/Free-TV/IPTV', note: 'playlist.m3u8, grupy krajów' },
  ],
  playlist: 'https://iptv-org.github.io/iptv/countries/{io}.m3u',
  totals, categories: cats, countries: out,
};
const file = path.join(root, 'shared/data/iptv-stats.js');
fs.writeFileSync(file, `/* Generated by tools/build-data.mjs on ${payload.generated}. Do not edit by hand. */\nwindow.CP_DATA = ${JSON.stringify(payload)};\n`);
console.log(`wrote ${path.relative(root, file)}: ${out.length} countries, ${totals.channels} playable channels, ${(fs.statSync(file).size / 1024).toFixed(0)} KB`);
