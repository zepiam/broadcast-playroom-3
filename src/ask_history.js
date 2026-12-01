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
.akh-row{display:flex;align-items:center;gap:12px;padding:8px;border-radius:8px;background:#232428;border:1px solid rgba(255,255,255,.07);}
.akh-thumb{flex:none;width:112px;height:64px;border-radius:6px;object-fit:cover;object-position:top;background:#1e1f22;cursor:pointer;border:1px solid rgba(255,255,255,.08);}
.akh-info{flex:1;min-width:0;}
.akh-time{font-size:11.5px;color:#94a3b8;font-variant-numeric:tabular-nums;}
.akh-q{font-size:13px;font-weight:700;color:#f8fafc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin:2px 0;}
.akh-win{font-size:12px;color:#34d399;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.akh-win.none{color:#64748b;}
.akh-btns{flex:none;display:flex;gap:6px;}
.akh-btns .btn-del{color:#f87171;}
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
    return `<div class="akh-row" data-id="${id}">${img}<div class="akh-info"><div class="akh-time">${when}</div>`
      + `<div class="akh-q" title="${esc(it.question)}">${esc(it.question || '-')}</div>${win}</div>`
      + `<div class="akh-btns">${it.has_image ? `<button type="button" class="btn-topbar-action" onclick="askHistoryOpen('${id}')">${esc(T('เปิดภาพ'))}</button>` : ''}`
      + `<button type="button" class="btn-topbar-action btn-del" onclick="askHistoryDelete('${id}')">${esc(T('ลบ'))}</button></div></div>`;
  }

  window.askHistoryRender = function () {
    const box = document.getElementById('askHistoryList');
    if (!box) return Promise.resolve();
    ensureStyle();
    return fetch('/api/ask/history', {cache: 'no-store'}).then((r) => r.json()).then((res) => {
      const items = (res && res.success && Array.isArray(res.items)) ? res.items : [];
      box.innerHTML = items.length ? items.map(rowHtml).join('') : `<div class="akh-empty">${esc(T('ยังไม่มีผลโหวตที่เก็บไว้'))}</div>`;
    }).catch(() => { box.innerHTML = `<div class="akh-empty">${esc(T('โหลดรายการไม่สำเร็จ'))}</div>`; });
  };

  const post = (url, body) => fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})}).then((r) => r.json());

  window.askHistoryOpen = function (id) {
    return post('/api/ask/history/open', id ? {id} : {}).then((res) => {
      if (!res || !res.success) { try { window.showToast && window.showToast('⚠️ ' + T('เปิดไฟล์ไม่สำเร็จ')); } catch (_) {} }
      return res;
    }).catch(() => null);
  };

  window.askHistoryDelete = function (id) {
    if (!id) return Promise.resolve(null);
    if (!window.confirm(T('ลบผลโหวตนี้ออกจากเครื่องเลยไหม? ลบแล้วกู้คืนไม่ได้'))) return Promise.resolve(null);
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
