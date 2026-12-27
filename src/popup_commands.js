/* Chat commands shown by Popup Info (merged with Replie). The list lives with the Replie commands
   (window._replieCommands, bp3_replie_commands); a command made here carries a `pi` part, older ones stay as they were.
   Used by the Popup Info settings (tab "คำสั่งแชท") and by the Replie window. */
(() => {
  'use strict';
  const KEY = 'bp3_replie_commands';
  const all = () => window._replieCommands || (window._replieCommands = {});
  const PI = () => window.BP3PopupInfo;
  const clamp = (v, d, lo, hi) => { const n = Number(v); return v !== '' && v != null && Number.isFinite(n) ? Math.min(hi, Math.max(lo, n)) : d; };
  let timer = 0, dirty = false;
  function flush() { clearTimeout(timer); timer = 0; if (!dirty) return; dirty = false; try { localStorage.setItem(KEY, JSON.stringify(all())); } catch (_) {} window.renderReplieCommands?.(); }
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
  // an old Replie command becomes a Popup Info command; what it was is kept so it can go back
  function convert(name) {
    const r = all()[name]; if (!r || r.pi) return;
    const old = r.legacyPayload, t = (old && old.ticker) || {}, i = (old && old.image) || {};
    let s = {}; try { s = JSON.parse(localStorage.getItem('bp3_replie_settings')) || {}; } catch (_) {}
    const text = old ? (t.enabled ? t.text || '' : '') : r.text || '', img = old ? (i.enabled ? i.image_url || '' : '') : r.imageUrl || '';
    r.before = { text: r.text, imageUrl: r.imageUrl, duration: r.duration, legacyPayload: old }; delete r.legacyPayload;
    r.pi = { kind: text && img ? 'both' : img ? 'image' : 'text', label: old && t.enabled ? t.title || '' : '', text, style: '', img,
      x: clamp(old ? i.pos_x : s.pos_x, 50, 0, 100), y: clamp(old ? i.pos_y : s.pos_y, 50, 0, 100), size: 40, dur: clamp(old ? old.duration_sec : r.duration, 10, 3, 120) };
    mirror(r); save(true);
  }
  function revert(name) {
    const r = all()[name]; if (!r || !r.before) return;
    const b = r.before; delete r.pi; delete r.before;
    for (const k of ['text', 'imageUrl', 'duration', 'legacyPayload']) if (b[k] === undefined) delete r[k]; else r[k] = b[k];
    save(true);
  }
  const kindName = (r) => !r.pi ? 'แบบเดิม' : r.pi.kind === 'image' ? 'รูปภาพ' : r.pi.kind === 'both' ? 'ข้อความและรูป' : 'แถบข้อความ';

  function bodyHtml(name, r, o) {
    const P = PI(), esc = P.esc;
    if (!r.pi) return `<div class="pi-hint">คำสั่งนี้ทำไว้ใน Replie เดิม แสดงแบบเดิมทุกอย่างจนกว่าจะเปลี่ยน</div>
      <div class="pc-del-row" style="padding:0"><button type="button" class="pc-btn" data-pc="old">✏️ แก้ไข</button><button type="button" class="pc-btn" data-pc="convert">เปลี่ยนเป็น Popup Info</button></div>`;
    const p = r.pi, own = P.styles.some(s => s[0] === p.style), cur = own ? p.style : o.style;
    const pages = Math.ceil(P.styles.length / 10), page = Math.max(0, Math.floor(P.styles.findIndex(s => s[0] === cur) / 10)), now = new Date();
    const dur = clamp(p.dur, 10, 3, 120), cool = clamp(r.cooldown, 0, 0, 300);
    return `<div class="pc-lab">คำสั่งที่ผู้ชมพิมพ์</div><input type="text" class="cwc-input pc-in" data-pc-f="name" value="${esc(name)}" maxlength="40" spellcheck="false" aria-label="คำสั่งที่ผู้ชมพิมพ์"><div class="pc-err" role="alert"></div>
      ${P.kindHtml(p.kind || 'text')}
      <div class="pc-text">
        <div class="pc-lab">ป้ายและข้อความ</div>
        <input type="text" class="cwc-input pc-in" data-pc-f="label" value="${esc(p.label)}" placeholder="ป้าย" maxlength="24">
        <textarea class="cwc-input pc-in" data-pc-f="text" rows="2" placeholder="พิมพ์ข้อความที่จะขึ้นจอ">${esc(p.text)}</textarea>
        <div class="comp-field-row"><span class="comp-field-label">ใช้ธีมเดียวกับ Popup Info</span><label class="cwc-switch"><input type="checkbox" data-pc-f="same" ${own ? '' : 'checked'}><span class="cwc-switch-slider"></span></label></div>
        <div class="pc-themes" ${own ? '' : 'hidden'}>
          <div class="pc-lab">ธีมของคำสั่งนี้</div>
          <div class="pi-style-grid">${P.styles.map(([id, n], i) => P.tile({ ...o, labelMode: 'text', style: cur }, id, n, i, page, now)).join('')}</div>
          <div class="pi-pager">${Array.from({ length: pages }, (_, i) => `<button type="button" class="pi-page-btn${i === page ? ' active' : ''}" data-pi-goto="${i}">${i + 1}</button>`).join('')}</div>
        </div>
      </div>
      ${P.picFields(p)}
      <div class="comp-field-row"><span class="comp-field-label">แสดงนาน</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" data-pc-f="dur" min="3" max="120" value="${dur}" aria-label="แสดงนาน"><span class="cwc-slider-val">${dur} วิ</span></div></div>
      <div class="comp-field-row"><span class="comp-field-label">กันสแปม</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" data-pc-f="cooldown" min="0" max="300" step="5" value="${cool}" aria-label="กันสแปม"><span class="cwc-slider-val">${cool} วิ</span></div></div>
      ${r.before ? '<button type="button" class="pc-btn" data-pc="revert" style="width:100%;margin-top:8px">กลับไปใช้แบบเดิม</button>' : ''}`;
  }

  // ctl: {name, open, del, opts(), redraw()}; one card, used in the list and alone in the Replie window
  function cardOf(d, name, ctl) {
    const r = all()[name], esc = PI().esc, card = d.createElement('div');
    const draw = () => {
      const open = ctl.isOpen(name), del = ctl.del === name;
      card.className = 'pc-card' + (open ? ' open' : '') + (r.enabled === false ? ' off' : ''); card.dataset.cmd = name;
      if (r.pi) card.dataset.kind = r.pi.kind || 'text'; else delete card.dataset.kind;
      card.innerHTML = `<div class="pc-head"><label class="cwc-switch" title="เปิดใช้คำสั่งนี้"><input type="checkbox" data-pc="on" ${r.enabled === false ? '' : 'checked'}><span class="cwc-switch-slider"></span></label>
        <button type="button" class="pc-title" data-pc="toggle" aria-expanded="${open}"><span class="pc-name" translate="no">${esc(name)}</span><span class="pc-kind">${kindName(r)}</span></button>
        <button type="button" class="pi-btn" data-pc="test" title="ขึ้นจอทดสอบ">▶</button><button type="button" class="pi-btn danger" data-pc="del" title="ลบคำสั่งนี้">🗑</button></div>
        ${del ? '<div class="pc-del-row"><button type="button" class="pc-btn danger" data-pc="yes">ยืนยันลบ</button><button type="button" class="pc-btn" data-pc="no">ไม่ลบ</button></div>' : ''}
        ${open ? `<div class="pc-body">${bodyHtml(name, r, ctl.opts())}</div>` : ''}`;
      bind(open);
    };
    const on = (act, fn) => card.querySelector(`[data-pc="${act}"]`)?.addEventListener('click', fn);
    function bind(open) {
      card.querySelector('[data-pc="on"]').addEventListener('change', (e) => { r.enabled = e.target.checked; all()[name] = r; card.classList.toggle('off', !r.enabled); save(true); });
      on('toggle', () => ctl.toggle(name)); on('del', () => { ctl.del = ctl.del === name ? null : name; draw(); });
      on('no', () => { ctl.del = null; draw(); }); on('yes', () => { ctl.del = null; delete all()[name]; save(true); ctl.gone(name); });
      on('test', () => { flush(); window.demoReplieAction?.(name, r.text, r.emotion); });
      on('old', () => window.editReplieCommandClassic(name)); on('convert', () => { convert(name); draw(); }); on('revert', () => { revert(name); draw(); });
      if (!open || !r.pi) return;
      const p = r.pi, changed = () => { all()[name] = r; mirror(r); save(); };   // the list may have been read again from another window
      card.querySelectorAll('[data-pc-f]').forEach(inp => {
        const f = inp.dataset.pcF;
        if (f === 'name') { inp.addEventListener('change', () => rename(inp)); inp.addEventListener('input', () => { card.querySelector('.pc-err').textContent = ''; }); return; }
        inp.addEventListener(f === 'same' ? 'change' : 'input', () => {
          if (f === 'same') { p.style = inp.checked ? '' : (card.querySelector('.pi-style-tile.active')?.dataset.piStyle || ctl.opts().style); card.querySelector('.pc-themes').hidden = inp.checked; }
          else if (f === 'dur' || f === 'cooldown') { (f === 'dur' ? p : r)[f] = Number(inp.value); inp.nextElementSibling.textContent = inp.value + ' วิ'; }
          else p[f] = inp.value;
          changed();
        });
      });
      card.querySelectorAll('[data-pi-kind]').forEach(b => b.addEventListener('click', () => {
        p.kind = b.dataset.piKind; card.dataset.kind = p.kind; card.querySelector('.pc-kind').textContent = kindName(r);
        card.querySelectorAll('[data-pi-kind]').forEach(x => { x.classList.toggle('active', x === b); x.setAttribute('aria-pressed', String(x === b)); });
        changed();
      }));
      card.querySelectorAll('[data-pi-style]').forEach(b => b.addEventListener('click', () => { p.style = b.dataset.piStyle; card.querySelectorAll('.pi-style-tile').forEach(x => x.classList.toggle('active', x === b)); changed(); }));
      card.querySelectorAll('[data-pi-goto]').forEach(b => b.addEventListener('click', () => {
        card.querySelectorAll('.pi-style-tile').forEach(x => { x.style.display = x.dataset.piPage === b.dataset.piGoto ? '' : 'none'; });
        card.querySelectorAll('.pi-page-btn').forEach(x => x.classList.toggle('active', x === b));
      }));
      PI().bindPic(card, () => p, changed, () => 'cmd:' + name);
    }
    function rename(inp) {
      const next = inp.value.trim().toLowerCase(), err = card.querySelector('.pc-err');
      if (next === name.toLowerCase()) { inp.value = name; err.textContent = ''; return; }
      const why = !next ? 'กรุณาใส่คำสั่ง เช่น !กฎ' : /\s/.test(next) ? 'คำสั่งต้องไม่มีเว้นวรรค' : Object.keys(all()).some(k => k !== name && k.toLowerCase() === next) ? 'มีคำสั่งนี้อยู่แล้ว กรุณาใช้ชื่ออื่น' : '';
      if (why) { err.textContent = why; return; }
      const list = Object.entries(all()); for (const k of Object.keys(all())) delete all()[k];
      for (const [k, v] of list) all()[k === name ? next : k] = v;   // keeps its place in the list
      ctl.renamed?.(name, next); name = next;
      card.dataset.cmd = name; card.querySelector('.pc-name').textContent = name; inp.value = name; save(true);
    }
    draw(); return card;
  }

  let openName = null, listBox = null, listOpts = null;
  function mount(box, opts) {
    if (!box) return;
    listBox = box; listOpts = opts; const d = box.ownerDocument;
    const ctl = { del: null, opts, isOpen: (n) => n === openName, toggle: (n) => { openName = openName === n ? null : n; render(); }, gone: render, renamed: (a, b) => { if (openName === a) openName = b; } };
    function render() {
      const top = d.createElement('div'); top.className = 'pi-hint'; top.style.marginBottom = '8px'; top.textContent = 'ขึ้นจอเมื่อมีคนพิมพ์คำสั่งในแชท กด ▶ เพื่อขึ้นจอทดสอบทันที';
      const add = d.createElement('button'); add.type = 'button'; add.className = 'pi-add'; add.id = 'pcAdd'; add.textContent = '➕ เพิ่มคำสั่ง';
      add.addEventListener('click', () => { openName = create(); render(); const i = box.querySelector('.pc-card.open [data-pc-f="name"]'); i?.focus(); i?.select(); });
      box.replaceChildren(top, ...Object.keys(all()).map(n => cardOf(d, n, ctl)), add);
    }
    render();
  }
  // the Replie window: the same card alone in a dialog
  function edit(name) {
    const d = getToolDocument('replie'), isNew = !name; if (isNew) name = create();
    const dlg = d.createElement('dialog'); dlg.className = 'pc-dlg'; dlg.id = 'popupCommandDialog';
    const head = d.createElement('div'); head.className = 'pc-dlg-head';
    const title = d.createElement('span'); title.textContent = isNew ? 'สร้างคำสั่งใหม่' : 'แก้ไขคำสั่ง';
    const close = d.createElement('button'); close.type = 'button'; close.className = 'pc-btn'; close.style.flex = '0 0 auto'; close.textContent = 'เสร็จแล้ว'; close.onclick = () => dlg.close();
    head.append(title, close); dlg.append(head);
    const ctl = { del: null, opts: () => ({ style: 'pop', labelMode: 'text', clock: 'time', lang: 'th', font: 'Kanit' }), isOpen: () => true, toggle() {}, gone: () => dlg.close(), renamed: (a, b) => { name = b; } };
    dlg.append(cardOf(d, name, ctl)); d.body.append(dlg);
    dlg.addEventListener('close', () => {
      flush(); const r = all()[name];
      if (isNew && r && r.pi && !String(r.pi.text).trim() && !r.pi.img) { delete all()[name]; save(true); }   // nothing was put in it
      dlg.remove();
    });
    dlg.showModal(); if (isNew) { const i = dlg.querySelector('[data-pc-f="name"]'); i.focus(); i.select(); }
  }
  // changed in another window: show it here too, unless something is being typed
  window.addEventListener('storage', (e) => {
    if (e.key !== KEY || dirty) return;
    setTimeout(() => { if (listBox && listBox.isConnected && !listBox.contains(listBox.ownerDocument.activeElement)) mount(listBox, listOpts); }, 0);
  });
  window.BP3PopupCommands = { mount, edit, kindName };
})();
