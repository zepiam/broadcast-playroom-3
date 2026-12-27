/* Tutorial window: main headings > topics on the left, one picture or clip with a short text on the right.
   The owner writes everything on men9ch.com; the app's server fetches, checks and keeps it (tutorial_service.py).
   Text is always put in as text, never as HTML; only **word** (highlight) and line breaks mean something. */
(function () {
  'use strict';
  const SEEN = 'bp3_tutorial_last';
  let doc = null, online = null, topicId = '', pageAt = 0, asking = false, shut = new Set(), drawn = '';
  const body = () => document.getElementById('tutorialBody');
  const isOpen = () => { const w = document.getElementById('win-tutorial'); return !!w && w.getBoundingClientRect().width > 0; };
  const lang = () => (window.BP3I18N && window.BP3I18N.lang === 'en' ? 'en' : 'th');
  const pick = (v) => (v && (v[lang()] || v.th || v.en)) || '';
  const topics = () => (doc ? doc.sections.flatMap(s => s.topics) : []);
  const topic = () => topics().find(t => t.id === topicId) || topics()[0] || null;
  const fileUrl = (f) => '/api/tutorial/media/' + f.file;
  const make = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
  const own = (n) => { n.setAttribute('data-i18n-skip', ''); return n; };   // the owner's words, already in the right language

  function words(host, text) {
    text.split(/\*\*([^*\n]+)\*\*/).forEach((part, i) => { if (part) host.append(i % 2 ? make('b', '', part) : part); });
  }

  async function load() {
    if (asking) return; asking = true;
    try {
      const get = async (path) => { const r = await fetch(path, { cache: 'no-store' }); if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); };
      if (!doc) { const kept = await get('/api/tutorial'); if (kept.doc) { doc = kept.doc; draw(); } }   // the saved copy first, so the page opens at once
      const now = await get('/api/tutorial?refresh=1');
      const changed = JSON.stringify(now.doc) !== JSON.stringify(doc) || now.online !== online;
      doc = now.doc; online = now.online;
      if (changed || !drawn) draw();
    } catch (_) { online = false; draw(); }
    finally { asking = false; }
  }

  function draw() {
    const host = body(); if (!host) return;
    const list = topics();
    if (!list.length) {
      drawn = 'empty'; host.replaceChildren();
      const box = make('div', 'tu-empty');
      box.append(make('b', '', online === false ? 'โหลด Tutorial ไม่ได้' : online === null ? 'กำลังโหลด' : 'ยังไม่มีเนื้อหา'));
      if (online === false) { box.append(make('span', '', 'ตรวจอินเทอร์เน็ต แล้วลองใหม่')); const b = make('button', 'tu-retry', 'ลองใหม่'); b.type = 'button'; b.onclick = () => { online = null; draw(); load(); }; box.append(b); }
      host.append(box); return;
    }
    if (!list.some(t => t.id === topicId)) { let last = ''; try { last = localStorage.getItem(SEEN) || ''; } catch (_) {} topicId = list.some(t => t.id === last) ? last : list[0].id; pageAt = 0; }
    pageAt = Math.min(pageAt, topic().pages.length - 1);
    if (drawn !== 'full') {
      drawn = 'full'; host.replaceChildren();
      host.append(make('div', 'tu-side'), make('div', 'tu-main'));   // not <nav>: a pop-out window hides those
      host.firstChild.setAttribute('role', 'navigation'); host.firstChild.setAttribute('aria-label', 'หัวข้อ');
    }
    drawSide(); drawPage();
  }

  function drawSide() {
    const side = body().querySelector('.tu-side'), at = side.scrollTop; side.replaceChildren();
    doc.sections.forEach(s => {
      const open = !shut.has(s.id), head = make('button', 'tu-sec'); head.type = 'button'; head.setAttribute('aria-expanded', String(open));
      head.append(own(make('span', '', pick(s.title))), make('i', 'tu-caret'));
      head.onclick = () => { open ? shut.add(s.id) : shut.delete(s.id); drawSide(); };
      side.append(head);
      if (open) s.topics.forEach(t => {
        const b = own(make('button', 'tu-topic', pick(t.title))); b.type = 'button'; b.dataset.topic = t.id;
        if (t.id === topicId) b.setAttribute('aria-current', 'true');
        b.onclick = () => go(t.id, 0); side.append(b);
      });
    });
    side.scrollTop = at;
  }

  function go(id, page) {
    topicId = id; pageAt = page;
    try { localStorage.setItem(SEEN, id); } catch (_) {}
    body().querySelectorAll('.tu-topic').forEach(b => { if (b.dataset.topic === id) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current'); });
    drawPage();
  }

  function mediaBox(f) {
    const box = make('div', 'tu-media'); if (!f) { box.classList.add('none'); return box; }
    const fail = () => {
      box.replaceChildren(make('span', 'tu-miss', f.type === 'video' ? 'โหลดวิดีโอไม่ได้' : 'โหลดภาพไม่ได้'));
      const b = make('button', 'tu-retry', 'ลองใหม่'); b.type = 'button'; b.onclick = () => box.replaceWith(mediaBox(f)); box.append(b);
    };
    let n;
    if (f.type === 'video') {
      n = document.createElement('video'); n.muted = true; n.loop = true; n.autoplay = true; n.playsInline = true; n.disablePictureInPicture = true;
      if (f.poster) n.poster = fileUrl(f.poster);
      n.addEventListener('loadeddata', () => box.classList.add('ready'), { once: true });
    } else { n = document.createElement('img'); n.alt = ''; n.addEventListener('load', () => box.classList.add('ready'), { once: true }); }
    n.addEventListener('error', fail, { once: true }); n.src = fileUrl(f); box.append(n);
    return box;
  }

  function drawPage() {
    const main = body().querySelector('.tu-main'), t = topic(), p = t.pages[pageAt], many = t.pages.length > 1;
    main.querySelectorAll('video').forEach(v => { v.pause(); v.removeAttribute('src'); v.load(); });   // let go of the last clip at once
    const title = own(make('h2', 'tu-title', pick(t.title)));
    const row = make('div', 'tu-stage'), arrow = (dir, label) => {
      const b = make('button', 'tu-arrow ' + (dir < 0 ? 'prev' : 'next')); b.type = 'button'; b.title = label; b.setAttribute('aria-label', label);
      b.disabled = !t.pages[pageAt + dir]; if (!many) b.hidden = true; b.onclick = () => turn(dir); return b;
    };
    row.append(arrow(-1, 'หน้าก่อนหน้า'), mediaBox(p.media[lang()] || p.media.th || p.media.en), arrow(1, 'หน้าถัดไป'));
    const dots = make('div', 'tu-dots');
    if (many) t.pages.forEach((_, i) => { const d = make('button', 'tu-dot'); d.type = 'button'; d.setAttribute('aria-label', `${i + 1} / ${t.pages.length}`); if (i === pageAt) d.setAttribute('aria-current', 'true'); d.onclick = () => { pageAt = i; drawPage(); }; dots.append(d); });
    const text = own(make('div', 'tu-text')); text.setAttribute('aria-live', 'polite'); words(text, pick(p.text));
    main.replaceChildren(title, row, dots, text); main.scrollTop = 0;
    if (online === false) main.append(make('div', 'tu-offline', 'ออฟไลน์ กำลังแสดงเนื้อหาที่เคยโหลดไว้'));
  }

  function turn(dir) { const t = topic(); if (t && t.pages[pageAt + dir]) { pageAt += dir; drawPage(); body().querySelector(dir < 0 ? '.tu-arrow.prev' : '.tu-arrow.next')?.focus({ preventScroll: true }); } }

  document.addEventListener('keydown', (e) => {
    if ((e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') || e.ctrlKey || e.altKey || e.metaKey || !isOpen()) return;
    if (/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable) return;
    if (!document.documentElement.classList.contains('popout-standalone-window') && !document.getElementById('win-tutorial').contains(document.activeElement)) return;
    e.preventDefault(); turn(e.key === 'ArrowLeft' ? -1 : 1);
  });

  // dark letters on a light accent (yellow, sky), white on a dark one
  function ink() {
    const c = getComputedStyle(document.documentElement).getPropertyValue('--dc-blurple').trim(), m = /^#([0-9a-f]{6})$/i.exec(c), win = document.getElementById('win-tutorial');
    if (!m || !win) return;
    const [r, g, bl] = [0, 2, 4].map(i => { const v = parseInt(m[1].slice(i, i + 2), 16) / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    const on = 0.2126 * r + 0.7152 * g + 0.0722 * bl > 0.3 ? '#14161a' : '#ffffff';
    if (win.style.getPropertyValue('--tu-on') !== on) win.style.setProperty('--tu-on', on);
  }

  // ask the site only when the window is opened; clips rest while nobody can see them
  let open = false;
  function watch() {
    const now = isOpen() && !document.hidden;
    if (now === open) return; open = now;
    if (now) { draw(); load(); }
    body()?.querySelectorAll('video').forEach(v => { if (now) v.play().catch(() => {}); else v.pause(); });
  }
  function start() {
    const win = document.getElementById('win-tutorial'); if (!win) return;
    new ResizeObserver(watch).observe(win); document.addEventListener('visibilitychange', watch); watch();
    ink(); new MutationObserver(ink).observe(document.documentElement, { attributes: true, attributeFilter: ['style'] });
    let shown = lang(); setInterval(() => { if (open && lang() !== shown) { shown = lang(); if (doc && drawn === 'full') draw(); } }, 1000);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
