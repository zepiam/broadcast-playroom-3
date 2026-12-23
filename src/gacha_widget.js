/* Gacha widget: plays what the server drew (GACHA_PLAY), one viewer after another, in gacha.html inside the widget's box.
   On the OBS page the frame exists only while something plays, so waiting costs nothing. In the Composer it stays and shows
   the machine standing still, so the owner can place it. */
(function () {
  'use strict';
  const W = new Map(), Q = new Map(), images = new Map();
  const PAD = { l: .08, r: .08, t: .06, b: .28 };   // room around the box, as parts of it: the machine comes in from below
  const editor = () => !!document.getElementById('composerCanvasStage');
  const host = (id) => [...document.querySelectorAll('.gc-host[data-gc]')].find((h) => h.dataset.gc === id && h.offsetWidth > 0) || null;
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => '&#' + c.charCodeAt(0) + ';');
  const en = () => !!(window.BP3I18N && window.BP3I18N.lang === 'en');
  function picture(url) {   // gacha.html takes picture data only
    if (!/^\/playroom-media\/[a-f0-9]{64}\.(png|jpe?g|webp|gif)$/i.test(url || '')) return Promise.resolve(null);
    if (!images.has(url)) {
      images.set(url, fetch(url).then((r) => { if (!r.ok) throw Error(r.status); return r.blob(); }).then((b) => new Promise((ok, no) => {
        const f = new FileReader(); f.onload = () => ok(f.result); f.onerror = no; f.readAsDataURL(b);
      })).catch(() => { images.delete(url); return null; }));
      while (images.size > 8) images.delete(images.keys().next().value);
    }
    return images.get(url);
  }
  async function options(w) {
    const q = w._gcLook || {};
    return { box: PAD, x: 50, y: 50, scale: 1, lang: en() ? 'en' : 'th', holdSeconds: Math.min(30, Math.max(1, Number(w.gcHold) || 5)), theme: w.gcTheme || 'classic',
      machineTitle: String(w.gcSign || '').trim().slice(0, 60) || (en() ? 'Daily Fortune' : 'เสี่ยงดวงประจำวัน'), colorMain: w.gcMain || null, colorAccent: w.gcAccent || null,
      font: q.font || 'Kanit', look: q, machineImage: await picture(w.gcImg), resultImages: {} };
  }
  function frameOf(h) {
    let f = h.querySelector('iframe');
    if (!f) {
      f = document.createElement('iframe'); f.className = 'gc-frame'; f.title = 'Gacha'; f.tabIndex = -1; f.setAttribute('scrolling', 'no');
      f.style.cssText = `position:absolute;border:0;background:transparent;pointer-events:none;color-scheme:normal;left:${-PAD.l * 100}%;top:${-PAD.t * 100}%;width:${(1 + PAD.l + PAD.r) * 100}%;height:${(1 + PAD.t + PAD.b) * 100}%`;
      f._ready = new Promise((ok) => { f.addEventListener('load', () => ok(f.contentWindow && f.contentWindow.GachaOverlay), { once: true }); setTimeout(() => ok(null), 8000); });
      f.src = './gacha.html'; h.replaceChildren(f);
    }
    return f;
  }
  const stillSig = (w) => JSON.stringify([w.gcTheme, w.gcSign, w.gcImg, w.gcMain, w.gcAccent, w._gcLook, en()]);
  async function still(id) {
    const h = host(id), w = W.get(id); if (!h || !w || (Q.get(id) || {}).on) return;
    const f = frameOf(h), sig = stillSig(w); if (f._sig === sig) return;
    f._sig = sig;
    const api = await f._ready, o = await options(w);
    if (!api || f._sig !== sig || (Q.get(id) || {}).on) return;
    api.setOptions(o); await api.font(); if (f._sig === sig && !(Q.get(id) || {}).on) api.still();
  }
  async function run(id) {
    const q = Q.get(id); if (q.on) return; q.on = true;
    let f = null;
    while (q.list.length) {
      const d = q.list.shift(), h = host(id), w = W.get(id);
      if (!h || !w) { q.list.length = 0; break; }
      try {
        f = frameOf(h); f._sig = '';
        const api = await f._ready, o = await options(w); if (!api) throw Error('gacha.html did not load');
        const img = await picture((w.gcImgs || [])[d.tier]);
        api.setOptions(o); await api.font();
        const done = api.play({ name: d.name, number: d.number, tier: d.tier, title: d.title || '', text: d.text || undefined, seed: d.seed, image: img });
        // never stuck: the frame can go away in the middle (page changed, widget deleted)
        await new Promise((ok) => { const t0 = Date.now(), t = setInterval(() => { if (!f.isConnected || Date.now() - t0 > (o.holdSeconds + 12) * 1000) fin(); }, 500), fin = () => { clearInterval(t); ok(); }; done.then(fin, fin); });
      } catch (e) { console.error('Gacha', e); }
    }
    q.on = false;
    if (editor()) still(id); else if (f) f.remove();
  }
  function play(d) {
    const id = String(d.widget || ''); if (!host(id)) return;
    if (!Q.has(id)) Q.set(id, { list: [], on: false });
    const q = Q.get(id); if (q.list.length < 25) q.list.push(d);
    run(id);
  }
  const ro = window.ResizeObserver ? new ResizeObserver((l) => l.forEach((x) => { if (x.contentRect.width && editor()) still(x.target.dataset.gc); })) : null;
  let raf = 0;
  function sync() { raf = 0; document.querySelectorAll('.gc-host[data-gc]').forEach((h) => { if (ro && !h._gcRo) { h._gcRo = true; ro.observe(h); } if (editor()) still(h.dataset.gc); }); }
  function render(w, look) {
    W.set(String(w.id), { ...w, _gcLook: look });
    if (!raf) raf = requestAnimationFrame(sync);
    return `<div class="composer-widget-inner widget-type-gacha gc-host" data-gc="${esc(w.id)}"></div>`;
  }
  // the words now in use, so the main window does not read them aloud
  let cmds = [];
  const norm = (t) => String(t || '').trim().replace(/\s+/g, ' ').toLowerCase();
  const loadCmds = () => fetch('/api/gacha').then((r) => r.json()).then((d) => { cmds = d.commands || []; }).catch(() => {});
  if (document.getElementById('botCommandsList')) {
    let t = 0; const soon = () => { clearTimeout(t); t = setTimeout(loadCmds, 800); };
    soon(); window.addEventListener('bp3:remote-event', (e) => { if (e.detail && e.detail.event === 'CANVAS_LAYOUT_SAVED') soon(); });
    try { new BroadcastChannel('bp3_system_channel').addEventListener('message', (e) => { if (e.data && e.data.event === 'CANVAS_LAYOUT_SAVED') soon(); }); } catch (_) {}
  }
  window.addEventListener('bp3:remote-event', (e) => { const d = e.detail || {}; if (d.event === 'GACHA_PLAY' && d.payload) play(d.payload); });
  // the ready-made fortunes (5 results, each a list), read once from gacha.html so there is only one copy of them
  let banks = null;
  const bank = () => banks || (banks = new Promise((ok, no) => {
    const f = document.createElement('iframe'); f.style.cssText = 'position:fixed;left:-9999px;top:0;width:200px;height:200px;border:0;visibility:hidden'; f.tabIndex = -1; f.title = 'Gacha';
    const t = setTimeout(() => { f.remove(); no(Error('gacha.html did not load')); }, 8000);
    f.addEventListener('load', () => { clearTimeout(t); try { const a = f.contentWindow.GachaOverlay; ok(JSON.parse(JSON.stringify({ th: a.bank('th'), en: a.bank('en') }))); } catch (e) { no(e); } f.remove(); }, { once: true });
    f.src = './gacha.html'; document.body.append(f);
  }).catch((e) => { banks = null; throw e; }));
  window.BP3Gacha = { render, bank, isCommand: (t) => { const x = norm(t); return cmds.some((c) => x === c || x.startsWith(c + ' ')); },
    TIERS: ['โชคดีมาก', 'โชคดี', 'ปกติ', 'โชคร้าย', 'โชคร้ายมาก'], TIERS_EN: ['Very Lucky', 'Lucky', 'Normal', 'Unlucky', 'Very Unlucky'], THEMES: [['classic', 'ญี่ปุ่นคลาสสิก'], ['gaming', 'เกมมิ่ง'], ['floral', 'หวานพาสเทล']] };
})();
