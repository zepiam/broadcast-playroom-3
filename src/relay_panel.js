/* ยิงสตรีมพร้อมกันหลายเว็บไซต์ (multistream relay) — the relay window, the far-left menu badge, the live row in each platform
   card, the disconnect / quit warnings and the relay notices in the live chat. Backend: relay_service.py. */
(function () {
  'use strict';
  const PLAT_ORDER = ['twitch', 'youtube', 'kick', 'tiktok', 'mylive', 'soop'];
  const NAMES = { twitch: 'Twitch', youtube: 'YouTube', kick: 'KICK', tiktok: 'TikTok', mylive: 'MyLive', soop: 'SOOP' };
  const KEY_ONLY = { youtube: 1, mylive: 1, kick: 1 };          // server built in: the user pastes the key only
  const PASTE_URL = { tiktok: 1, soop: 1 };                     // the user pastes URL and key
  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const $ = (id) => document.getElementById(id);
  const pIcon = (t) => t.kind === 'custom' || !NAMES[t.id] ? '<span class="rl-pic rl-pic-custom" aria-hidden="true">R</span>'
    : `<img class="rl-pic" src="/logo/${esc(t.id)}" alt="" onerror="this.style.visibility='hidden'">`;
  const tName = (t) => esc(t.kind === 'custom' ? (t.name || 'Custom RTMP') : t.label);
  let full = null, compact = null, twitchServers = null, obs = null, speed = null, manualMbps = 0, obsKbps = null;
  const pendingKeys = {};   // key typed but not saved yet, per destination: kept across list redraws
  let lastObsAt = 0, twitchTriedAt = 0, speedTimer = null, busyCompact = false, busyFull = false, renderedTargets = '';

  const mbps = (bps) => (bps / 1e6);
  const fmtRate = (bps) => { const m = mbps(bps || 0); return m >= 10 ? m.toFixed(0) : m.toFixed(1); };
  const fmtTime = (s) => { s = Math.max(0, Math.floor(s || 0)); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60; return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(x).padStart(2, '0'); };
  const fmtBytes = (b) => b >= 1e9 ? (b / 1e9).toFixed(2) + ' GB' : (b / 1e6).toFixed(0) + ' MB';
  const isOpen = () => { const w = $('win-relay'); return !!w && w.style.display !== 'none' && getComputedStyle(w).display !== 'none'; };

  async function api(path, body) {
    const opt = body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
    const r = await fetch(path, opt); const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || ('HTTP ' + r.status));
    return j;
  }

  // ------------------------------------------------------------------ compact status: rail badge + card rows
  async function pollCompact() {
    if (busyCompact) return; busyCompact = true;
    try { compact = await api('/api/relay/compact'); renderRail(); renderCards(); renderDeck(); } catch (_) {}
    finally { busyCompact = false; }
  }

  function renderRail() {
    const b = $('btnRailRelay'); if (!b || !compact) return;
    const on = compact.targets > 0;
    b.classList.toggle('relay-on', on);
    b.classList.toggle('relay-warn', on && compact.level === 'warn');
    b.classList.toggle('relay-down', on && compact.level === 'down');
    const t = b.querySelector('.relay-rail-title'), r = b.querySelector('.relay-rail-rate');
    if (t) t.textContent = compact.level === 'down' ? 'Relay ✕' : (compact.level === 'warn' ? 'Relay ⚠' : 'Relay On');
    if (r) r.textContent = fmtRate(compact.out_bitrate);
    b.title = on ? `ยิงสตรีมพร้อมกันหลายเว็บไซต์: กำลังถ่ายทอด ${compact.live}/${compact.targets} ปลายทาง · ${fmtRate(compact.out_bitrate)} Mbps` : 'ยิงสตรีมพร้อมกันหลายเว็บไซต์';
  }

  function cardsFor(key) {
    // every copy of the platform card (the app can hold more than one), matched by button rather than by id
    return Array.from(document.querySelectorAll('[id="btn-plat-' + key + '"]')).map((btn) => {
      const controls = btn.closest('.plat-controls-row');
      return controls && controls.parentElement ? { card: controls.parentElement, controls } : null;
    }).filter(Boolean);
  }

  function renderCards() {
    const rows = (compact && compact.targets_state) || {};
    PLAT_ORDER.forEach((key) => {
      const st = rows[key];
      cardsFor(key).forEach((c) => {
        let row = c.card.querySelector(':scope > .plat-relay-row');
        if (!st) {
          if (row) row.remove();
          c.card.classList.remove('plat-card-relay-live', 'plat-card-relay-warn');
          return;
        }
        if (!row) {
          row = document.createElement('div'); row.dataset.relayRow = key;
          row.title = 'คลิกเพื่อเปิดหน้ายิงสตรีมพร้อมกันหลายเว็บไซต์'; row.style.cursor = 'pointer';
          row.addEventListener('click', () => openRelay());
        }
        if (row.nextElementSibling !== c.controls) c.card.insertBefore(row, c.controls);   // under the title row, above the buttons
        row.className = 'plat-relay-row st-' + st.state;
        let left = '', right = '';
        if (st.state === 'live') { left = '🟢 กำลังถ่ายทอด · ' + esc(st.server || ''); right = fmtRate(st.bitrate) + ' Mbps · ' + fmtTime(st.uptime); }
        else if (st.state === 'delaying') { left = '⏳ รอครบเวลาดีเลย์'; right = fmtTime(st.left); }
        else if (st.state === 'ending') { left = '⏳ กำลังส่งส่วนที่ดีเลย์ไว้'; right = fmtTime(st.left); }
        else if (st.state === 'connecting') { left = '🟡 กำลังเชื่อมต่อ'; right = esc(st.server || ''); }
        else if (st.state === 'reconnecting') { left = '🟡 กำลังเชื่อมต่อใหม่'; right = st.down_for ? fmtTime(st.down_for) : ''; }
        else if (st.state === 'stopped_here') { left = '⚪ หยุดยิงสตรีมแล้ว'; right = ''; }
        else { left = '⚪ ' + esc(st.state); }
        const html = `<span class="rr-l">${left}</span><span class="rr-r">${right}</span>`;
        if (row._html !== html) { row._html = html; row.innerHTML = html; }
        c.card.classList.toggle('plat-card-relay-live', st.state === 'live' || st.state === 'ending');
        c.card.classList.toggle('plat-card-relay-warn', st.state === 'connecting' || st.state === 'reconnecting');
      });
    });
  }

  // ------------------------------------------------------------------ live panel above the main window's chat
  // Shown only while OBS is sending to BP3. Folds to one line while all is well, opens again when a destination has a problem.
  const deck = { el: null, key: '', fold: null, calmAt: 0, asked: {} };
  const inMain = !new URLSearchParams(location.search).has('popout');
  const isSending = (d) => ['live', 'connecting', 'reconnecting', 'delaying', 'ending'].includes(d.state);
  const SHORT = { no_key: 'ยังไม่ใส่สตรีมคีย์', no_url: 'ยังไม่ใส่ URL', no_chat: 'ยังไม่ต่อแชท', stopped_here: 'หยุดแล้ว', held: 'พร้อม' };
  const PROBLEM = ['no_key', 'no_url', 'no_chat'];
  function destView(d) {
    if (d.state === 'live') return d.drop_rate > 0.05 ? { cls: 'warn', text: `ออกอยู่ · เฟรมตก ${Math.round(d.drop_rate * 100)}%`, act: 'stop' } : { cls: 'ok', text: `ออกอยู่ · ${fmtRate(d.bitrate)} Mbps`, act: 'stop' };
    if (d.state === 'delaying') return { cls: '', text: `รอดีเลย์ ${fmtTime(d.left)}`, act: 'stop' };
    if (d.state === 'ending') return { cls: 'ok', text: `ส่งส่วนที่ดีเลย์ ${fmtTime(d.left)}`, act: 'cut' };
    if (d.state === 'reconnecting') return { cls: 'warn', text: 'หลุด กำลังต่อใหม่', act: 'stop' };
    if (d.state) return { cls: 'warn', text: 'กำลังเชื่อมต่อ', act: 'stop' };
    if (d.skip === 'no_chat' && deck.asked[d.id] > Date.now()) return { cls: 'warn', text: 'กำลังต่อแชท', act: '' };
    if (!d.skip) return { cls: '', text: 'กำลังเริ่ม', act: '' };
    return { cls: PROBLEM.includes(d.skip) ? 'warn' : '', text: SHORT[d.skip] || '', act: d.skip === 'no_chat' ? 'chat' : PROBLEM.includes(d.skip) ? 'setup' : 'go' };
  }
  const ACT = { stop: ['หยุด', 'stop'], cut: ['ตัดทันที', 'stop'], go: ['ยิง', 'go'], chat: ['ต่อแชท', ''], setup: ['ตั้งค่า', ''] };
  function renderDeck() {
    if (!inMain) return;
    const p = compact && compact.panel, list = $('chatList');
    if (!p || !list) { if (deck.el) { deck.el.remove(); deck.el = null; } deck.key = ''; deck.trouble = undefined; deck.fold = null; deck.asked = {}; return; }
    if (!deck.el) {
      const el = document.createElement('section'); el.id = 'relayDeck'; el.className = 'rd'; el.setAttribute('aria-label', 'แผงคุมไลฟ์');
      el.innerHTML = `<div class="rd-head"><i class="rd-dot"></i><div class="rd-txt"><b class="rd-title"><span data-t></span> <span data-clock></span></b><span class="rd-sub" data-sub></span></div>
        <span class="rd-icons" data-icons></span><button type="button" class="rd-btn go" data-all="go"></button><button type="button" class="rd-btn stop" data-all="stop">หยุดทุกเว็บ</button>
        <button type="button" class="rd-btn" data-all="setup">ตั้งค่า</button><button type="button" class="rd-btn" data-all="fold"></button><button type="button" class="tu-hint" data-tu-hint="relay.deck" title="อธิบายส่วนนี้" aria-label="อธิบายส่วนนี้">?</button></div><div class="rd-grid" data-grid></div>`;
      el.addEventListener('click', deckClick); deck.el = el;
      const head = list.parentNode.querySelector('.chat-panel-header'); if (head) head.after(el); else list.before(el);
    }
    const el = deck.el, q = (s) => el.querySelector(s), set = (n, t) => { if (n._src !== t) { n._src = t; n.textContent = t; } };
    const dest = p.dest, views = dest.map(destView), live = dest.filter((d) => d.state === 'live' || d.state === 'ending'), sending = dest.filter(isSending), ready = dest.filter((d) => d.skip === 'held' || d.skip === 'stopped_here');
    // what is wrong right now; a change of this takes back the user's fold or unfold
    const trouble = dest.filter((d, i) => views[i].cls === 'warn').map((d) => d.id + (PROBLEM.includes(d.skip) ? d.skip : 'x')).join() || (sending.length ? '' : 'idle');
    if (deck.trouble !== trouble) { deck.trouble = trouble; deck.fold = null; deck.calmAt = Date.now(); }
    const folded = deck.fold !== null ? deck.fold : (!trouble && Date.now() - deck.calmAt > 8000);
    const atEnd = list.scrollHeight - list.clientHeight - list.scrollTop < 36;
    const state = live.length ? 'live' : sending.length ? 'busy' : 'wait';
    el.dataset.state = state; el.classList.toggle('rd-folded', folded); el.classList.toggle('rd-trouble', state === 'live' && !!trouble);
    set(q('[data-t]'), !compact.obs_in ? 'OBS หยุดแล้ว กำลังส่งส่วนที่ดีเลย์ไว้' : state === 'live' ? 'กำลังไลฟ์' : state === 'busy' ? 'กำลังเริ่มไลฟ์' : dest.length ? 'OBS ส่งภาพมาแล้ว ยังไม่ออกเว็บไหน' : 'OBS ส่งภาพมาแล้ว แต่ยังไม่ได้เปิดปลายทาง');
    deck.since = state === 'live' && compact.obs_in ? p.out_since : 0; deckClock();
    const video = p.height ? `${p.height}p${p.fps ? Math.round(p.fps) : ''}` : '', inRate = p.in_bitrate ? fmtRate(p.in_bitrate) + ' Mbps' : '';
    set(q('[data-sub]'), (state === 'wait' ? [video, inRate] : [trouble || live.length < dest.length ? `ออก ${live.length} จาก ${dest.length} เว็บ` : `ออก ${live.length} เว็บ ปกติทุกเว็บ`, video, folded ? '' : inRate]).filter(Boolean).join(' · '));
    const key = JSON.stringify([folded, dest.map((d, i) => [d.id, d.label, views[i].act])]);
    if (deck.key !== key) {
      // rebuilt only when a button changes, so a click never lands on a button that was just replaced
      deck.key = key;
      q('[data-icons]').innerHTML = folded ? dest.map((d) => `<span data-ic="${esc(d.id)}">${pIcon(d)}</span>`).join('') : '';
      q('[data-grid]').innerHTML = folded ? '' : dest.map((d, i) => {
        const a = ACT[views[i].act], name = d.kind === 'custom' ? ' data-i18n-skip' : '';
        const btn = a ? `<button type="button" class="rd-btn ${a[1]}" data-act="${views[i].act}" data-id="${esc(d.id)}">${a[0]}</button>` : '';
        return `<div class="rd-card" data-card="${esc(d.id)}">${pIcon(d)}<div class="rd-txt"><b${name} title="${esc(d.label)}">${esc(d.label)}</b><span data-st></span></div>${btn}</div>`;
      }).join('');
    }
    dest.forEach((d, i) => {
      const c = q(`[data-card="${CSS.escape(d.id)}"]`), ic = q(`[data-ic="${CSS.escape(d.id)}"]`);
      if (c) { c.className = 'rd-card ' + views[i].cls; set(c.querySelector('[data-st]'), views[i].text); }
      if (ic) ic.className = isSending(d) ? '' : 'off';
    });
    const go = q('[data-all=go]'); go.hidden = folded || !compact.obs_in || !ready.length || (sending.length > 0 && ready.length < 2); set(go, sending.length ? `ยิงอีก ${ready.length} เว็บ` : `เริ่มยิง ${ready.length} เว็บ`);
    q('[data-all=stop]').hidden = folded || sending.length < 2;
    q('[data-all=setup]').hidden = dest.length > 0;
    const f = q('[data-all=fold]'); f.hidden = !dest.length; set(f, folded ? 'ขยายแผง' : 'ย่อ'); f.setAttribute('aria-expanded', String(!folded));
    if (atEnd) list.scrollTop = list.scrollHeight;
  }
  function deckClock() { const c = deck.el && deck.el.querySelector('[data-clock]'); if (c) c.textContent = deck.since ? fmtTime(Date.now() / 1000 - deck.since) : ''; }
  async function deckSend(act, ids) {
    try { for (const id of ids) await api('/api/relay/target/' + act, { id }); }
    catch (_) { window.showToast && window.showToast(act === 'start' ? '⚠️ เริ่มยิงสตรีมไม่สำเร็จ ลองอีกครั้ง' : '⚠️ หยุดยิงสตรีมไม่สำเร็จ ลองอีกครั้ง'); }
    pollCompact();
  }
  function deckClick(e) {
    const b = e.target.closest('button'); const p = compact && compact.panel; if (!b || !p) return;
    const dest = p.dest;
    if (b.dataset.all === 'fold') { deck.fold = !deck.el.classList.contains('rd-folded'); renderDeck(); return; }
    if (b.dataset.all === 'setup' || b.dataset.act === 'setup') { openRelay(); return; }
    if (b.dataset.all === 'go') { b.disabled = true; deckSend('start', dest.filter((d) => d.skip === 'held' || d.skip === 'stopped_here').map((d) => d.id)).finally(() => { b.disabled = false; }); return; }
    if (b.dataset.all === 'stop') {
      dangerBox('หยุดยิงสตรีมทุกเว็บ?', 'การถ่ายทอดสดทุกเว็บจะสิ้นสุดลง ส่วน OBS ยังส่งภาพมาที่ BP3 ต่อ กดยิงใหม่ได้', 'หยุดทุกเว็บ', () => deckSend('stop', dest.filter(isSending).map((d) => d.id))); return;
    }
    const d = dest.find((x) => x.id === b.dataset.id); if (!d) return;
    if (b.dataset.act === 'go') { b.disabled = true; deckSend('start', [d.id]).finally(() => { b.disabled = false; }); }
    else if (b.dataset.act === 'chat') {
      const chan = savedChannel(d.id);
      if (chan) { deck.asked[d.id] = Date.now() + 15000; mainCmd({ type: 'connect', key: d.id, target: chan }); renderDeck(); } else chatFirst(d);
    } else {
      const name = d.label;
      dangerBox(`หยุดยิงสตรีมไปที่ ${name}?`, `การถ่ายทอดสดบน ${name} จะสิ้นสุดลง ส่วนปลายทางอื่นยังถ่ายทอดสดต่อตามปกติ`, 'หยุดยิงสตรีม', () => deckSend('stop', [d.id]));
    }
  }

  // ------------------------------------------------------------------ window
  function openRelay() { if (typeof window.openToolWindow === 'function') window.openToolWindow('relay'); lastObsAt = Date.now(); setTimeout(() => { if (isOpen()) refreshFull(true); }, 50); }
  window.openRelayPanel = openRelay;

  async function refreshFull(force) {
    if (busyFull) return; busyFull = true;
    try {
      const extras = [];   // fetched alongside, so the page draws as soon as the status arrives
      // an empty or failed list is fetched again (v3.159-3.161 drew the cached page with [] and never fetched the list)
      if ((!twitchServers || !twitchServers.length) && Date.now() - twitchTriedAt > 10000) {
        twitchTriedAt = Date.now();
        extras.push(api('/api/relay/twitch-servers').then((r) => { const l = r.servers || []; if (l.length) twitchServers = l; }, () => {}));
      }
      if (force || !obs) extras.push(api('/api/relay/obs').then((r) => { obs = r; }, () => { obs = obs || { linked: false }; }));
      if (obsKbps === null) extras.push(api('/api/relay/obs-bitrate').then((r) => { obsKbps = r; }, () => { obsKbps = { kbps: 0 }; }));
      full = await api('/api/relay/status');
      render(); saveCache();
      if (extras.length) { await Promise.all(extras); renderedTargets = ''; render(); }
    } catch (e) {
      const body = $('relayBody'); if (body && !full) body.innerHTML = `<div class="rl-sec">โหลดหน้ายิงสตรีมพร้อมกันหลายเว็บไซต์ไม่ได้: ${esc(e.message)}</div>`;
    } finally { busyFull = false; }
  }
  // the last layout (no keys, no live state) so the window shows its page at once while fresh data loads
  function saveCache() {
    try {
      const c = Object.assign({}, full, { obs_streaming_in: false, live_count: 0, log: [], in_info: {},
        targets: (full.targets || []).map((t) => Object.assign({}, t, { state: 'idle', history: [] })),
        twitch_servers: twitchServers && twitchServers.length ? twitchServers : undefined });
      localStorage.setItem('bp3_relay_cache', JSON.stringify(c));
    } catch (_) {}
  }
  function paintFromCache() {
    if (full) return;
    try { const c = JSON.parse(localStorage.getItem('bp3_relay_cache') || 'null'); if (c && c.targets) { const keep = twitchServers; twitchServers = (keep && keep.length) ? keep : (c.twitch_servers || []); full = c; render(); full = null; twitchServers = keep; renderedTargets = ''; } } catch (_) {}
  }

  function render() {
    const body = $('relayBody'); if (!body || !full) return;
    if (!body.dataset.built) { body.dataset.built = '1'; body.innerHTML = skeleton(); wireStatic(); }
    const on = full.enabled;
    $('rlEnable').checked = on;
    $('rlTools').classList.toggle('rl-off', !on);
    $('rlTools').setAttribute('aria-disabled', on ? 'false' : 'true');
    document.querySelectorAll('input[name=rlHold]').forEach((r) => { r.checked = (r.value === '1') === !!full.hold; });
    renderLive(); renderObs(); renderTargets(); renderSpeed(); renderLog();
  }

  function skeleton() {
    return `
    <div class="rl-gate">
      <span class="rl-gate-title" style="display:inline-flex;align-items:center;gap:8px">ยิงสตรีมพร้อมกันหลายเว็บไซต์ <button type="button" class="tu-hint" data-tu-hint="win.relay" title="อธิบายส่วนนี้" aria-label="อธิบายส่วนนี้">?</button></span>
      <label class="rl-switch" title="เปิด/ปิด ยิงสตรีมพร้อมกันหลายเว็บไซต์"><input type="checkbox" id="rlEnable" aria-label="ยิงสตรีมพร้อมกันหลายเว็บไซต์"><span></span></label>
    </div>
    <div class="rl-tools" id="rlTools">
      <div id="rlLive"></div>
      <section class="rl-sec"><h3>การเชื่อมต่อ OBS</h3><div id="rlObs"></div></section>
      <section class="rl-sec"><h3>เมื่อกดเริ่มสตรีมใน OBS</h3>
        <label class="rl-hold"><input type="radio" name="rlHold" value="0"><span><b>ยิงทันทีทุกเว็บที่พร้อม</b></span></label>
        <label class="rl-hold"><input type="radio" name="rlHold" value="1"><span><b>รอให้กดยิงเอง</b><small>ดูภาพและเสียงให้เรียบร้อยก่อน แล้วกดยิงจากแผงเหนือแชทในหน้าหลัก</small></span></label>
        <div class="rl-muted">เปลี่ยนระหว่างไลฟ์จะมีผลตอนเริ่มสตรีมครั้งถัดไป</div></section>
      <section class="rl-sec"><h3>ปลายทางการถ่ายทอดสด</h3>
        <div class="rl-muted" style="margin-bottom:8px">ระบบจะส่งสัญญาณไปยังแพลตฟอร์มที่เชื่อมต่อแชทไว้ในหน้าหลักเท่านั้น ส่วน Custom RTMP ส่งได้โดยไม่ต้องเชื่อมต่อแชท สตรีมคีย์จะถูกเข้ารหัสและเก็บไว้ในเครื่องนี้</div>
        <div id="rlTargets" class="rl-target-grid"></div>
        <div class="rl-row rl-add-row"><span class="rl-tray" id="rlHiddenTray"></span><button type="button" class="rl-btn" id="rlAddCustom">＋ เพิ่ม Custom RTMP</button></div>
      </section>
      <section class="rl-sec"><h3>ทดสอบความเร็วอินเทอร์เน็ต</h3><div id="rlSpeed"></div></section>
      <details class="rl-sec rl-howto" id="rlHowto">
        <summary style="cursor:pointer;font-weight:700;color:#f2f3f5">วิธีใช้งาน</summary>
        <ol>
          <li>เปิดสวิตช์ ยิงสตรีมพร้อมกันหลายเว็บไซต์ ด้านบน</li>
          <li>ตั้งค่า OBS ให้ส่งสัญญาณมาที่ BP3 กดปุ่มตั้งค่าอัตโนมัติ หรือคัดลอก Server และ Stream Key ไปใส่ใน OBS เอง</li>
          <li>ใส่สตรีมคีย์ของแต่ละแพลตฟอร์ม แล้วเปิดสวิตช์ของปลายทางที่ต้องการ</li>
          <li>ทดสอบความเร็วอินเทอร์เน็ต เพื่อดูว่ารองรับได้กี่ปลายทาง</li>
          <li>เชื่อมต่อแชทของแพลตฟอร์มนั้นในหน้าหลัก แล้วเริ่มสตรีม ระบบจะส่งสัญญาณไปทุกปลายทางที่เชื่อมต่อแชทไว้</li>
          <li>ระหว่างถ่ายทอดสดต้องเปิดโปรแกรมนี้ไว้ หากปิดโปรแกรม การถ่ายทอดสดทุกปลายทางจะหยุดทันที</li>
        </ol>
      </details>
      <details class="rl-sec"><summary style="cursor:pointer;font-weight:700;color:#f2f3f5">บันทึกเหตุการณ์</summary><div class="rl-log" id="rlLog" style="margin-top:8px"></div></details>
    </div>`;
  }

  function wireStatic() {
    const setEnabled = async (on) => {
      try { full = await api('/api/relay/enable', { on }); } catch (err) { alertBox('เปิดระบบไม่สำเร็จ: ' + err.message); }
      refreshFull(true); pollCompact();
    };
    $('rlEnable').addEventListener('change', (e) => {
      const on = e.target.checked;
      const n = liveCount();
      if (on || !n) return setEnabled(on);
      e.target.checked = true;                 // stays on until the user confirms
      const text = `ขณะนี้กำลังยิงสตรีมอยู่ ${n} ปลายทาง หากปิด การยิงสตรีมทุกปลายทางจะหยุดทันที`;
      dangerBox('ปิดระบบยิงสตรีมพร้อมกันหลายเว็บไซต์?', text, 'ปิดและหยุดยิงสตรีม', () => { $('rlEnable').checked = false; setEnabled(false); });
    });
    document.querySelectorAll('input[name=rlHold]').forEach((r) => r.addEventListener('change', () => { if (r.checked) saveSettings({ hold: r.value === '1' }); }));
    try { if (!localStorage.getItem('bp3_relay_howto_seen')) { $('rlHowto').open = true; if (isOpen()) localStorage.setItem('bp3_relay_howto_seen', '1'); } } catch (_) {}
    $('rlAddCustom').addEventListener('click', () => {
      const customs = (full.targets || []).filter((t) => t.kind === 'custom').map((t) => ({ id: t.id.slice(7), name: t.name, url: t.url, enabled: t.enabled }));
      if (customs.length >= 8) return;
      customs.push({ name: 'Custom RTMP ' + (customs.length + 1), url: '', enabled: false });
      saveSettings({ customs });
    });
  }

  // ---- step 1: OBS
  function renderObs() {
    const el = $('rlObs'); if (!el) return;
    const url = full.ingest_url;
    const manual = `<div class="rl-muted rl-obs-help">หากต้องการตั้งค่าเอง ให้คัดลอก URL ด้านล่างไปใส่ใน OBS ที่ Settings › Stream › Service: Custom แล้ววางในช่อง Server และใส่ Stream Key ตามที่แสดง</div>
      <div class="rl-copy"><span class="rl-copy-l">Server</span><span class="rl-code" id="rlIngestUrl">${esc(url)}</span><button type="button" class="rl-btn rl-sm" data-copy="${esc(url)}">คัดลอก</button></div>
      <div class="rl-copy"><span class="rl-copy-l">Stream Key</span><span class="rl-code">bp3</span><button type="button" class="rl-btn rl-sm" data-copy="bp3">คัดลอก</button></div>`;
    let html = '';
    if (!full.listening && full.enabled) html += `<div class="rl-row"><span class="rl-tag bad">เปิดพอร์ตรับสัญญาณไม่ได้</span><span class="rl-muted">มีโปรแกรมอื่นใช้พอร์ต 1935–1944 อยู่</span></div>`;
    if (!obs || !obs.linked) {
      html += `<div class="rl-row"><span class="rl-tag warn">ยังไม่ได้เชื่อมต่อ OBS กับ BP3</span><button type="button" class="rl-btn rl-sm" id="rlOpenObsLink">ตั้งค่าการเชื่อมต่อ OBS</button></div>
               <div class="rl-muted">เมื่อเชื่อมต่อ OBS แล้ว BP3 จะตั้งค่า OBS ให้อัตโนมัติได้</div>`;
    } else if (obs.pointed) {
      html += `<div class="rl-row"><span class="rl-tag ok">OBS ส่งสัญญาณมาที่ BP3 แล้ว</span>${full.obs_pointed_saved ? '<button type="button" class="rl-btn rl-sm" id="rlObsRestore">คืนค่า OBS เดิม</button>' : ''}</div>
               ${full.obs_pointed_saved ? '<div class="rl-muted">หากต้องการสตรีมไปปลายทางเดียวโดยไม่ผ่าน BP3 ให้กด "คืนค่า OBS เดิม" ก่อน</div>' : ''}`;
    } else {
      html += `<div class="rl-row"><span class="rl-tag warn">OBS ยังส่งสัญญาณไปที่อื่น${obs.service ? ' · ' + esc(obs.service) : ''}</span>
               <button type="button" class="rl-btn rl-primary" id="rlObsPoint">ตั้งค่า OBS อัตโนมัติ</button></div>
               <div class="rl-muted">BP3 จะบันทึกค่าเดิมของ OBS ไว้ และคืนค่าได้ทุกเมื่อ</div>`;
      if (obs.multitrack) html += `<div class="rl-row"><span class="rl-tag warn">OBS เปิด Enhanced Broadcasting อยู่</span><span class="rl-muted">ตัวเลือกนี้จะไม่ถูกใช้เมื่อส่งสัญญาณผ่าน BP3</span></div>`;
    }
    html += manual;
    if (el.dataset.html !== html) { el.dataset.html = html; el.innerHTML = html; wireObs(el); }
  }

  function wireObs(el) {
    el.querySelectorAll('[data-copy]').forEach((b) => b.addEventListener('click', () => { try { navigator.clipboard.writeText(b.dataset.copy); b.textContent = 'คัดลอกแล้ว'; setTimeout(() => (b.textContent = 'คัดลอก'), 1500); } catch (_) {} }));
    const ol = $('rlOpenObsLink'); if (ol) ol.addEventListener('click', () => window.openToolWindow && window.openToolWindow('settings', 'obs'));
    const pt = $('rlObsPoint'); if (pt) pt.addEventListener('click', () => confirmBox('ตั้งค่า OBS อัตโนมัติ',
      'BP3 จะเปลี่ยนปลายทางสตรีมใน OBS ให้ส่งมาที่ BP3 และบันทึกค่าเดิมไว้ ระหว่างถ่ายทอดสดต้องเปิดโปรแกรมนี้ไว้ หากต้องการสตรีมไปปลายทางเดียวแบบเดิม ให้กด "คืนค่า OBS เดิม" ก่อน',
      'ตั้งค่า', async () => {
        try { obs = await api('/api/relay/obs/point', {}); } catch (e) { alertBox(e.message === 'obs-streaming' ? 'OBS กำลังสตรีมอยู่ กรุณาหยุดสตรีมก่อน แล้วลองอีกครั้ง' : 'ตั้งค่า OBS ไม่สำเร็จ: ' + e.message); }
        refreshFull(true);
      }));
    const rs = $('rlObsRestore'); if (rs) rs.addEventListener('click', async () => {
      try { obs = await api('/api/relay/obs/restore', {}); } catch (e) { alertBox(e.message === 'obs-streaming' ? 'OBS กำลังสตรีมอยู่ กรุณาหยุดสตรีมก่อน แล้วลองอีกครั้ง' : 'คืนค่าไม่สำเร็จ: ' + e.message); }
      refreshFull(true);
    });
  }

  // ---- step 2: targets
  function chatTag(t) {
    if (t.kind === 'custom') return '<span class="rl-tag">ไม่มีแชท</span>';
    if (t.chat_waiting) return '<span class="rl-tag warn" title="แชทจะเชื่อมต่อเองเมื่อห้องไลฟ์เปิด เปิดสวิตช์ยิงสตรีมไว้ได้เลย">แชทรอห้องไลฟ์เปิด</span>';
    return t.chat_connected ? '<span class="rl-tag ok">เชื่อมต่อแชทแล้ว</span>' : '<span class="rl-tag">ยังไม่เชื่อมต่อแชท</span>';
  }
  function keyRow(t, link) {
    const ph = t.has_key ? '••••••••••••' + esc(t.key_tail) : 'สตรีมคีย์';
    // a saved key shows only as dots in the box, which read as "empty" (owner 2026-12-19): say it is saved, in words
    return `<div class="rl-row"><input class="rl-input rl-key${t.has_key ? ' rl-key-saved' : ''}" type="text" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" translate="no" data-form-type="other" data-lpignore="true" data-f="key" placeholder="${ph}" aria-label="สตรีมคีย์ ${esc(t.label)}">
      <button type="button" class="rl-btn rl-sm rl-keysave" data-act="savekey"></button>
      <button type="button" class="rl-btn rl-sm" data-act="reveal" aria-label="แสดงสตรีมคีย์" title="แสดงสตรีมคีย์">👁</button>
      ${t.has_key ? '<button type="button" class="rl-btn rl-sm rl-danger" data-act="clearkey" aria-label="ลบสตรีมคีย์" title="ลบสตรีมคีย์">✕</button>' : ''}</div>
      ${link ? `<div><a class="rl-link" href="${esc(link)}" target="_blank" rel="noopener">รับสตรีมคีย์ ↗</a></div>` : ''}`;
  }
  // delay: this destination runs behind OBS. Off = sent at once, as always
  function delayRow(t) {
    const d = Number(t.delay) || 30, running = t.run_delay !== undefined && t.state !== 'ending', now = t.delay_on ? d : 0;
    const num = (k, v, label) => `<input class="rl-input rl-delay-n" type="text" inputmode="numeric" maxlength="3" autocomplete="off" data-delay="${k}" value="${v}" aria-label="${label}"><span class="rl-muted">${label}</span>`;
    return `<div class="rl-delay"><div class="rl-row"><label class="rl-delay-on"><input type="checkbox" data-delay="on"${t.delay_on ? ' checked' : ''}><span>เพิ่มดีเลย์</span></label>
      ${t.delay_on ? num('min', Math.floor(d / 60), 'นาที') + num('sec', d % 60, 'วินาที') : ''}</div>
      ${running && t.run_delay !== now ? '<div class="rl-delay-note">กำลังยิงสตรีมด้วยค่าเดิม ค่าใหม่จะใช้เมื่อกดหยุดยิงสตรีม แล้วกดยิงสตรีมต่อ</div>'
        : t.delay_on ? '<div class="rl-muted">ผู้ชมที่นี่จะเห็นช้ากว่า OBS ตามเวลานี้ ตั้งได้สูงสุด 5 นาที</div>' : ''}</div>`;
  }
  function targetHtml(t) {
    const links = Object.assign({}, full.fixed || {}, full.paste || {});
    const link = t.id === 'twitch' ? full.twitch_key_link : (links[t.id] || {}).key_link;
    let fields = '';
    if (t.kind === 'custom') {
      fields = `<div class="rl-row"><input class="rl-input" data-f="name" maxlength="40" value="${esc(t.name)}" placeholder="ชื่อปลายทาง เช่น Facebook" aria-label="ชื่อปลายทาง"></div>
        <div class="rl-row"><input class="rl-input" data-f="url" value="${esc(t.url)}" placeholder="rtmp://… หรือ rtmps://…" aria-label="RTMP URL"></div>` + keyRow(t, '') +
        `<div class="rl-row"><button type="button" class="rl-btn rl-sm rl-danger" data-act="delcustom">ลบปลายทาง</button></div>`;
    } else if (t.id === 'twitch') {
      const opts = (sel) => (twitchServers || []).map((s) => `<option value="${esc(s.url)}"${s.url === sel ? ' selected' : ''}>${esc(s.name)}</option>`).join('');
      fields = keyRow(t, link) + `<label class="rl-field"><span class="rl-muted">เซิร์ฟเวอร์หลัก</span><select class="rl-select" data-f="server">${opts(t.server || (twitchServers[0] || {}).url)}</select></label>
        <label class="rl-field"><span class="rl-muted">เซิร์ฟเวอร์สำรอง</span><select class="rl-select" data-f="backup"><option value="">ไม่ใช้</option>${opts(t.backup)}</select></label>
        <div class="rl-muted">หากเชื่อมต่อเซิร์ฟเวอร์หลักไม่ได้ 2 ครั้ง ระบบจะเปลี่ยนไปใช้เซิร์ฟเวอร์สำรอง</div>`;
    } else if (PASTE_URL[t.id]) {
      fields = `<div class="rl-row"><input class="rl-input" data-f="url" value="${esc(t.url)}" placeholder="Server URL" aria-label="Server URL ${esc(t.label)}"></div>` + keyRow(t, link) +
        (t.id === 'tiktok' ? '<div class="rl-muted">TikTok จะออก URL และสตรีมคีย์ใหม่ทุกครั้งที่เริ่มไลฟ์ ต้องใส่ใหม่ทุกครั้ง</div>' : '<div class="rl-muted">คัดลอก Server URL และ Stream Name จากหน้าตั้งค่าการไลฟ์ผ่านอุปกรณ์ภายนอกของ SOOP</div>');
    } else {
      fields = keyRow(t, link) + `<details class="rl-adv"><summary>เปลี่ยน URL</summary><div class="rl-row" style="margin-top:6px"><input class="rl-input" data-f="url" value="${esc(t.url)}" placeholder="เว้นว่างไว้เพื่อใช้ค่าเริ่มต้นของ ${esc(t.label)}" aria-label="URL ${esc(t.label)}"></div></details>`;
    }
    const hideBtn = t.kind === 'custom' ? '' : `<button type="button" class="rl-hide" data-act="hide" title="ซ่อนแพลตฟอร์มนี้" aria-label="ซ่อน ${tName(t)}">ซ่อน</button>`;
    return `<div class="rl-target${t.enabled ? '' : ' rl-tgt-off'}${t.state === 'live' ? ' rl-tgt-live' : ''}" data-id="${esc(t.id)}">
      <div class="rl-target-head">${pIcon(t)}<span class="rl-target-name">${tName(t)}</span>
        <span style="flex:1"></span>
        ${hideBtn}
        <label class="rl-switch" title="ส่งสัญญาณไปปลายทางนี้"><input type="checkbox" data-f="enabled"${t.enabled ? ' checked' : ''} aria-label="ส่งสัญญาณไปที่ ${tName(t)}"><span></span></label></div>
      <div class="rl-target-sub">${chatTag(t)}</div>
      <div class="rl-target-fields">${fields}${delayRow(t)}</div></div>`;
  }
  function renderTargets() {
    const el = $('rlTargets'); if (!el) return;
    const sig = JSON.stringify((full.targets || []).map((t) => [t.id, t.enabled, t.hidden, t.has_key, t.key_tail, t.url, t.server, t.backup, t.name, t.chat_connected, t.chat_waiting, t.state === 'live', t.delay_on, t.delay, t.run_delay, t.state === 'ending'])) + (twitchServers || []).length;
    if (sig === renderedTargets && el.childElementCount) return;
    const ae = document.activeElement;   // don't rebuild while typing or choosing (a clicked switch keeps focus but must not freeze the boxes)
    if (el.contains(ae) && (ae.tagName === 'SELECT' || (ae.tagName === 'INPUT' && ae.type !== 'checkbox'))) return;
    renderedTargets = sig;
    el.innerHTML = (full.targets || []).filter((t) => !t.hidden).map(targetHtml).join('');
    el.querySelectorAll('.rl-target').forEach(wireTarget);
    const tray = $('rlHiddenTray');
    if (tray) {
      const hid = (full.targets || []).filter((t) => t.hidden);
      tray.innerHTML = hid.map((t) => `<button type="button" class="rl-tray-btn" data-unhide="${esc(t.id)}" title="แสดง ${tName(t)}" aria-label="แสดง ${tName(t)}">${pIcon(t)}</button>`).join('');
      tray.querySelectorAll('[data-unhide]').forEach((b) => b.addEventListener('click', () => saveSettings({ targets: { [b.dataset.unhide]: { hidden: false } } })));
    }
  }
  function customsWith(id, change) {
    return (full.targets || []).filter((t) => t.kind === 'custom').map((t) => {
      const c = { id: t.id.slice(7), name: t.name, url: t.url, enabled: t.enabled };
      return t.id === id ? Object.assign(c, change) : c;
    });
  }
  function wireTarget(box) {
    const id = box.dataset.id; const custom = id.startsWith('custom:');
    const send = (change) => custom ? saveSettings({ customs: customsWith(id, change) }) : saveSettings({ targets: { [id]: change } });
    box.querySelectorAll('[data-f]').forEach((inp) => {
      const f = inp.dataset.f;
      const ev = (inp.type === 'checkbox' || inp.tagName === 'SELECT') ? 'change' : 'change';
      inp.addEventListener(ev, () => {
        if (f === 'enabled') {
          const t = (full.targets || []).find((x) => x.id === id) || {};
          if (inp.checked && !custom && !t.chat_connected) { inp.checked = false; return chatFirst(t); }
          return send({ enabled: inp.checked });
        }
        if (f === 'key') return;   // saved by the Save button or Enter (owner 2026-12-19), see below
        send({ [f]: inp.value.trim() });
      });
    });
    // delay: minutes and seconds are one value, saved when the user leaves both boxes (or presses Enter)
    const dly = box.querySelector('.rl-delay');
    const delayNow = () => { const n = (k) => { const x = dly.querySelector(`[data-delay="${k}"]`); return x ? Math.max(0, parseInt(x.value, 10) || 0) : 0; }; return Math.min(300, n('min') * 60 + n('sec')); };
    dly.querySelector('[data-delay="on"]').addEventListener('change', (e) => { const v = delayNow(); send(Object.assign({ delay_on: e.target.checked }, v ? { delay: v } : {})); });
    dly.querySelectorAll('.rl-delay-n').forEach((inp) => {
      inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); inp.blur(); } });
      inp.addEventListener('focusout', (e) => {
        if (e.relatedTarget && dly.contains(e.relatedTarget)) return;
        const v = delayNow(); if (v === tNow().delay && v) return;
        if (v) send({ delay: v }); else { renderedTargets = ''; setTimeout(renderTargets, 0); }          // nothing readable typed: back to the saved time
      });
    });
    // stream key: [บันทึก] while something is typed, [✔] once a key is saved and nothing new is typed
    const kin = box.querySelector('[data-f="key"]'), kbtn = box.querySelector('[data-act="savekey"]');
    const tNow = () => (full.targets || []).find((x) => x.id === id) || {};
    const keyState = () => {
      if (!kin || !kbtn) return;
      const typed = !kin.classList.contains('rl-shown') && kin.value.trim();
      const saved = !typed && tNow().has_key;
      kbtn.textContent = saved ? '✔' : 'บันทึก';
      kbtn.classList.toggle('rl-primary', !!typed); kbtn.classList.toggle('rl-key-ok', !!saved);
      kbtn.disabled = !typed;
      kbtn.title = saved ? 'บันทึกสตรีมคีย์แล้ว' : 'บันทึกสตรีมคีย์';
      kbtn.setAttribute('aria-label', kbtn.title);
    };
    const saveKey = () => {
      const v = kin && !kin.classList.contains('rl-shown') ? kin.value.trim() : '';
      if (!v) return;
      kin.value = ''; delete pendingKeys[id]; keyState();
      Promise.resolve(send({ key: v })).then(() => {   // the list does not redraw while the box keeps focus (Enter): update this card here
        keyState(); const t = tNow();
        if (t.has_key) { kin.placeholder = '••••••••••••' + (t.key_tail || ''); kin.classList.add('rl-key-saved'); }
      });
    };
    if (kin) {
      if (pendingKeys[id]) kin.value = pendingKeys[id];
      kin.addEventListener('input', () => { if (!kin.classList.contains('rl-shown')) { if (kin.value.trim()) pendingKeys[id] = kin.value; else delete pendingKeys[id]; } keyState(); });
      kin.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); saveKey(); } });
      kbtn && kbtn.addEventListener('click', saveKey);
      keyState();
    }
    box.querySelectorAll('[data-act]').forEach((b) => b.addEventListener('click', async () => {
      const act = b.dataset.act;
      if (act === 'reveal') {
        const inp = box.querySelector('[data-f="key"]');
        if (inp.classList.contains('rl-shown')) { inp.classList.remove('rl-shown'); inp.value = pendingKeys[id] || ''; return keyState(); }
        try { const r = await api('/api/relay/reveal', { id }); inp.classList.add('rl-shown'); inp.value = r.key || ''; } catch (_) {}
        keyState();
      } else if (act === 'clearkey') {   // ✕ sits next to the key box: ask first, a slip must not throw the key away
        dangerBox('ลบสตรีมคีย์', 'สตรีมคีย์ของปลายทางนี้จะถูกลบออกจากเครื่อง ถ้าจะยิงสตรีมไปที่นี่อีก ต้องไปรับคีย์มาใส่ใหม่', 'ลบสตรีมคีย์', () => send({ key: '', clear_key: true }));
      }
      else if (act === 'hide') {
        const t = (full.targets || []).find((x) => x.id === id) || {};
        if (t.state && !['idle', 'stopped_here'].includes(t.state)) return alertBox(`${tName(t)} กำลังถ่ายทอดสดอยู่ กรุณาหยุดยิงสตรีมก่อน จึงจะซ่อนได้`);
        // a key typed but not saved yet goes with the hide, so it is there when the card comes back
        const pend = kin && !kin.classList.contains('rl-shown') ? kin.value.trim() : '';
        if (pend) { kin.value = ''; delete pendingKeys[id]; }
        if (box.contains(document.activeElement)) document.activeElement.blur();   // the list waits while a box is being typed in
        send(pend ? { hidden: true, key: pend } : { hidden: true });
      }
      else if (act === 'delcustom') confirmBox('ลบปลายทาง', 'ชื่อ URL และสตรีมคีย์ของปลายทางนี้จะถูกลบออกจากเครื่อง', 'ลบ', () => saveSettings({ customs: customsWith(id, null).filter((c) => 'c' + c.id !== 'c' + id.slice(7)) }));
    }));
  }
  async function saveSettings(data) {
    try { full = await api('/api/relay/settings', data); renderedTargets = ''; render(); pollCompact(); }
    catch (e) { alertBox(String(e.message).startsWith('url') ? 'URL ไม่ถูกต้อง ต้องขึ้นต้นด้วย rtmp:// หรือ rtmps://' : 'บันทึกไม่สำเร็จ: ' + e.message); refreshFull(); }
  }

  // ---- step 3: speed test
  function streamKbps() { return (obsKbps && obsKbps.kbps) || (speed && speed.stream_kbps) || 6160; }
  function fits(up, kbps, headroom) { return up && kbps ? Math.max(0, Math.floor(up * (1 - headroom) / (kbps * 1.05 / 1000))) : 0; }
  function chosenCount() { return (full.targets || []).filter((t) => t.enabled && t.has_key && (t.kind === 'custom' ? t.url : true)).length; }
  function renderSpeed() {
    const el = $('rlSpeed'); if (!el) return;
    const s = speed || {}; const kb = streamKbps();
    let html = '';
    if (s.running) {
      const left = Math.max(0, Math.ceil(10 * (1 - (s.progress || 0))));
      html = `<div class="rl-row" style="justify-content:space-between"><b>กำลังทดสอบความเร็วอัปโหลด${s.city ? ' · เซิร์ฟเวอร์' + esc(s.city) : ''}</b><span class="rl-muted">เหลือ ${left} วินาที</span></div>
        <div class="rl-bar" style="margin-top:6px"><div style="width:${Math.round((s.progress || 0) * 100)}%"></div></div>
        <div class="rl-muted" style="margin-top:6px">ความเร็วขณะนี้ ${(s.mbps_now || 0).toFixed(1)} Mbps</div>`;
    } else {
      html = `<div class="rl-row"><button type="button" class="rl-btn rl-primary" id="rlSpeedGo">เริ่มทดสอบ 10 วินาที</button>
        <span class="rl-muted">วัดความเร็วอัปโหลดกับเซิร์ฟเวอร์ Cloudflare ที่ใกล้ที่สุด</span></div>`;
      const up = (s.result && s.result.upload_mbps) || manualMbps;
      if (up) {
        const n = fits(up, kb, manualMbps && !(s.result) ? 0.3 : 0.25); const chosen = chosenCount();
        const used = chosen * kb * 1.05 / 1000;
        const warn = chosen > n;
        const upTxt = up.toFixed ? up.toFixed(1) : up;
        const bigText = n >= 1 ? `รองรับได้ประมาณ ${n} ปลายทาง` : 'ความเร็วอัปโหลดไม่เพียงพอสำหรับบิตเรตนี้';
        const usedText = chosen ? `เปิดใช้งาน ${chosen} ปลายทาง ใช้ประมาณ ${used.toFixed(1)} จาก ${upTxt} Mbps` : 'ยังไม่ได้เปิดปลายทางใด';
        const warnText = warn ? ' · เกินกว่าที่อินเทอร์เน็ตรองรับ ภาพอาจกระตุกหรือหลุด แนะนำให้ลดจำนวนปลายทางหรือลดบิตเรตใน OBS' : '';
        html += `<div class="rl-result${warn || n < 1 ? ' rl-res-warn' : ''}">
          <div class="rl-result-big">${bigText}</div>
          <div class="rl-metrics">
            <div class="rl-metric"><b>${up.toFixed ? up.toFixed(1) : up} Mbps</b><span>ความเร็วอัปโหลด${s.result && s.result.city ? ' · ' + esc(s.result.city) : (manualMbps ? ' · ระบุเอง' : '')}</span></div>
            <div class="rl-metric"><b>${(kb / 1000).toFixed(1)} Mbps</b><span>บิตเรตต่อปลายทาง${obsKbps && obsKbps.source === 'obs' ? ' · จาก OBS' : (obsKbps && obsKbps.source === 'manual' ? ' · ระบุเอง' : ' · ค่าประมาณ')}</span></div>
            <div class="rl-metric"><b>25%</b><span>สำรองไว้กันภาพกระตุก</span></div></div>
          <div class="rl-muted">${usedText}${warnText}</div></div>`;
      }
      if (s.error && s.error !== 'cancelled') {
        html += `<div class="rl-result rl-res-warn"><div class="rl-result-big">เชื่อมต่อเซิร์ฟเวอร์ทดสอบไม่ได้</div>
          <div class="rl-muted" style="margin:4px 0 8px">ทดสอบที่ fast.com แทนได้ กด "Show more info" เพื่อดูค่า Upload แล้วระบุในช่องนี้</div>
          <div class="rl-row"><a class="rl-btn rl-sm" href="https://fast.com/" target="_blank" rel="noopener" style="display:inline-flex;align-items:center;text-decoration:none">เปิด fast.com</a>
          <input class="rl-input" id="rlManualUp" type="number" min="0" step="0.1" style="max-width:120px" placeholder="Upload Mbps" value="${manualMbps || ''}"><span class="rl-muted">Mbps</span></div></div>`;
      }
      html += `<details class="rl-adv" style="margin-top:8px"><summary>บิตเรตที่ใช้คำนวณ</summary><div class="rl-row" style="margin-top:6px">
        <input class="rl-input" id="rlKbps" type="number" min="0" step="100" style="max-width:120px" value="${full.bitrate_kbps || ''}" placeholder="${kb}"><span class="rl-muted">kbps รวมภาพและเสียง · เว้นว่างไว้เพื่ออ่านค่าจาก OBS</span></div>
        <div class="rl-muted" style="margin-top:4px">ทุกปลายทางได้บิตเรตเท่ากับที่ตั้งไว้ใน OBS เนื่องจาก BP3 ไม่เข้ารหัสภาพใหม่ KICK รองรับสูงสุด 8000 kbps</div></details>`;
    }
    if (el.dataset.html === html) return;
    if (el.contains(document.activeElement) && document.activeElement.tagName === 'INPUT') return;
    el.dataset.html = html; el.innerHTML = html;
    const go = $('rlSpeedGo'); if (go) go.addEventListener('click', startSpeed);
    const mu = $('rlManualUp'); if (mu) mu.addEventListener('change', () => { manualMbps = Math.max(0, parseFloat(mu.value) || 0); el.dataset.html = ''; renderSpeed(); });
    const kbps = $('rlKbps'); if (kbps) kbps.addEventListener('change', async () => { await saveSettings({ bitrate_kbps: parseInt(kbps.value, 10) || 0 }); obsKbps = null; refreshFull(); });
  }
  async function startSpeed() {
    try { speed = await api('/api/relay/speedtest/start', {}); } catch (_) { return; }
    renderSpeed(); clearInterval(speedTimer);
    speedTimer = setInterval(async () => {
      try { speed = await api('/api/relay/speedtest'); } catch (_) {}
      if (!speed || !speed.running) { clearInterval(speedTimer); speedTimer = null; }
      renderSpeed();
    }, 300);
  }

  // ---- step 4: live
  function spark(hist) {
    if (!hist || hist.length < 2) return '';
    const max = Math.max(...hist, 1); const n = hist.length;
    const pts = hist.map((v, i) => `${(i / (n - 1) * 600).toFixed(1)},${(26 - v / max * 22).toFixed(1)}`).join(' ');
    return `<svg class="rl-spark" viewBox="0 0 600 28" preserveAspectRatio="none" aria-hidden="true"><polyline fill="none" stroke="#22c55e" stroke-width="2" points="${pts}"/></svg>`;
  }
  const SKIP = { off: 'ปิดอยู่', no_key: 'ยังไม่ใส่สตรีมคีย์', no_url: 'ยังไม่ใส่ URL', no_chat: 'ยังไม่เชื่อมต่อแชท', stopped_here: 'หยุดยิงสตรีมแล้ว', held: 'รอกดยิง' };
  function tile(val, label, cls, title) {
    return `<div class="rl-tile${cls ? ' ' + cls : ''}"${title ? ` title="${esc(title)}"` : ''}><b>${val}</b><span>${label}</span></div>`;
  }
  function renderLive() {
    const el = $('rlLive'); if (!el) return;
    const live = full.obs_streaming_in; const rows = (full.targets || []);
    const active = rows.filter((t) => t.state && !['idle', 'stopped_here', 'delaying'].includes(t.state));
    const tail = !live && rows.some((t) => t.state === 'ending');
    const ready = rows.filter((t) => !t.skip);
    const info = full.in_info || {};
    const obsTile = live
      ? tile('ได้รับแล้ว', 'สัญญาณจาก OBS', 'ok', 'BP3 ได้รับสัญญาณจาก OBS แล้ว')
      : tile(obs && obs.streaming && !obs.pointed ? 'ส่งไปที่อื่น' : 'รอสัญญาณ', 'สัญญาณจาก OBS', obs && obs.streaming && !obs.pointed ? 'warn' : '',
             'กด Start Streaming ใน OBS');
    const vid = live && info.height ? `${info.height}p${info.fps ? Math.round(info.fps) : ''}` : '-';
    const vidTip = live && info.height ? [`${info.width}x${info.height}`, info.fps ? info.fps + ' fps' : '', info.vcodec, info.acodec, info.encoder].filter(Boolean).join(' · ') : '';
    const liveCls = live ? (full.live_count < active.length ? 'warn' : (full.live_count ? 'ok' : '')) : '';
    let html = '<div class="rl-strip">' +
      tile(live ? fmtTime(Date.now() / 1000 - full.live_since) : '0:00', 'ระยะเวลาไลฟ์', live ? 'ok' : '') +
      obsTile +
      tile(esc(vid), 'ความละเอียด', '', vidTip) +
      tile(live ? fmtRate(full.in_bitrate) + ' Mbps' : '-', 'บิตเรตขาเข้า') +
      tile(live || tail ? fmtRate(full.out_bitrate) + ' Mbps' : '-', 'บิตเรตขาออกรวม') +
      tile(live ? `${full.live_count}/${active.length}` : String(ready.length), live ? 'กำลังถ่ายทอด' : 'ปลายทางที่พร้อม', liveCls) +
      tile(String(active.reduce((a, t) => a + (t.reconnects || 0), 0)), 'เชื่อมต่อใหม่') + '</div>';
    const shown = rows.filter((t) => t.state && t.state !== 'idle');
    if (shown.length) html += '<div class="rl-live">' + shown.map((t) => {
      const name = tName(t);
      if (t.state === 'stopped_here') return `<div class="rl-live-row st-stopped_here"><div class="rl-live-top"><span class="rl-live-name">${pIcon(t)}<b>${name}</b> <span class="rl-muted">· หยุดยิงสตรีมแล้ว</span></span><span style="flex:1"></span><button type="button" class="rl-btn rl-sm" data-start="${esc(t.id)}">ยิงสตรีมต่อ</button></div></div>`;
      if (t.state === 'delaying') return `<div class="rl-live-row st-delaying"><div class="rl-live-top"><span class="rl-live-name">${pIcon(t)}<b>${name}</b> <span class="rl-muted">· รอครบเวลาดีเลย์</span></span><span style="flex:1"></span><span class="rl-muted">${fmtTime(t.left)}</span>
          <button type="button" class="rl-btn rl-sm rl-outline-danger" data-stop="${esc(t.id)}" data-name="${name}">หยุดยิงสตรีม</button></div></div>`;
      if (t.state === 'ending') return `<div class="rl-live-row st-live"><div class="rl-live-top"><span class="rl-live-name">${pIcon(t)}<b>${name}</b> <span class="rl-muted">· กำลังส่งส่วนที่ดีเลย์ไว้</span></span><span style="flex:1"></span><span class="rl-muted">${fmtTime(t.left)}</span>
          <button type="button" class="rl-btn rl-sm rl-outline-danger" data-stop="${esc(t.id)}" data-name="${name}">ตัดทันที</button></div></div>`;
      const label = { live: '', connecting: 'กำลังเชื่อมต่อ · ', reconnecting: 'กำลังเชื่อมต่อใหม่ · ' }[t.state] || '';
      const extra = (t.reconnects ? ' · หลุด ' + t.reconnects + ' ครั้ง' : '') + (t.drop_rate > 0.01 ? ' · เฟรมตก ' + Math.round(t.drop_rate * 100) + '%' : '');
      return `<div class="rl-live-row st-${esc(t.state)}"><div class="rl-live-top">
          <span class="rl-live-name">${pIcon(t)}<b>${name}</b> <span class="rl-muted">· ${label}${esc(t.server || '')}</span></span><span style="flex:1"></span>
          <span class="rl-muted" title="ส่งไปแล้ว ${fmtBytes(t.bytes_sent || 0)}">${fmtRate(t.bitrate)} Mbps · ${fmtTime(t.uptime)}${extra}</span>
          <button type="button" class="rl-btn rl-sm rl-outline-danger" data-stop="${esc(t.id)}" data-name="${name}">หยุดยิงสตรีม</button></div>
        ${t.state !== 'live' && t.error ? `<div class="rl-muted">สาเหตุ: ${esc(t.error)}</div>` : ''}</div>`;
    }).join('') + '</div>';
    const skipped = rows.filter((t) => t.skip && t.skip !== 'off' && t.skip !== 'stopped_here');
    if (skipped.length) html += `<div class="rl-muted rl-skipped">ไม่ได้ส่งสัญญาณ: ${skipped.map((t) => tName(t) + ' · ' + (SKIP[t.skip] || t.skip)).join(', ')}</div>`;
    if (el._html === html) return;
    el._html = html; el.innerHTML = html;
    el.querySelectorAll('[data-stop]').forEach((b) => b.addEventListener('click', () => dangerBox(`หยุดยิงสตรีมไปที่ ${b.dataset.name}?`,
      `การถ่ายทอดสดบน ${b.dataset.name} จะสิ้นสุดลง ส่วนปลายทางอื่นยังถ่ายทอดสดต่อตามปกติ`, 'หยุดยิงสตรีม',
      async () => { await api('/api/relay/target/stop', { id: b.dataset.stop }).catch(() => {}); refreshFull(); pollCompact(); })));
    el.querySelectorAll('[data-start]').forEach((b) => b.addEventListener('click', async () => { await api('/api/relay/target/start', { id: b.dataset.start }).catch(() => {}); refreshFull(); pollCompact(); }));
  }

  function renderLog() {
    const el = $('rlLog'); if (!el) return;
    const items = (full.log || []).slice().reverse();
    el.innerHTML = items.length ? items.map((i) => `<div class="l-${esc(i.level)}">${new Date(i.t * 1000).toLocaleTimeString('th-TH', { hour12: false })} · ${esc(i.text)}</div>`).join('') : '<div>ยังไม่มีเหตุการณ์</div>';
  }

  // destinations sending right now (live, connecting or reconnecting)
  function liveCount() {
    const rows = (full && full.targets) || [];
    const n = rows.filter((t) => t.state && !['idle', 'stopped_here', 'off'].includes(t.state)).length;
    return n || ((compact && compact.live) || 0);
  }

  // ------------------------------------------------------------------ chat must be connected before streaming to a platform
  // The relay window asks the main window (BroadcastChannel) to show the platform card or connect its chat.
  const RELAY_CMD = 'bp3_relay_cmd';
  function mainCmd(msg) { try { const c = new BroadcastChannel(RELAY_CMD); c.postMessage(msg); c.close(); } catch (_) {} }
  function savedChannel(id) { try { return (localStorage.getItem('bp3_channel_' + id) || '').trim(); } catch (_) { return ''; } }
  function chatFirst(t) {
    const name = esc(t.label || NAMES[t.id] || t.id), id = t.id;
    const chan = savedChannel(id);
    const title = `เชื่อมต่อแชท ${t.label || NAMES[id]} ก่อน`;
    const text = `ระบบจะยิงสตรีมไปยังแพลตฟอร์มที่เชื่อมต่อแชทไว้ในหน้าหลักเท่านั้น เมื่อเชื่อมต่อแชทสำเร็จ ระบบจะเปิดสวิตช์และเริ่มยิงสตรีมให้ทันที`;
    const bg = modal(title, text, [{ label: 'ยกเลิก' }]);
    const box = bg.querySelector('.rl-modal'), btns = bg.querySelector('.rl-modal-btns');
    btns.classList.add('rl-btns-end');
    const form = document.createElement('div'); form.className = 'rl-chatfirst';
    const chanLabel = `ชื่อช่อง ${t.label || NAMES[id]}`;
    form.innerHTML = (chan ? `<div class="rl-muted">ชื่อช่องที่ตั้งไว้: <b>${esc(chan)}</b></div>`
      : `<label class="rl-field"><span>${esc(chanLabel)}</span><input class="rl-input" data-chan type="text" autocomplete="off" spellcheck="false" placeholder="กรุณาใส่ชื่อช่องเพื่อเชื่อมต่อแชท"></label>`)
      + '<div class="rl-muted" data-msg aria-live="polite"></div>';
    box.insertBefore(form, btns);
    const msg = form.querySelector('[data-msg]'), chanInp = form.querySelector('[data-chan]');
    const show = document.createElement('button'); show.type = 'button'; show.className = 'rl-btn'; show.textContent = 'แสดงในหน้าหลัก';
    show.addEventListener('click', () => { mainCmd({ type: 'show', key: id }); msg.textContent = `แสดง ${t.label || NAMES[id]} ในหน้าหลักแล้ว`; });
    const go = document.createElement('button'); go.type = 'button'; go.className = 'rl-btn rl-primary'; go.textContent = 'เชื่อมต่อแชท';
    let busy = false;
    go.addEventListener('click', async () => {
      if (busy) return;
      const target = chan || (chanInp ? chanInp.value.trim() : '');
      if (!target) { msg.textContent = 'กรุณาใส่ชื่อช่องก่อน'; if (chanInp) chanInp.focus(); return; }
      busy = true; go.disabled = true; msg.textContent = 'กำลังเชื่อมต่อแชท…';
      mainCmd({ type: 'connect', key: id, target });
      for (let i = 0; i < 25 && document.body.contains(bg); i++) {
        await new Promise((r) => setTimeout(r, 1000));
        try {
          const st = await api('/api/relay/status');
          const row = (st.targets || []).find((x) => x.id === id);
          if (row && row.chat_connected) {
            full = st; bg.remove();
            await saveSettings({ targets: { [id]: { enabled: true } } });
            return;
          }
        } catch (_) {}
      }
      busy = false; go.disabled = false;
      if (document.body.contains(bg)) msg.textContent = 'เชื่อมต่อแชทไม่สำเร็จ กรุณาตรวจสอบชื่อช่องในหน้าหลักแล้วลองอีกครั้ง';
    });
    if (chanInp) chanInp.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); go.click(); } });
    btns.appendChild(show); btns.appendChild(go);
    (chanInp || go).focus();
  }
  // main window only: carry out what the relay window asked
  (function listenMain() {
    if (new URLSearchParams(location.search).has('popout')) return;
    let ch; try { ch = new BroadcastChannel(RELAY_CMD); } catch (_) { return; }
    ch.onmessage = (e) => {
      const d = e.data || {}, k = d.key;
      if (!NAMES[k]) return;
      try { if (typeof window.unhidePlatform === 'function' && (window._hiddenPlatforms || []).includes(k)) window.unhidePlatform(k); } catch (_) {}
      try { const c = document.getElementById('card-' + k); if (c) { c.scrollIntoView({ block: 'center', behavior: 'smooth' }); c.classList.add('rl-flash'); setTimeout(() => c.classList.remove('rl-flash'), 1600); } } catch (_) {}
      if (d.type === 'connect' && typeof d.target === 'string' && d.target.trim()) {
        try {
          if (typeof window.setPlatformChannel === 'function') window.setPlatformChannel(k, d.target.trim());
          const st = (window._platformStates || {})[k];
          if (typeof window.togglePlatformConnect === 'function' && !(st && (st.connected || st.pending))) window.togglePlatformConnect(k, NAMES[k]);
        } catch (_) {}
      }
    };
  })();

  // ------------------------------------------------------------------ small modals
  function modal(title, text, buttons) {
    const bg = document.createElement('div'); bg.className = 'rl-modal-bg'; bg.setAttribute('role', 'dialog'); bg.setAttribute('aria-modal', 'true');
    bg.innerHTML = `<div class="rl-modal"><h4>${esc(title)}</h4><p>${esc(text)}</p><div class="rl-modal-btns"></div></div>`;
    bg.dataset.escOwn = '1';   // the app's Esc handler leaves the window open while this box is up
    const box = bg.querySelector('.rl-modal-btns');
    const onKey = (e) => { if (e.key === 'Escape') { e.preventDefault(); close(); } };
    const close = () => { bg.remove(); document.removeEventListener('keydown', onKey, true); };
    buttons.forEach((b) => {
      const el = document.createElement('button'); el.type = 'button'; el.className = 'rl-btn ' + (b.cls || ''); el.textContent = b.label;
      el.addEventListener('click', () => { close(); if (b.run) b.run(); }); box.appendChild(el);
    });
    document.addEventListener('keydown', onKey, true);
    bg.addEventListener('mousedown', (e) => { if (e.target === bg) close(); });   // click outside = cancel
    document.body.appendChild(bg); const first = box.querySelector('button'); if (first) first.focus();
    return bg;
  }
  function alertBox(text) { modal('ยิงสตรีมพร้อมกันหลายเว็บไซต์', text, [{ label: 'ตกลง', cls: 'rl-primary' }]); }
  function confirmBox(title, text, ok, run) { modal(title, text, [{ label: ok, cls: 'rl-primary', run }, { label: 'ยกเลิก' }]); }
  // cancel first and focused, so Enter or a slip never stops a stream
  function dangerBox(title, text, ok, run) { const bg = modal(title, text, [{ label: 'ยกเลิก' }, { label: ok, cls: 'rl-danger-solid', run }]); bg.querySelector('.rl-modal-btns').classList.add('rl-btns-end'); }

  // ------------------------------------------------------------------ chat notices (in-app only)
  window.BP3RelayNotice = function (msg) {
    const list = $('chatList'); if (!list) return;
    const row = document.createElement('div');
    row.className = 'chat-row relay-notice lv-' + (msg.level || 'info'); row.dataset.messageId = String(msg.id);
    const icon = { error: '❌', warn: '⚠️', ok: '✅' }[msg.level] || '📡';
    row.innerHTML = `<span aria-hidden="true">${icon}</span><span style="flex:1">${esc(msg.text)}</span><span class="rn-time">${esc(msg.time || '')}</span>`;
    row.title = 'ข้อความนี้แสดงเฉพาะในโปรแกรม ไม่แสดงบน overlay';
    list.appendChild(row);
    try { if (typeof window.trimChatList === 'function') window.trimChatList(); } catch (_) {}
    try { const sc = list.closest('[data-chat-scroll]') || list.parentElement; if (sc && sc.scrollHeight - sc.scrollTop - sc.clientHeight < 160) sc.scrollTop = sc.scrollHeight; } catch (_) {}
  };

  // ------------------------------------------------------------------ guards: disconnecting chat / quitting while live
  function liveOn(key) { const s = compact && compact.targets_state && compact.targets_state[key]; return !!s && ['live', 'connecting', 'reconnecting', 'delaying', 'ending'].includes(s.state); }
  function wrapGuards() {
    const orig = window.togglePlatformConnect;
    if (typeof orig === 'function' && !orig._relayWrapped) {
      const wrapped = function (key, label) {
        const s = compact && compact.targets_state && compact.targets_state[key];
        if (s && s.chat && liveOn(key)) {
          const name = NAMES[key] || label || key; const self = this, args = arguments;
          modal(`${name} กำลังถ่ายทอดสดอยู่`, `หากตัดการเชื่อมต่อแชทอย่างเดียว การถ่ายทอดสดบน ${name} จะดำเนินต่อไป หากต้องการหยุดยิงสตรีมไปที่ ${name} ด้วย ให้เลือกตัวเลือกที่สอง`, [
            { label: 'ตัดแชทอย่างเดียว ถ่ายทอดสดต่อ', cls: 'rl-primary', run: () => orig.apply(self, args) },
            { label: `ตัดแชทและหยุดยิงสตรีมไปที่ ${name}`, cls: 'rl-danger', run: async () => { await api('/api/relay/target/stop', { id: key }).catch(() => {}); pollCompact(); orig.apply(self, args); } },
            { label: 'ยกเลิก' }]);
          return;
        }
        return orig.apply(this, arguments);
      };
      wrapped._relayWrapped = true; window.togglePlatformConnect = wrapped;
    }
    const exitOrig = window.requestAppExit;
    if (typeof exitOrig === 'function' && !exitOrig._relayWrapped) {
      const w = function () {
        if (compact && (compact.obs_in || compact.live > 0)) {
          modal('กำลังถ่ายทอดสดผ่าน BP3', 'หากปิดโปรแกรมตอนนี้ การถ่ายทอดสดทุกปลายทางจะหยุดทันที เนื่องจาก OBS ส่งสัญญาณผ่านโปรแกรมนี้', [
            { label: 'ไม่ปิด ถ่ายทอดสดต่อ', cls: 'rl-primary' },
            { label: 'ปิดโปรแกรมและหยุดถ่ายทอดสด', cls: 'rl-danger', run: () => (window.executeAppExit ? window.executeAppExit() : exitOrig()) }]);
          return;
        }
        return exitOrig.apply(this, arguments);
      };
      w._relayWrapped = true; window.requestAppExit = w;
    }
  }

  // ------------------------------------------------------------------ loops
  function tick() {
    pollCompact();
    if (isOpen()) { const now = Date.now(); const obsDue = now - lastObsAt > 6000; if (obsDue) lastObsAt = now; refreshFull(obsDue); }
  }
  function start() {
    wrapGuards(); setTimeout(wrapGuards, 3000);
    pollCompact(); setInterval(tick, 1500); if (inMain) setInterval(deckClock, 1000);
    // the relay window opened as its own window: draw at once instead of waiting for the first 1.5 s tick
    const first = () => { if (isOpen()) { paintFromCache(); lastObsAt = Date.now(); refreshFull(true); return true; } return false; };
    if (!first()) { let n = 0; const t = setInterval(() => { if (first() || ++n > 20) clearInterval(t); }, 100); }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
