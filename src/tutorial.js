/* Tutorial window: main headings > topics on the left, a page of text, pictures and clips in any order on the right.
   The owner writes everything on men9ch.com; the app's server fetches, checks and keeps it (tutorial_service.py).
   Text is always put in as text, never as HTML; only **word** (highlight), line breaks and list lines ("- a", "1. a") mean something.
   A block with runs says bold, italic, highlight and size piece by piece; ** means nothing in those. */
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

  // [[icon:<sha256>]], [[lucide:<name>]] and [[bp3:<name>]] stand for a small picture inside the sentence; any other [[x:y]] is left out
  const MARK = /\[\[([a-z0-9]+:[^\[\]\n]*)\]\]/g;
  const plain = (text) => text.replace(MARK, '');
  const SVG = 'http://www.w3.org/2000/svg';
  function icon(name, block) {
    const f = name.startsWith('icon:') && block.icons[name.slice(5)], shapes = block.glyphs[name];
    if (f) { const n = make('img', 'tu-icon'); n.alt = ''; n.addEventListener('error', () => n.remove(), { once: true }); n.src = fileUrl(f); return n; }
    if (!shapes) return '';
    const n = document.createElementNS(SVG, 'svg');
    Object.entries({ class: 'tu-icon', viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', role: 'img', 'aria-label': name.split(':')[1].replace(/-/g, ' ') }).forEach(([k, v]) => n.setAttribute(k, v));
    shapes.forEach(([tag, attrs]) => { const x = document.createElementNS(SVG, tag); Object.entries(attrs).forEach(([k, v]) => x.setAttribute(k, v)); n.append(x); });
    return n;
  }
  const marks = (to, text, block) => text.split(MARK).forEach((x, k) => { if (x) to.append(k % 2 ? icon(x, block) : x); });
  function styled(host, runs, block) {
    runs.forEach(r => {
      const cls = [r.b && 'tu-bold', r.i && 'tu-italic', r.size && 'tu-size-' + r.size].filter(Boolean).join(' ');
      const to = r.e ? make('b', cls) : cls ? make('span', cls) : host;
      marks(to, r.t, block);
      if (to !== host && to.hasChildNodes()) host.append(to);
    });
  }
  const pieces = (text) => text.split(/\*\*([^*\n]+)\*\*/).map((x, i) => ({ t: x, e: i % 2 })).filter(r => r.t);
  // a line starting with "- " or "1. " is a list item; the same rule as on men9ch.com. Not one: -5, --, 1.5
  const ITEM = /^(?:([-•])(?: +|(?![\d\s-]))|(\d{1,3}\.)(?: +|(?![\d.\s])))(?=\S)/;
  function write(host, runs, block) {
    const lines = [[]];
    runs.forEach(r => r.t.split('\n').forEach((x, i) => { if (i) lines.push([]); if (x) lines[lines.length - 1].push({ ...r, t: x }); }));
    const items = lines.map(line => line.map(r => r.t).join('').match(ITEM));
    if (!items.some(Boolean)) return styled(host, runs, block);
    host.classList.add('has-list');
    lines.forEach((line, i) => {
      const m = items[i], row = make('div', m ? 'tu-item' : 'tu-line'); host.append(row);
      if (!m) return styled(row, line, block);
      const size = line[0].size; let cut = m[0].length;   // the marker may be split across pieces
      const rest = line.map(r => { const n = Math.min(cut, r.t.length); cut -= n; return { ...r, t: r.t.slice(n) }; }).filter(r => r.t);
      const said = make('div', 'tu-said'); styled(said, rest, block);
      row.append(make('span', 'tu-mark' + (size ? ' tu-size-' + size : ''), m[1] ? '•' : m[2]), said);
    });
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
      if (changed) { try { localStorage.setItem('bp3_tutorial_rev', String(Date.now())); } catch (_) {} }   // the ? buttons in other windows check again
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
    const jumped = follow();
    if (!list.some(t => t.id === topicId)) { let last = ''; try { last = localStorage.getItem(SEEN) || ''; } catch (_) {} topicId = list.some(t => t.id === last) ? last : list[0].id; pageAt = 0; }
    pageAt = Math.min(pageAt, topic().pages.length - 1);
    if (drawn !== 'full') {
      drawn = 'full'; host.replaceChildren();
      host.append(make('div', 'tu-side'), make('div', 'tu-main'));   // not <nav>: a pop-out window hides those
      host.firstChild.setAttribute('role', 'navigation'); host.firstChild.setAttribute('aria-label', 'หัวข้อ');
    }
    drawSide(); drawPage(); if (jumped) showTopic();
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

  // from a button inside the page: its main heading opens and the topic shows in the list
  function jump(to, page) {
    const s = doc.sections.find(x => x.topics.includes(to)); if (s && shut.delete(s.id)) drawSide();
    go(to.id, page); body().querySelector('.tu-topic[aria-current]')?.scrollIntoView({ block: 'nearest' }); body().querySelector('.tu-page').focus({ preventScroll: true });
  }

  function mediaBox(f) {
    const box = make('div', 'tu-media'); box.style.setProperty('--w', f.width || 1280); box.style.setProperty('--h', f.height || 720);   // the place is kept before the file arrives
    const fail = () => {
      box.classList.add('bad'); box.replaceChildren(make('span', 'tu-miss', f.type === 'video' ? 'โหลดวิดีโอไม่ได้' : 'โหลดภาพไม่ได้'));
      const b = make('button', 'tu-retry', 'ลองใหม่'); b.type = 'button'; b.onclick = () => { const next = mediaBox(f); box.replaceWith(next); watchClips(next); }; box.append(b);
    };
    let n;
    if (f.type === 'video') {
      n = document.createElement('video'); n.muted = true; n.loop = true; n.playsInline = true; n.disablePictureInPicture = true; n.preload = 'metadata';
      if (f.poster) n.poster = fileUrl(f.poster);
    } else { n = document.createElement('img'); n.alt = ''; n.loading = 'lazy'; }
    n.addEventListener('error', fail, { once: true }); n.src = fileUrl(f); box.append(n);
    return box;
  }

  // a page can hold several clips: only the ones on screen play
  let seen = null;
  const playClip = (v) => { if (open && v.dataset.inView === '1') v.play().catch(() => {}); else v.pause(); };
  function watchClips(host) { if (seen) host.querySelectorAll('video').forEach(v => seen.observe(v)); }

  function drawPage() {
    const main = body().querySelector('.tu-main'), t = topic(), p = t.pages[pageAt], many = t.pages.length > 1;
    if (seen) seen.disconnect();
    main.querySelectorAll('video').forEach(v => { v.pause(); v.removeAttribute('src'); v.load(); });   // let go of the last clips at once
    const arrow = (dir, label) => {
      const b = make('button', 'tu-arrow ' + (dir < 0 ? 'prev' : 'next')); b.type = 'button'; b.title = label; b.setAttribute('aria-label', label);
      b.disabled = !t.pages[pageAt + dir]; if (!many) b.hidden = true; b.onclick = () => turn(dir); return b;
    };
    const page = make('div', 'tu-page'); page.tabIndex = 0;   // Up / Down scroll a long page
    let long = p.blocks.filter(b => b.type !== 'link').length > 2;
    const name = pick(p.title); if (name) page.append(own(make('h3', 'tu-name', name)));   // a page may have its own heading
    p.blocks.forEach(b => {
      if (b.type === 'media') { page.append(mediaBox(b.media[lang()] || b.media.th || b.media.en)); return; }
      if (b.type === 'link') {   // a button to another page; left out when that page is not in this tutorial
        const [tid, pid] = b.to.split('/'), to = topics().find(x => x.id === tid), at = to ? to.pages.findIndex(x => x.id === pid) : -1;
        if (at >= 0) { const n = own(make('button', 'tu-link', pick(b.text))); n.type = 'button'; n.onclick = () => jump(to, at); page.append(n); }
        return;
      }
      const text = pick(b.text), n = own(make('div', 'tu-text')), runs = b.runs && b.runs[b.text[lang()] ? lang() : b.text.th ? 'th' : 'en'];
      write(n, runs || pieces(text), b);
      if (plain(text).length > 160) long = true; page.append(n);
    });
    page.classList.toggle('long', long);   // reading text starts at the left; a short caption sits in the middle
    const dots = make('div', 'tu-dots');
    if (many) t.pages.forEach((_, i) => { const d = make('button', 'tu-dot'); d.type = 'button'; d.setAttribute('aria-label', `${i + 1} / ${t.pages.length}`); if (i === pageAt) d.setAttribute('aria-current', 'true'); d.onclick = () => { pageAt = i; drawPage(); }; dots.append(d); });
    const foot = make('div', 'tu-foot'), all = topics(), after = all[all.indexOf(t) + 1]; foot.append(dots);
    if (after && !t.pages[pageAt + 1]) {   // read to the end: straight on to the next topic, also into the next main heading
      const b = make('button', 'tu-after'); b.type = 'button'; b.title = pick(after.title); own(b.appendChild(make('span', 'tu-after-name', pick(after.title)))).before(make('span', '', 'หัวข้อถัดไป:'));
      b.onclick = () => jump(after, 0);
      foot.append(b);
    }
    main.replaceChildren(own(make('h2', 'tu-title', pick(t.title))), arrow(-1, 'หน้าก่อนหน้า'), page, arrow(1, 'หน้าถัดไป'), foot);
    if (online === false) main.append(make('div', 'tu-offline', 'ออฟไลน์ กำลังแสดงเนื้อหาที่เคยโหลดไว้'));
    seen = new IntersectionObserver(list => list.forEach(e => { e.target.dataset.inView = e.isIntersecting ? '1' : ''; playClip(e.target); }), { root: page, threshold: 0.25 });
    watchClips(page);
  }

  // a ? somewhere in the app asked for a page (tutorial_hints.js); kept until the tutorial is here, then used once
  let want = null;
  try { const w = JSON.parse(localStorage.getItem('bp3_tutorial_want') || 'null'); if (w && Date.now() - w.at < 20000) want = w; } catch (_) {}
  function follow() {
    const t = want && topics().find(x => x.id === want.topic); if (!t) return false;
    const s = doc.sections.find(x => x.topics.includes(t)); shut.delete(s.id);
    const page = Math.max(0, t.pages.findIndex(p => p.id === want.page)); want = null; topicId = t.id; pageAt = page;
    try { localStorage.setItem(SEEN, t.id); } catch (_) {}
    return true;
  }
  const wanted = (w) => { want = w; if (doc && drawn === 'full' && isOpen() && follow()) { drawSide(); drawPage(); showTopic(); } };
  const showTopic = () => body()?.querySelector('.tu-topic[aria-current]')?.scrollIntoView({ block: 'nearest' });
  window.addEventListener('storage', (e) => { if (e.key === 'bp3_tutorial_want' && e.newValue) { try { wanted(JSON.parse(e.newValue)); } catch (_) {} } });
  window.addEventListener('bp3:tutorial-want', (e) => wanted(e.detail));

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
    const on = 0.2126 * r + 0.7152 * g + 0.0722 * bl > 0.21 ? '#14161a' : '#ffffff';
    if (win.style.getPropertyValue('--tu-on') !== on) win.style.setProperty('--tu-on', on);
  }

  // ask the site only when the window is opened; clips rest while nobody can see them
  let open = false;
  function watch() {
    const now = isOpen() && !document.hidden;
    if (now === open) return; open = now;
    if (now) { draw(); load(); }
    body()?.querySelectorAll('video').forEach(playClip);
  }
  function start() {
    const win = document.getElementById('win-tutorial'); if (!win) return;
    new ResizeObserver(watch).observe(win); document.addEventListener('visibilitychange', watch); watch();
    ink(); new MutationObserver(ink).observe(document.documentElement, { attributes: true, attributeFilter: ['style'] });
    let shown = lang(); setInterval(() => { if (open && lang() !== shown) { shown = lang(); if (doc && drawn === 'full') draw(); } }, 1000);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
