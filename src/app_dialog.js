/* The app's own question boxes, in place of the browser's alert / confirm / prompt.
   BP3Dialog.alert(text), .confirm(text) -> true/false, .prompt(text, value) -> text or null (cancelled).
   They return a promise: use await. opts.win = the window to show it in, opts.ok = button text, opts.danger = red button. */
(() => {
  const CSS = `.bp3dlg{box-sizing:border-box;width:min(420px,calc(100vw - 24px));max-height:calc(100vh - 24px);overflow:auto;margin:auto;padding:20px;border:1px solid rgba(255,255,255,.14);border-radius:10px;background:#2b2d31;color:#f2f3f5;font:500 14px/1.6 var(--font-family,'Kanit','Noto Sans Thai',sans-serif);text-align:left;box-shadow:0 16px 48px rgba(0,0,0,.5)}
.bp3dlg::backdrop{background:rgba(0,0,0,.6)}
.bp3dlg-msg{white-space:pre-line;overflow-wrap:anywhere}
.bp3dlg input{box-sizing:border-box;width:100%;margin-top:12px;padding:9px 11px;border:1px solid rgba(255,255,255,.18);border-radius:6px;background:#1e1f22;color:#f2f3f5;font:inherit;outline:none}
.bp3dlg input:focus{border-color:#5865f2}
.bp3dlg-row{display:flex;justify-content:flex-end;gap:8px;margin-top:18px}
.bp3dlg button{min-width:84px;padding:7px 16px;border:0;border-radius:6px;background:#4e5058;color:#fff;font:600 14px/1.5 var(--font-family,'Kanit','Noto Sans Thai',sans-serif);cursor:pointer}
.bp3dlg button:hover{filter:brightness(1.12)}
.bp3dlg button:focus-visible{outline:2px solid #fff;outline-offset:2px}
.bp3dlg .ok{background:#4752c4}.bp3dlg .ok.danger{background:#b3282d}`;
  const t = (s) => String(s).split('\n').map((line) => (window.BP3I18N ? window.BP3I18N.t(line) : line)).join('\n');
  const last = new WeakMap();   // one at a time in each window; the next one waits
  function show(kind, text, value, opts) {
    const win = opts.win || window, before = last.get(win);
    const run = () => open(win, kind, text, value, opts);
    const p = before ? before.then(run) : run();
    last.set(win, p); p.then(() => { if (last.get(win) === p) last.delete(win); });
    return p;
  }
  function open(win, kind, text, value, opts) {
    return new Promise((resolve) => {
      const none = kind === 'prompt' ? null : kind === 'confirm' ? false : undefined;
      const doc = win.closed ? null : win.document; if (!doc || !doc.body) { resolve(none); return; }
      if (!doc.getElementById('bp3dlgCss')) { const st = doc.createElement('style'); st.id = 'bp3dlgCss'; st.textContent = CSS; doc.head.append(st); }
      const back = doc.activeElement, box = doc.createElement('dialog'); box.className = 'bp3dlg notranslate'; box.dataset.kind = kind;
      const msg = doc.createElement('div'); msg.className = 'bp3dlg-msg'; msg.id = 'bp3dlgMsg'; msg.textContent = t(text); box.setAttribute('aria-labelledby', 'bp3dlgMsg'); box.append(msg);
      let input = null;
      if (kind === 'prompt') { input = doc.createElement('input'); input.type = 'text'; input.autocomplete = 'off'; input.spellcheck = false; input.value = value == null ? '' : String(value); input.setAttribute('aria-labelledby', 'bp3dlgMsg'); box.append(input); }
      const row = doc.createElement('div'); row.className = 'bp3dlg-row';
      const button = (label, cls, fn) => { const b = doc.createElement('button'); b.type = 'button'; b.className = cls; b.textContent = t(label); b.addEventListener('click', fn); row.append(b); return b; };
      let done = false;
      const finish = (result) => {
        if (done) return; done = true;
        win.removeEventListener('keydown', keys, true); win.removeEventListener('pagehide', gone);
        try { box.close(); } catch (_) {} box.remove();
        try { if (back && back !== doc.body) back.focus({ preventScroll: true }); } catch (_) {}
        resolve(result);
      };
      const yes = () => finish(kind === 'prompt' ? input.value : kind === 'confirm' ? true : undefined), gone = () => finish(none);
      if (kind !== 'alert') button('ยกเลิก', 'no', gone);
      const ok = button(opts.ok || 'ตกลง', 'ok' + (opts.danger ? ' danger' : ''), yes);
      // keys stay inside the box, so shortcuts of the page behind it (Delete, Ctrl+Z) do nothing meanwhile
      const keys = (e) => {
        e.stopPropagation();
        if (e.isComposing) return;
        if (e.key === 'Escape') { e.preventDefault(); gone(); } else if (e.key === 'Enter' && e.target === input) { e.preventDefault(); yes(); }
      };
      box.addEventListener('cancel', (e) => { e.preventDefault(); gone(); });
      box.append(row); doc.body.append(box);
      win.addEventListener('keydown', keys, true); win.addEventListener('pagehide', gone);
      box.showModal();
      if (input) { input.focus(); input.select(); } else ok.focus();
    });
  }
  window.BP3Dialog = {
    alert: (text, opts) => show('alert', text, null, opts || {}),
    confirm: (text, opts) => show('confirm', text, null, opts || {}),
    prompt: (text, value, opts) => show('prompt', text, value, opts || {}),
  };
})();
