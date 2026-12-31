/* Stream summary in the main window: the question when OBS stops streaming, and the switch in Settings.
   The pictures themselves are drawn in stream_summary.html. */
(() => {
  const popout = (() => { try { return !!window.opener || new URLSearchParams(location.search).has('popout'); } catch (_) { return false; } })();
  const CSS = `#ssAsk{position:fixed;inset:0;z-index:2147482000;display:grid;place-items:center;background:rgba(0,0,0,.6);font-family:var(--font-family,'Kanit','Noto Sans Thai',sans-serif);color:#f2f3f5}
#ssAsk .ss-box{width:min(520px,calc(100vw - 32px));box-sizing:border-box;padding:26px 28px 20px;background:#2b2d31;border:1px solid rgba(255,255,255,.12);border-radius:12px;box-shadow:0 20px 60px rgba(0,0,0,.6)}
#ssAsk h2{margin:0;font-size:22px;font-weight:700}#ssAsk p{margin:8px 0 22px;font-size:15px;line-height:1.55;color:#c4c6cc}
#ssAsk .ss-row{display:flex;gap:10px}#ssAsk button{flex:1;min-height:44px;border:0;border-radius:8px;background:#4e5058;color:#fff;font:600 15px/1.3 inherit;font-family:inherit;cursor:pointer}
#ssAsk button.ss-yes{flex:1.6;background:#4752c4}#ssAsk button:hover{filter:brightness(1.12)}#ssAsk button:focus-visible{outline:2px solid #fff;outline-offset:2px}
#ssAsk label{display:flex;align-items:center;gap:9px;margin-top:18px;padding-top:14px;border-top:1px solid rgba(255,255,255,.1);font-size:13.5px;color:#c4c6cc;cursor:pointer}#ssAsk label input{width:17px;height:17px;margin:0;accent-color:#5865f2}#ssAsk label small{margin-left:auto;font-size:12px;color:#a5a8b0}`;
  const post = (body) => fetch('/api/stream-summary', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then((r) => r.ok ? r.json() : Promise.reject(new Error('failed')));
  const settings = () => { const l = [document]; try { const d = getToolDocument('settings'); if (d) l.push(d); } catch (_) {} try { const n = window._toolWindowNodes?.settings; if (n) l.push(n); } catch (_) {} return l; };
  const paint = (ask) => settings().forEach((root) => root.querySelectorAll?.('.stream-summary-ask').forEach((el) => { el.checked = ask; }));

  window.openStreamSummary = (id) => {
    const w = window.open('/stream_summary.html' + (typeof id === 'string' ? '?id=' + encodeURIComponent(id) : ''), 'bp3_stream_summary', 'width=1080,height=900,menubar=no,toolbar=no,status=no,resizable=yes');
    try { w && w.focus(); } catch (_) {}
    return w;
  };

  function ask(pending) {
    const old = document.getElementById('ssAsk');
    if (old) { if (old.dataset.id === pending.id) return; old.remove(); }
    if (!document.getElementById('ssAskCss')) { const st = document.createElement('style'); st.id = 'ssAskCss'; st.textContent = CSS; document.head.append(st); }
    const box = document.createElement('div'); box.id = 'ssAsk'; box.dataset.id = pending.id; box.setAttribute('data-esc-own', '');
    box.innerHTML = `<div class="ss-box" role="dialog" aria-modal="true" aria-labelledby="ssAskTitle"><h2 id="ssAskTitle">หยุดสตรีมแล้ว</h2><p>ต้องการผลสรุปการถ่ายทอดสดรอบนี้เลยหรือไม่</p>
<div class="ss-row"><button type="button" class="ss-yes">ดูผลสรุป</button><button type="button" class="ss-no">ยังไม่ต้อง</button></div>
<label><input type="checkbox"><span>ไม่ต้องการผลสรุปอีก</span><small>เปิดใหม่ได้ใน Setting</small></label></div>`;
    const answer = (yes) => {
      const never = box.querySelector('input').checked;
      const w = yes ? window.openStreamSummary('wait') : null;   // opened in the click itself, or the browser would block it
      box.remove();
      post({ action: 'answer', yes, never }).then((r) => { if (never) paint(false); if (w && r.id) w.location.replace('/stream_summary.html?id=' + encodeURIComponent(r.id)); })
        .catch(() => { window.showToast?.('⚠️ ทำผลสรุปไม่สำเร็จ ลองอีกครั้ง'); try { w?.close(); } catch (_) {} sync(); });
    };
    box.querySelector('.ss-yes').addEventListener('click', () => answer(true));
    box.querySelector('.ss-no').addEventListener('click', () => answer(false));
    // Tab stays inside the question; Esc does nothing, because closing it would throw the numbers away
    box.addEventListener('keydown', (e) => {
      e.stopPropagation();
      if (e.key !== 'Tab') return;
      const all = [...box.querySelectorAll('button,input')], i = all.indexOf(document.activeElement);
      e.preventDefault(); all[(i + (e.shiftKey ? all.length - 1 : 1)) % all.length].focus();
    });
    document.body.append(box); box.querySelector('.ss-yes').focus({ preventScroll: true });
  }
  function sync() {
    return fetch('/api/stream-summary', { cache: 'no-store' }).then((r) => r.json()).then((s) => {
      paint(s.ask !== false);
      if (popout) return;
      if (s.pending) ask(s.pending); else document.getElementById('ssAsk')?.remove();
    }).catch(() => {});
  }
  window.BP3StreamSummary = { sync, setAsk: (on) => post({ action: 'ask', on: !!on }).then(() => paint(!!on)).catch(() => { window.showToast?.('⚠️ บันทึกไม่สำเร็จ'); sync(); }) };
  window.addEventListener('bp3:remote-event', (e) => { if (e.detail?.event === 'STREAM_SUMMARY') sync(); });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', sync); else sync();
})();
