/*
 * Country picker, round 2 (4K): what the four new layouts share.
 *   regions      the six continents in a geographic order (plus the whole world), their countries grouped by sub-region
 *   home         the viewer's country: ?c=XX, else the browser's time zone, else Poland
 *   daylight     local time and the sun at each country right now (the same clock as the globe: ?t= and ?rate= move it)
 *   CountryView  the country screen's two lists: categories in one vertical line, and the channels of the focused one
 *   Callout4k    the label on the globe, with the local time and a sun or a moon
 * Needs app.js (CP), icons.js and earth-globe.js (EarthGlobe), and shared/data/country-tz.js.
 */
(function () {
  'use strict';
  const { fmt, esc } = CP;
  const EG = window.EarthGlobe;

  // ------------------------------------------------------------------ regions
  const ORDER = [
    { id: 'eu', name: 'Europa', short: 'Europa' },
    { id: 'as', name: 'Azja', short: 'Azja' },
    { id: 'af', name: 'Afryka', short: 'Afryka' },
    { id: 'na', name: 'Ameryka Północna', short: 'Ameryka Płn.' },
    { id: 'sa', name: 'Ameryka Południowa', short: 'Ameryka Płd.' },
    { id: 'oc', name: 'Oceania', short: 'Oceania' },
  ];
  const pack = (r, countries) => Object.assign({}, r, {
    countries, codes: countries.map((c) => c.c), set: new Set(countries.map((c) => c.c)),
    ch: countries.reduce((s, c) => s + c.ch, 0), n: countries.length,
  });
  CP.REGIONS = ORDER.map((r) => pack(r, CP.continentCountries(r.name).sort((a, b) => b.ch - a.ch)));
  CP.WORLD = pack({ id: 'world', name: 'Cały świat', short: 'Świat', world: true }, CP.data.countries.slice().sort((a, b) => b.ch - a.ch));
  CP.REGIONS_ALL = CP.REGIONS.concat([CP.WORLD]);
  CP.regionById = (id) => CP.REGIONS_ALL.find((r) => r.id === id) || CP.REGIONS[0];
  CP.regionOf = (code) => CP.REGIONS.find((r) => r.set.has(code)) || CP.REGIONS[0];
  /** The countries of a region in sections: sub-regions with the most channels first; inside, by channel count. */
  CP.regionSections = (r, { groups = true } = {}) => {
    if (r.world || !groups) return [{ title: null, items: r.countries }];
    const by = new Map();
    for (const c of r.countries) { if (!by.has(c.reg)) by.set(c.reg, []); by.get(c.reg).push(c); }
    if (by.size < 2 || r.id === 'oc') return [{ title: null, items: r.countries }];
    return Array.from(by, ([title, items]) => ({ title, items, ch: items.reduce((s, c) => s + c.ch, 0) })).sort((a, b) => b.ch - a.ch);
  };
  CP.regionLine = (r) => `${fmt.countries(r.n)} · ${fmt.channels(r.ch)}`;

  // ------------------------------------------------------------------ where the viewer is
  CP.homeInfo = (() => {
    const p = (CP.q.get('c') || '').toUpperCase();
    if (CP.byCode.has(p)) return { code: p, why: 'param' };
    let tz = '';
    try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { /* no Intl time zones */ }
    const byTz = (window.CP_TZ_COUNTRY || {})[tz];
    if (byTz && CP.byCode.has(byTz)) return { code: byTz, why: 'tz', tz };
    return { code: 'PL', why: 'default' };
  })();
  CP.home = CP.homeInfo.code;

  // ------------------------------------------------------------------ local time and daylight
  const fmts = new Map();
  CP.localTime = (code, ms) => {
    const tz = (window.CP_TZ || {})[code];
    try {
      if (!fmts.has(tz)) fmts.set(tz, new Intl.DateTimeFormat('pl-PL', { hour: '2-digit', minute: '2-digit', timeZone: tz }));
      return fmts.get(tz).format(ms);
    } catch (e) {
      const c = CP.byCode.get(code), d = new Date(ms + (c.lng / 15) * 3600000); // mean solar time
      return `${String(d.getUTCHours()).padStart(2, '0')}:${String(d.getUTCMinutes()).padStart(2, '0')}`;
    }
  };
  CP.dateLine = (ms, tz) => {
    try { return new Intl.DateTimeFormat('pl-PL', { weekday: 'long', day: 'numeric', month: 'long', timeZone: tz }).format(ms); } catch (e) { return ''; }
  };
  CP.duration = (min) => {
    if (min < 60) return `${min} min`;
    const h = Math.floor(min / 60), m = min % 60;
    return m ? `${h} h ${m} min` : `${h} h`;
  };
  /** Where the sun is for a country right now, cheaply (no search for the next sunrise or sunset). */
  CP.phase = (code, ms) => {
    const c = CP.byCode.get(code);
    const e = EG.sunElevation(c.lat, c.lng, ms);
    const rising = EG.sunElevation(c.lat, c.lng, ms + 600000) > e;
    if (e > 6) return { phase: 'day', icon: 'sun', label: 'Dzień', e, rising };
    if (e > -0.833) return { phase: 'dusk', icon: rising ? 'sunrise' : 'sunset', label: rising ? 'Poranek' : 'Złota godzina', e, rising };
    if (e > -12) return { phase: 'dusk', icon: rising ? 'sunrise' : 'sunset', label: rising ? 'Świt' : 'Zmierzch', e, rising };
    return { phase: 'night', icon: 'moon', label: 'Noc', e, rising };
  };
  /** Daylight with the next sunrise or sunset: { phase, icon, label, next, time }. */
  CP.daylight = (code, ms) => {
    const c = CP.byCode.get(code), p = CP.phase(code, ms), ev = EG.sunEvent(c.lat, c.lng, ms);
    const next = ev.kind === 'sunset' ? `zachód słońca za ${CP.duration(ev.minutes)}`
      : ev.kind === 'sunrise' ? `wschód słońca za ${CP.duration(ev.minutes)}`
      : ev.kind === 'polarDay' ? 'dzień polarny' : 'noc polarna';
    return Object.assign(p, { next, event: ev, time: CP.localTime(code, ms) });
  };
  CP.clockHtml = (code, ms, { label = false } = {}) => {
    const p = CP.phase(code, ms);
    return `<span class="clock ${p.phase}" title="${esc(p.label)}">${CP.icon(p.icon)}${CP.localTime(code, ms)}${label ? ` · ${esc(p.label)}` : ''}</span>`;
  };
  CP.daylightBlock = (code, ms) => {
    const d = CP.daylight(code, ms);
    return `<div class="daybox ${d.phase}"><span class="ic">${CP.icon(d.icon)}</span><div><b class="num">${d.time} · ${esc(d.label)}</b><span class="dim">${esc(CP.cap(d.next))}</span></div></div>`;
  };
  CP.cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s);
  CP.daylightChip = (code, ms) => {
    const d = CP.daylight(code, ms);
    return `<span class="chip ${d.phase}">${CP.icon(d.icon)}<b class="num">${d.time}</b><span>${esc(d.label)}</span><span class="dim">· ${esc(d.next)}</span></span>`;
  };

  // ------------------------------------------------------------------ hero pieces of the country screen
  CP.leadOf = (c) => CP.text(c.c) || `${c.n} w liczbach: ${fmt.channels(c.ch)} na żywo z publicznych list IPTV, w tym ${fmt.int(c.hd)} w jakości HD.`;
  CP.leadSource = (c) => (CP.text(c.c) ? window.CP_TEXT_SOURCE || 'Wikipedia' : 'iptv-org · Free-TV/IPTV');
  CP.factsHtml = (c, n = 6) => CP.facts(c).slice(0, n - 1).concat([CP.tvFact(c)])
    .map((f) => `<div class="fact"><div class="k">${CP.icon(f.ic)}${esc(f.k)}</div><div class="v">${esc(f.v)}</div></div>`).join('');
  /** Put a country's photo into a .photo-card (with its caption); a soft empty card where there is none. */
  CP.photoCard = (() => {
    const tokens = new WeakMap();
    return async (card, code) => {
      const tok = (tokens.get(card) || 0) + 1;
      tokens.set(card, tok);
      const old = card.querySelector('img');
      if (old) { old.classList.remove('in'); setTimeout(() => old.remove(), 900); }
      let cap = card.querySelector('.cap');
      if (!cap) { cap = document.createElement('div'); cap.className = 'cap'; card.appendChild(cap); }
      const img = await CP.photos.load(code);
      if (tokens.get(card) !== tok) return;
      const meta = CP.photos.caption(code);
      card.classList.toggle('empty', !img);
      cap.innerHTML = meta ? `<b>${esc(meta.title)}</b>${esc(meta.credit)}` : '';
      if (!img) return;
      const el = document.createElement('img');
      el.src = img.src; el.alt = meta ? meta.title : '';
      card.insertBefore(el, cap);
      requestAnimationFrame(() => requestAnimationFrame(() => el.classList.add('in')));
    };
  })();

  // ------------------------------------------------------------------ the country screen: categories in one line, channels beside them
  const interleave = (cats, max) => {
    const out = [], seen = new Set();
    for (let i = 0; out.length < max && i < 8; i++) {
      for (const k of cats) {
        const n = k.top[i];
        if (n && !seen.has(n)) { seen.add(n); out.push(n); if (out.length >= max) break; }
      }
    }
    return out;
  };
  CP.CountryView = class {
    /**
     * cats: viewport element for the category list; channels: element for the channel rows;
     * head: element for the channel column's title; onWatch(channelName|null, cat); onZone(zone).
     */
    constructor({ cats, channels, head, onWatch, onZone, onCat, maxChannels = 7, focusLine = 0.28 }) {
      this.chEl = channels; this.head = head; this.onWatch = onWatch; this.onZone = onZone; this.onCat = onCat; this.maxChannels = maxChannels;
      this.zone = 'cats'; this.chIdx = 0; this.cat = null;
      this.list = new CP.List(cats, {
        focusLine,
        render: (it) => {
          const k = it.cat, el = document.createElement('div');
          el.className = 'row focusable sheen';
          el.innerHTML = `<span class="ic">${CP.icon(k.id === 'all' ? 'grid' : k.id)}</span><span class="nm">${esc(k.name)}</span><span class="ct num">${fmt.int(k.n)}</span><span class="chev">${CP.icon('chevronRight')}</span>`;
          return el;
        },
        onFocus: (it, i, o) => { this._show(it.cat); if (o.pointer) this.setZone('cats'); },
        onSelect: () => this.setZone('channels'),
      });
    }
    set(c) {
      this.country = c;
      const cats = CP.catsOf(c);
      const all = { id: 'all', name: 'Wszystkie kanały', n: c.ch, top: interleave(cats, 8) };
      this.cats = [all].concat(cats);
      this.list.setSections([{ title: null, items: this.cats.map((cat) => ({ c: cat.id, cat })) }], 'all');
      this._show(all, { instant: true });
      this.setZone('cats');
    }
    get rows() { return Array.from(this.chEl.querySelectorAll('.ch-row')); }
    _show(cat, { instant = false } = {}) {
      if (this.cat === cat) return;
      this.cat = cat;
      const names = cat.top.slice(0, this.maxChannels);
      const more = cat.n - names.length;
      if (this.head) this.head.innerHTML = `<div class="t-headline">${esc(cat.name)}</div><div class="t-foot t-2 num">${fmt.channels(cat.n)} · ${esc(this.country.n)}</div>`;
      this.chEl.innerHTML = names.map((name) =>
        `<div class="ch-row focusable"><span class="logo" style="--h:${CP.hue(name)}">${esc(CP.mono(name))}</span><span class="nm">${esc(name)}</span><span class="live">NA ŻYWO</span></div>`).join('') +
        `<div class="ch-row more focusable">${CP.icon('play')}<span class="nm">${more > 0 ? `Wszystkie ${fmt.int(cat.n)}` : 'Oglądaj wszystkie'}</span></div>`;
      this.rows.forEach((r, i) => r.addEventListener('click', () => { this.chIdx = i; this.setZone('channels'); this._watch(); }));
      if (!instant) this.chEl.animate([{ opacity: 0, transform: 'translateX(40px)' }, { opacity: 1, transform: 'none' }], { duration: 420, easing: 'cubic-bezier(.2,.8,.2,1)' });
      this.chIdx = 0;
      if (this.onCat) this.onCat(cat);
    }
    setZone(z) {
      this.zone = z;
      this.list.setActive(z === 'cats');
      this.rows.forEach((r, i) => r.classList.toggle('is-focused', z === 'channels' && i === this.chIdx));
      if (this.onZone) this.onZone(z);
    }
    _watch() {
      const rows = this.rows, last = this.chIdx === rows.length - 1;
      this.onWatch && this.onWatch(last ? null : this.cat.top[this.chIdx], this.cat);
    }
    /** D-pad; returns false when the key should be handled by the page (left or back in the category list). */
    key(k) {
      if (this.zone === 'cats') {
        if (k === 'up') { this.list.move(-1); return true; }
        if (k === 'down') { this.list.move(1); return true; }
        if (k === 'right' || k === 'ok') { this.setZone('channels'); return true; }
        if (k === 'play') { this.onWatch && this.onWatch(null, this.cat); return true; }
        return false;
      }
      const n = this.rows.length;
      if (k === 'up') { this.chIdx = Math.max(0, this.chIdx - 1); this.setZone('channels'); return true; }
      if (k === 'down') { this.chIdx = Math.min(n - 1, this.chIdx + 1); this.setZone('channels'); return true; }
      if (k === 'left' || k === 'back') { this.setZone('cats'); return true; }
      if (k === 'ok' || k === 'play') { this._watch(); return true; }
      return true;
    }
  };

  /** Toast for "watch": what would open in the Live TV player. */
  CP.watchToast = (c, channel, cat) => {
    const what = channel ? `<b>${esc(channel)}</b> · ${esc(c.n)}` : `<b>${esc(c.n)}</b> · ${cat && cat.id !== 'all' ? esc(cat.name) + ' · ' : ''}${fmt.channels(cat ? cat.n : c.ch)}`;
    CP.toast(`Live TV: ${what} <span style="opacity:.55">· playlista iptv-org/${c.io}.m3u</span>`, 'play');
  };

  // ------------------------------------------------------------------ the globe label, with a clock
  CP.Callout4k = class extends CP.Callout {
    constructor(parent, stage, globe, opts = {}) {
      super(parent, stage, globe, Object.assign({ stem: 150 }, opts));
      this.clockEl = document.createElement('span');
      this.bubble.appendChild(this.clockEl);
    }
    show(code) {
      super.show(code);
      this.refresh();
    }
    refresh() { if (this.code) this.clockEl.outerHTML = CP.clockHtml(this.code, this.globe.now()); this.clockEl = this.bubble.querySelector('.clock') || this.clockEl; }
  };

  /** Every 20 s: run fn (to refresh clocks); returns a stop function. */
  // Clocks refresh every 20 s; with a time-lapse (?rate=) often enough that they keep up with the globe.
  CP.everyMinute = (fn) => {
    const rate = (window.G && window.G.clockRate) || 1;
    const t = setInterval(fn, rate > 1 ? Math.max(1000, 20000 / rate) : 20000);
    return () => clearInterval(t);
  };

  /** The 4K board, the globe and the letterbox, set up the same way in every layout. */
  CP.boot4k = ({ look, frame, globeOpts = {} } = {}) => {
    const stageEl = document.getElementById('stage');
    const G = (window.G = new EarthGlobe(document.getElementById('globe'), Object.assign({ data: CP_DATA, look }, globeOpts)));
    const stage = new CP.Stage(stageEl, { width: 3840, height: 2160, onChange: (r) => G.setStage(r) });
    G.setStage(stage.rect);
    if (frame) G.setFrame(frame, { duration: 0 });
    if (!document.querySelector('.letterbox')) { const lb = document.createElement('div'); lb.className = 'letterbox'; document.body.appendChild(lb); }
    const sync = () => { const r = stage.rect, lb = document.querySelector('.letterbox'); Object.assign(lb.style, { left: r.left + 'px', top: r.top + 'px', width: r.width + 'px', height: r.height + 'px', right: 'auto', bottom: 'auto' }); };
    addEventListener('resize', sync); sync();
    return { G, stage, stageEl };
  };
})();
