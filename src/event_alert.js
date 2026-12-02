/* Event Alert: our own alerts for platform events (Twitch / YouTube / Kick).
   - The Composer widget "event_alert" is only a blank layer; what each alert looks like and where it shows
     comes from the alert settings (event_alerts.json via /api/event-alerts/config), one entry per platform:event.
   - Events arrive as BP3_BUS / overlay-transport event 'EVENT_ALERT' with payload
     {id, event, platform, username, amount, amountText, count, months, viewers, text, demo}.
   - Idle = nothing rendered (fully transparent). Every animation is finite. */
(() => {
  'use strict';
  if (window.BP3EventAlert) return;

  const CANVAS_W = 1920, CANVAS_H = 1080;
  const PLATFORM = {
    twitch:  { color: '#a970ff', name: 'Twitch' },
    youtube: { color: '#ff3b3b', name: 'YouTube' },
    kick:    { color: '#53fc18', name: 'Kick' },
    soop:    { color: '#4f7dff', name: 'SOOP' },
    // one donation alert for every donation service: EasyDonate and Hiwdo both arrive as easydonate:donation (payload.source tells which)
    easydonate: { color: '#f5b301', name: 'EasyDonate · Hiwdo', needsConnection: true },
  };
  // key -> label, icon, default title/subtitle, which value "minimum" applies to, test sample
  // `pending: true` = we have not seen this event's real data yet: hidden from the settings, never alerted.
  const KEYS_ALL = {
    'twitch:sub':        { label: 'ซับ / ต่ออายุ', icon: '⭐', title: '{name} สมัครสมาชิก', subtitle: 'ครบ {months} เดือน', sample: { username: 'ผู้ชมทดสอบ', months: 6, text: 'ขอบคุณสำหรับไลฟ์สนุกๆ ครับ' } },
    'twitch:giftsub':    { label: 'ซับของขวัญ', icon: '🎁', title: '{name} ส่งซับเป็นของขวัญ {count} ซับ', min: 'count', minLabel: 'จำนวนซับขั้นต่ำ', sample: { username: 'สายเปย์', count: 5 } },
    'twitch:bits':       { label: 'Bits', icon: '💎', title: '{name} เชียร์ {amount} Bits', min: 'amount', minLabel: 'Bits ขั้นต่ำ', sample: { username: 'ผู้ชมทดสอบ', amount: 500, text: 'เชียร์เลย!' } },
    'twitch:raid':       { label: 'Raid', icon: '🚀', title: '{name} บุกมาพร้อมผู้ชม {viewers} คน', min: 'viewers', minLabel: 'ผู้ชมขั้นต่ำ', sample: { username: 'สตรีมเมอร์เพื่อน', viewers: 42 } },
    'twitch:follow': { label: 'ผู้ติดตามใหม่', icon: '❤️', needs: 'streamlabs', title: '{name} กดติดตามแล้ว', sample: { username: 'ผู้ชมใหม่' } },
    'youtube:sub':       { label: 'สมาชิก', icon: '⭐', title: '{name} เป็นสมาชิก', subtitle: 'ครบ {months} เดือน', sample: { username: 'แฟนคลับ', months: 3, text: 'ยินดีที่ได้เป็นสมาชิกครับ' } },
    'youtube:giftsub':   { label: 'ของขวัญสมาชิก', icon: '🎁', title: '{name} มอบสมาชิก {count} คน', min: 'count', minLabel: 'จำนวนขั้นต่ำ', sample: { username: 'สายเปย์', count: 10 } },
    'youtube:superchat': { label: 'Super Chat', icon: '💬', title: '{name} ส่ง Super Chat {amount}', min: 'amount', minLabel: 'ยอดขั้นต่ำ', sample: { username: 'แฟนคลับ', amount: 100, amountText: '฿100.00', text: 'ทักทายจาก YouTube ครับ' } },
    'youtube:follow': { label: 'ผู้ติดตามใหม่', icon: '❤️', needs: 'streamlabs', title: '{name} กดติดตามแล้ว', sample: { username: 'ผู้ชมใหม่' } },
    'kick:sub':          { label: 'ซับ', icon: '⭐', title: '{name} สมัครซับ', subtitle: 'ครบ {months} เดือน', sample: { username: 'ผู้ชมทดสอบ', months: 2 } },
    'kick:giftsub':      { label: 'ซับของขวัญ', icon: '🎁', title: '{name} ส่งซับเป็นของขวัญ {count} ซับ', min: 'count', minLabel: 'จำนวนซับขั้นต่ำ', sample: { username: 'สายเปย์', count: 3 } },
    'kick:bits':         { label: 'KICKs', icon: '💚', title: '{name} ส่ง {amount} KICKs', min: 'amount', minLabel: 'KICKs ขั้นต่ำ', sample: { username: 'ผู้ชมทดสอบ', amount: 100, text: 'สู้ๆ ครับ' } },
    'kick:follow': { label: 'ผู้ติดตามใหม่', icon: '❤️', needs: 'streamlabs', title: '{name} กดติดตามแล้ว', sample: { username: 'ผู้ชมใหม่' } },
    'soop:balloon':      { label: 'บอลลูน', icon: '🎈', title: '{name} ส่งบอลลูน {count} ลูก', min: 'count', minLabel: 'จำนวนลูกขั้นต่ำ', sample: { username: 'แฟนคลับ', count: 10 } },
    'soop:adballoon':    { label: 'แอดบอลลูน', icon: '🎈', title: '{name} ส่งแอดบอลลูน {count} ลูก', min: 'count', minLabel: 'จำนวนลูกขั้นต่ำ', sample: { username: 'แฟนคลับ', count: 20 } },
    'easydonate:donation': { label: 'โดเนท', icon: '💰', title: '{name} โดเนท {amount}', min: 'amount', minLabel: 'ยอดขั้นต่ำเป็นบาท', sample: { username: 'ผู้สนับสนุน', amount: 100, amountText: '฿100', text: 'สู้ๆ นะครับ' } },
  };
  const PENDING = new Set([]);   // filled after live verification
  const KEYS = Object.fromEntries(Object.entries(KEYS_ALL).filter(([k, v]) => !v.pending && !PENDING.has(k)));
  const DEFAULT_ALERT = {
    enabled: true, x: 480, y: 60, w: 960, h: 220, mediaUrl: '', mediaType: 'image', mediaSize: 100, videoVolume: 0,
    layout: 'left', title: '', subtitle: '', showMessage: true, fontSize: 40, fontWeight: 700, textColor: '#ffffff',
    highlightColor: '', textAnim: 'wave', animTarget: 'highlight', enterAnim: 'pop', exitAnim: 'fade', subtitleSize: 26, messageSize: 24, keyMode: 'none', keyColor: '#00ff00', keySimilarity: 40, keySmoothness: 10, keySpill: 50, ttsOn: false, ttsText: '', ttsMin: 0, ttsVolume: 100, soundName: '', soundUrl: '', volume: 70, duration: 6, minAmount: 0,
  };
  // Default media shipped with the program (src/assets/alerts); users can replace or clear them per alert.
  const DEFAULT_MEDIA = { follow: 'follow.gif', sub: 'sub.gif', giftsub: 'sub.gif', bits: 'bits.gif', superchat: 'donate.gif', donation: 'donate.gif', raid: 'raid.gif' };
  function defaultsFor(key) {
    const ev = key.split(':')[1];
    return { ...DEFAULT_ALERT, mediaUrl: '/assets/alerts/' + (DEFAULT_MEDIA[ev] || 'default.gif'), mediaType: 'image', soundUrl: '/assets/alerts/alert.mp3', ...(ev === 'raid' ? { y: 820 } : (ev === 'bits' || ev === 'superchat' || ev === 'donation') ? { y: 600 } : {}) };
  }
  // ---- read-aloud text (TTS) -------------------------------------------------------------------
  // default spoken sentence per event; {amount} is read with its unit (บาท / ดอลลาร์ / เยน / Bits ...)
  const TTS_DEFAULT = {
    sub: '{name} สมัครสมาชิก {message}', giftsub: '{name} ส่งของขวัญ {count} ซับ', bits: '{name} ส่ง {amount} {message}',
    raid: '{name} บุกมาพร้อมผู้ชม {viewers} คน', superchat: '{name} ส่ง Super Chat {amount} {message}', donation: '{name} โดเนท {amount} {message}',
    follow: '{name} กดติดตาม', balloon: '{name} ส่งบอลลูน {count} ลูก', adballoon: '{name} ส่งแอดบอลลูน {count} ลูก',
  };
  // built-in texts follow the app language (English when the TH/EN switch is EN); what the user typed is never changed
  const L = (s) => (s && window.BP3I18N && window.BP3I18N.lang === 'en') ? window.BP3I18N.t(s) : s;
  const Lsample = (o) => { if (!o || !(window.BP3I18N && window.BP3I18N.lang === 'en')) return o; const r = {...o}; for (const k of ['username', 'text', 'gift']) if (typeof r[k] === 'string') r[k] = L(r[k]); return r; };
  const ttsDefault = (key) => L(TTS_DEFAULT[key.split(':')[1]] || '{name} {message}');
  const CURRENCY_WORD = [['CA$', 'ดอลลาร์แคนาดา'], ['A$', 'ดอลลาร์ออสเตรเลีย'], ['NZ$', 'ดอลลาร์นิวซีแลนด์'], ['HK$', 'ดอลลาร์ฮ่องกง'], ['NT$', 'ดอลลาร์ไต้หวัน'],
    ['R$', 'เรียลบราซิล'], ['S$', 'ดอลลาร์สิงคโปร์'], ['฿', 'บาท'], ['$', 'ดอลลาร์'], ['€', 'ยูโร'], ['£', 'ปอนด์'], ['¥', 'เยน'], ['₩', 'วอน'], ['₹', 'รูปี'],
    ['THB', 'บาท'], ['USD', 'ดอลลาร์'], ['JPY', 'เยน'], ['EUR', 'ยูโร']];
  /** "฿1,250.00" -> "1250 บาท", "A$2.00" -> "2 ดอลลาร์ออสเตรเลีย", bits 500 -> "500 บิตส์" */
  function spokenAmount(p) {
    const ev = p.event;
    const n = (v) => { const x = Number(v); return Number.isFinite(x) ? String(Math.round(x * 100) / 100) : String(v ?? ''); };
    if (ev === 'bits') return `${n(p.amount)} ${p.platform === 'kick' ? 'คิกส์' : 'บิตส์'}`;
    if (ev === 'balloon' || ev === 'adballoon') return `${n(p.count || p.amount)} ลูก`;
    const t = String(p.amountText || '').trim();
    if (t) {
      const num = (t.match(/[\d][\d,]*(?:\.\d+)?/) || [''])[0].replace(/,/g, '');
      const cur = CURRENCY_WORD.find(([sym]) => t.includes(sym));
      const val = num ? String(Math.round(Number(num) * 100) / 100) : '';
      return [val, cur ? cur[1] : t.replace(/[\d.,\s]/g, '')].filter(Boolean).join(' ');
    }
    return p.amount != null && p.amount !== '' ? n(p.amount) : '';
  }
  /** The sentence to read for an alert, or '' when this alert must not be read. */
  function speechFor(key, p, cfgOverride) {
    const a = cfgOverride || alertCfg(key);
    if (!a.ttsOn) return '';
    const meta = KEYS[key] || {};
    if (num(a.ttsMin, 0) > 0 && meta.min && num(p[meta.min], 0) < num(a.ttsMin, 0)) return '';
    const vals = { name: p.username || 'ผู้ชม', amount: spokenAmount(p), count: p.count ?? '', months: p.months ?? '', viewers: p.viewers ?? '',
                   platform: (PLATFORM[p.platform] || {}).name || '', message: String(p.text || '').trim() };
    const tpl = String(a.ttsText || '').trim() || ttsDefault(key);
    return tpl.replace(/\{(name|amount|count|months|viewers|platform|message)\}/g, (_, k) => String(vals[k] ?? '')).replace(/\s{2,}/g, ' ').trim();
  }
  /** Ask the main window to read this alert (after the alert's own sound). Every OBS page may ask; the main window reads it once. */
  // main window <-> OBS page: START (sound about to play: hold chat TTS) / SPEAK (sound over: read) / SPOKEN (reading over)
  function signal(event, msg) {
    if (window.BP3_BUS && typeof window.BP3_BUS.emit === 'function') window.BP3_BUS.emit(event, msg);
    else if (window.BP3Transport && typeof window.BP3Transport.publish === 'function') window.BP3Transport.publish(event, msg);
  }
  const spokenWaiters = new Map();   // alert id -> resolve(), when the main window says its reading is over
  function onSpoken(m) { const id = String((m && m.id) || ''); const r = spokenWaiters.get(id); if (r) { spokenWaiters.delete(id); r(); } }
  function waitSpoken(id, ms) {
    return new Promise((resolve) => { spokenWaiters.set(id, resolve); setTimeout(() => { if (spokenWaiters.get(id) === resolve) { spokenWaiters.delete(id); resolve(); } }, ms); });
  }
  function requestSpeech(key, p) {
    signal('EVENT_ALERT_SPEAK', { id: String(p.id || ''), key, payload: p });     // every alert: also tells the main window the sound is over
  }

  let config = { rev: 0, global: { gap: 1 }, alerts: {} };
  const alertCfg = (key) => ({ ...defaultsFor(key), ...((config.alerts || {})[key] || {}) });

  // ---- styles (injected once per document) ----------------------------------------------------
  const CSS = `
@font-face { font-family: 'BP3 Alert Thai'; src: url('/assets/fonts/NotoSansThai-Regular.ttf') format('truetype'); font-weight: 400; font-display: swap; }
@font-face { font-family: 'BP3 Alert Thai'; src: url('/assets/fonts/NotoSansThai-Medium.ttf') format('truetype'); font-weight: 500; font-display: swap; }
@font-face { font-family: 'BP3 Alert Thai'; src: url('/assets/fonts/NotoSansThai-Bold.ttf') format('truetype'); font-weight: 600 800; font-display: swap; }
.bp3ea-layer { position: absolute; inset: 0; pointer-events: none; overflow: hidden; contain: layout style paint; }
.bp3ea-box { position: absolute; display: flex; align-items: center; justify-content: center; box-sizing: border-box; }
.bp3ea-card { display: flex; align-items: center; gap: 0.5em; width: 100%; height: 100%; box-sizing: border-box; color: #fff;
  font-family: 'BP3 Alert Thai', 'Segoe UI', sans-serif; text-shadow: 0 0.06em 0.18em rgba(0,0,0,.85), 0 0 0.04em rgba(0,0,0,.9); }
.bp3ea-card.bp3ea-l-right { flex-direction: row-reverse; }
.bp3ea-card.bp3ea-l-top { flex-direction: column; justify-content: center; text-align: center; }
.bp3ea-card.bp3ea-l-over { position: relative; justify-content: center; text-align: center; }
.bp3ea-media { flex: 0 0 auto; height: 100%; display: flex; align-items: center; justify-content: center; }
/* media scales to its box (small GIFs grow, big ones shrink), keeping its proportions */
.bp3ea-media img, .bp3ea-media video, .bp3ea-media canvas { width: 100%; height: 100%; object-fit: contain; display: block; }
.bp3ea-media { position: relative; }
.bp3ea-media .bp3ea-keysrc { position: absolute; width: 1px; height: 1px; opacity: 0; pointer-events: none; }
.bp3ea-l-left .bp3ea-media, .bp3ea-l-right .bp3ea-media { width: 45%; max-width: 45%; }
.bp3ea-l-top .bp3ea-media { height: auto; flex: 1 1 auto; min-height: 0; width: 100%; }
.bp3ea-l-over .bp3ea-media { position: absolute; inset: 0; height: 100%; }
.bp3ea-icon { font-size: 2.2em; line-height: 1; }
.bp3ea-text { min-width: 0; display: flex; flex-direction: column; gap: 0.12em; position: relative; }
.bp3ea-l-left .bp3ea-text, .bp3ea-l-right .bp3ea-text { flex: 1 1 auto; }
.bp3ea-title { line-height: 1.25; overflow-wrap: anywhere; }
.bp3ea-subtitle { font-weight: 500; opacity: .92; line-height: 1.3; }
.bp3ea-msg { font-weight: 400; line-height: 1.35; overflow-wrap: anywhere; opacity: .95; }
.bp3ea-hl { display: inline-block; white-space: pre; }
.bp3ea-ch { display: inline-block; white-space: pre; }
.bp3ea-in-fade { animation: bp3ea-fade .45s ease-out both; }
.bp3ea-in-pop { animation: bp3ea-pop .5s cubic-bezier(.18,.9,.32,1.2) both; }
.bp3ea-in-slide-up { animation: bp3ea-su .5s cubic-bezier(.2,.8,.3,1) both; }
.bp3ea-in-slide-down { animation: bp3ea-sd .5s cubic-bezier(.2,.8,.3,1) both; }
.bp3ea-in-slide-left { animation: bp3ea-sl .5s cubic-bezier(.2,.8,.3,1) both; }
.bp3ea-in-slide-right { animation: bp3ea-sr .5s cubic-bezier(.2,.8,.3,1) both; }
.bp3ea-out-fade { animation: bp3ea-out .4s ease-in both !important; }
.bp3ea-out-shrink { animation: bp3ea-shrink .4s ease-in both !important; }
.bp3ea-out-slide-up { animation: bp3ea-oup .4s ease-in both !important; }
.bp3ea-out-slide-down { animation: bp3ea-odown .4s ease-in both !important; }
.bp3ea-out-slide-left { animation: bp3ea-oleft .4s ease-in both !important; }
.bp3ea-out-slide-right { animation: bp3ea-oright .4s ease-in both !important; }

.bp3ea-ta-wave .bp3ea-ch { animation: bp3ea-wave 1.2s ease-in-out .5s both; animation-iteration-count: var(--ea-iter, 3); }
.bp3ea-ta-bounce { animation: bp3ea-bounce 1.2s ease-out .5s both; animation-iteration-count: var(--ea-iter, 3); }
.bp3ea-ta-shake { animation: bp3ea-shake 1.5s linear .5s both; animation-iteration-count: var(--ea-iter, 3); }
.bp3ea-ta-float { animation: bp3ea-float 2.4s ease-in-out .5s both; animation-iteration-count: var(--ea-iter, 2); }
.bp3ea-ta-pulse { animation: bp3ea-pulse 1.2s ease-in-out .5s both; animation-iteration-count: var(--ea-iter, 3); }
.bp3ea-ta-wiggle { animation: bp3ea-wiggle 1.2s ease-in-out .5s both; animation-iteration-count: var(--ea-iter, 3); }
@keyframes bp3ea-fade { from { opacity: 0; } to { opacity: 1; } }
@keyframes bp3ea-pop { from { opacity: 0; transform: scale(.7); } to { opacity: 1; transform: none; } }
@keyframes bp3ea-su { from { opacity: 0; transform: translateY(40%); } to { opacity: 1; transform: none; } }
@keyframes bp3ea-sd { from { opacity: 0; transform: translateY(-40%); } to { opacity: 1; transform: none; } }
@keyframes bp3ea-sl { from { opacity: 0; transform: translateX(30%); } to { opacity: 1; transform: none; } }
@keyframes bp3ea-sr { from { opacity: 0; transform: translateX(-30%); } to { opacity: 1; transform: none; } }
@keyframes bp3ea-out { from { opacity: 1; } to { opacity: 0; } }
@keyframes bp3ea-shrink { from { opacity: 1; } to { opacity: 0; transform: scale(.6); } }
@keyframes bp3ea-oup { from { opacity: 1; } to { opacity: 0; transform: translateY(-40%); } }
@keyframes bp3ea-odown { from { opacity: 1; } to { opacity: 0; transform: translateY(40%); } }
@keyframes bp3ea-oleft { from { opacity: 1; } to { opacity: 0; transform: translateX(-30%); } }
@keyframes bp3ea-oright { from { opacity: 1; } to { opacity: 0; transform: translateX(30%); } }
@keyframes bp3ea-shake { 0%, 36%, 100% { transform: none; } 4% { transform: translateX(-0.06em) rotate(-1deg); } 8% { transform: translateX(0.06em) rotate(1deg); } 12% { transform: translateX(-0.05em); } 16% { transform: translateX(0.05em); } 20% { transform: translateX(-0.03em); } 24% { transform: translateX(0.03em); } 28% { transform: translateX(-0.01em); } }
@keyframes bp3ea-float { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-0.12em); } }
@keyframes bp3ea-wave { 0%, 60%, 100% { transform: none; } 30% { transform: translateY(-0.18em); } }
@keyframes bp3ea-bounce { 0%, 100% { transform: none; } 20% { transform: translateY(-0.28em); } 40% { transform: none; } 55% { transform: translateY(-0.1em); } 70% { transform: none; } }
@keyframes bp3ea-wiggle { 0%, 100% { transform: none; } 20% { transform: rotate(-4deg); } 40% { transform: rotate(4deg); } 60% { transform: rotate(-2deg); } 80% { transform: rotate(1deg); } }
@keyframes bp3ea-pulse { 0%, 100% { transform: none; } 50% { transform: scale(1.08); } }
#composerCanvasStage .widget-type-event-alert:empty::after { content: '🔔 ชั้นแจ้งเตือน · ตั้งตำแหน่งในหน้า "ตั้งค่าแจ้งเตือน"'; position: absolute; inset: 0; display: flex;
  align-items: center; justify-content: center; color: rgba(226,232,240,0.5); font: 500 22px 'BP3 Alert Thai', 'Segoe UI', sans-serif;
  border: 1px dashed rgba(148,163,184,0.35); }
`;
  function ensureStyle(doc) {
    if (doc.getElementById('bp3-event-alert-style')) return;
    const st = doc.createElement('style'); st.id = 'bp3-event-alert-style'; st.textContent = CSS;
    (doc.head || doc.documentElement).appendChild(st);
  }

  // ---- text -----------------------------------------------------------------------------------
  const num = (v, d) => { const n = Number(v); return Number.isFinite(n) ? n : d; };
  function values(p) {
    let amount = '';
    if (p.amountText) amount = String(p.amountText);
    else if (p.amount != null && p.amount !== '') amount = num(p.amount, 0).toLocaleString();
    const plat = PLATFORM[p.platform] || {};
    return { name: p.username || 'ผู้ชม', amount, count: p.count ?? '', months: p.months ?? '', viewers: p.viewers ?? '', platform: plat.name || '' };
  }
  const segmenter = (typeof Intl !== 'undefined' && Intl.Segmenter) ? new Intl.Segmenter('th', { granularity: 'grapheme' }) : null;
  // Thai vowels / tone marks must stay with their consonant: split by grapheme, never by code point.
  function graphemes(s) { return segmenter ? Array.from(segmenter.segment(s), x => x.segment) : [s]; }
  /** Fill a template; tokens become highlighted spans (name/amount/...). Returns null when a used token is empty. */
  function buildLine(doc, tpl, vals, hlColor, perChar, allowEmpty) {
    const line = doc.createElement('div');
    const re = /\{(name|amount|count|months|viewers|platform)\}/g;
    let last = 0, m, missing = false, delay = 0;
    while ((m = re.exec(tpl))) {
      if (m.index > last) line.append(doc.createTextNode(tpl.slice(last, m.index)));
      const v = String(vals[m[1]] ?? '');
      if (!v || (m[1] === 'months' && num(v, 0) <= 1)) missing = true;
      const hl = doc.createElement('span'); hl.className = 'bp3ea-hl';
      if (hlColor) hl.style.color = hlColor;
      if (perChar) {
        for (const g of graphemes(v)) { const c = doc.createElement('span'); c.className = 'bp3ea-ch'; c.textContent = g; c.style.animationDelay = (0.5 + delay * 0.06).toFixed(2) + 's'; delay++; hl.append(c); }
      } else hl.textContent = v;
      line.append(hl);
      last = re.lastIndex;
    }
    if (last < tpl.length) line.append(doc.createTextNode(tpl.slice(last)));
    return missing && !allowEmpty ? null : line;
  }

  /** Render one alert card for `key` into a positioned box. Used by the overlay and by the settings preview. */
  function renderCard(doc, key, a, p, opts = {}) {
    ensureStyle(doc);
    const meta = KEYS[key] || KEYS['twitch:sub'];
    const plat = PLATFORM[p.platform] || PLATFORM.twitch;
    const vals = values(p);
    const card = doc.createElement('div');
    card.className = `bp3ea-card bp3ea-l-${a.layout || 'left'}`;
    const k = num(opts.scale, 1);
    card.style.fontSize = num(a.fontSize, 40) * k + 'px';
    card.style.fontWeight = String(a.fontWeight || 700);
    card.style.color = a.textColor || '#ffffff';
    const media = doc.createElement('div'); media.className = 'bp3ea-media';
    if (a.layout !== 'over') media.style.height = num(a.mediaSize, 100) + '%';
    const url = String(a.mediaUrl || '').trim();
    if (url && a.mediaType === 'video') {
      const v = doc.createElement('video'); v.src = url; v.autoplay = !opts.still; v.loop = false; v.playsInline = true;
      const vol = num(a.videoVolume, 0) / 100; v.muted = opts.mute || vol <= 0; v.volume = Math.max(0, Math.min(1, vol));
      media.append(v);
      if (a.keyMode && a.keyMode !== 'none') keyMedia(doc, media, v, a);
    } else if (url) {
      const im = doc.createElement('img'); im.src = url; im.alt = ''; media.append(im);
      if (a.keyMode && a.keyMode !== 'none') keyMedia(doc, media, im, a);
    } else {
      const ic = doc.createElement('span'); ic.className = 'bp3ea-icon'; ic.textContent = meta.icon; media.append(ic);
    }
    const text = doc.createElement('div'); text.className = 'bp3ea-text';
    const hl = a.highlightColor || plat.color;
    const anim = (!opts.still && a.textAnim && a.textAnim !== 'none') ? a.textAnim : '';
    const target = a.animTarget || 'highlight';
    const perChar = anim === 'wave' && target === 'highlight';
    const title = buildLine(doc, String(a.title || '').trim() || L(meta.title), vals, hl, perChar, true);
    title.className = 'bp3ea-title'; text.append(title);
    const subTpl = String(a.subtitle || '').trim() || L(meta.subtitle) || '';
    if (subTpl) { const s = buildLine(doc, subTpl, vals, hl, false, false); if (s) { s.className = 'bp3ea-subtitle'; s.style.fontSize = num(a.subtitleSize, 26) * k + 'px'; text.append(s); } }
    const message = String(p.text || '').trim();
    if (a.showMessage !== false && message) { const m = doc.createElement('div'); m.className = 'bp3ea-msg'; m.style.fontSize = num(a.messageSize, 24) * k + 'px'; m.textContent = message.slice(0, 220); text.append(m); }
    if (anim) {
      // hold animation: runs while the alert stays, then stops (finite iterations from the duration)
      const period = { wave: 1.2, bounce: 1.2, shake: 1.5, float: 2.4, pulse: 1.2, wiggle: 1.2 }[anim] || 1.2;
      // the settings canvas loops it (opts.loop) so the look is visible without pressing test
      const iter = opts.loop ? 'infinite' : String(Math.max(1, Math.floor((num(a.duration, 6) - 0.9) / period)));
      const targets = anim === 'wave' ? [text] : target === 'text' ? [text] : target === 'title' ? [title] : Array.from(title.querySelectorAll('.bp3ea-hl'));
      if (anim === 'wave' && target !== 'highlight') {
        // wave on the whole title / text: split every text node of the title into grapheme spans
        let d = 0;
        for (const node of Array.from((target === 'title' ? title : text).querySelectorAll('*')).concat([target === 'title' ? title : text])) {
          for (const tn of Array.from(node.childNodes)) {
            if (tn.nodeType !== 3 || !tn.textContent) continue;
            const frag = doc.createDocumentFragment();
            for (const g of graphemes(tn.textContent)) { const c = doc.createElement('span'); c.className = 'bp3ea-ch'; c.textContent = g; c.style.animationDelay = (0.5 + d++ * 0.05).toFixed(2) + 's'; frag.append(c); }
            tn.replaceWith(frag);
          }
        }
      }
      if (anim === 'wave') { text.classList.add('bp3ea-ta-wave'); text.style.setProperty('--ea-iter', iter); }
      else for (const t of targets) { t.classList.add('bp3ea-ta-' + anim); t.style.setProperty('--ea-iter', iter); }
    }
    card.append(media, text);
    return card;
  }

  // ---- background removal (chroma / luma key) on the GPU -------------------------------------
  // Runs only while the alert is on screen (stops when its canvas leaves the page) and frees the GL context.
  const KEY_PRESET = { green: '#00ff00', blue: '#0047ff' };
  const VS = 'attribute vec2 p;varying vec2 uv;void main(){uv=vec2((p.x+1.0)*0.5,(1.0-p.y)*0.5);gl_Position=vec4(p,0.0,1.0);}';
  const FS = 'precision mediump float;uniform sampler2D t;uniform vec3 k;uniform float sim;uniform float sm;uniform float spill;uniform int luma;varying vec2 uv;' +
    'vec2 cc(vec3 c){return vec2(-0.1687*c.r-0.3313*c.g+0.5*c.b,0.5*c.r-0.4187*c.g-0.0813*c.b);}' +
    'void main(){vec4 c=texture2D(t,uv);float a;' +
    'if(luma==1){float l=dot(c.rgb,vec3(0.299,0.587,0.114));a=smoothstep(sim,sim+sm,l);}' +
    'else{float d=distance(cc(c.rgb),cc(k));a=smoothstep(sim,sim+sm,d);' +
    'float s=clamp(1.0-(d-sim)/(sm+0.25),0.0,1.0)*spill;vec3 g=vec3(dot(c.rgb,vec3(0.299,0.587,0.114)));c.rgb=mix(c.rgb,g,s);}' +
    'a*=c.a;gl_FragColor=vec4(c.rgb*a,a);}';
  function hexRgb(h) { const m = /^#?([0-9a-f]{6})$/i.exec(h || ''); const v = m ? parseInt(m[1], 16) : 0x00ff00; return [(v >> 16 & 255) / 255, (v >> 8 & 255) / 255, (v & 255) / 255]; }
  /** Replace `src` (img/video already in `holder`) by a keyed canvas. Returns false when WebGL is unavailable. */
  function keyMedia(doc, holder, src, a) {
    const canvas = doc.createElement('canvas');
    const gl = canvas.getContext('webgl', { premultipliedAlpha: true, alpha: true }) || canvas.getContext('experimental-webgl');
    if (!gl) return false;
    const sh = (type, code) => { const x = gl.createShader(type); gl.shaderSource(x, code); gl.compileShader(x); return x; };
    const prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return false;
    gl.useProgram(prog);
    const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
    for (const [p, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, p, v);
    const luma = a.keyMode === 'black';
    const color = a.keyMode === 'custom' ? a.keyColor : (KEY_PRESET[a.keyMode] || '#00ff00');
    const simV = num(a.keySimilarity, 40) / 100, smV = num(a.keySmoothness, 10) / 100;
    gl.uniform3fv(gl.getUniformLocation(prog, 'k'), hexRgb(color));
    gl.uniform1f(gl.getUniformLocation(prog, 'sim'), luma ? simV * 0.6 : simV * 0.4);
    gl.uniform1f(gl.getUniformLocation(prog, 'sm'), Math.max(0.002, luma ? smV * 0.3 : smV * 0.2));
    gl.uniform1f(gl.getUniformLocation(prog, 'spill'), luma ? 0 : num(a.keySpill, 50) / 100);
    gl.uniform1i(gl.getUniformLocation(prog, 'luma'), luma ? 1 : 0);
    src.classList.add('bp3ea-keysrc');                 // stays in the page so GIFs keep animating and videos keep playing
    holder.append(canvas);
    const view = doc.defaultView || window;
    let stopped = false;
    const stop = () => { if (stopped) return; stopped = true; try { gl.getExtension('WEBGL_lose_context')?.loseContext(); } catch (_) {} };
    const frame = () => {
      if (stopped) return;
      if (!canvas.isConnected) { stop(); return; }
      const w = src.videoWidth || src.naturalWidth, h = src.videoHeight || src.naturalHeight;
      if (w && h) {
        const sc = Math.min(1, 1280 / Math.max(w, h));            // cap the work for large media
        const cw = Math.round(w * sc), ch = Math.round(h * sc);
        if (canvas.width !== cw || canvas.height !== ch) { canvas.width = cw; canvas.height = ch; gl.viewport(0, 0, cw, ch); }
        try {
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
          gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        } catch (_) {                                              // e.g. an image from another site that blocks reading: show it as is
          canvas.remove(); src.classList.remove('bp3ea-keysrc'); stop(); return;
        }
      }
      view.requestAnimationFrame(frame);
    };
    view.requestAnimationFrame(frame);
    return true;
  }

  // ---- widgets / queue ------------------------------------------------------------------------
  function widgets() {
    const list = window._overlayWidgets || window.ComposerStudio?.getActivePage?.()?.widgets || [];
    return list.filter(w => w && w.type === 'event_alert' && !w.hidden);
  }
  const inComposer = (el) => !!el.closest('#composerCanvasStage');
  const queues = new Map();
  const seen = new Set(), seenOrder = [];
  function remember(id) { seen.add(id); seenOrder.push(id); while (seenOrder.length > 400) seen.delete(seenOrder.shift()); }
  function passesMin(key, a, p) {
    const meta = KEYS[key]; if (!meta || !meta.min) return true;
    const minV = num(a.minAmount, 0); if (minV <= 0) return true;
    return num(p[meta.min], 0) >= minV;
  }

  function show(p) {
    if (!p || !p.event || !p.platform) return;
    const key = p.platform + ':' + p.event;
    if (!KEYS[key]) return;
    const id = p.id != null ? String(p.id) : '';
    if (id) { if (seen.has(id)) return; remember(id); }
    const a = alertCfg(key);
    if (!a.enabled && !p.demo) return;
    if (!p.demo && !passesMin(key, a, p)) return;
    for (const w of widgets()) {
      const q = queues.get(w.id) || { items: [], busy: false };
      queues.set(w.id, q);
      if (q.items.length < 50) q.items.push(p);
      pump(w.id);
    }
  }

  function pump(wid) {
    const q = queues.get(wid);
    if (!q || q.busy || !q.items.length) return;
    const w = widgets().find(x => String(x.id) === String(wid));
    const el = document.getElementById('widget-event-alert-' + wid);
    if (!w || !el) { q.items.length = 0; return; }
    if (!el.getClientRects().length) { q.items.length = 0; return; }   // hidden canvas never plays
    const p = q.items.shift();
    q.busy = true;
    play(w, el, p, () => { q.busy = false; setTimeout(() => pump(wid), Math.max(0, num(config.global?.gap, 1)) * 1000 + 50); });
  }

  const START_LEAD_MS = 600;   // time for the main window to hear "alert starting" before the sound
  function play(w, el, p, done) {
    const key0 = p.platform + ':' + p.event, a0 = alertCfg(key0), id0 = String(p.id || '');
    if (String(a0.soundUrl || '').trim() || a0.ttsOn) {
      signal('EVENT_ALERT_START', { id: id0, key: key0 });
      setTimeout(() => playNow(w, el, p, done), START_LEAD_MS);
    } else playNow(w, el, p, done);
  }
  function playNow(w, el, p, done) {
    const doc = el.ownerDocument;
    ensureStyle(doc);
    const key = p.platform + ':' + p.event;
    const a = alertCfg(key);
    const sx = num(w.width, CANVAS_W) / CANVAS_W, sy = num(w.height, CANVAS_H) / CANVAS_H;
    const layer = doc.createElement('div'); layer.className = 'bp3ea-layer';
    const box = doc.createElement('div'); box.className = 'bp3ea-box';
    Object.assign(box.style, { left: a.x * sx + 'px', top: a.y * sy + 'px', width: a.w * sx + 'px', height: a.h * sy + 'px' });
    const composer = inComposer(el);
    const card = renderCard(doc, key, a, p, { mute: composer && !p.demo, scale: Math.min(sx, sy) });
    card.classList.add('bp3ea-in-' + (a.enterAnim || 'pop'));
    box.append(card); layer.append(box);
    el.replaceChildren(layer);
    const sound = String(a.soundUrl || '').trim();
    // read-aloud comes after the alert's own sound, so the two never overlap
    let spoke = false;
    const speak = () => { if (spoke) return; spoke = true; requestSpeech(key, p); };
    if (sound && (!composer || p.demo)) {
      try {
        const au = new Audio(sound); au.volume = Math.max(0, Math.min(1, num(a.volume, 70) / 100));
        au.addEventListener('ended', speak, { once: true }); au.addEventListener('error', speak, { once: true });
        au.play().catch(() => setTimeout(speak, 600));
        setTimeout(speak, 15000);                                   // a very long or stuck sound never blocks the reading
      } catch (_) { setTimeout(speak, 600); }
    } else {
      setTimeout(speak, 600);                                       // no sound: read once the card is in
    }
    const ms = Math.max(2, Math.min(30, num(a.duration, 6))) * 1000;
    // the next alert (and its sound) waits until this alert's reading is over (25 s cap), so they never overlap
    const reading = a.ttsOn ? waitSpoken(String(p.id || ''), 25000 + ms) : Promise.resolve();
    const finish = done; done = () => { reading.then(finish); };
    setTimeout(() => {
      card.classList.add('bp3ea-out-' + (a.exitAnim || 'fade'));
      setTimeout(() => { const v = card.querySelector('video'); if (v) { try { v.pause(); v.removeAttribute('src'); v.load(); } catch (_) {} } if (layer.parentNode === el) el.replaceChildren(); done(); }, 420);
    }, ms);
  }

  // ---- config ---------------------------------------------------------------------------------
  let loading = null;
  function reloadConfig() {
    if (loading) return loading;
    loading = fetch('/api/event-alerts/config', { cache: 'no-store' }).then(r => r.ok ? r.json() : null)
      .then(c => { if (c && c.alerts) config = c; return config; }).catch(() => config).finally(() => { loading = null; });
    return loading;
  }
  function setConfig(c) { if (c && c.alerts) config = c; }

  /** Test alert: goes to every page through the bus (Composer canvas + OBS overlay). `which` = 'twitch:sub' or an event name. */
  function test(which) {
    let key = KEYS[which] ? which : Object.keys(KEYS).find(k => k.endsWith(':' + which)) || 'twitch:sub';
    const [platform, event] = key.split(':');
    const p = { id: 'demo-' + Date.now() + '-' + Math.random().toString(16).slice(2), event, platform, demo: true, ...Lsample(KEYS[key].sample) };
    if (window.BP3_BUS && typeof window.BP3_BUS.emit === 'function') window.BP3_BUS.emit('EVENT_ALERT', p);
    else show(p);
    return p.id;
  }

  function onConfigSignal() { reloadConfig(); }
  function hook() {
    ensureStyle(document);
    const bus = window.BP3_BUS;
    if (bus && typeof bus.on === 'function' && !hook.bus) { hook.bus = true; bus.on('EVENT_ALERT', show); bus.on('EVENT_ALERT_CONFIG', onConfigSignal); bus.on('EVENT_ALERT_SPOKEN', onSpoken); }
  }
  window.addEventListener('bp3:remote-event', e => {
    const d = e.detail || {};
    if (d.event === 'EVENT_ALERT') show(d.payload);
    else if (d.event === 'EVENT_ALERT_CONFIG') onConfigSignal();
    else if (d.event === 'EVENT_ALERT_SPOKEN') onSpoken(d.payload);
  });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', hook, { once: true }); else hook();
  window.addEventListener('load', hook, { once: true });
  reloadConfig();

  window.BP3EventAlert = { L, Lsample, show, test, speechFor, ttsDefault, spokenAmount, passesMin, KEYS, PLATFORM, CANVAS_W, CANVAS_H, defaultsFor, alertCfg, renderCard, reloadConfig, setConfig, getConfig: () => config };
})();
