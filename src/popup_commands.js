/* Chat commands shown by Popup Info (Replie moved in here). The list is window._replieCommands, saved as bp3_replie_commands;
   what goes on screen is in each command's `pi` part. Commands from before the move are changed over by themselves, once.
   Used by the Popup Info settings, tab "คำสั่งแชท": the same cards as the timed messages, in the Composer and in the window
   behind the rail button. The bar style, label, clock and way of showing are the widget's own, shared with the timed messages. */
(() => {
  'use strict';
  const KEY = 'bp3_replie_commands';
  const all = () => window._replieCommands || (window._replieCommands = {});
  const PI = () => window.BP3PopupInfo;
  const clamp = (v, d, lo, hi) => { const n = Number(v); return v !== '' && v != null && Number.isFinite(n) ? Math.min(hi, Math.max(lo, n)) : d; };
  let timer = 0, dirty = false;
  function flush() { clearTimeout(timer); timer = 0; if (!dirty) return; dirty = false; try { localStorage.setItem(KEY, JSON.stringify(all())); } catch (_) {} }
  function save(now) { dirty = true; clearTimeout(timer); if (now) flush(); else timer = setTimeout(flush, 250); }
  window.addEventListener('pagehide', flush);
  // the plain fields follow, for lists and for anything that reads a command the old way
  function mirror(rule) { const p = rule.pi; rule.text = p.kind === 'image' ? '' : p.text; rule.imageUrl = p.kind === 'text' ? '' : p.img || ''; rule.duration = p.dur; }
  function freshName() { const w = window.BP3I18N && BP3I18N.lang === 'en' ? '!command' : '!คำสั่ง'; let n = 1; while (all()[w + n]) n++; return w + n; }
  function create() {
    const name = freshName();
    all()[name] = { enabled: true, cooldown: 10, pi: { kind: 'text', label: '', text: '', style: '', dur: 10 } };
    mirror(all()[name]); save(true); return name;
  }
  // a command from before the move: its text, picture, place, time and animations carry over; what it was is kept in `before`
  const PLACE = { 'top-left': [5, 10], top: [50, 10], 'top-right': [95, 10], left: [5, 50], center: [50, 50], right: [95, 50], 'bottom-left': [5, 90], bottom: [50, 90], 'bottom-right': [95, 90] };
  const ANIM_IN = { fade: 'fade', 'slide-up': 'slide-up', 'slide-down': 'slide-down', 'slide-left': 'slide-right', 'slide-right': 'slide-left', zoom: 'zoom', bounce: 'pop' };   // Replie named the side it came from
  const ANIM_OUT = { fade: 'fade', 'slide-up': 'slide-up', 'slide-down': 'slide-down', 'slide-left': 'slide-left', 'slide-right': 'slide-right', zoom: 'zoom' };
  function convert(r, s) {
    const old = r.legacyPayload, t = (old && old.ticker) || {}, i = (old && old.image) || {}, at = PLACE[s.anchor] || PLACE['bottom-right'];
    const img = old ? (i.enabled ? i.image_url || '' : '') : r.imageUrl || '', around = img ? [i.top_text, i.bottom_text].filter(Boolean).join(' ') : '';
    const text = (old ? (t.enabled ? t.text || '' : '') : r.text || '') || around;
    r.before = { text: r.text, imageUrl: r.imageUrl, duration: r.duration, legacyPayload: old }; delete r.legacyPayload;
    r.pi = { kind: text && img ? 'both' : img ? 'image' : 'text', label: old && t.enabled ? t.title || '' : '', text, style: '', img,
      x: clamp(old ? i.pos_x : s.pos_x, old ? 85 : at[0], 0, 100), y: clamp(old ? i.pos_y : s.pos_y, old ? 50 : at[1], 0, 100),
      size: clamp(40 * (old ? clamp(i.scale, 1, .3, 3) : clamp(s.scale, 100, 30, 300) / 100), 40, 10, 100),
      picIn: ANIM_IN[i.anim_in] || 'slide-left', picOut: ANIM_OUT[i.anim_out] || 'slide-right',
      dur: (old ? old.is_loop : s.isLoop) ? 120 : clamp(old ? old.duration_sec || r.before.duration : s.duration, old ? 8 : 4, 3, 120) };   // "stay until closed" becomes the longest time
    mirror(r);
  }
  function upgrade() {
    const old = Object.values(all()).filter(r => r && typeof r === 'object' && !r.pi); if (!old.length) return;
    let s = {}; try { s = JSON.parse(localStorage.getItem('bp3_replie_settings')) || {}; } catch (_) {}
    old.forEach(r => convert(r, s)); save(true);
  }

  /** Puts a command on screen. ▶ and the Dock go up at once; chat waits in line. */
  window.demoReplieAction = function (cmd, text, emotion, opts) {
    const r = all()[cmd]; if (!r) return; if (!r.pi) upgrade();
    window.BP3_BUS?.emit('REPLIE_ACTION', { cmd, text: r.text || '', pi: r.pi, duration: clamp(r.pi.dur, 10, 3, 120), isLoop: false, test: !(opts && opts.chat), uid: Date.now() + '-' + Math.random().toString(36).slice(2, 8) });
  };
  /** A changed setting: the first command with a text plays on the Composer canvas. */
  function preview() {
    const has = Object.entries(all()).filter(([, r]) => r.pi && r.pi.kind !== 'image' && String(r.pi.text || '').trim()), it = has.find(([, r]) => r.enabled !== false) || has[0];
    if (it) PI().command({ cmd: it[0], pi: { ...it[1].pi, kind: 'text' }, duration: Math.min(12, clamp(it[1].pi.dur, 10, 3, 120)) });
  }

  // one card, laid out like a timed message; ctl: {del, opts(), gone(), renamed()}
  function cardOf(d, name, ctl) {
    const P = PI(), esc = P.esc, r = all()[name], p = r.pi, card = d.createElement('div');
    const own = () => P.styles.some(s => s[0] === p.style), cool = clamp(r.cooldown, 0, 0, 300), dur = clamp(p.dur, 10, 3, 120);
    const time = (f, label, v, lo, hi) => `<span class="pi-every">${label} <input type="number" class="cwc-input pi-in-every" data-pc-f="${f}" value="${v}" min="${lo}" max="${hi}" aria-label="${label}"> วิ</span>`;
    card.className = 'pi-msg-card pc-card' + (r.enabled === false ? ' off' : ''); card.dataset.cmd = name; card.dataset.kind = p.kind || 'text';
    card.innerHTML = `<div class="pi-msg-top">
        <label class="cwc-switch" title="เปิดใช้คำสั่งนี้"><input type="checkbox" data-pc="on" ${r.enabled === false ? '' : 'checked'}><span class="cwc-switch-slider"></span></label>
        <input type="text" class="cwc-input pi-in-label pc-name" data-pc-f="name" value="${esc(name)}" maxlength="40" spellcheck="false" title="คำสั่งที่ผู้ชมพิมพ์" aria-label="คำสั่งที่ผู้ชมพิมพ์">
        <input type="text" class="cwc-input pi-in-label" data-pc-f="label" value="${esc(p.label)}" placeholder="ป้าย" maxlength="24">
        <button type="button" class="pi-btn" data-pc="test" title="ขึ้นจอทดสอบ">▶</button>
        <button type="button" class="pi-btn danger" data-pc="del" title="ลบคำสั่งนี้">🗑</button>
      </div>
      <div class="pc-err" role="alert"></div>
      <div class="pc-del-row" hidden><button type="button" class="pc-btn danger" data-pc="yes">ยืนยันลบ</button><button type="button" class="pc-btn" data-pc="no">ไม่ลบ</button></div>
      <div class="pc-times">${time('dur', 'แสดงนาน', dur, 3, 120)}${time('cooldown', 'กันสแปม', cool, 0, 300)}</div>
      <textarea class="cwc-input pi-in-text" data-pc-f="text" rows="2" placeholder="พิมพ์ข้อความที่จะขึ้นจอ">${esc(p.text)}</textarea>
      ${P.kindHtml(p.kind || 'text')}
      <div class="pc-text">
        <div class="comp-field-row"><span class="comp-field-label">ใช้ธีมเดียวกับ Popup Info</span><label class="cwc-switch"><input type="checkbox" data-pc-f="same" ${own() ? '' : 'checked'}><span class="cwc-switch-slider"></span></label></div>
        <div class="pc-themes" hidden></div>
      </div>
      ${P.picFields(p)}`;
    const q = (sel) => card.querySelector(sel), on = (act, fn) => q(`[data-pc="${act}"]`).addEventListener('click', fn);
    const changed = () => { all()[name] = r; mirror(r); save(); };   // the list may have been read again from another window
    // the theme tiles are drawn only for a command with a theme of its own: fifty of them in every card would be slow
    function themes() {
      const box = q('.pc-themes'); box.hidden = !own(); box.replaceChildren(); if (!own()) return;
      const o = ctl.opts(), now = new Date(), pages = Math.ceil(P.styles.length / 10), page = Math.floor(P.styles.findIndex(s => s[0] === p.style) / 10);
      box.innerHTML = `<div class="pc-lab">ธีมของคำสั่งนี้</div>
        <div class="pi-style-grid">${P.styles.map(([id, n], i) => P.tile({ ...o, labelMode: 'text', style: p.style }, id, n, i, page, now)).join('')}</div>
        <div class="pi-pager">${Array.from({ length: pages }, (_, i) => `<button type="button" class="pi-page-btn${i === page ? ' active' : ''}" data-pi-goto="${i}">${i + 1}</button>`).join('')}</div>`;
      box.querySelectorAll('[data-pi-style]').forEach(b => b.addEventListener('click', () => { p.style = b.dataset.piStyle; box.querySelectorAll('.pi-style-tile').forEach(x => x.classList.toggle('active', x === b)); changed(); }));
      box.querySelectorAll('[data-pi-goto]').forEach(b => b.addEventListener('click', () => {
        box.querySelectorAll('.pi-style-tile').forEach(x => { x.style.display = x.dataset.piPage === b.dataset.piGoto ? '' : 'none'; });
        box.querySelectorAll('.pi-page-btn').forEach(x => x.classList.toggle('active', x === b));
      }));
    }
    const ask = (yes) => { ctl.del = yes ? name : null; q('.pc-del-row').hidden = !yes; };
    q('[data-pc="on"]').addEventListener('change', (e) => { r.enabled = e.target.checked; card.classList.toggle('off', !r.enabled); all()[name] = r; save(true); });
    on('test', () => { flush(); window.demoReplieAction(name); });
    on('del', () => ask(ctl.del !== name)); on('no', () => ask(false));
    on('yes', () => { ctl.del = null; delete all()[name]; save(true); ctl.gone(); });
    card.querySelectorAll('[data-pc-f]').forEach(inp => {
      const f = inp.dataset.pcF;
      if (f === 'name') { inp.addEventListener('change', () => rename(inp)); inp.addEventListener('input', () => { q('.pc-err').textContent = ''; }); return; }
      if (f === 'dur' || f === 'cooldown') {
        const lo = Number(inp.min), hi = Number(inp.max), o = f === 'dur' ? p : r;
        inp.addEventListener('input', () => { const n = Math.round(Number(inp.value)); if (inp.value === '' || !(n >= lo && n <= hi)) return; o[f] = n; changed(); });
        inp.addEventListener('change', () => { const n = Math.round(clamp(inp.value, o[f] ?? lo, lo, hi)); inp.value = n; o[f] = n; changed(); });
        return;
      }
      inp.addEventListener(f === 'same' ? 'change' : 'input', () => {
        if (f === 'same') { p.style = inp.checked ? '' : ctl.opts().style; themes(); } else p[f] = inp.value;
        changed();
      });
    });
    card.querySelectorAll('[data-pi-kind]').forEach(b => b.addEventListener('click', () => {
      p.kind = b.dataset.piKind; card.dataset.kind = p.kind;
      card.querySelectorAll('[data-pi-kind]').forEach(x => { x.classList.toggle('active', x === b); x.setAttribute('aria-pressed', String(x === b)); });
      changed();
    }));
    P.bindPic(card, () => p, changed, () => 'cmd:' + name);
    function rename(inp) {
      const next = inp.value.trim().toLowerCase(), err = q('.pc-err');
      if (next === name.toLowerCase()) { inp.value = name; err.textContent = ''; return; }
      const why = !next ? 'กรุณาใส่คำสั่ง เช่น !กฎ' : /\s/.test(next) ? 'คำสั่งต้องไม่มีเว้นวรรค' : Object.keys(all()).some(k => k !== name && k.toLowerCase() === next) ? 'มีคำสั่งนี้อยู่แล้ว กรุณาใช้ชื่ออื่น' : '';
      if (why) { err.textContent = why; return; }
      const list = Object.entries(all()); for (const k of Object.keys(all())) delete all()[k];
      for (const [k, v] of list) all()[k === name ? next : k] = v;   // keeps its place in the list
      if (ctl.del === name) ctl.del = next;
      name = next; card.dataset.cmd = name; inp.value = name; save(true);
    }
    themes(); if (ctl.del === name) ask(true);
    return card;
  }

  let listBox = null, listOpts = null;
  function mount(box, opts) {
    if (!box) return;
    upgrade(); listBox = box; listOpts = opts; const d = box.ownerDocument, ctl = { del: null, opts, gone: render };
    function render() {
      const top = d.createElement('div'); top.className = 'pi-hint'; top.textContent = 'ขึ้นจอเมื่อมีคนพิมพ์คำสั่งในแชท กด ▶ เพื่อขึ้นจอทดสอบทันที';
      const add = d.createElement('button'); add.type = 'button'; add.className = 'pi-add'; add.id = 'pcAdd'; add.textContent = '➕ เพิ่มคำสั่ง';
      add.addEventListener('click', () => { create(); render(); const i = [...box.querySelectorAll('.pc-name')].pop(); i?.focus(); i?.select(); });
      box.replaceChildren(top, ...Object.keys(all()).map(n => cardOf(d, n, ctl)), add);
    }
    render();
  }
  const refresh = () => { if (listBox && listBox.isConnected) mount(listBox, listOpts); };
  // changed in another window: show it here too, unless something is being typed
  window.addEventListener('storage', (e) => {
    if (e.key !== KEY || dirty) return;
    setTimeout(() => { if (!(listBox && listBox.querySelector('.pi-grab.busy')) && !(document.hasFocus() && listBox && listBox.contains(document.activeElement))) refresh(); }, 0);   // a window in the background keeps a focused field, nobody types there
  });
  window.BP3PopupCommands = { mount, refresh, upgrade, preview };
  upgrade();
})();
