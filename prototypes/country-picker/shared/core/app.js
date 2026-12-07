/*
 * Country picker prototypes — shared runtime.
 * Stage scaling, data helpers, Polish formatting, photos, D-pad input, springs, lists, segmented control,
 * grids, the callout that rides on a bar, toasts and the idle "journey".
 */
(function () {
  'use strict';
  const D = window.CP_DATA;
  const CP = (window.CP = {});
  CP.data = D;
  CP.byCode = new Map(D.countries.map((c) => [c.c, c]));
  CP.maxCh = D.countries.reduce((m, c) => Math.max(m, c.ch), 1);
  const $ = (CP.$ = (sel, root = document) => root.querySelector(sel));
  CP.$$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  CP.clamp = clamp;
  const esc = (CP.esc = (s) => String(s ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch])));

  // ------------------------------------------------------------------ Polish formatting
  const nf = new Intl.NumberFormat('pl-PL');
  const nfd = (d) => new Intl.NumberFormat('pl-PL', { minimumFractionDigits: d, maximumFractionDigits: d });
  const fmt = (CP.fmt = {
    int: (n) => nf.format(n),
    plural(n, one, few, many) {
      const n10 = n % 10, n100 = n % 100;
      if (n === 1) return one;
      if (n10 >= 2 && n10 <= 4 && (n100 < 12 || n100 > 14)) return few;
      return many;
    },
    channels: (n) => `${nf.format(n)} ${fmt.plural(n, 'kanał', 'kanały', 'kanałów')}`,
    channelsWord: (n) => fmt.plural(n, 'kanał', 'kanały', 'kanałów'),
    countries: (n) => `${nf.format(n)} ${fmt.plural(n, 'kraj', 'kraje', 'krajów')}`,
    streams: (n) => `${nf.format(n)} ${fmt.plural(n, 'strumień', 'strumienie', 'strumieni')}`,
    pop(n) {
      if (!n) return '—';
      if (n >= 1e9) return `${nfd(2).format(n / 1e9)} mld`;
      if (n >= 1e8) return `${nfd(0).format(n / 1e6)} mln`;
      if (n >= 1e6) return `${nfd(1).format(n / 1e6)} mln`;
      if (n >= 1e4) return `${nfd(0).format(n / 1e3)} tys.`;
      return nf.format(n);
    },
    area: (n) => (n ? `${nf.format(Math.round(n))} km²` : '—'),
    cap: (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s),
  });

  // ------------------------------------------------------------------ geography & sorting
  CP.continentOf = (c) => {
    const r = c.reg || '';
    if (r.startsWith('Europa')) return 'Europa';
    if (r.startsWith('Afryka')) return 'Afryka';
    if (r.startsWith('Azja') || r === 'Bliski Wschód') return 'Azja';
    if (r === 'Ameryka Południowa') return 'Ameryka Południowa';
    if (r.startsWith('Ameryka') || r === 'Karaiby') return 'Ameryka Północna';
    return 'Oceania';
  };
  const contTotals = {};
  D.countries.forEach((c) => { const k = CP.continentOf(c); contTotals[k] = (contTotals[k] || 0) + c.ch; });
  CP.CONTINENTS = Object.keys(contTotals).sort((a, b) => contTotals[b] - contTotals[a]);
  CP.continentTotals = contTotals;
  CP.continentCountries = (name) => D.countries.filter((c) => CP.continentOf(c) === name);

  const collator = new Intl.Collator('pl', { sensitivity: 'base' });
  /** Sections for a sort mode: 'top' | 'az' | 'region'. Each: { title, items:[country] }. */
  CP.sections = (mode) => {
    const list = D.countries.slice();
    if (mode === 'az') {
      list.sort((a, b) => collator.compare(a.n, b.n));
      const out = [];
      for (const c of list) {
        const L = c.n.charAt(0).toLocaleUpperCase('pl');
        if (!out.length || out[out.length - 1].title !== L) out.push({ title: L, items: [] });
        out[out.length - 1].items.push(c);
      }
      return out;
    }
    if (mode === 'region') {
      return CP.CONTINENTS.map((k) => ({ title: k, items: list.filter((c) => CP.continentOf(c) === k).sort((a, b) => b.ch - a.ch) }));
    }
    list.sort((a, b) => b.ch - a.ch);
    return [{ title: null, items: list }];
  };

  // ------------------------------------------------------------------ categories & facts
  const CATS = new Map(D.categories.map((c) => [c.id, c]));
  CP.catName = (id) => (id === 'other' ? 'Pozostałe' : CATS.get(id)?.pl || id);
  CP.catsOf = (c) => c.cat
    .map(([id, n, top]) => ({ id, n, top: top || [], name: CP.catName(id) }))
    .sort((a, b) => (a.id === 'other') - (b.id === 'other') || b.n - a.n);
  /** At most `max` categories for a grid: the largest ones, with "Pozostałe" kept as the last tile when present. */
  CP.topCats = (c, max = 8) => {
    const all = CP.catsOf(c), other = all.find((k) => k.id === 'other'), rest = all.filter((k) => k.id !== 'other');
    return other ? rest.slice(0, max - 1).concat([other]) : rest.slice(0, max);
  };
  CP.facts = (c) => [
    { ic: 'capital', k: 'Stolica', v: c.cap || '—' },
    { ic: 'population', k: 'Ludność', v: fmt.pop(c.pop) },
    { ic: 'area', k: 'Powierzchnia', v: fmt.area(c.area) },
    { ic: 'language', k: (c.lang || []).length > 1 ? 'Języki' : 'Język', v: fmt.cap((c.lang || []).slice(0, 2).join(', ')) || '—' },
    { ic: 'currency', k: 'Waluta', v: c.cur ? fmt.cap(c.cur) : '—' },
    { ic: 'globe', k: 'Region', v: c.reg || '—' },
  ];
  CP.text = (code) => (window.CP_TEXT || {})[code] || '';
  /** Channel monogram ("TVP", "PN") and a stable hue for its tile. */
  CP.mono = (name) => {
    const w = String(name).replace(/[^\p{L}\p{N}+ ]/gu, ' ').trim().split(/\s+/).filter(Boolean);
    if (!w.length) return '•';
    if (/^[\p{Lu}0-9+]{2,4}$/u.test(w[0])) return w[0];
    return (w[0][0] + (w[1] ? w[1][0] : w[0][1] || '')).toUpperCase();
  };
  CP.hue = (s) => { let h = 7; for (const ch of String(s)) h = (h * 31 + ch.codePointAt(0)) % 360; return h; };
  CP.tvFact = (c) => ({ ic: 'antenna', k: 'Języki kanałów', v: fmt.cap((c.tvLang || []).slice(0, 3).join(', ')) || '—' });
  CP.icon = (n, sw) => window.CP_ICON(n, sw);

  // ------------------------------------------------------------------ flags (emoji where the system draws them, a monogram otherwise)
  CP.emojiFlags = (() => {
    try {
      const cv = document.createElement('canvas'); cv.width = cv.height = 20;
      const x = cv.getContext('2d', { willReadFrequently: true });
      x.textBaseline = 'top'; x.font = '18px sans-serif'; x.fillText('\u{1F1F5}\u{1F1F1}', 0, 0);
      const d = x.getImageData(0, 0, 20, 20).data;
      for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 40 && Math.abs(d[i] - d[i + 2]) > 60) return true;
      return false;
    } catch (e) { return false; }
  })();
  document.documentElement.classList.toggle('no-emoji-flags', !CP.emojiFlags);
  CP.flag = (c) => (CP.emojiFlags ? `<span>${c.flag}</span>` : `<em class="mono">${c.c}</em>`);

  // ------------------------------------------------------------------ stage: a fixed board (1920×1080, or 3840×2160 for the 4K layouts) scaled into the window
  CP.Stage = class {
    constructor(el, { onChange, width = 1920, height = 1080 } = {}) {
      this.el = el; this.onChange = onChange; this.width = width; this.height = height;
      this.fit = this.fit.bind(this);
      addEventListener('resize', this.fit);
      this.fit();
    }
    fit() {
      const W = innerWidth, H = innerHeight, s = Math.min(W / this.width, H / this.height);
      const w = this.width * s, h = this.height * s, left = (W - w) / 2, top = (H - h) / 2;
      this.scale = s; this.rect = { left, top, width: w, height: h };
      this.el.style.transform = `translate(${left}px, ${top}px) scale(${s})`;
      this.onChange && this.onChange(this.rect);
    }
    toStage(x, y) { return { x: (x - this.rect.left) / this.scale, y: (y - this.rect.top) / this.scale }; }
  };

  // ------------------------------------------------------------------ one animation loop for the UI
  const tickers = new Set();
  let last = 0, running = false;
  function loop(now) {
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    for (const f of Array.from(tickers)) if (f(dt) === false) tickers.delete(f);
    if (tickers.size) requestAnimationFrame(loop); else running = false;
  }
  CP.tick = (f) => {
    tickers.add(f);
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(loop); }
    return () => tickers.delete(f);
  };
  /** Fast-forward springs (and the globe) — used for screenshots in slow headless browsers. */
  CP.advance = (seconds, globe) => {
    const step = 1 / 60;
    for (let t = 0; t < seconds; t += step) {
      for (const f of Array.from(tickers)) if (f(step) === false) tickers.delete(f);
      if (globe) globe._tick(step);
    }
  };

  CP.Spring = class {
    constructor(v = 0, { k = 170, zeta = 1 } = {}) { this.v = v; this.t = v; this.vel = 0; this.k = k; this.c = 2 * Math.sqrt(k) * zeta; }
    set(t) { this.t = t; }
    jump(v) { this.v = this.t = v; this.vel = 0; }
    step(dt) {
      const a = (this.t - this.v) * this.k - this.vel * this.c;
      this.vel += a * dt; this.v += this.vel * dt;
      if (Math.abs(this.t - this.v) < 0.05 && Math.abs(this.vel) < 0.05) { this.v = this.t; this.vel = 0; return false; }
      return true;
    }
  };
  /** Animate a number with CP.tick and an easing; returns a cancel function. */
  CP.animate = (ms, fn, easeFn = (t) => 1 - Math.pow(1 - t, 3), done) => {
    let t = 0;
    return CP.tick((dt) => {
      t = Math.min(1, t + dt / (ms / 1000));
      fn(easeFn(t));
      if (t >= 1) { done && done(); return false; }
      return true;
    });
  };

  // ------------------------------------------------------------------ input
  const KEYMAP = { ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right', Enter: 'ok', NumpadEnter: 'ok', ' ': 'ok', Escape: 'back', Backspace: 'back', GoBack: 'back', BrowserBack: 'back', MediaPlayPause: 'play', MediaPlay: 'play', p: 'play', P: 'play', ContextMenu: 'menu', m: 'menu', M: 'menu' };
  CP.keys = (handler) => {
    let lastRepeat = 0;
    addEventListener('keydown', (e) => {
      const k = KEYMAP[e.key];
      if (!k || e.metaKey || e.ctrlKey || e.altKey) return;
      e.preventDefault();
      if (e.repeat) {
        const now = performance.now();
        if (now - lastRepeat < 62) return;
        lastRepeat = now;
      }
      document.body.classList.add('using-keys');
      handler(k, { repeat: e.repeat, event: e });
    });
    addEventListener('pointermove', () => document.body.classList.remove('using-keys'), { passive: true });
  };

  // ------------------------------------------------------------------ list of pills with a spring scroll (vertical, or horizontal with axis: 'x')
  CP.List = class {
    constructor(viewport, { render, onFocus, onSelect, focusLine = 0.42, sectionClass = 'list-section', k = 210, axis = 'y' } = {}) {
      this.vp = viewport; this.render = render; this.onFocus = onFocus; this.onSelect = onSelect; this.focusLine = focusLine; this.sectionClass = sectionClass;
      this.horiz = axis === 'x';
      this.track = document.createElement('div'); this.track.className = 'list-track';
      viewport.appendChild(this.track);
      this.items = []; this.index = 0; this.active = true;
      this.scroll = new CP.Spring(0, { k, zeta: 1 });
      this._run = () => { const going = this.scroll.step(this._dt || 1 / 60); this._apply(); return going; };
      viewport.addEventListener('wheel', (e) => {
        e.preventDefault();
        this.scroll.set(clamp(this.scroll.t + (this.horiz ? e.deltaX || e.deltaY : e.deltaY), 0, this.maxScroll));
        this._kick();
      }, { passive: false });
    }
    setSections(sections, focusCode, { animate = false } = {}) {
      const tr = this.track;
      const old = this.items.length ? this.code : null;
      tr.innerHTML = '';
      this.items = [];
      for (const s of sections) {
        if (s.title) { const h = document.createElement('div'); h.className = this.sectionClass; h.textContent = s.title; tr.appendChild(h); }
        for (const c of s.items) {
          const el = this.render(c);
          el.dataset.code = c.c;
          const idx = this.items.length;
          el.addEventListener('click', () => { if (this.index === idx && this.active) this.onSelect && this.onSelect(c, idx); else { this.focusIndex(idx); this.onFocus && this.onFocus(c, idx, { pointer: true }); } });
          tr.appendChild(el);
          this.items.push({ c, el });
        }
      }
      this._measure();
      const want = focusCode || old;
      const i = Math.max(0, this.items.findIndex((it) => it.c.c === want));
      this.focusIndex(i, { instant: !animate, silent: true });
      if (animate) {
        const a = this.horiz ? 'translateX' : 'translateY';
        tr.animate([{ opacity: 0, transform: `${a}(${-this.scroll.v + 30}px)` }, { opacity: 1, transform: `${a}(${-this.scroll.v}px)` }], { duration: 520, easing: 'cubic-bezier(.2,.8,.2,1)' });
      }
    }
    _measure() {
      const x = this.horiz;
      this.vh = x ? this.vp.clientWidth : this.vp.clientHeight;
      this.items.forEach((it) => { it.top = x ? it.el.offsetLeft : it.el.offsetTop; it.h = x ? it.el.offsetWidth : it.el.offsetHeight; });
      this.maxScroll = Math.max(0, (x ? this.track.scrollWidth : this.track.scrollHeight) - this.vh + 40);
    }
    get code() { return this.items[this.index]?.c.c; }
    get country() { return this.items[this.index]?.c; }
    setActive(on) {
      this.active = on;
      const it = this.items[this.index];
      if (it) { it.el.classList.toggle('is-focused', on); it.el.classList.toggle('is-current', !on); }
    }
    focusIndex(i, { instant = false, silent = false } = {}) {
      i = clamp(i, 0, this.items.length - 1);
      const prev = this.items[this.index];
      if (prev) prev.el.classList.remove('is-focused', 'is-current');
      this.index = i;
      const it = this.items[i];
      if (!it) return;
      it.el.classList.add(this.active ? 'is-focused' : 'is-current');
      const target = clamp(it.top + it.h / 2 - this.vh * this.focusLine, 0, this.maxScroll);
      this.scroll.set(target);
      if (instant) { this.scroll.jump(target); this._apply(); } else this._kick();
      if (!silent && this.onFocus) this.onFocus(it.c, i, {});
    }
    focusCode(code, opts) { const i = this.items.findIndex((it) => it.c.c === code); if (i >= 0) this.focusIndex(i, opts); return i >= 0; }
    move(d) {
      const j = this.index + d;
      if (j < 0 || j >= this.items.length) return false;
      this.focusIndex(j);
      return true;
    }
    _kick() { if (!this._ticking) { this._ticking = true; CP.tick((dt) => { this._dt = dt; const g = this._run(); if (!g) this._ticking = false; return g; }); } }
    _apply() { this.track.style.transform = this.horiz ? `translate3d(${-this.scroll.v}px, 0, 0)` : `translate3d(0, ${-this.scroll.v}px, 0)`; }
  };

  // ------------------------------------------------------------------ segmented control
  CP.Segmented = class {
    constructor(el, options, { value, onChange } = {}) {
      this.el = el; this.options = options; this.onChange = onChange;
      el.classList.add('segmented');
      el.innerHTML = `<div class="thumb"></div>` + options.map((o) => `<button class="seg" data-id="${o.id}">${esc(o.label)}</button>`).join('');
      this.thumb = el.querySelector('.thumb');
      this.segs = Array.from(el.querySelectorAll('.seg'));
      this.segs.forEach((s, i) => s.addEventListener('click', () => this.set(options[i].id, { emit: true })));
      this.value = value ?? options[0].id;
      requestAnimationFrame(() => this._place(true));
      this._place(true);
    }
    get index() { return this.options.findIndex((o) => o.id === this.value); }
    set(id, { emit = false } = {}) {
      if (id === this.value) return;
      this.value = id; this._place();
      if (emit && this.onChange) this.onChange(id);
    }
    move(d) {
      const j = this.index + d;
      if (j < 0 || j >= this.options.length) return false;
      this.set(this.options[j].id, { emit: true });
      return true;
    }
    setActive(on) { this.el.classList.toggle('is-focused-zone', on); this.segs.forEach((s, i) => s.classList.toggle('is-focused', on && i === this.index)); }
    _place(instant) {
      const s = this.segs[this.index];
      this.segs.forEach((x) => x.classList.toggle('is-selected', x === s));
      if (this.el.classList.contains('is-focused-zone')) this.segs.forEach((x) => x.classList.toggle('is-focused', x === s));
      if (!s) return;
      if (instant) this.thumb.style.transition = 'none';
      this.thumb.style.left = s.offsetLeft + 'px';
      this.thumb.style.width = s.offsetWidth + 'px';
      if (instant) { void this.thumb.offsetWidth; this.thumb.style.transition = ''; }
    }
  };

  // ------------------------------------------------------------------ grid of focusable cards
  CP.Grid = class {
    constructor(el, { cols = 2, onFocus, onSelect } = {}) {
      this.el = el; this.cols = cols; this.onFocus = onFocus; this.onSelect = onSelect; this.items = []; this.index = 0; this.active = false;
    }
    setItems(list, render) {
      this.el.innerHTML = '';
      this.items = list.map((x, i) => {
        const node = render(x, i);
        node.addEventListener('click', () => { this.focus(i); this.onSelect && this.onSelect(x, i); });
        this.el.appendChild(node);
        return { x, el: node };
      });
      this.index = 0;
    }
    setActive(on) { this.active = on; this.items.forEach((it, i) => it.el.classList.toggle('is-focused', on && i === this.index)); }
    focus(i) {
      i = clamp(i, 0, this.items.length - 1);
      this.items[this.index]?.el.classList.remove('is-focused');
      this.index = i;
      if (this.active) this.items[i]?.el.classList.add('is-focused');
      this.onFocus && this.onFocus(this.items[i]?.x, i);
    }
    /** Returns false at an edge so the caller can hand focus to another zone. */
    move(dir) {
      const c = this.cols, i = this.index, n = this.items.length;
      let j = i;
      if (dir === 'left') { if (i % c === 0) return false; j = i - 1; }
      if (dir === 'right') { if (i % c === c - 1 || i + 1 >= n) return false; j = i + 1; }
      if (dir === 'up') { if (i - c < 0) return false; j = i - c; }
      if (dir === 'down') { if (i + c >= n) { if (Math.floor(i / c) < Math.floor((n - 1) / c)) j = n - 1; else return false; } else j = i + c; }
      this.focus(j);
      return true;
    }
    get item() { return this.items[this.index]?.x; }
  };

  // ------------------------------------------------------------------ the callout that rides on top of the focused bar
  CP.Callout = class {
    constructor(parent, stage, globe, { stem = 64, className = '' } = {}) {
      this.stage = stage; this.globe = globe; this.stemH = stem;
      const el = (this.el = document.createElement('div'));
      el.className = 'callout ' + className;
      el.innerHTML = `<div class="stem"></div><div class="bubble glass"><span class="flag"></span><b></b><i class="num"></i></div>`;
      parent.appendChild(el);
      this.bubble = el.querySelector('.bubble'); this.stem = el.querySelector('.stem');
      el.style.setProperty('--stem', stem + 'px');
      this.code = null; this.alpha = 0; this.shown = false;
      globe.on('frame', () => this.update());
    }
    show(code) {
      const c = CP.byCode.get(code);
      if (!c) return this.hide();
      this.shown = true;
      if (code === this.code) return;
      this.code = code;
      this.bubble.querySelector('.flag').innerHTML = CP.flag(c);
      this.bubble.querySelector('b').textContent = c.n;
      this.bubble.querySelector('i').textContent = fmt.channels(c.ch);
      this.bubble.animate([{ transform: 'translate(-50%, 0) scale(.86)', opacity: 0.2 }, { transform: 'translate(-50%, 0) scale(1)', opacity: 1 }], { duration: 520, easing: 'cubic-bezier(.34,1.4,.5,1)' });
    }
    hide() { this.shown = false; }
    update() {
      if (!this.code) return;
      const p = this.globe.project(this.code);
      const vis = this.shown && p && p.facing > 0.12 ? clamp((p.facing - 0.12) / 0.2, 0, 1) : 0;
      this.alpha += (vis - this.alpha) * 0.2;
      if (this.alpha < 0.01) { this.el.style.opacity = 0; return; }
      const s = this.stage.toStage(p.x, p.y);
      this.el.style.opacity = this.alpha.toFixed(3);
      this.el.style.transform = `translate3d(${s.x.toFixed(1)}px, ${s.y.toFixed(1)}px, 0)`;
    }
  };

  // ------------------------------------------------------------------ photos (JS-wrapped data URIs so WebGL can use them from file:// too)
  const photoWaiters = new Map();
  window.CP_PHOTO = (code, uri) => { const w = photoWaiters.get(code); if (w) { photoWaiters.delete(code); w(uri); } };
  const photoCache = new Map();
  CP.photos = {
    get meta() { return window.CP_PHOTO_META || {}; },
    has(code) { return !!this.meta[code]; },
    caption(code) {
      const m = this.meta[code];
      if (!m) return null;
      return { title: m.t, place: m.p || '', credit: [m.a, m.l].filter(Boolean).join(' · ') };
    },
    load(code) {
      if (!this.has(code)) return Promise.resolve(null);
      if (photoCache.has(code)) return photoCache.get(code);
      const pr = new Promise((resolve) => {
        const s = document.createElement('script');
        const timer = setTimeout(() => { photoWaiters.delete(code); resolve(null); }, 15000);
        photoWaiters.set(code, async (uri) => {
          clearTimeout(timer); s.remove();
          const img = new Image();
          img.src = uri;
          try { await img.decode(); resolve(img); } catch (e) { resolve(null); }
        });
        s.onerror = () => { clearTimeout(timer); photoWaiters.delete(code); resolve(null); };
        s.src = `photos/${code}.js`;
        document.head.appendChild(s);
      });
      photoCache.set(code, pr);
      if (photoCache.size > 28) { const k = photoCache.keys().next().value; photoCache.delete(k); }
      return pr;
    },
    preload(codes) { codes.filter((c) => c && this.has(c)).slice(0, 4).forEach((c) => this.load(c)); },
  };

  /** Debounced follower: runs fn(code) once the focus has rested for `ms`. */
  CP.settle = (ms, fn) => {
    let t = null, lastCode = null;
    return (code) => { lastCode = code; clearTimeout(t); t = setTimeout(() => fn(lastCode), ms); };
  };

  // ------------------------------------------------------------------ toast
  CP.toast = (() => {
    let el = null, t = null;
    return (html, icon = 'check', { parent = document.querySelector('.stage'), ms = 2600 } = {}) => {
      if (!el) { el = document.createElement('div'); el.className = 'toast glass'; parent.appendChild(el); }
      el.innerHTML = `${CP.icon(icon)}<span>${html}</span>`;
      requestAnimationFrame(() => el.classList.add('show'));
      clearTimeout(t); t = setTimeout(() => el.classList.remove('show'), ms);
    };
  })();

  // ------------------------------------------------------------------ remote hints
  CP.hints = (items) => items.map(([k, label]) => {
    const key = { dpad: CP.icon('dpad'), ok: 'OK', back: CP.icon('back'), play: CP.icon('play'), menu: CP.icon('list') }[k] || esc(k);
    return `<span><span class="k">${key}</span>${esc(label)}</span>`;
  }).join('');

  // ------------------------------------------------------------------ the journey: after a while without input the globe travels on its own
  CP.Journey = class {
    constructor({ delay = 28, interval = 10, onStep, onStart, onStop, canStart } = {}) {
      this.delay = delay; this.interval = interval; this.onStep = onStep; this.onStart = onStart; this.onStop = onStop; this.canStart = canStart || (() => true);
      this.idle = 0; this.running = false; this.next = 0; this.visited = [];
      this.pool = D.countries.filter((c) => CP.photos.has(c.c) || c.ch >= 20).map((c) => c.c);
      const poke = (e) => this.poke(e);
      addEventListener('keydown', poke, true); addEventListener('pointerdown', poke, true); addEventListener('wheel', poke, { passive: true, capture: true });
      CP.tick((dt) => this._tick(dt));
    }
    poke(e) { this.idle = 0; if (this.running) this.stop(e); }
    start(from) {
      if (this.running) return;
      this.running = true; this.next = 2.5; this.current = from; this.visited = from ? [from] : [];
      this.onStart && this.onStart();
    }
    stop(e) { if (!this.running) return; this.running = false; this.onStop && this.onStop(this.current, e); }
    toggle(from) { if (this.running) this.stop(); else { this.start(from); this.idle = 0; } }
    pick() {
      const cur = CP.byCode.get(this.current) || D.countries[0];
      const g = window.EarthGlobe || window.GlassGlobe;
      const a = g.dirFromLatLng(cur.lat, cur.lng);
      const cands = this.pool.filter((c) => !this.visited.includes(c)).map((code) => {
        const c = CP.byCode.get(code), b = g.dirFromLatLng(c.lat, c.lng);
        const ang = Math.acos(clamp(a.dot(b), -1, 1)) * 57.3;
        const want = 38; // degrees: a flight long enough to feel like travelling
        return { code, score: Math.abs(ang - want) + Math.random() * 30 - (CP.photos.has(code) ? 25 : 0) };
      }).sort((x, y) => x.score - y.score);
      const code = (cands[0] || { code: this.pool[Math.floor(Math.random() * this.pool.length)] }).code;
      this.visited.push(code); if (this.visited.length > 40) this.visited.shift();
      return code;
    }
    _tick(dt) {
      if (!this.running) {
        this.idle += dt;
        if (this.delay > 0 && this.idle > this.delay && this.canStart()) this.start(this.current);
        return true;
      }
      this.next -= dt;
      if (this.next <= 0) {
        this.next = this.interval;
        this.current = this.pick();
        this.onStep && this.onStep(this.current);
      }
      return true;
    }
  };

  // ------------------------------------------------------------------ ready: fade the veil once the first frame is on screen
  CP.ready = (globe, fn) => {
    let n = 0;
    const off = () => {
      const v = document.querySelector('.veil');
      if (v) { v.style.opacity = 0; setTimeout(() => v.remove(), 1000); }
      document.body.classList.add('ready');
      fn && fn();
    };
    if (!globe) return off();
    let done = false;
    globe.on('frame', () => { if (!done && ++n > 3) { done = true; off(); } });
  };

  /** Query parameters for screenshots and demos: ?c=PL&view=detail&adv=4 */
  CP.q = new URLSearchParams(location.search);

  // the prototype switcher shows for a moment after loading and whenever the pointer nears the top edge
  addEventListener('pointermove', (e) => document.body.classList.toggle('show-nav', e.clientY < 70), { passive: true });
  if (!CP.q.has('nonav')) { setTimeout(() => document.body.classList.add('show-nav'), 1800); setTimeout(() => document.body.classList.remove('show-nav'), 5200); }
})();
