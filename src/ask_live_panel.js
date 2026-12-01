/* Live ASK poll panel for the streamer: slides down at the top of the live chat while a poll runs
 * (question, time left, total votes, one live bar per choice), and when voting ends posts the compact
 * result card into the live chat. Main window only. Updates come from the ASK window through ASK_UPDATE
 * (the relay when ASK is popped out, the local bus otherwise). Finite transitions only, nothing loops. */
(() => {
  'use strict';
  if (window.BP3AskLivePanel) return;
  try { if (window.opener || new URLSearchParams(location.search).has('popout')) return; } catch (_) {}

  const CSS = `
.ask-live-panel{flex:none;overflow:hidden;max-height:0;opacity:0;transform:translateY(-12px);transition:max-height .35s ease,opacity .25s ease,transform .3s ease,margin .3s ease;margin:0 20px;border-radius:10px;background:#1e1f22;border:1px solid rgba(56,189,248,.35);border-left:4px solid #38bdf8;box-shadow:0 6px 18px rgba(0,0,0,.35);contain:layout paint;}
.ask-live-panel.on{max-height:420px;opacity:1;transform:none;margin:10px 20px 4px;}
.ask-live-panel.collapsed .alp-choices{display:none;}
.alp-head{display:flex;align-items:center;gap:8px;padding:8px 10px 6px;}
.alp-live{flex:none;font-size:10.5px;font-weight:800;letter-spacing:.04em;padding:1px 7px;border-radius:999px;background:rgba(239,68,68,.18);color:#f87171;border:1px solid rgba(239,68,68,.4);}
.alp-live.paused{background:rgba(245,158,11,.15);color:#fbbf24;border-color:rgba(245,158,11,.4);}
.alp-q{flex:1;min-width:0;font-size:13px;font-weight:700;color:#f8fafc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.alp-meta{flex:none;font-size:11.5px;color:#cbd5e1;font-variant-numeric:tabular-nums;white-space:nowrap;}
.alp-meta b{color:#f8fafc;}
.alp-btn{flex:none;width:22px;height:22px;border-radius:6px;border:1px solid rgba(255,255,255,.14);background:transparent;color:#94a3b8;cursor:pointer;font-size:12px;line-height:1;padding:0;}
.alp-btn:hover{color:#f8fafc;border-color:rgba(255,255,255,.3);}
.alp-time{height:3px;margin:0 10px;border-radius:3px;background:rgba(255,255,255,.08);overflow:hidden;}
.alp-time i{display:block;height:100%;width:100%;background:#38bdf8;transform-origin:left center;transition:transform 1s linear;}
.alp-choices{padding:6px 10px 9px;display:grid;gap:4px;}
.alp-row{position:relative;display:flex;align-items:center;gap:7px;height:24px;padding:0 8px 0 4px;border-radius:6px;overflow:hidden;background:rgba(255,255,255,.05);}
.alp-fill{position:absolute;left:0;top:0;bottom:0;width:100%;transform-origin:left center;transform:scaleX(0);transition:transform .45s ease;opacity:.32;}
.alp-row.lead .alp-fill{opacity:.5;}
.alp-key{position:relative;min-width:18px;height:18px;line-height:18px;text-align:center;border-radius:4px;background:rgba(0,0,0,.35);font-size:11px;font-weight:800;}
.alp-text{position:relative;flex:1;min-width:0;font-size:12px;font-weight:600;color:#f1f5f9;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.alp-num{position:relative;font-size:11px;color:#cbd5e1;font-variant-numeric:tabular-nums;white-space:nowrap;}
.alp-num b{color:#f8fafc;}
`;
  let panel = null, lastPhase = 'idle', lastKey = '', collapsed = false, sawVoting = false;
  const esc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const fmt = (s) => { s = Math.max(0, Math.floor(Number(s) || 0)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };

  function ensurePanel() {
    if (panel && panel.isConnected) return panel;
    const list = document.getElementById('chatList');
    if (!list || !list.parentNode) return null;
    if (!document.getElementById('ask-live-panel-style')) {
      const st = document.createElement('style'); st.id = 'ask-live-panel-style'; st.textContent = CSS; document.head.appendChild(st);
    }
    panel = document.createElement('div');
    panel.id = 'askLivePanel';
    panel.className = 'ask-live-panel';
    panel.setAttribute('role', 'region');
    panel.setAttribute('aria-label', 'โหวตที่กำลังเปิดอยู่');
    panel.innerHTML = '<div class="alp-head"><span class="alp-live">โหวตสด</span><span class="alp-q"></span>'
      + '<span class="alp-meta"></span><button type="button" class="alp-btn alp-toggle" title="ย่อ / ขยาย">▴</button></div>'
      + '<div class="alp-time"><i></i></div><div class="alp-choices"></div>';
    panel.querySelector('.alp-toggle').addEventListener('click', () => {
      collapsed = !collapsed; panel.classList.toggle('collapsed', collapsed);
      panel.querySelector('.alp-toggle').textContent = collapsed ? '▾' : '▴';
    });
    list.parentNode.insertBefore(panel, list);
    return panel;
  }

  function render(st) {
    const p = ensurePanel(); if (!p) return;
    const choices = Array.isArray(st.choices) ? st.choices : [];
    const total = choices.reduce((a, c) => a + (Number(c.votes) || 0), 0);
    const paused = st.phase === 'paused';
    const live = p.querySelector('.alp-live');
    live.textContent = paused ? 'พักโหวตอยู่' : 'โหวตสด';
    live.classList.toggle('paused', paused);
    const q = p.querySelector('.alp-q'); if (q.textContent !== st.question) { q.textContent = st.question || ''; q.title = st.question || ''; }
    const hasTime = Number(st.durationSec) > 0 && st.remainingSec != null;
    p.querySelector('.alp-meta').innerHTML = (hasTime ? `⏱ <b>${fmt(st.remainingSec)}</b> · ` : '⏱ ไม่จำกัดเวลา · ') + `<b>${total}</b> โหวต`;
    const bar = p.querySelector('.alp-time i');
    p.querySelector('.alp-time').style.display = hasTime ? '' : 'none';
    if (hasTime) bar.style.transform = `scaleX(${Math.max(0, Math.min(1, st.remainingSec / st.durationSec))})`;
    const box = p.querySelector('.alp-choices');
    const max = choices.reduce((m, c) => Math.max(m, Number(c.votes) || 0), 0);
    if (box.children.length !== choices.length) {
      box.innerHTML = choices.map(() => '<div class="alp-row"><div class="alp-fill"></div><span class="alp-key"></span><span class="alp-text"></span><span class="alp-num"></span></div>').join('');
    }
    box.style.gridTemplateColumns = choices.length > 6 ? 'repeat(2,minmax(0,1fr))' : '1fr';
    choices.forEach((c, i) => {
      const row = box.children[i], votes = Number(c.votes) || 0, pct = total ? Math.round(votes / total * 100) : 0, color = c.color || '#38bdf8';
      row.classList.toggle('lead', votes > 0 && votes === max);
      const fill = row.querySelector('.alp-fill'); fill.style.background = color; fill.style.transform = `scaleX(${pct / 100})`;
      const key = row.querySelector('.alp-key'); key.textContent = c.label || ''; key.style.color = color;
      const tx = row.querySelector('.alp-text'); if (tx.textContent !== c.text) { tx.textContent = c.text || ''; tx.title = c.text || ''; }
      row.querySelector('.alp-num').innerHTML = `<b>${votes}</b> · ${pct}%`;
    });
    p.classList.add('on');
  }

  function hide() { if (panel) panel.classList.remove('on'); }

  function onState(st) {
    if (!st || st.demo) return;
    const phase = st.phase || (st.active ? 'voting' : 'idle');
    const key = String(st.question || '') + '|' + (st.choices || []).map((c) => c.label + c.text).join(',');
    if (phase === 'voting' || phase === 'paused') {
      sawVoting = true; lastKey = key; render(st);
    } else {
      // voting just ended for a poll this window watched: the compact result goes into the live chat, once
      if (phase === 'ended' && sawVoting && lastPhase !== 'ended' && key === lastKey && typeof window.renderAskPollResultInChat === 'function') {
        try { window.renderAskPollResultInChat({question: st.question, choices: (st.choices || []).map((c) => ({...c})), winner: st.winner, voters: {}}); } catch (_) {}
        sawVoting = false;
      }
      hide();
    }
    lastPhase = phase;
  }

  window.addEventListener('bp3:remote-event', (e) => { const it = e && e.detail; if (it && it.event === 'ASK_UPDATE') onState(it.payload); });
  const hook = () => {
    if (window.BP3_BUS && typeof window.BP3_BUS.on === 'function') window.BP3_BUS.on('ASK_UPDATE', onState);
    else setTimeout(hook, 300);
  };
  hook();
  window.BP3AskLivePanel = {onState};
})();
