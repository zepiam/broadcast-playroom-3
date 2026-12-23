/* Speedrun timer (widget type speedrun): one clock from the start of a game to its end and the points to pass on the way.
   The run lives on the server (/api/speedrun, speedrun.json); this file keeps this page's copy of it, draws the widget
   (overlay, Composer) and holds the shortcut picker shared by the Composer settings and the OBS Dock.
   Only the clock's digits change while it runs; nothing else moves. */
(() => {
  'use strict';
  if (window.BP3Speedrun) return;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const en = () => !!(window.BP3I18N && window.BP3I18N.lang === 'en');
  const W = (th, e) => en() ? e : th;

  // ── time ──
  const p2 = (n) => String(n).padStart(2, '0');
  function fmt(ms, dec = 0) {
    ms = Math.max(0, Math.floor(ms)); const s = Math.floor(ms / 1000), h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60);
    const f = dec === 2 ? '.' + p2(Math.floor(ms % 1000 / 10)) : dec === 1 ? '.' + Math.floor(ms % 1000 / 100) : '';
    return (h ? h + ':' + p2(m) : m) + ':' + p2(s % 60) + f;
  }
  function fmtDelta(ms) {
    const a = Math.abs(ms), sign = ms <= 0 ? '−' : '+';
    if (a < 60000) return sign + (Math.floor(a / 100) / 10).toFixed(1);
    return sign + fmt(a);
  }
  // "1:02:30", "15:00", "2:05.4"; a number alone is minutes. '' = no time, null = not a time
  function parse(text) {
    const t = String(text || '').trim().replace(/[．。]/g, '.').replace(/[;；：]/g, ':');
    if (!t) return '';
    if (/^\d{1,4}$/.test(t)) return Number(t) ? Number(t) * 60000 : null;
    const m = /^(?:(\d{1,3}):)?(\d{1,3}):(\d{2})(?:\.(\d{1,3}))?$/.exec(t);
    if (!m || Number(m[3]) > 59 || (m[1] != null && Number(m[2]) > 59)) return null;
    const ms = ((Number(m[1] || 0) * 60 + Number(m[2])) * 60 + Number(m[3])) * 1000 + Number(((m[4] || '') + '000').slice(0, 3));
    return ms > 0 ? ms : null;
  }

  // ── this page's copy of the run ──
  const M = { st: null, t0: 0 }, subs = new Set();
  function set(st) {
    if (!st || !st.game || !st.game.run) return false;
    const old = M.st, now = performance.now(), t0 = now - st.game.run.el;
    const same = old && old.game.id === st.game.id && old.game.run.state === 'run' && st.game.run.state === 'run' && Math.abs(t0 - M.t0) < 120;
    if (!same) M.t0 = t0;            // small differences between two answers would make the clock jitter
    M.st = st;
    if (!old || JSON.stringify([old.rev, old.keyInfo]) !== JSON.stringify([st.rev, st.keyInfo])) subs.forEach(f => { try { f(st); } catch (e) { console.error(e); } });
    loop();
    return true;
  }
  const elapsed = () => !M.st ? 0 : M.st.game.run.state === 'run' ? Math.max(0, performance.now() - M.t0) : M.st.game.run.el;
  let fetching = null;
  function load() {
    if (!fetching) fetching = fetch('/api/speedrun', { cache: 'no-store' }).then(r => r.ok ? r.json() : null).then(set).catch(() => {}).finally(() => { fetching = null; });
    return fetching;
  }
  let line = Promise.resolve();            // one at a time, in the order pressed: two saves must never overtake each other
  function act(body) { const p = line.then(() => post(body)); line = p; return p; }
  function post(body) {
    return fetch('/api/speedrun', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      .then(r => r.json()).then(d => { if (d && d.error) return d; set(d); return d; }).catch(() => null);
  }

  // ── the run seen against the times to beat ──
  // cmp: the times the user set, or the best run (the set times until there is one)
  function view(st, el) {
    const g = st.game, run = g.run, usePb = st.cmp === 'pb' && g.pbTotal;
    let last = null, prev = 0;
    const rows = g.splits.map((s, i) => {
      const goal = (usePb ? g.pb[s.id] : s.goal) || null, done = i < run.i, cur = i === run.i && run.state !== 'idle' && run.state !== 'done';
      const t = done ? run.times[s.id] || null : null;
      const r = { id: s.id, n: i + 1, name: s.name, goal, t, done, cur, d: null, gold: false };
      if (done) {
        if (t && goal) last = r.d = t - goal;
        if (t && prev != null && g.gold[s.id] && t - prev < g.gold[s.id]) r.gold = true;
        prev = t;
      } else if (cur && goal && el > goal) last = r.d = el - goal;
      return r;
    });
    let segFrom = 0;
    for (let i = run.i - 1; i >= 0; i--) { const t = run.times[g.splits[i].id]; if (t) { segFrom = t; break; } }
    return { rows, last, seg: Math.max(0, el - segFrom), tone: run.state === 'idle' || last == null ? '' : last <= 0 ? 'ah' : 'bh' };
  }

  // ── looks ──
  // [id, name, font]
  const STYLES = [['classic', 'คลาสสิก', 'Roboto'], ['glass', 'กระจกใส', 'Prompt'], ['neon', 'นีออน', 'Orbitron'], ['pixel', 'พิกเซลเกม', 'Silkscreen'],
    ['hud', 'แท็กติคอล HUD', 'Oxanium'], ['paper', 'สมุดโน้ต', 'Mali'], ['pastel', 'พาสเทล', 'Mitr'], ['lcd', 'จอ LCD', 'Share Tech Mono'],
    ['esports', 'อีสปอร์ต', 'Teko'], ['minimal', 'มินิมอล', 'Kanit']];
  // ahead, behind, best segment ever
  const TONE = { classic: ['#4ade80', '#f87171', '#fbbf24'], glass: ['#86efac', '#fda4af', '#fde68a'], neon: ['#5eead4', '#ff6bcb', '#fde047'], pixel: ['#7ee787', '#ff8a7a', '#ffd84d'],
    hud: ['#2dd4bf', '#fb923c', '#fde047'], paper: ['#15803d', '#c81e1e', '#a16207'], pastel: ['#15803d', '#d11b5b', '#a35a00'], lcd: ['#14532d', '#7f1d1d', '#1c2610'],
    esports: ['#4ade80', '#ff5d6c', '#facc15'], minimal: ['#4ade80', '#ff7b7b', '#fde047'] };
  const SAMPLE = { rev: 0, cmp: 'goal', cur: 's', games: [], game: { id: 's', name: 'My Game', cat: 'Any%', tries: 11, done: 3, pb: {}, pbTotal: 5110000, gold: { a: 1e9 },
    splits: [{ id: 'a', name: 'Forest', goal: 600000 }, { id: 'b', name: 'Castle', goal: 1500000 }, { id: 'c', name: 'Boss', goal: 2700000 }],
    run: { state: 'pause', i: 2, el: 2411400, times: { a: 582000, b: 1512000 } } } };
  const color = (v) => /^#[0-9a-f]{6}$/i.test(String(v || '')) ? v : '';
  function opts(w, ts) {
    const st = STYLES.find(x => x[0] === w.srStyle) || STYLES[0], t = TONE[st[0]];
    const lab = (k, d) => String(w[k] == null ? d : w[k]).slice(0, 20);
    return { style: st[0], font: st[2], size: w.srSize === 'narrow' ? 'narrow' : 'wide', ts: ts || {},
      dec: [0, 1, 2].includes(w.srDec) ? w.srDec : 1, tsz: Math.max(70, Math.min(130, Math.round(Number(w.srTextPct) || 100))),
      title: w.srShowTitle !== false, tries: w.srShowTries === true, seg: w.srShowSeg !== false, best: w.srShowBest !== false,
      labSeg: lab('srLabSeg', 'Segment'), labBest: lab('srLabBest', 'Best'), ah: color(w.srAheadC) || t[0], bh: color(w.srBehindC) || t[1], gd: color(w.srGoldC) || t[2],
      ownTone: !!(w.srAheadC || w.srBehindC || w.srGoldC) };
  }
  const cells = (s) => [...s].map(c => `<i${/\d/.test(c) ? '' : ' class="p"'}>${c}</i>`).join('');
  function rowHtml(r, o) {
    const time = r.done ? (r.t ? fmt(r.t) : '–') : r.goal ? fmt(r.goal) : '';
    return `<div class="sr-row${r.done ? ' done' : ''}${r.cur ? ' cur' : ''}"><span class="sr-n">${esc(r.name || W('จุดที่ ', 'Point ') + r.n)}</span>`
      + `<span class="sr-d ${r.gold ? 'gd' : r.d == null ? '' : r.d <= 0 ? 'ah' : 'bh'}">${r.d == null ? '' : fmtDelta(r.d)}</span><span class="sr-t">${time}</span></div>`;
  }
  // which rows show when not all fit: the point being played near the middle, the last point always at the bottom
  function windowed(rows, at, n) {
    if (rows.length <= n) return rows;
    if (n <= 1) return [rows[Math.min(at, rows.length - 1)]];
    const k = n - 1, from = Math.max(0, Math.min(rows.length - 1 - k, at - Math.floor((k - 1) / 2)));
    if (at >= rows.length - 1) return rows.slice(rows.length - n);
    return rows.slice(from, from + k).concat(rows[rows.length - 1]);
  }
  function html(o, st, el, n) {
    const v = view(st, el), g = st.game, ts = o.ts, tries = o.tries ? g.tries + (g.run.state === 'idle' ? 0 : 1) : 0;
    const css = `--ah:${o.ah};--bh:${o.bh};--gd:${o.gd};--srf:'${ts.font || o.font}'` + (ts.ownColor ? `;--own:${ts.color}` : '')
      + (ts.stroke ? `;--sstk:${ts.sw}px ${ts.sc}` : '') + (ts.shadow ? `;--ssh:0 2px ${ts.sb}px ${ts.shc}` : '');
    const head = o.title && (g.name || g.cat) || tries ? `<div class="sr-head">${o.title && g.name ? `<div class="sr-title">${esc(g.name)}</div>` : ''}`
      + ((o.title && g.cat) || tries ? `<div class="sr-cat">${o.title && g.cat ? `<span>${esc(g.cat)}</span>` : ''}${tries ? `<span class="sr-try">#${tries}</span>` : ''}</div>` : '') + '</div>' : '';
    const rows = windowed(v.rows, g.run.i, n);
    const seg = o.seg && g.splits.length > 1, best = o.best && g.pbTotal;
    return `<div data-i18n-skip class="sr-box sr-s-${o.style} sr-z-${o.size}${ts.stroke ? ' sr-stk' : ''}${ts.shadow ? ' sr-sh' : ''}${ts.ownColor ? ' sr-own' : ''}" style="${css}"><span class="sr-deco" aria-hidden="true"></span>${head}`
      + (rows.length ? `<div class="sr-rows">${rows.map(r => rowHtml(r, o)).join('')}</div>` : '')
      + `<div class="sr-foot"><div class="sr-clock ${v.tone}">${cells(fmt(el, o.dec))}</div>`
      + (seg || best ? `<div class="sr-sub">${seg ? `<span>${esc(o.labSeg)} <b class="sr-seg">${fmt(v.seg)}</b></span>` : ''}${best ? `<span>${esc(o.labBest)} <b>${fmt(g.pbTotal)}</b></span>` : ''}</div>` : '')
      + '</div></div>';
  }

  // ── size ──
  // the widest digit of a font, so the clock's digits sit in equal cells and never shiver
  const dw = {};
  function digitWidth(font) {
    if (dw[font]) return dw[font];
    try {
      const c = digitWidth.c || (digitWidth.c = document.createElement('canvas').getContext('2d'));
      c.font = `700 100px '${font}', Kanit, sans-serif`;
      return dw[font] = Math.max(...[...'0123456789'].map(d => c.measureText(d).width)) / 100 + 0.01;
    } catch (_) { return 0.64; }
  }
  // The widget's width sets the text size, its height sets how many points show. A long low frame (the strip under a
  // MASK's game screen) becomes a bar: name, points, clock side by side. Too low for everything: the name goes first,
  // then the small line, then all but the point being played; only then does the text shrink.
  function fit(host, o0, st, el) {
    const hw = host.clientWidth, hh = host.clientHeight; if (!hw || !hh) return;
    const total = st.game.splits.length, bar = o0.size === 'wide' && total > 0 && hw / hh > 2.6, tsz = o0.tsz / 100;
    const F = o0.ts.font || o0.font, D = digitWidth(F), P = 0.32;
    const px = (box, v) => box.style.setProperty('font-size', 'calc(' + v.toFixed(2) + 'px)', 'important');   // calc + important: see grFit
    const draw = (o, n, em) => {
      host.innerHTML = html(o, st, el, n);
      const box = host.firstElementChild; if (bar) box.classList.add('sr-bar'); px(box, em); box.style.setProperty('--dw', D + 'em');
      // the clock fills the width, with room for hours from the start
      const ck = box.querySelector('.sr-clock'), foot = ck.parentElement, cs = getComputedStyle(foot);
      const digits = [...ck.children].filter(c => !c.className).length, base = parseFloat(getComputedStyle(ck).fontSize);
      const need = (Math.max(digits, 5 + o.dec) * D + Math.max(ck.children.length - digits, 2 + (o.dec ? 1 : 0)) * P) * base;
      if (bar) { ck.style.minWidth = need.toFixed(1) + 'px'; return box; }
      const room = foot.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      if (need > room) ck.style.setProperty('font-size', 'calc(' + (base * room / need).toFixed(2) + 'px)', 'important');
      return box;
    };
    const measure = (box) => {
      const list = box.querySelectorAll('.sr-row').length, rows = box.querySelector('.sr-rows'), rh = list ? rows.offsetHeight / list : 0;
      const side = bar ? Math.max(0, ...['.sr-head', '.sr-foot'].map(q => { const x = box.querySelector(q); return x ? x.offsetHeight : 0; })) : 0;
      return { rh, rest: bar ? 0 : box.offsetHeight - rh * list, side, wide: box.scrollWidth > box.clientWidth + 1 || (bar && rows.clientWidth < 15 * parseFloat(getComputedStyle(box).fontSize)) };   // a bar keeps room for the point's name
    };
    const ideal = Math.max(3, (bar ? Math.min(hw / 40, hh / 5.6) : hw / (o0.size === 'narrow' ? 13.5 : 25)) * tsz);
    const bare = { ...o0, title: false, tries: false }, last = { ...bare, seg: false, best: false };
    const plans = bar ? [[o0, 1], [bare, 1], [last, 1]] : [[o0, Math.min(total, 2)], [bare, Math.min(total, 2)], [last, Math.min(total, 2)], [last, Math.min(total, 1)]];
    for (let k = 0; k < plans.length; k++) {
      const [o, least] = plans[k], end = k === plans.length - 1;
      let em = ideal, box = draw(o, least, em);
      for (let i = 0; i < 6; i++) {
        const m = measure(box), high = Math.max(m.rest + least * m.rh, m.side);
        if (high <= hh + 1 && !m.wide) {
          const n = m.rh ? Math.min(total, Math.max(least, Math.floor((hh - m.rest + 1) / m.rh))) : 0;
          if (n !== least) draw(o, n, em);
          host.dataset.srFit = hw + 'x' + hh; return;
        }
        em *= m.wide ? 0.92 : Math.min(0.97, hh / high);
        if (!end && em < ideal * 0.75) break;          // rather leave something out than print it tiny
        box = draw(o, least, Math.max(2, em));
      }
    }
    host.dataset.srFit = hw + 'x' + hh;
  }

  // ── drawing and the running clock ──
  const hosts = new Map();           // widget id -> its options
  // changing the size of the widget by hand follows the mouse
  const sizes = window.ResizeObserver ? new ResizeObserver(list => list.forEach(({ target: h }) => {
    if (!h.isConnected) sizes.unobserve(h); else if (h.dataset.srFit !== h.clientWidth + 'x' + h.clientHeight) paint(h, true);
  })) : null;
  function paint(host, force) {
    const o = hosts.get(host.dataset.sr); if (!o || !M.st) return;
    if (sizes && !host._srRo) { host._srRo = true; sizes.observe(host); }
    const el = elapsed(), sig = JSON.stringify([o, M.st.rev, M.st.game.id, en()]);
    if (!force && host._srSig === sig && host.firstElementChild) return tickHost(host, o, el);
    host._srSig = sig; fit(host, o, M.st, el); host._srLen = fmt(el, o.dec).length;
  }
  function tickHost(host, o, el) {
    const txt = fmt(el, o.dec), ck = host.querySelector('.sr-clock'); if (!ck) return;
    if (txt.length !== host._srLen) return paint(host, true);          // 9:59 -> 10:00: lay the clock out again
    [...txt].forEach((c, i) => { const x = ck.children[i]; if (x && x.textContent !== c) x.textContent = c; });
    const v = view(M.st, el), cls = 'sr-clock ' + v.tone; if (ck.className !== cls) ck.className = cls;
    const sg = host.querySelector('.sr-seg'), s = fmt(v.seg); if (sg && sg.textContent !== s) sg.textContent = s;
    const cur = v.rows.find(r => r.cur), d = host.querySelector('.sr-row.cur .sr-d');
    if (d) { const t = cur && cur.d != null ? fmtDelta(cur.d) : ''; if (d.textContent !== t) { d.textContent = t; d.className = 'sr-d' + (t ? ' bh' : ''); } }
  }
  const all = () => document.querySelectorAll('.sr-host[data-sr]');
  const refresh = (force) => { all().forEach(h => paint(h, force)); loop(); };
  let timer = 0; const tickers = new Set();   // extra things to redraw with the clock (the Dock, the settings panel)
  function loop() {
    clearTimeout(timer); timer = 0;
    if (!M.st || M.st.game.run.state !== 'run') return;
    let dec = tickers.size ? 0 : -1;
    all().forEach(h => { const o = hosts.get(h.dataset.sr); if (o) dec = Math.max(dec, o.dec); });
    if (dec < 0) return;               // nothing here shows the clock
    const el = elapsed(), step = dec === 2 ? 33 : dec === 1 ? 100 : 1000;
    timer = setTimeout(() => {
      const t = elapsed(); all().forEach(h => { const o = hosts.get(h.dataset.sr); if (o) tickHost(h, o, t); });
      tickers.forEach(f => { try { f(t); } catch (_) {} }); loop();
    }, step - (el % step) + 2);
  }
  // the widget's own HTML; it is filled in once it is on the page and has a size
  let soon = 0;
  function widget(w, ts, ensureFont) {
    const o = opts(w, ts); hosts.set(String(w.id), o); if (ensureFont) ensureFont(o.ts.font || o.font);
    if (!M.st) load().then(() => refresh());
    if (!soon) soon = requestAnimationFrame(() => { soon = 0; refresh(); });
    return `<div class="composer-widget-inner widget-type-speedrun sr-host" data-sr="${esc(String(w.id))}"></div>`;
  }
  // a style tile in the settings, with example times
  function tile(host, w, ts) { const o = opts(w, ts); fit(host, o, SAMPLE, SAMPLE.game.run.el); const b = host.firstElementChild; if (b) host.parentElement.style.height = b.offsetHeight + 'px'; }   // the picture ends where the timer ends
  subs.add(() => refresh());
  try { document.fonts && document.fonts.addEventListener('loadingdone', () => { for (const k in dw) delete dw[k]; refresh(true); }); } catch (_) {}
  setInterval(() => { all().forEach(h => { if (h.dataset.srFit !== h.clientWidth + 'x' + h.clientHeight) paint(h, true); }); }, 1000);
  setInterval(() => { if (all().length) load(); }, 15000);        // in case an update was missed
  window.addEventListener('bp3:remote-event', (e) => { const d = e.detail || {}; if (d.event === 'SPEEDRUN_UPDATE' && (all().length || tickers.size)) load(); });

  // ── shortcuts ──
  const KEY_ROWS = [['split', 'เริ่ม / ผ่านจุด'], ['undo', 'ย้อนกลับ'], ['skip', 'ข้ามจุด'], ['pause', 'หยุดเวลา / เดินต่อ'], ['reset', 'เริ่มใหม่']];
  const CODES = { NumpadMultiply: 'nummul', NumpadAdd: 'numadd', NumpadSubtract: 'numsub', NumpadDecimal: 'numdec', NumpadDivide: 'numdiv', ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down' };
  const SIMPLE = ['Space', 'PageUp', 'PageDown', 'End', 'Home', 'Insert', 'Delete', 'Pause', 'ScrollLock', 'Backquote', 'Minus', 'Equal', 'BracketLeft', 'BracketRight', 'Backslash', 'Semicolon', 'Quote', 'Comma', 'Period', 'Slash'];
  function chordOf(e) {
    let k = CODES[e.code] || '', m;
    if (!k && (m = /^Key([A-Z])$/.exec(e.code))) k = m[1].toLowerCase();
    if (!k && (m = /^Digit(\d)$/.exec(e.code))) k = m[1];
    if (!k && (m = /^Numpad(\d)$/.exec(e.code))) k = 'num' + m[1];
    if (!k && /^F\d{1,2}$/.test(e.code)) k = e.code.toLowerCase();
    if (!k && SIMPLE.includes(e.code)) k = e.code.toLowerCase();
    return k ? [e.ctrlKey && 'ctrl', e.shiftKey && 'shift', e.altKey && 'alt', k].filter(Boolean).join('+') : '';
  }
  const SHOW = { nummul: 'Num *', numadd: 'Num +', numsub: 'Num -', numdec: 'Num .', numdiv: 'Num /', left: '←', right: '→', up: '↑', down: '↓', space: 'Space', pageup: 'PgUp', pagedown: 'PgDn', scrolllock: 'ScrLk',
    backquote: '`', minus: '-', equal: '=', bracketleft: '[', bracketright: ']', backslash: '\\', semicolon: ';', quote: "'", comma: ',', period: '.', slash: '/' };
  const keyName = (c) => String(c || '').split('+').filter(Boolean).map(p => SHOW[p] || (/^num\d$/.test(p) ? 'Num ' + p[3] : p.length === 1 || /^f\d/.test(p) ? p.toUpperCase() : p[0].toUpperCase() + p.slice(1))).join(' + ');
  function keysPanel(box) {
    let taking = '', msg = '';
    const doc = box.ownerDocument, win = doc.defaultView;
    const stop = () => { if (!taking) return; taking = ''; win.removeEventListener('keydown', onKey, true); win.clearTimeout(box._srT); };
    const cancel = () => { if (!taking) return; stop(); act({ action: 'key_hold', on: false }); draw(); };
    const BAD = { 'needs ctrl or alt': 'ปุ่มตัวอักษร ตัวเลข และลูกศร ต้องกดคู่กับ Ctrl หรือ Alt', 'key not supported': 'ใช้ปุ่มนี้ไม่ได้ ลองปุ่มอื่น' };
    function onKey(e) {
      e.preventDefault(); e.stopImmediatePropagation();
      if (['Control', 'Shift', 'Alt', 'Meta'].includes(e.key) || e.repeat) return;
      if (e.code === 'Escape') { msg = ''; return cancel(); }
      const c = chordOf(e); if (!c) { msg = BAD['key not supported']; return draw(); }
      const key = taking;
      act({ action: 'key_set', key, chord: c }).then(d => { if (d && d.error) { msg = BAD[d.error] || BAD['key not supported']; draw(); } else { msg = ''; stop(); draw(); } });
    }
    function draw() {
      const st = M.st; if (!st) return;
      const busy = (st.keyInfo && st.keyInfo.busy) || [];
      const h = `<label class="sr-k-on"><input type="checkbox" ${st.keysOn ? 'checked' : ''}><span>ใช้คีย์ลัด</span></label>`
        + KEY_ROWS.map(([a, name]) => `<div class="sr-k-row${busy.includes(a) ? ' busy' : ''}"><span>${name}</span><button type="button" class="sr-k-key${taking === a ? ' on' : ''}" data-k="${a}"${taking === a ? ' data-capturing="true"' : ''} title="คลิกแล้วกดปุ่มที่ต้องการ">${taking === a ? 'กดปุ่มที่ต้องการ' : st.keys[a] ? `<span data-i18n-skip>${esc(keyName(st.keys[a]))}</span>` : 'ไม่ได้ตั้ง'}</button>`
          + `<button type="button" class="sr-k-x" data-x="${a}" title="ลบคีย์ลัด"${st.keys[a] ? '' : ' disabled'}>✕</button></div>${busy.includes(a) ? '<div class="sr-k-warn">โปรแกรมอื่นใช้ปุ่มนี้อยู่ เลือกปุ่มอื่น</div>' : ''}`).join('')
        + (msg ? `<div class="sr-k-warn">${msg}</div>` : '')
        + '<div class="sr-k-hint">กดได้ทั้งที่อยู่ในเกม ปุ่ม Num ใช้ได้ตอนเปิด Num Lock ปุ่มที่ตั้งไว้จะใช้พิมพ์ในโปรแกรมอื่นไม่ได้ จนกว่าจะปิดคีย์ลัดหรือลบ Widget จับเวลา</div>'
        + '<div class="sr-k-hint">เริ่มใหม่ตอนเวลายังเดิน ต้องกดคีย์ลัด 2 ครั้งติดกัน กันกดพลาด</div>';
      if (box._srH !== h) { box.innerHTML = h; box._srH = h; }
      if (taking) box.querySelector('.sr-k-key.on')?.focus({ preventScroll: true });   // data-capturing on the focused button: Esc must not close the window
    }
    if (!box._srBound) {
      box._srBound = true; box._srCancel = cancel;
      box.addEventListener('click', (e) => {
        const b = e.target.closest('.sr-k-key'), x = e.target.closest('.sr-k-x');
        if (x) { stop(); msg = ''; act({ action: 'key_set', key: x.dataset.x, chord: '' }).then(draw); return; }
        if (!b) return;
        if (taking === b.dataset.k) return cancel();
        stop(); taking = b.dataset.k; msg = '';
        win.addEventListener('keydown', onKey, true); act({ action: 'key_hold', on: true });
        box._srT = win.setTimeout(cancel, 14000); draw();
      });
      box.addEventListener('change', (e) => { if (e.target.type === 'checkbox') act({ action: 'keys_on', on: e.target.checked }).then(draw); });
      const sub = () => { if (!box.isConnected) { subs.delete(sub); cancel(); return; } draw(); };
      subs.add(sub);
    }
    if (M.st) draw(); else load().then(draw);
  }

  // ── presets and points, typed in the Dock. Each preset (a game) holds its name, points, times and best run, and saves itself ──
  function pointsPanel(box) {
    if (box._srDraw) return box._srDraw(true);
    let msg = '', naming = false, sure = 0, shape = '', drawing = false;
    const $ = (q) => box.querySelector(q), typing = () => { const a = box.ownerDocument.activeElement; return !!a && a.tagName === 'INPUT' && box.contains(a); };
    const LOCKED = 'จุดที่ผ่านแล้วแก้ลำดับหรือลบไม่ได้ กดเริ่มใหม่ก่อน', BADTIME = 'อ่านเวลาในช่องสีแดงไม่ออก ใส่แบบ 15:00 หรือ 1:30:00';
    const say = (t) => { msg = t; const m = $('.sr-p-msg'); if (m) { m.textContent = t; m.hidden = !t; } };
    const inp = (cls, v, n, name, ph) => `<input type="text" class="${cls}" data-i18n-own maxlength="${n}" value="${esc(v)}" placeholder="${ph || ''}" aria-label="${name}" autocomplete="off" spellcheck="false">`;
    function draw(force) {
      const st = M.st; if (!st) return; const g = st.game;
      const now = JSON.stringify([st.cur, st.games.length, g.name, g.cat, g.splits, naming, !!sure]);
      if (!force && (now === shape || typing())) return;         // never redraw under someone who is typing
      shape = now; drawing = true;                               // a box taken away while focused reports a change: not a new edit
      box.innerHTML = `<label class="sr-p-f"><span>ชื่อ Preset</span>${inp('sr-p-name', g.name, 60, 'ชื่อ Preset')}</label><label class="sr-p-f"><span>ข้อความใต้ชื่อ</span>${inp('sr-p-cat', g.cat, 60, 'ข้อความใต้ชื่อ', 'Any%')}</label>`
        + g.splits.map((s, i) => `<div class="sr-p-row" data-pt="${esc(s.id)}"><span>${i + 1}</span>${inp('sr-pt-name', s.name, 40, 'ชื่อจุด', 'ชื่อจุด')}${inp('sr-pt-time', s.goal ? fmt(s.goal, s.goal % 1000 ? 1 : 0) : '', 12, 'เวลาที่ควรถึง', '15:00')}`
          + `<button type="button" data-p="up" title="เลื่อนขึ้น"${i ? '' : ' disabled'}>▲</button><button type="button" data-p="down" title="เลื่อนลง"${i < g.splits.length - 1 ? '' : ' disabled'}>▼</button><button type="button" data-p="del" title="ลบจุดนี้">✕</button></div>`).join('')
        + `<button type="button" class="sr-p-add" data-p="add"${g.splits.length >= 60 ? ' disabled' : ''}>＋ เพิ่มจุด</button><div class="sr-k-warn sr-p-msg"${msg ? '' : ' hidden'}>${msg}</div>`
        + (naming ? `<div class="sr-p-save">${inp('sr-p-new', (g.name + ' 2').trim(), 60, 'ชื่อ Preset ใหม่', 'ชื่อ Preset ใหม่')}<button type="button" data-p="save">บันทึก</button><button type="button" data-p="cancel">ยกเลิก</button></div>`
          : `<div class="sr-p-btns"><button type="button" data-p="name">💾 บันทึกเป็น Preset ใหม่</button><button type="button" data-p="blank">＋ Preset ว่าง</button><button type="button" data-p="drop"${sure ? ' class="armed"' : ''}>${sure ? 'กดอีกครั้ง' : '🗑 ลบ Preset'}</button></div>`)
        + '<div class="sr-k-hint">แก้แล้วบันทึกให้เองทันที เวลาที่ควรถึงนับจากเริ่มเกม เว้นว่างได้</div><button type="button" class="sr-p-add sr-p-done" data-p="done">✔ เสร็จแล้ว</button>'; drawing = false;
    }
    const read = () => {
      let ok = true;
      const list = [...box.querySelectorAll('[data-pt]')].map(r => { const t = r.querySelector('.sr-pt-time'), v = parse(t.value); t.classList.toggle('bad', v === null); if (v === null) ok = false; return { id: r.dataset.pt, name: r.querySelector('.sr-pt-name').value, goal: v || null }; });
      if (!ok) say(BADTIME); return ok ? list : null;
    };
    const done = (d) => { if (!d) say('ติดต่อโปรแกรมไม่ได้'); else if (d.error) { msg = d.error === 'too many games' ? 'Preset เต็มแล้ว ลบอันที่ไม่ใช้ก่อน' : LOCKED; draw(true); } return !!d && !d.error; };
    const send = (list, redraw) => list ? act({ action: 'splits', game: M.st.game.id, list }).then(d => { if (!done(d)) return false; say(''); if (redraw) draw(true); return true; }) : Promise.resolve(false);
    const disarm = () => { clearTimeout(sure); sure = 0; };
    const add = () => { const l = read(); if (l && l.length < 60) send(l.concat({ name: '', goal: null }), true).then(ok => { if (ok) [...box.querySelectorAll('.sr-pt-name')].pop()?.focus(); }); };
    const saveNew = () => { const name = $('.sr-p-new').value.trim(); if (!name) return $('.sr-p-new').focus(); if (!read()) return; act({ action: 'game_add', copy: true, name }).then(d => { naming = false; if (done(d)) { say(''); draw(true); } }); };
    box.addEventListener('change', (e) => {
      const t = e.target; if (drawing) return;
      if (t.classList.contains('sr-p-name')) act({ action: 'game_edit', name: t.value }).then(done);
      else if (t.classList.contains('sr-p-cat')) act({ action: 'game_edit', cat: t.value }).then(done);
      else if (t.closest('[data-pt]')) { const l = read(); if (t.classList.contains('sr-pt-time')) { const v = parse(t.value); if (v) t.value = fmt(v, v % 1000 ? 1 : 0); } send(l, false); }
    });
    box.addEventListener('keydown', (e) => {
      const t = e.target; if (t.tagName !== 'INPUT') return;
      if (e.key === 'Escape' && t.classList.contains('sr-p-new')) { e.preventDefault(); e.stopPropagation(); naming = false; return draw(true); }
      if (e.key !== 'Enter' || e.isComposing) return;
      e.preventDefault();
      const r = t.closest('[data-pt]');
      if (t.classList.contains('sr-p-new')) saveNew();
      else if (!r) t.blur();
      else if (t.classList.contains('sr-pt-name')) r.querySelector('.sr-pt-time').focus();
      else { const n = r.nextElementSibling; n && n.dataset.pt ? n.querySelector('.sr-pt-name').focus() : add(); }
    });
    box.addEventListener('click', (e) => {
      const b = e.target.closest('[data-p]'); if (!b || b.disabled) return;
      const k = b.dataset.p, r = b.closest('[data-pt]');
      if (r) { const l = read(); if (!l) return; const i = [...box.querySelectorAll('[data-pt]')].indexOf(r), [x] = l.splice(i, 1); if (k !== 'del') l.splice(i + (k === 'up' ? -1 : 1), 0, x); return void send(l, true); }
      if (k === 'drop' && !sure) { sure = setTimeout(() => { disarm(); draw(); }, 3000); return draw(true); }
      disarm();
      if (k === 'done') { if (read()) box.dispatchEvent(new Event('sr-done')); }
      else if (k === 'add') add();
      else if (k === 'save') saveNew();
      else if (k === 'name' || k === 'cancel') { naming = k === 'name'; draw(true); if (naming) $('.sr-p-new').select(); }
      else if (k === 'blank') act({ action: 'game_add' }).then(d => { if (done(d)) { say(''); draw(true); $('.sr-p-name').focus(); } });
      else if (k === 'drop') act({ action: 'game_del', id: M.st.game.id }).then(d => { if (done(d)) { say(''); draw(true); } });
    });
    let cur = M.st && M.st.cur;
    const sub = () => { if (!box.isConnected) return subs.delete(sub); if (box.hidden || !M.st) return; const other = cur !== M.st.cur; cur = M.st.cur; if (other) { naming = false; msg = ''; disarm(); } draw(other); };
    subs.add(sub); box._srDraw = draw;
    if (M.st) draw(true); else load().then(() => draw(true));
  }

  window.BP3Speedrun = { STYLES, TONE, M, set, load, act, opts, widget, tile, refresh, elapsed, view, fmt, fmtDelta, parse, keysPanel, pointsPanel, keyName, esc, subs, tickers, loop };
})();
