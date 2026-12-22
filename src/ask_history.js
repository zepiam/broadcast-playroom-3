/* Saved ASK poll results (ASK window, "saved results" tab). The main window saves one jpeg per finished poll
 * to <data>/log/ask/<date_time>/ (ask_live_panel.js); this tab lists them, opens an image or the folder,
 * and deletes a result (its folder and files are removed). Runs in whichever window holds the ASK tool. */
(() => {
  'use strict';
  if (window.askHistoryRender) return;
  const T = (s) => { try { return window.BP3I18N ? window.BP3I18N.t(s) : s; } catch (_) { return s; } };
  const esc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const CSS = `
.akh-wrap{padding:14px 18px;}
.akh-head{display:flex;align-items:center;gap:12px;margin-bottom:12px;}
.akh-intro{flex:1;margin:0;font-size:12.5px;color:#94a3b8;line-height:1.45;}
.akh-list{display:grid;gap:8px;}
.akh-empty{padding:28px 10px;text-align:center;color:#64748b;font-size:13px;}
.akh-row{display:flex;align-items:flex-start;gap:12px;padding:8px;border-radius:8px;background:#232428;border:1px solid rgba(255,255,255,.07);}
.akh-thumb{flex:none;width:112px;height:64px;border-radius:6px;object-fit:cover;object-position:top;background:#1e1f22;cursor:pointer;border:1px solid rgba(255,255,255,.08);}
.akh-info{flex:1;min-width:0;}
.akh-time{font-size:11.5px;color:#94a3b8;font-variant-numeric:tabular-nums;}
.akh-q{font-size:13px;font-weight:700;color:#f8fafc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin:2px 0;}
.akh-win{font-size:12px;color:#34d399;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.akh-win.none{color:#64748b;}
.akh-btns{flex:none;display:flex;gap:6px;}
.akh-btns .btn-del{color:#f87171;}
.akh-who{margin-top:5px;padding:2px 8px;font-size:11.5px;}
.akh-more{justify-self:center;margin-top:4px;}
.akhv{display:flex;flex-direction:column;gap:8px;}
.akhv-top{display:flex;align-items:center;gap:10px;}
.akhv-title{flex:1;min-width:0;}
.akhv-q{font-size:14px;font-weight:700;color:#f8fafc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.akhv-sub{font-size:11.5px;color:#94a3b8;font-variant-numeric:tabular-nums;}
.akhv-tools{display:flex;flex-wrap:wrap;align-items:center;gap:6px;}
.akhv-chips{flex:1;min-width:0;display:flex;flex-wrap:wrap;gap:6px;}
.akhv-chip{padding:3px 10px;border-radius:999px;border:1px solid rgba(255,255,255,.12);background:transparent;color:#cbd5e1;font-size:12px;cursor:pointer;font-variant-numeric:tabular-nums;max-width:220px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.akhv-chip:hover{border-color:rgba(255,255,255,.3);color:#f8fafc;}
.akhv-chip.on{background:#38bdf8;border-color:#38bdf8;color:#0b1220;font-weight:700;}
.akhv-search{margin-left:auto;width:200px;padding:5px 9px;border-radius:6px;border:1px solid rgba(255,255,255,.14);background:#1e1f22;color:#f8fafc;font-size:12.5px;}
.akhv-list{height:250px;overflow-y:auto;border-radius:8px;background:#232428;border:1px solid rgba(255,255,255,.07);contain:strict;}
.akhv-row{display:grid;grid-template-columns:56px minmax(0,1fr) 90px 44px;align-items:center;gap:8px;height:28px;padding:0 12px;font-size:12.5px;border-bottom:1px solid rgba(255,255,255,.04);}
.akhv-n{color:#64748b;font-variant-numeric:tabular-nums;text-align:right;}
.akhv-name{color:#f1f5f9;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.akhv-pf{color:#94a3b8;font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.akhv-c{justify-self:end;min-width:22px;text-align:center;border-radius:4px;background:rgba(0,0,0,.35);color:#f8fafc;font-weight:800;font-size:11.5px;}
.akhv-pager{display:flex;align-items:center;gap:8px;}
.akhv-info{flex:1;font-size:12px;color:#94a3b8;font-variant-numeric:tabular-nums;}
`;
  function ensureStyle() {
    if (document.getElementById('ask-history-style')) return;
    const st = document.createElement('style'); st.id = 'ask-history-style'; st.textContent = CSS; document.head.appendChild(st);
  }

  function rowHtml(it) {
    const id = esc(it.id);
    const when = esc(it.saved_at || String(it.id).replace('_', ' ').replace(/-(\d\d)-(\d\d)(_\d+)?$/, ':$1:$2'));
    const w = it.winner;
    const total = Number(it.total_votes) || 0;
    const win = w && (Number(w.votes) || 0) > 0
      ? `<div class="akh-win">${esc(T('ผู้ชนะ'))} ${esc(w.label)}. ${esc(w.text)} · ${esc(T(`${total} โหวต`))}</div>`
      : `<div class="akh-win none">${esc(T('ไม่มีคะแนนโหวต'))}</div>`;
    const img = it.has_image ? `<img class="akh-thumb" loading="lazy" alt="" src="/api/ask/history/image?id=${encodeURIComponent(it.id)}" onclick="askHistoryOpen('${id}')">` : '<div class="akh-thumb"></div>';
    const nv = Number(it.voter_count) || 0;
    const who = nv ? `<button type="button" class="btn-topbar-action akh-who" onclick="askHistoryVoters('${id}')">${esc(T(`รายชื่อผู้โหวต ${nv} คน`))}</button>` : '';
    return `<div class="akh-row" data-id="${id}">${img}<div class="akh-info"><div class="akh-time">${when}</div>`
      + `<div class="akh-q" title="${esc(it.question)}">${esc(it.question || '-')}</div>${win}${who}</div>`
      + `<div class="akh-btns">${it.has_image ? `<button type="button" class="btn-topbar-action" onclick="askHistoryOpen('${id}')">${esc(T('เปิดภาพ'))}</button>` : ''}`
      + `<button type="button" class="btn-topbar-action btn-del" onclick="askHistoryDelete('${id}')">${esc(T('ลบ'))}</button></div></div>`;
  }

  const PAGE_POLLS = 50;
  let polls = [], shown = 0;
  const byId = {};

  function listHtml() {
    const more = polls.length > shown ? `<button type="button" class="btn-topbar-action akh-more" onclick="askHistoryMore()">${esc(T(`แสดงเพิ่ม เหลืออีก ${polls.length - shown} รายการ`))}</button>` : '';
    return polls.slice(0, shown).map(rowHtml).join('') + more;
  }

  window.askHistoryRender = function () {
    const box = document.getElementById('askHistoryList');
    if (!box) return Promise.resolve();
    ensureStyle();
    showListView(true);
    return fetch('/api/ask/history', {cache: 'no-store'}).then((r) => r.json()).then((res) => {
      polls = (res && res.success && Array.isArray(res.items)) ? res.items : [];
      polls.forEach((it) => { byId[it.id] = it; });
      shown = Math.min(polls.length, Math.max(shown, PAGE_POLLS));
      box.innerHTML = polls.length ? listHtml() : `<div class="akh-empty">${esc(T('ยังไม่มีผลโหวตที่เก็บไว้'))}</div>`;
    }).catch(() => { box.innerHTML = `<div class="akh-empty">${esc(T('โหลดรายการไม่สำเร็จ'))}</div>`; });
  };

  window.askHistoryMore = function () {
    const box = document.getElementById('askHistoryList'); if (!box) return;
    shown = Math.min(polls.length, shown + PAGE_POLLS); box.innerHTML = listHtml();
  };

  /* ---- voter page: 100 names at a time from the backend, filter by choice, search by name ---- */
  const PAGE = 100;
  const V = {id: '', choice: '', q: '', offset: 0, token: 0, timer: 0};

  function showListView(on) {
    const wrap = document.querySelector('#paneAskTab3 .akh-wrap'); if (!wrap) return null;
    wrap.querySelector('.akh-head').style.display = on ? '' : 'none';
    document.getElementById('askHistoryList').style.display = on ? '' : 'none';
    let v = document.getElementById('askHistoryVoters');
    if (!on && !v) { v = document.createElement('div'); v.id = 'askHistoryVoters'; v.className = 'akhv'; wrap.appendChild(v); }
    if (v) { v.style.display = on ? 'none' : ''; if (on) v.innerHTML = ''; }
    return v;
  }

  window.askHistoryBack = function () { V.token++; clearTimeout(V.timer); showListView(true); };

  window.askHistoryVoters = function (id) {
    ensureStyle();
    const it = byId[id] || {id};
    Object.assign(V, {id, choice: '', q: '', offset: 0});
    const v = showListView(false); if (!v) return Promise.resolve();
    v.innerHTML = `<div class="akhv-top"><button type="button" class="btn-topbar-action" onclick="askHistoryBack()">← ${esc(T('กลับ'))}</button>`
      + `<div class="akhv-title"><div class="akhv-q" title="${esc(it.question)}">${esc(it.question || '-')}</div><div class="akhv-sub">${esc(it.saved_at || '')}</div></div>`
      + `<button type="button" class="btn-topbar-action" onclick="askHistoryOpen('${esc(id)}','voters')">${esc(T('เปิดไฟล์รายชื่อ'))}</button></div>`
      + `<div class="akhv-tools"><div class="akhv-chips"></div><input type="search" class="akhv-search" placeholder="${esc(T('ค้นหาชื่อ'))}" aria-label="${esc(T('ค้นหาชื่อ'))}"></div>`
      + '<div class="akhv-list" role="list"></div>'
      + `<div class="akhv-pager"><span class="akhv-info"></span><button type="button" class="btn-topbar-action akhv-prev">‹ ${esc(T('ก่อนหน้า'))}</button><button type="button" class="btn-topbar-action akhv-next">${esc(T('ถัดไป'))} ›</button></div>`;
    v.querySelector('.akhv-search').addEventListener('input', (e) => {
      clearTimeout(V.timer);
      V.timer = setTimeout(() => { V.q = e.target.value; V.offset = 0; loadVoters(); }, 250);
    });
    v.querySelector('.akhv-prev').onclick = () => { V.offset = Math.max(0, V.offset - PAGE); loadVoters(); };
    v.querySelector('.akhv-next').onclick = () => { V.offset += PAGE; loadVoters(); };
    return loadVoters();
  };

  function loadVoters() {
    const v = document.getElementById('askHistoryVoters'); if (!v) return Promise.resolve();
    const token = ++V.token;
    const qs = new URLSearchParams({id: V.id, choice: V.choice, q: V.q, offset: String(V.offset), limit: String(PAGE)});
    return fetch('/api/ask/history/voters?' + qs, {cache: 'no-store'}).then((r) => r.json()).then((res) => {
      if (token !== V.token || !res || !res.success) return;
      const it = byId[V.id] || {};
      const choices = Array.isArray(it.choices) ? it.choices : [];
      const chip = (val, text, n) => `<button type="button" class="akhv-chip${V.choice === val ? ' on' : ''}" data-c="${esc(val)}" title="${esc(text)}">${esc(text)} · ${n}</button>`;
      const chips = v.querySelector('.akhv-chips');
      chips.innerHTML = chip('', T('ทั้งหมด'), res.total) + choices.filter((c) => res.counts[c.label]).map((c) => chip(c.label, `${c.label}. ${c.text}`, res.counts[c.label])).join('');
      chips.querySelectorAll('.akhv-chip').forEach((b) => { b.onclick = () => { V.choice = b.dataset.c; V.offset = 0; loadVoters(); }; });
      const list = v.querySelector('.akhv-list');
      list.innerHTML = res.items.length
        ? res.items.map((x) => `<div class="akhv-row" role="listitem"><span class="akhv-n">${x.n}</span><span class="akhv-name" title="${esc(x.name)}">${esc(x.name)}</span><span class="akhv-pf">${esc(x.platform)}</span><span class="akhv-c">${esc(x.choice)}</span></div>`).join('')
        : `<div class="akh-empty">${esc(T('ไม่พบชื่อนี้'))}</div>`;
      list.scrollTop = 0;
      const from = res.matched ? res.offset + 1 : 0, to = res.offset + res.items.length;
      v.querySelector('.akhv-info').textContent = T(`${from}-${to} จาก ${res.matched} คน`);
      v.querySelector('.akhv-prev').disabled = res.offset <= 0;
      v.querySelector('.akhv-next').disabled = to >= res.matched;
    }).catch(() => {});
  }

  const post = (url, body) => fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})}).then((r) => r.json());

  window.askHistoryOpen = function (id, what) {
    return post('/api/ask/history/open', id ? {id, what: what || 'image'} : {}).then((res) => {
      if (!res || !res.success) { try { window.showToast && window.showToast('⚠️ ' + T('เปิดไฟล์ไม่สำเร็จ')); } catch (_) {} }
      return res;
    }).catch(() => null);
  };

  window.askHistoryDelete = async function (id) {
    if (!id) return null;
    if (!await BP3Dialog.confirm(T('ลบผลโหวตนี้ออกจากเครื่องเลยไหม? ลบแล้วกู้คืนไม่ได้'), { ok: 'ลบ', danger: true })) return null;
    return post('/api/ask/history/delete', {id}).then((res) => {
      if (!res || !res.success) { try { window.showToast && window.showToast('⚠️ ' + T('ลบไม่สำเร็จ')); } catch (_) {} }
      return window.askHistoryRender().then(() => res);
    }).catch(() => null);
  };

  // a new result was saved (main window): refresh this list, and the ASK pop-out's list if it is open
  window.addEventListener('bp3:ask-history-changed', () => {
    const pane = document.getElementById('paneAskTab3');
    if (pane && pane.style.display !== 'none') window.askHistoryRender();
    try {
      const pop = window._popoutWindows && window._popoutWindows.ask;
      if (pop && pop !== window && !pop.closed && pop.askHistoryRender) {
        const pp = pop.document.getElementById('paneAskTab3');
        if (pp && pp.style.display !== 'none') pop.askHistoryRender();
      }
    } catch (_) {}
  });
})();
