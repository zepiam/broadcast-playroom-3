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
  const CARD_STYLES = ['none', 'trophy', 'unlock', 'gold', 'neon', 'ribbon', 'cyber', 'pixel', 'carbon', 'fire', 'galaxy', 'aurora', 'minimal', 'pastel', 'sakura', 'candy', 'bubble', 'comic',
    'royal', 'ocean', 'forest', 'sunset', 'ice', 'glass', 'chrome', 'esports', 'hud', 'terminal', 'vaporwave', 'paper', 'chalk', 'wood', 'halloween', 'christmas', 'thai', 'love',
    'arcade', 'rpg', 'scifi', 'circuit', 'blueprint', 'lcd', 'lava', 'rain', 'thunder', 'snow', 'desert', 'moon', 'cookie', 'mint', 'lemon', 'peach', 'grape', 'cloud', 'marble', 'platinum', 'ruby', 'emerald', 'sapphire', 'rosegold', 'newspaper', 'photo', 'sticker', 'denim', 'graffiti', 'ticket',
    'vinyl', 'cassette', 'film', 'chess', 'honey', 'matcha', 'boba', 'tropical', 'loykrathong', 'muaythai', 'artdeco', 'western', 'pirate', 'toxic', 'amethyst', 'airmail', 'notebook', 'scoreboard', 'tartan', 'circus'];
  const LIGHT_STYLES = ['minimal', 'pastel', 'sakura', 'candy', 'bubble', 'comic', 'ice', 'chrome', 'paper', 'love', 'lcd', 'snow', 'desert', 'cookie', 'mint', 'lemon', 'peach', 'cloud', 'marble', 'platinum', 'rosegold', 'newspaper', 'photo', 'sticker', 'ticket', 'chess', 'honey', 'matcha', 'boba', 'tropical', 'western', 'pirate', 'airmail', 'notebook', 'circus'];   // light panels: dark text
  // each theme's colours: t = main line, n = name and amount (null = the platform colour), s = sub line (null = like the main line)
  const THEME_COLORS = {
    trophy: { t: '#ffffff', n: null, s: '#c9d6ee' }, unlock: { t: '#ffffff', n: null }, gold: { t: '#ffffff', n: '#f5c542', s: '#f1d27a' },
    neon: { t: '#ffffff', n: null }, ribbon: { t: '#ffffff', n: '#ffffff' }, cyber: { t: '#e6fbff', n: '#67e8f9' }, pixel: { t: '#ffffff', n: '#fde047' },
    carbon: { t: '#ffffff', n: null }, fire: { t: '#ffffff', n: '#fff3b0' }, galaxy: { t: '#ffffff', n: '#f0abfc' }, aurora: { t: '#ffffff', n: '#a7f3d0' },
    minimal: { t: '#1f2937', n: '#4338ca' }, pastel: { t: '#4a2b5c', n: '#c2255c' }, sakura: { t: '#6b2142', n: '#db2777' },
    candy: { t: '#3b2d4f', n: '#e63971' }, bubble: { t: '#2b2238', n: '#7c3aed' }, comic: { t: '#111111', n: '#dc2626' },
    royal: { t: '#ffffff', n: '#fde68a', s: '#e9d5ff' }, ocean: { t: '#ffffff', n: '#a5f3fc' }, forest: { t: '#f7fee7', n: '#bef264' },
    sunset: { t: '#ffffff', n: '#fef08a' }, ice: { t: '#0c4a6e', n: '#0284c7' }, glass: { t: '#ffffff', n: null }, chrome: { t: '#0f172a', n: '#1d4ed8' },
    esports: { t: '#ffffff', n: null }, hud: { t: '#e0f2fe', n: null }, terminal: { t: '#4ade80', n: '#bbf7d0' }, vaporwave: { t: '#ffffff', n: '#fffb96', s: '#a5f3fc' },
    paper: { t: '#3f3a2e', n: '#b45309' }, chalk: { t: '#f8fafc', n: '#fde68a' }, wood: { t: '#fff7e6', n: '#fcd34d' }, halloween: { t: '#ffffff', n: '#fb923c' },
    christmas: { t: '#ffffff', n: '#fde68a' }, thai: { t: '#fff7d6', n: '#f5c542', s: '#f1d27a' }, love: { t: '#881337', n: '#e11d48' },
    arcade: { t: '#ffffff', n: '#fde047', s: '#a5f3fc' }, rpg: { t: '#ffffff', n: '#fcd34d' }, scifi: { t: '#e0fbff', n: '#5eead4' }, circuit: { t: '#ecfdf5', n: '#fbbf24' },
    blueprint: { t: '#eff6ff', n: '#bfdbfe' }, lcd: { t: '#1f2d0f', n: '#0f380f' }, lava: { t: '#ffffff', n: '#fdba74' }, rain: { t: '#f1f5f9', n: '#93c5fd' },
    thunder: { t: '#ffffff', n: '#facc15' }, snow: { t: '#1e3a8a', n: '#2563eb' }, desert: { t: '#451a03', n: '#9a3412' }, moon: { t: '#ffffff', n: '#fef3c7' },
    cookie: { t: '#3b1f0b', n: '#7c2d12' }, mint: { t: '#064e3b', n: '#047857' }, lemon: { t: '#422006', n: '#a16207' }, peach: { t: '#431407', n: '#c2410c' },
    grape: { t: '#ffffff', n: '#f5d0fe' }, cloud: { t: '#0c4a6e', n: '#0369a1' }, marble: { t: '#1f2937', n: '#a16207' }, platinum: { t: '#111827', n: '#4b5563' },
    ruby: { t: '#ffffff', n: '#fecdd3' }, emerald: { t: '#ffffff', n: '#bbf7d0' }, sapphire: { t: '#ffffff', n: '#bfdbfe' }, rosegold: { t: '#3f1d24', n: '#7f1d3a' },
    newspaper: { t: '#111111', n: '#b91c1c' }, photo: { t: '#1f2937', n: '#db2777' }, sticker: { t: '#1f2937', n: '#7c3aed' }, denim: { t: '#ffffff', n: '#fcd34d' },
    graffiti: { t: '#ffffff', n: '#a3e635' }, ticket: { t: '#451a03', n: '#b91c1c' },
    vinyl: { t: '#ffffff', n: '#f87171' }, cassette: { t: '#f4f4f5', n: '#fb923c' }, film: { t: '#f5f5f5', n: '#fbbf24' }, chess: { t: '#1c1917', n: '#92400e' },
    honey: { t: '#451a03', n: '#7c2d12' }, matcha: { t: '#1f2d10', n: '#3f5a1e' }, boba: { t: '#3f2a1d', n: '#be185d' }, tropical: { t: '#14532d', n: '#c2410c' },
    loykrathong: { t: '#f8fafc', n: '#facc15' }, muaythai: { t: '#f4f4f5', n: '#f87171' }, artdeco: { t: '#f5f0e1', n: '#d4af37' }, western: { t: '#3b1d0b', n: '#991b1b' },
    pirate: { t: '#3b1d0b', n: '#b91c1c' }, toxic: { t: '#ecfccb', n: '#a3e635' }, amethyst: { t: '#faf5ff', n: '#f0abfc' }, airmail: { t: '#1f2937', n: '#1d4ed8' },
    notebook: { t: '#1f2937', n: '#1d4ed8' }, scoreboard: { t: '#fef3c7', n: '#f59e0b' }, tartan: { t: '#fef3c7', n: '#facc15' }, circus: { t: '#450a0a', n: '#dc2626' },
  };
  // fonts: the bundled Noto Sans Thai, or a Thai font that ships with Windows (OBS runs on the same PC); Noto stays as fallback
  const FONT_STACKS = { leelawadee: "'Leelawadee UI', 'Leelawadee'", tahoma: 'Tahoma', angsana: "'Angsana New', 'AngsanaUPC'", cordia: "'Cordia New', 'CordiaUPC'", browallia: "'Browallia New', 'BrowalliaUPC'" };
  /** The colours an alert really uses: the user's own per-line colour, else the theme's (no-frame theme: textColor / highlightColor). */
  function colorsFor(a, platformKey) {
    const cs = CARD_STYLES.includes(a.cardStyle) ? a.cardStyle : 'none';
    const th = THEME_COLORS[cs] || null, platC = (PLATFORM[platformKey] || PLATFORM.twitch).color;
    const title = a.titleColor || (th ? th.t : (a.textColor || '#ffffff'));
    const name = a.nameColor || (th && th.n) || a.highlightColor || platC;
    return { title, name, sub: a.subtitleColor || (th && th.s) || title, msg: a.messageColor || title, accent: a.nameColor || a.highlightColor || platC };
  }
  const OPEN_STYLES = ['ribbon', 'bubble'];   // parts reach outside the card: not clipped, so no shine
  const DEFAULT_ALERT = {
    enabled: true, x: 480, y: 60, w: 960, h: 220, mediaUrl: '', mediaType: 'image', mediaSize: 100, videoVolume: 0,
    layout: 'left', cardStyle: 'none', fontFamily: '', titleColor: '', nameColor: '', subtitleColor: '', messageColor: '', title: '', subtitle: '', showMessage: true, fontSize: 40, fontWeight: 700, textColor: '#ffffff',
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
  function requestSpeech(key, p, page) {
    signal('EVENT_ALERT_SPEAK', { id: String(p.id || ''), key, payload: p, page: page || '' });     // every alert: also tells the main window the sound is over
  }

  let config = { rev: 0, global: { gap: 1 }, alerts: {}, extraPages: [] };
  // alert pages: page 1 is config.alerts (id ''), more pages are config.extraPages. A widget uses w.alertPage;
  // a page that no longer exists falls back to page 1.
  const extraPage = (id) => (id && Array.isArray(config.extraPages)) ? config.extraPages.find(x => x && x.id === id) : null;
  const pageId = (id) => (extraPage(id) ? String(id) : '');
  const pageOf = (w) => pageId(w && w.alertPage);
  const pageAlerts = (id) => { const pg = extraPage(id); return (pg ? pg.alerts : config.alerts) || {}; };
  const alertCfg = (key, page) => ({ ...defaultsFor(key), ...(pageAlerts(page)[key] || {}) });
  function pages() {
    const list = [{ id: '', name: String(config.mainName || '').trim() || 'หน้า 1' }];
    (config.extraPages || []).forEach((pg, i) => { if (pg && pg.id) list.push({ id: pg.id, name: String(pg.name || '').trim() || 'หน้า ' + (i + 2) }); });
    return list;
  }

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
/* card styles: a framed panel behind the image and text (achievement / trophy look). --ea-accent = highlight colour.
   Only finite one-time animations (shine, unfold); nothing loops. No backdrop-filter. */
.bp3ea-styled { position: relative; overflow: hidden; padding: 0.3em 0.9em 0.3em 0.35em; gap: 0.55em; text-shadow: 0 0.04em 0.12em rgba(0,0,0,.65); }
.bp3ea-styled.bp3ea-l-right { padding: 0.3em 0.35em 0.3em 0.9em; }
.bp3ea-styled.bp3ea-l-top, .bp3ea-styled.bp3ea-l-over { padding: 0.35em 0.6em; }
.bp3ea-styled.bp3ea-l-left .bp3ea-media, .bp3ea-styled.bp3ea-l-right .bp3ea-media { width: auto; max-width: 42%; aspect-ratio: 1 / 1; }
.bp3ea-styled .bp3ea-text { z-index: 1; }
.bp3ea-shine::after { content: ''; position: absolute; top: 0; bottom: 0; left: 0; width: 22%; pointer-events: none;
  background: linear-gradient(100deg, rgba(255,255,255,0) 0%, rgba(255,255,255,.26) 50%, rgba(255,255,255,0) 100%);
  transform: translateX(-110%) skewX(-18deg); animation: bp3ea-shine 1.1s ease-out .6s 1 both; }
@keyframes bp3ea-shine { from { transform: translateX(-110%) skewX(-18deg); } to { transform: translateX(560%) skewX(-18deg); } }
/* trophy: dark blue panel, image in a rounded tile */
.bp3ea-s-trophy { border-radius: 0.3em; background: linear-gradient(180deg, rgba(28,44,78,.96), rgba(10,18,36,.96));
  border: 0.03em solid rgba(255,255,255,.22); box-shadow: 0 0.12em 0.5em rgba(0,0,0,.55), inset 0 0.03em 0 rgba(255,255,255,.12); }
.bp3ea-s-trophy .bp3ea-media { border-radius: 0.22em; background: rgba(255,255,255,.07); box-shadow: inset 0 0 0 0.03em rgba(255,255,255,.16); overflow: hidden; }
/* unlock: charcoal pill that unfolds from the round image */
.bp3ea-s-unlock { border-radius: 999px; background: linear-gradient(90deg, rgba(24,24,24,.97), rgba(40,40,40,.95));
  box-shadow: 0 0.12em 0.45em rgba(0,0,0,.6); padding-right: 1.2em; }
.bp3ea-s-unlock.bp3ea-l-right { padding-left: 1.2em; }
.bp3ea-s-unlock .bp3ea-media { border-radius: 50%; overflow: hidden; background: #111; box-shadow: 0 0 0 0.08em var(--ea-accent, #9147ff); }
.bp3ea-s-unlock.bp3ea-unfold { animation: bp3ea-unfold .7s cubic-bezier(.2,.8,.3,1) .1s 1 both; }
.bp3ea-s-unlock.bp3ea-unfold .bp3ea-text { animation: bp3ea-fade .4s ease-out .55s 1 both; }
@keyframes bp3ea-unfold { from { clip-path: inset(0 82% 0 0 round 999px); } to { clip-path: inset(0 0 0 0 round 999px); } }
/* gold: black panel, gold frame, gold subtitle */
.bp3ea-s-gold { border-radius: 0.35em; background: radial-gradient(120% 140% at 0% 0%, rgba(70,52,16,.97), rgba(14,11,6,.97) 60%);
  border: 0.05em solid #d4af37; box-shadow: 0 0.12em 0.5em rgba(0,0,0,.6), inset 0 0 0.35em rgba(212,175,55,.35); }
.bp3ea-s-gold .bp3ea-media { border-radius: 50%; overflow: hidden; background: rgba(212,175,55,.12); box-shadow: 0 0 0 0.05em #d4af37; }
/* neon: dark panel with a glowing border in the accent colour (still glow, no pulsing) */
.bp3ea-s-neon { border-radius: 0.4em; background: rgba(8,8,18,.92); border: 0.05em solid var(--ea-accent, #9147ff);
  box-shadow: 0 0 0.45em var(--ea-accent, #9147ff), inset 0 0 0.35em var(--ea-accent, #9147ff); }
.bp3ea-s-neon .bp3ea-media { border-radius: 0.25em; overflow: hidden; }
/* ribbon: slanted banner in the accent colour */
.bp3ea-s-ribbon { overflow: visible; padding-left: 0.6em; }
.bp3ea-s-ribbon::before { content: ''; position: absolute; top: 0; bottom: 0; left: 0.25em; right: 0.25em; z-index: 0; border-radius: 0.12em;
  transform: skewX(-10deg); background: linear-gradient(90deg, rgba(0,0,0,.05), rgba(0,0,0,.45)), var(--ea-accent, #9147ff); box-shadow: 0 0.12em 0.45em rgba(0,0,0,.5); }
.bp3ea-s-ribbon .bp3ea-media { z-index: 1; }
.bp3ea-s-ribbon .bp3ea-media { border-radius: 50%; overflow: hidden; background: rgba(255,255,255,.92); }
.bp3ea-s-ribbon .bp3ea-hl { text-decoration: underline; text-decoration-thickness: 0.06em; text-underline-offset: 0.12em; }
/* light panels: no dark text shadow (their dark text colours come from THEME_COLORS) */
.bp3ea-light { text-shadow: none !important; }
.bp3ea-light .bp3ea-subtitle, .bp3ea-light .bp3ea-msg { opacity: .85; }
/* cyber: cut corners, scan lines, cyan edge */
.bp3ea-s-cyber { border-radius: 0; clip-path: polygon(0.6em 0, 100% 0, 100% calc(100% - 0.6em), calc(100% - 0.6em) 100%, 0 100%, 0 0.6em);
  background: repeating-linear-gradient(0deg, rgba(34,211,238,.08) 0 0.04em, rgba(0,0,0,0) 0.04em 0.28em), linear-gradient(135deg, rgba(6,24,36,.97), rgba(12,10,30,.97));
  box-shadow: inset 0 0 0 0.05em #22d3ee, inset 0 0 0.5em rgba(34,211,238,.35); }
.bp3ea-s-cyber .bp3ea-media { clip-path: polygon(0.3em 0, 100% 0, 100% calc(100% - 0.3em), calc(100% - 0.3em) 100%, 0 100%, 0 0.3em); background: rgba(34,211,238,.12); }
/* pixel: retro game box with a stepped white border */
.bp3ea-s-pixel { border-radius: 0; background: #1c1c3a;
  box-shadow: 0.12em 0 0 0 #fff, -0.12em 0 0 0 #fff, 0 0.12em 0 0 #fff, 0 -0.12em 0 0 #fff, 0.24em 0.24em 0 0 rgba(0,0,0,.55); }
.bp3ea-s-pixel .bp3ea-media img { image-rendering: pixelated; }
/* carbon: carbon-fibre weave with a stripe in the accent colour */
.bp3ea-s-carbon { border-radius: 0.2em; border-left: 0.2em solid var(--ea-accent, #9147ff);
  background: linear-gradient(27deg, #151515 0.12em, rgba(0,0,0,0) 0.12em) 0 0.12em, linear-gradient(207deg, #151515 0.12em, rgba(0,0,0,0) 0.12em) 0.25em 0,
    linear-gradient(27deg, #262626 0.12em, rgba(0,0,0,0) 0.12em) 0 0.25em, linear-gradient(207deg, #262626 0.12em, rgba(0,0,0,0) 0.12em) 0.25em 0.12em,
    linear-gradient(90deg, #1b1b1b 0.25em, rgba(0,0,0,0) 0.25em), linear-gradient(#1d1d1d 25%, #1a1a1a 25%, #1a1a1a 50%, rgba(0,0,0,0) 50%, rgba(0,0,0,0) 75%, #242424 75%, #242424);
  background-color: #131313; background-size: 0.5em 0.5em; box-shadow: 0 0.12em 0.45em rgba(0,0,0,.6); }
.bp3ea-s-carbon .bp3ea-media { border-radius: 0.15em; overflow: hidden; }
/* fire: red to gold */
.bp3ea-s-fire { border-radius: 0.3em; background: linear-gradient(90deg, #7f1d1d, #dc2626 35%, #f97316 75%, #facc15);
  box-shadow: 0 0.12em 0.5em rgba(220,38,38,.55); text-shadow: 0 0.05em 0.14em rgba(60,0,0,.8); }
.bp3ea-s-fire .bp3ea-media { border-radius: 50%; overflow: hidden; background: rgba(0,0,0,.25); }
/* galaxy: deep purple with still stars */
.bp3ea-s-galaxy { border-radius: 0.45em; border: 0.03em solid rgba(196,181,253,.45);
  background: radial-gradient(0.05em 0.05em at 18% 30%, #fff, rgba(255,255,255,0)), radial-gradient(0.04em 0.04em at 62% 22%, #fff, rgba(255,255,255,0)),
    radial-gradient(0.06em 0.06em at 78% 70%, #fff, rgba(255,255,255,0)), radial-gradient(0.04em 0.04em at 40% 82%, #e9d5ff, rgba(255,255,255,0)),
    radial-gradient(0.05em 0.05em at 90% 35%, #fff, rgba(255,255,255,0)), radial-gradient(130% 140% at 0% 0%, #6d28d9, #1e1b4b 55%, #0b0820);
  box-shadow: 0 0.12em 0.5em rgba(76,29,149,.6); }
.bp3ea-s-galaxy .bp3ea-media { border-radius: 50%; overflow: hidden; background: rgba(255,255,255,.08); box-shadow: 0 0 0 0.04em rgba(233,213,255,.7); }
/* aurora: teal, blue, violet */
.bp3ea-s-aurora { border-radius: 0.5em; background: linear-gradient(120deg, rgba(15,118,110,.97), rgba(30,58,138,.97) 50%, rgba(109,40,217,.97));
  box-shadow: 0 0.12em 0.5em rgba(15,118,110,.45); }
.bp3ea-s-aurora .bp3ea-media { border-radius: 0.35em; overflow: hidden; background: rgba(255,255,255,.1); }
/* minimal: plain white card, thin bar in the accent colour */
.bp3ea-s-minimal { border-radius: 0.3em; background: rgba(255,255,255,.98); border-left: 0.16em solid var(--ea-accent, #9147ff);
  box-shadow: 0 0.1em 0.4em rgba(0,0,0,.25); }
.bp3ea-s-minimal .bp3ea-media { border-radius: 0.2em; overflow: hidden; }
/* pastel: pink, lilac and sky */
.bp3ea-s-pastel { border-radius: 1em; background: linear-gradient(135deg, #ffd6ec, #e5d9ff 55%, #cdeffd);
  border: 0.05em solid #fff; box-shadow: 0 0.1em 0.45em rgba(214,51,132,.28); }
.bp3ea-s-pastel .bp3ea-media { border-radius: 50%; overflow: hidden; background: #fff; box-shadow: 0 0 0 0.06em #fbcfe8; }
/* sakura: soft pink with a flower in the corner */
.bp3ea-s-sakura { border-radius: 0.7em; background: linear-gradient(135deg, #fff5f8, #ffd9e6); border: 0.04em solid #f9a8c4;
  box-shadow: 0 0.1em 0.45em rgba(236,72,153,.25); }
.bp3ea-s-sakura::before { content: '🌸'; position: absolute; right: 0.35em; top: 0.15em; font-size: 0.75em; opacity: .9; z-index: 1; }
.bp3ea-s-sakura .bp3ea-media { border-radius: 50%; overflow: hidden; background: #fff; box-shadow: 0 0 0 0.05em #f9a8c4; }
/* candy: rainbow pastel frame around a cream card */
.bp3ea-s-candy { border-radius: 0.8em; border: 0.09em solid rgba(0,0,0,0);
  background: linear-gradient(#fffdf7, #fffdf7) padding-box, linear-gradient(90deg, #ff8fab, #ffd166, #06d6a0, #4cc9f0, #b388eb) border-box;
  box-shadow: 0 0.1em 0.45em rgba(0,0,0,.2); }
.bp3ea-s-candy .bp3ea-media { border-radius: 0.5em; overflow: hidden; }
/* bubble: white speech bubble */
.bp3ea-s-bubble { overflow: visible; border-radius: 1.1em; background: #fff; box-shadow: 0 0.1em 0.4em rgba(0,0,0,.25); }
.bp3ea-s-bubble::before { content: ''; position: absolute; left: 1.4em; bottom: -0.38em; border-style: solid; border-width: 0.4em 0.35em 0 0.35em;
  border-color: #fff rgba(0,0,0,0) rgba(0,0,0,0) rgba(0,0,0,0); }
.bp3ea-s-bubble .bp3ea-media { border-radius: 50%; overflow: hidden; background: #f3e8ff; }
/* comic: yellow panel, thick outline, halftone dots */
.bp3ea-s-comic { border-radius: 0.15em; border: 0.08em solid #111; box-shadow: 0.14em 0.14em 0 #111;
  background: radial-gradient(rgba(0,0,0,.13) 18%, rgba(0,0,0,0) 20%) 0 0 / 0.32em 0.32em, #ffd43b; }
.bp3ea-s-comic .bp3ea-media { border-radius: 0.1em; overflow: hidden; background: #fff; box-shadow: 0 0 0 0.05em #111; }
/* ---- themes added in v3.120. Decorations use ::before only: ::after is the one-time shine. ---- */
/* royal: purple velvet, light frame, crown */
.bp3ea-s-royal { border-radius: 0.4em; background: radial-gradient(120% 150% at 50% 0%, #7e22ce, #3b0764 55%, #1e0538); border: 0.05em solid #e9d5ff;
  box-shadow: 0 0.12em 0.5em rgba(59,7,100,.6), inset 0 0 0 0.08em rgba(233,213,255,.25); }
.bp3ea-s-royal::before { content: '👑'; position: absolute; right: 0.35em; top: 0.12em; font-size: 0.7em; z-index: 1; }
.bp3ea-s-royal .bp3ea-media { border-radius: 50%; overflow: hidden; background: rgba(233,213,255,.12); box-shadow: 0 0 0 0.05em #fde68a; }
/* ocean: deep blue with small waves along the bottom */
.bp3ea-s-ocean { border-radius: 0.45em; background: radial-gradient(circle at 50% 100%, rgba(255,255,255,.22) 0.3em, rgba(255,255,255,0) 0.31em) 0 100% / 0.9em 0.35em repeat-x,
  linear-gradient(160deg, #0ea5e9, #1d4ed8 55%, #172554); box-shadow: 0 0.12em 0.5em rgba(14,165,233,.45); }
.bp3ea-s-ocean .bp3ea-media { border-radius: 50%; overflow: hidden; background: rgba(255,255,255,.12); }
/* forest: deep greens with a leaf */
.bp3ea-s-forest { border-radius: 0.5em; background: linear-gradient(135deg, #14532d, #166534 50%, #3f6212); border: 0.04em solid rgba(190,242,100,.5);
  box-shadow: 0 0.12em 0.5em rgba(20,83,45,.55); }
.bp3ea-s-forest::before { content: '🍃'; position: absolute; right: 0.35em; top: 0.12em; font-size: 0.7em; z-index: 1; }
.bp3ea-s-forest .bp3ea-media { border-radius: 0.4em; overflow: hidden; background: rgba(255,255,255,.08); }
/* sunset: orange, pink, violet */
.bp3ea-s-sunset { border-radius: 0.45em; background: linear-gradient(90deg, #f97316, #ec4899 55%, #7c3aed); box-shadow: 0 0.12em 0.5em rgba(236,72,153,.45);
  text-shadow: 0 0.05em 0.14em rgba(76,5,25,.7); }
.bp3ea-s-sunset .bp3ea-media { border-radius: 50%; overflow: hidden; background: rgba(255,255,255,.15); }
/* ice: pale blue, frosty white edge */
.bp3ea-s-ice { border-radius: 0.4em; background: linear-gradient(135deg, #f0f9ff, #bae6fd); border: 0.05em solid #fff;
  box-shadow: 0 0 0.4em rgba(56,189,248,.55), inset 0 0 0.4em rgba(255,255,255,.9); }
.bp3ea-s-ice .bp3ea-media { border-radius: 0.3em; overflow: hidden; background: rgba(255,255,255,.7); }
/* glass: see-through panel with a light edge (no blur: blur costs GPU on OBS) */
.bp3ea-s-glass { border-radius: 0.5em; background: linear-gradient(135deg, rgba(255,255,255,.24), rgba(255,255,255,.07)); border: 0.04em solid rgba(255,255,255,.6);
  box-shadow: 0 0.1em 0.4em rgba(0,0,0,.25), inset 0 0.04em 0 rgba(255,255,255,.5); }
.bp3ea-s-glass .bp3ea-media { border-radius: 0.35em; overflow: hidden; }
/* chrome: brushed silver */
.bp3ea-s-chrome { border-radius: 0.3em; background: linear-gradient(180deg, #f8fafc 0%, #cbd5e1 46%, #94a3b8 50%, #e2e8f0 100%); border: 0.04em solid #64748b;
  box-shadow: 0 0.1em 0.4em rgba(0,0,0,.35), inset 0 0.04em 0 #fff; }
.bp3ea-s-chrome .bp3ea-media { border-radius: 0.2em; overflow: hidden; background: #e2e8f0; box-shadow: inset 0 0 0 0.04em #64748b; }
/* esports: slanted dark plate with a stripe in the accent colour */
.bp3ea-s-esports { border-radius: 0; clip-path: polygon(0.5em 0, 100% 0, calc(100% - 0.5em) 100%, 0 100%);
  background: linear-gradient(90deg, var(--ea-accent, #9147ff) 0 0.3em, rgba(0,0,0,0) 0.3em), linear-gradient(135deg, #0f172a, #1f2937 60%, #111827); }
.bp3ea-styled.bp3ea-s-esports { padding-left: 0.75em; padding-right: 1em; }
.bp3ea-s-esports .bp3ea-media { clip-path: polygon(0.25em 0, 100% 0, calc(100% - 0.25em) 100%, 0 100%); background: rgba(255,255,255,.06); }
/* hud: dark see-through panel with corner brackets in the accent colour */
.bp3ea-s-hud { border-radius: 0;
  background: linear-gradient(var(--ea-accent, #22d3ee), var(--ea-accent, #22d3ee)) 0 0 / 0.9em 0.07em no-repeat,
    linear-gradient(var(--ea-accent, #22d3ee), var(--ea-accent, #22d3ee)) 0 0 / 0.07em 0.9em no-repeat,
    linear-gradient(var(--ea-accent, #22d3ee), var(--ea-accent, #22d3ee)) 100% 0 / 0.9em 0.07em no-repeat,
    linear-gradient(var(--ea-accent, #22d3ee), var(--ea-accent, #22d3ee)) 100% 0 / 0.07em 0.9em no-repeat,
    linear-gradient(var(--ea-accent, #22d3ee), var(--ea-accent, #22d3ee)) 0 100% / 0.9em 0.07em no-repeat,
    linear-gradient(var(--ea-accent, #22d3ee), var(--ea-accent, #22d3ee)) 0 100% / 0.07em 0.9em no-repeat,
    linear-gradient(var(--ea-accent, #22d3ee), var(--ea-accent, #22d3ee)) 100% 100% / 0.9em 0.07em no-repeat,
    linear-gradient(var(--ea-accent, #22d3ee), var(--ea-accent, #22d3ee)) 100% 100% / 0.07em 0.9em no-repeat,
    rgba(4,12,22,.82); }
.bp3ea-s-hud .bp3ea-media { overflow: hidden; }
/* terminal: black window with a title bar and green text */
.bp3ea-s-terminal { border-radius: 0.25em; background: #0b100b; border: 0.04em solid #334133; box-shadow: 0 0.12em 0.5em rgba(0,0,0,.6);
  text-shadow: 0 0 0.12em rgba(74,222,128,.45); }
.bp3ea-styled.bp3ea-s-terminal { padding-top: 0.6em; }
.bp3ea-s-terminal::before { content: ''; position: absolute; left: 0; right: 0; top: 0; height: 0.36em; z-index: 1;
  background: radial-gradient(circle at 0.4em 50%, #ff5f56 0.08em, rgba(0,0,0,0) 0.09em), radial-gradient(circle at 0.68em 50%, #ffbd2e 0.08em, rgba(0,0,0,0) 0.09em),
    radial-gradient(circle at 0.96em 50%, #27c93f 0.08em, rgba(0,0,0,0) 0.09em), #1c261c; }
.bp3ea-s-terminal .bp3ea-media { border-radius: 0.1em; overflow: hidden; }
/* vaporwave: violet to pink sky with a cyan grid */
.bp3ea-s-vaporwave { border-radius: 0.3em; border: 0.04em solid #01cdfe; box-shadow: 0 0 0.4em rgba(255,113,206,.55);
  background: repeating-linear-gradient(90deg, rgba(1,205,254,.38) 0 0.03em, rgba(0,0,0,0) 0.03em 0.7em) 0 100% / 100% 28% no-repeat,
    repeating-linear-gradient(0deg, rgba(1,205,254,.38) 0 0.03em, rgba(0,0,0,0) 0.03em 0.25em) 0 100% / 100% 28% no-repeat,
    linear-gradient(180deg, #2d0b5a, #b0156f 70%, #ff71ce); }
.bp3ea-s-vaporwave .bp3ea-media { border-radius: 0.2em; overflow: hidden; }
/* paper: lined note with a strip of tape */
.bp3ea-s-paper { border-radius: 0.1em; background: repeating-linear-gradient(0deg, rgba(59,130,246,.13) 0 0.03em, rgba(0,0,0,0) 0.03em 0.6em), #fdf6e3;
  box-shadow: 0 0.12em 0.4em rgba(0,0,0,.3); }
.bp3ea-s-paper::before { content: ''; position: absolute; top: -0.12em; left: 50%; width: 2.2em; height: 0.42em; margin-left: -1.1em; z-index: 1;
  background: rgba(250,204,21,.55); transform: rotate(-3deg); }
.bp3ea-s-paper .bp3ea-media { border-radius: 0.1em; overflow: hidden; background: #fff; box-shadow: 0 0 0 0.05em #fff, 0 0.04em 0.15em rgba(0,0,0,.25); }
/* chalk: green board in a wooden frame */
.bp3ea-s-chalk { border-radius: 0.15em; border: 0.16em solid #8b5a2b; background: radial-gradient(120% 120% at 30% 20%, #3f6b4f, #24412f 70%);
  box-shadow: 0 0.12em 0.45em rgba(0,0,0,.55), inset 0 0 0.6em rgba(0,0,0,.45); text-shadow: 0 0 0.06em rgba(255,255,255,.35); }
.bp3ea-s-chalk .bp3ea-media { border-radius: 0.1em; overflow: hidden; }
/* wood: warm planks */
.bp3ea-s-wood { border-radius: 0.25em; border: 0.05em solid #3e2410;
  background: repeating-linear-gradient(90deg, rgba(0,0,0,.09) 0 0.05em, rgba(0,0,0,0) 0.05em 0.55em), linear-gradient(180deg, #a0522d, #6b3a1d);
  box-shadow: 0 0.12em 0.45em rgba(0,0,0,.5), inset 0 0.04em 0 rgba(255,255,255,.18); }
.bp3ea-s-wood .bp3ea-media { border-radius: 0.2em; overflow: hidden; background: rgba(0,0,0,.18); }
/* halloween: night purple, pumpkin glow */
.bp3ea-s-halloween { border-radius: 0.4em; background: radial-gradient(120% 150% at 100% 100%, #f97316, #7c2d12 30%, #1c0f2e 70%);
  border: 0.04em solid rgba(251,146,60,.6); box-shadow: 0 0.12em 0.5em rgba(124,45,18,.55); }
.bp3ea-s-halloween::before { content: '🎃'; position: absolute; right: 0.35em; top: 0.12em; font-size: 0.7em; z-index: 1; }
.bp3ea-s-halloween .bp3ea-media { border-radius: 50%; overflow: hidden; background: rgba(0,0,0,.25); }
/* christmas: red card, green and gold edges, snowflake */
.bp3ea-s-christmas { border-radius: 0.4em; background: linear-gradient(135deg, #dc2626, #7f1d1d); border: 0.07em solid #15803d;
  box-shadow: 0 0.12em 0.5em rgba(127,29,29,.55), inset 0 0 0 0.05em #fde68a; }
.bp3ea-s-christmas::before { content: '❄️'; position: absolute; right: 0.35em; top: 0.12em; font-size: 0.7em; z-index: 1; }
.bp3ea-s-christmas .bp3ea-media { border-radius: 50%; overflow: hidden; background: rgba(255,255,255,.12); box-shadow: 0 0 0 0.05em #fde68a; }
/* thai: deep red and gold, double frame */
.bp3ea-s-thai { border-radius: 0.3em; background: linear-gradient(180deg, #8b1328, #4a0612); border: 0.05em solid #d4af37;
  box-shadow: 0 0.12em 0.5em rgba(0,0,0,.55), inset 0 0 0 0.09em #4a0612, inset 0 0 0 0.13em rgba(212,175,55,.75); }
.bp3ea-s-thai .bp3ea-media { border-radius: 0.25em; overflow: hidden; background: rgba(212,175,55,.12); box-shadow: 0 0 0 0.05em #d4af37; }
/* love: soft pink with a heart */
.bp3ea-s-love { border-radius: 1em; background: linear-gradient(135deg, #fff1f2, #fecdd3); border: 0.05em solid #fb7185;
  box-shadow: 0 0.1em 0.45em rgba(225,29,72,.3); }
.bp3ea-s-love::before { content: '💖'; position: absolute; right: 0.4em; top: 0.12em; font-size: 0.7em; z-index: 1; }
.bp3ea-s-love .bp3ea-media { border-radius: 50%; overflow: hidden; background: #fff; box-shadow: 0 0 0 0.06em #fda4af; }
/* ---- themes added in v3.122 (::before only for decorations; ::after is the one-time shine) ---- */
/* arcade: dark cabinet, pink and cyan double edge */
.bp3ea-s-arcade { border-radius: 0.3em; background: linear-gradient(180deg, #1a1037, #0b0620); border: 0.05em solid #22d3ee;
  box-shadow: 0 0 0 0.09em #0b0620, 0 0 0 0.14em #f472b6, 0 0.14em 0.5em rgba(0,0,0,.6); }
.bp3ea-s-arcade .bp3ea-media { border-radius: 0.15em; overflow: hidden; background: rgba(34,211,238,.1); }
/* rpg: dialogue box, navy with a white double frame */
.bp3ea-s-rpg { border-radius: 0.25em; background: linear-gradient(180deg, #1e3a8a, #172554); border: 0.07em solid #f8fafc;
  box-shadow: inset 0 0 0 0.06em #172554, inset 0 0 0 0.09em rgba(248,250,252,.55), 0 0.12em 0.45em rgba(0,0,0,.55); }
.bp3ea-s-rpg .bp3ea-media { border-radius: 0.15em; overflow: hidden; background: rgba(255,255,255,.08); box-shadow: 0 0 0 0.05em #f8fafc; }
/* scifi: dark teal panel, glowing top line */
.bp3ea-s-scifi { border-radius: 0.2em 0.9em 0.2em 0.9em; background: linear-gradient(180deg, rgba(94,234,212,.9) 0 0.06em, rgba(0,0,0,0) 0.06em), linear-gradient(160deg, #042f2e, #0f172a 70%);
  border: 0.03em solid rgba(94,234,212,.45); box-shadow: 0 0 0.4em rgba(45,212,191,.35); }
.bp3ea-s-scifi .bp3ea-media { border-radius: 0.2em 0.6em 0.2em 0.6em; overflow: hidden; background: rgba(94,234,212,.1); }
/* circuit: green board with copper traces */
.bp3ea-s-circuit { border-radius: 0.2em; border: 0.04em solid #14532d;
  background: radial-gradient(circle at 0.4em 0.4em, #fbbf24 0.06em, rgba(0,0,0,0) 0.07em) 0 0 / 1.6em 1.2em,
    linear-gradient(90deg, rgba(251,191,36,.25) 0.03em, rgba(0,0,0,0) 0.03em) 0.4em 0 / 1.6em 100%,
    linear-gradient(0deg, rgba(251,191,36,.2) 0.03em, rgba(0,0,0,0) 0.03em) 0 0.4em / 100% 1.2em, #0f3d24;
  box-shadow: 0 0.12em 0.45em rgba(0,0,0,.55); }
.bp3ea-s-circuit .bp3ea-media { border-radius: 0.1em; overflow: hidden; background: #0a2918; }
/* blueprint: blue paper with a white grid */
.bp3ea-s-blueprint { border-radius: 0.1em; border: 0.04em solid rgba(255,255,255,.7);
  background: linear-gradient(rgba(255,255,255,.12) 0.02em, rgba(0,0,0,0) 0.02em) 0 0 / 100% 0.5em,
    linear-gradient(90deg, rgba(255,255,255,.12) 0.02em, rgba(0,0,0,0) 0.02em) 0 0 / 0.5em 100%, #1e40af;
  box-shadow: 0 0.12em 0.45em rgba(30,64,175,.5); }
.bp3ea-s-blueprint .bp3ea-media { border-radius: 0.1em; overflow: hidden; box-shadow: 0 0 0 0.04em rgba(255,255,255,.7); }
/* lcd: old handheld screen, green with dark text */
.bp3ea-s-lcd { border-radius: 0.25em; background: repeating-linear-gradient(0deg, rgba(15,56,15,.06) 0 0.04em, rgba(0,0,0,0) 0.04em 0.12em), #a7c26b;
  border: 0.12em solid #4b5563; box-shadow: inset 0 0 0.35em rgba(15,56,15,.35), 0 0.12em 0.4em rgba(0,0,0,.45); }
.bp3ea-s-lcd .bp3ea-media { border-radius: 0.1em; overflow: hidden; background: rgba(15,56,15,.12); }
/* lava: black rock with glowing cracks */
.bp3ea-s-lava { border-radius: 0.35em;
  background: radial-gradient(60% 90% at 15% 110%, rgba(249,115,22,.85), rgba(0,0,0,0) 60%), radial-gradient(50% 80% at 85% -10%, rgba(220,38,38,.75), rgba(0,0,0,0) 60%),
    linear-gradient(135deg, #1c1917, #292524); border: 0.04em solid #ea580c; box-shadow: 0 0 0.5em rgba(234,88,12,.5); }
.bp3ea-s-lava .bp3ea-media { border-radius: 0.3em; overflow: hidden; background: rgba(0,0,0,.3); }
/* rain: slate blue with slanted streaks */
.bp3ea-s-rain { border-radius: 0.4em; background: repeating-linear-gradient(105deg, rgba(191,219,254,.12) 0 0.03em, rgba(0,0,0,0) 0.03em 0.45em), linear-gradient(180deg, #334155, #1e293b);
  border: 0.03em solid rgba(147,197,253,.4); box-shadow: 0 0.12em 0.45em rgba(0,0,0,.5); }
.bp3ea-s-rain .bp3ea-media { border-radius: 0.35em; overflow: hidden; background: rgba(255,255,255,.06); }
/* thunder: storm indigo with a bolt */
.bp3ea-s-thunder { border-radius: 0.35em; background: radial-gradient(90% 120% at 90% 0%, #4338ca, #1e1b4b 60%, #0f0d2e); border: 0.04em solid #facc15;
  box-shadow: 0 0 0.45em rgba(250,204,21,.4); }
.bp3ea-s-thunder::before { content: '⚡'; position: absolute; right: 0.35em; top: 0.12em; font-size: 0.7em; z-index: 1; }
.bp3ea-s-thunder .bp3ea-media { border-radius: 50%; overflow: hidden; background: rgba(250,204,21,.1); box-shadow: 0 0 0 0.05em #facc15; }
/* snow: pale sky with flakes */
.bp3ea-s-snow { border-radius: 0.6em; border: 0.05em solid #fff;
  background: radial-gradient(circle, #fff 0.04em, rgba(255,255,255,0) 0.05em) 0 0 / 0.7em 0.7em, radial-gradient(circle, #fff 0.03em, rgba(255,255,255,0) 0.04em) 0.35em 0.35em / 0.7em 0.7em,
    linear-gradient(180deg, #dbeafe, #f8fafc); box-shadow: 0 0.1em 0.4em rgba(59,130,246,.3); }
.bp3ea-s-snow .bp3ea-media { border-radius: 50%; overflow: hidden; background: #fff; box-shadow: 0 0 0 0.05em #bfdbfe; }
/* desert: warm sand dunes */
.bp3ea-s-desert { border-radius: 0.35em; background: radial-gradient(120% 60% at 30% 120%, #d97706, rgba(0,0,0,0) 60%), radial-gradient(100% 50% at 90% 115%, #b45309, rgba(0,0,0,0) 60%),
  linear-gradient(180deg, #fde68a, #fbbf24); box-shadow: 0 0.1em 0.4em rgba(180,83,9,.35); }
.bp3ea-s-desert .bp3ea-media { border-radius: 0.3em; overflow: hidden; background: rgba(255,255,255,.35); }
/* moon: night blue with a pale moon glow */
.bp3ea-s-moon { border-radius: 0.45em; background: radial-gradient(circle at 100% 0%, rgba(254,243,199,.22) 0 0.9em, rgba(254,243,199,.07) 1em 1.8em, rgba(0,0,0,0) 1.9em),
  linear-gradient(180deg, #1e293b, #0b1120); border: 0.03em solid rgba(254,243,199,.35); box-shadow: 0 0.12em 0.5em rgba(0,0,0,.55); }
.bp3ea-s-moon::before { content: '🌙'; position: absolute; right: 0.35em; top: 0.12em; font-size: 0.7em; z-index: 1; }
.bp3ea-s-moon .bp3ea-media { border-radius: 50%; overflow: hidden; background: rgba(254,243,199,.1); }
/* cookie: biscuit with chocolate chips */
.bp3ea-s-cookie { border-radius: 0.8em; border: 0.05em solid #b07a43;
  background: radial-gradient(circle, rgba(91,52,22,.35) 0.06em, rgba(0,0,0,0) 0.07em) 0.2em 0.3em / 2.2em 1.6em, radial-gradient(circle, rgba(91,52,22,.3) 0.05em, rgba(0,0,0,0) 0.06em) 1.3em 1.1em / 2.2em 1.6em, #f0cf9a;
  box-shadow: 0 0.1em 0.4em rgba(120,72,30,.35); }
.bp3ea-s-cookie .bp3ea-media { border-radius: 50%; overflow: hidden; background: #fff7ed; }
/* mint, lemon, peach: soft fruit colours */
.bp3ea-s-mint { border-radius: 0.8em; background: linear-gradient(135deg, #ecfdf5, #a7f3d0); border: 0.05em solid #34d399; box-shadow: 0 0.1em 0.4em rgba(16,185,129,.3); }
.bp3ea-s-mint .bp3ea-media { border-radius: 50%; overflow: hidden; background: #fff; }
.bp3ea-s-lemon { border-radius: 0.8em; background: linear-gradient(135deg, #fefce8, #fde047); border: 0.05em solid #eab308; box-shadow: 0 0.1em 0.4em rgba(202,138,4,.3); }
.bp3ea-s-lemon .bp3ea-media { border-radius: 50%; overflow: hidden; background: #fff; }
.bp3ea-s-peach { border-radius: 0.8em; background: linear-gradient(135deg, #fff1e6, #fdba74); border: 0.05em solid #fb923c; box-shadow: 0 0.1em 0.4em rgba(234,88,12,.3); }
.bp3ea-s-peach .bp3ea-media { border-radius: 50%; overflow: hidden; background: #fff; }
/* grape: deep purple with round highlights */
.bp3ea-s-grape { border-radius: 0.7em; background: radial-gradient(circle at 20% 25%, rgba(255,255,255,.18) 0 0.25em, rgba(0,0,0,0) 0.3em), linear-gradient(135deg, #7c3aed, #4c1d95);
  border: 0.04em solid #c4b5fd; box-shadow: 0 0.12em 0.45em rgba(76,29,149,.5); }
.bp3ea-s-grape .bp3ea-media { border-radius: 50%; overflow: hidden; background: rgba(255,255,255,.1); }
/* cloud: sky blue with a white puffy edge */
.bp3ea-s-cloud { border-radius: 1.2em; background: linear-gradient(180deg, #e0f2fe, #bae6fd); border: 0.08em solid #fff; box-shadow: 0 0.12em 0.45em rgba(14,165,233,.3); }
.bp3ea-s-cloud::before { content: '☁️'; position: absolute; right: 0.45em; top: 0.12em; font-size: 0.7em; z-index: 1; }
.bp3ea-s-cloud .bp3ea-media { border-radius: 50%; overflow: hidden; background: #fff; }
/* marble: white stone with grey veins and a gold edge */
.bp3ea-s-marble { border-radius: 0.25em; border: 0.05em solid #ca8a04;
  background: linear-gradient(115deg, rgba(0,0,0,0) 30%, rgba(107,114,128,.18) 31%, rgba(0,0,0,0) 33%), linear-gradient(160deg, rgba(0,0,0,0) 55%, rgba(107,114,128,.14) 56%, rgba(0,0,0,0) 58%),
    linear-gradient(35deg, rgba(0,0,0,0) 70%, rgba(107,114,128,.12) 71%, rgba(0,0,0,0) 73%), linear-gradient(135deg, #ffffff, #e5e7eb);
  box-shadow: 0 0.1em 0.4em rgba(0,0,0,.3); }
.bp3ea-s-marble .bp3ea-media { border-radius: 0.2em; overflow: hidden; box-shadow: 0 0 0 0.04em #ca8a04; }
/* platinum: bright silver with a double grey edge */
.bp3ea-s-platinum { border-radius: 0.35em; background: linear-gradient(120deg, #f4f4f5, #e4e4e7 40%, #fafafa 55%, #d4d4d8); border: 0.04em solid #a1a1aa;
  box-shadow: inset 0 0 0 0.07em #fafafa, inset 0 0 0 0.1em #a1a1aa, 0 0.1em 0.4em rgba(0,0,0,.3); }
.bp3ea-s-platinum .bp3ea-media { border-radius: 0.25em; overflow: hidden; background: #fff; }
/* ruby, emerald, sapphire: cut gem faces */
.bp3ea-s-ruby { border-radius: 0.3em; background: conic-gradient(from 45deg at 30% 50%, #9f1239, #e11d48, #881337, #be123c, #9f1239); border: 0.04em solid #fecdd3; box-shadow: 0 0 0.45em rgba(225,29,72,.45); }
.bp3ea-s-emerald { border-radius: 0.3em; background: conic-gradient(from 45deg at 30% 50%, #065f46, #10b981, #064e3b, #059669, #065f46); border: 0.04em solid #bbf7d0; box-shadow: 0 0 0.45em rgba(16,185,129,.45); }
.bp3ea-s-sapphire { border-radius: 0.3em; background: conic-gradient(from 45deg at 30% 50%, #1e3a8a, #3b82f6, #172554, #2563eb, #1e3a8a); border: 0.04em solid #bfdbfe; box-shadow: 0 0 0.45em rgba(59,130,246,.45); }
.bp3ea-s-ruby .bp3ea-media, .bp3ea-s-emerald .bp3ea-media, .bp3ea-s-sapphire .bp3ea-media { border-radius: 0.25em; overflow: hidden; background: rgba(255,255,255,.12); }
/* rosegold: pink metal */
.bp3ea-s-rosegold { border-radius: 0.4em; background: linear-gradient(120deg, #fbe4dd, #f2b8a8 45%, #fbd5c9 60%, #d99a8a); border: 0.04em solid #b76e79;
  box-shadow: 0 0.1em 0.4em rgba(183,110,121,.4); }
.bp3ea-s-rosegold .bp3ea-media { border-radius: 50%; overflow: hidden; background: #fff; box-shadow: 0 0 0 0.05em #b76e79; }
/* newspaper: newsprint with column rules and a black top bar */
.bp3ea-s-newspaper { border-radius: 0.05em; border-top: 0.14em solid #111;
  background: linear-gradient(90deg, rgba(0,0,0,0) calc(50% - 0.015em), rgba(0,0,0,.12) calc(50% - 0.015em), rgba(0,0,0,.12) calc(50% + 0.015em), rgba(0,0,0,0) calc(50% + 0.015em)), #f5f5f0;
  box-shadow: 0 0.1em 0.35em rgba(0,0,0,.35); }
.bp3ea-s-newspaper .bp3ea-media { border-radius: 0; overflow: hidden; filter: grayscale(1); }
/* photo: white print, deeper bottom edge */
.bp3ea-s-photo { border-radius: 0.06em; background: #fdfdfb; box-shadow: 0 0.12em 0.45em rgba(0,0,0,.35); }
.bp3ea-styled.bp3ea-s-photo { padding-bottom: 0.55em; }
.bp3ea-s-photo .bp3ea-media { border-radius: 0; overflow: hidden; background: #e5e7eb; }
/* sticker: thick white outline, little star */
.bp3ea-s-sticker { border-radius: 0.8em; background: #fff; border: 0.12em solid #fff; box-shadow: 0 0 0 0.04em #d4d4d8, 0.1em 0.14em 0 rgba(0,0,0,.25); }
.bp3ea-s-sticker::before { content: '⭐'; position: absolute; right: 0.4em; top: 0.1em; font-size: 0.7em; z-index: 1; }
.bp3ea-s-sticker .bp3ea-media { border-radius: 0.5em; overflow: hidden; background: #f5f3ff; }
/* denim: blue cloth with gold stitching */
.bp3ea-s-denim { border-radius: 0.3em; outline: 0.05em dashed #f59e0b; outline-offset: -0.22em;
  background: repeating-linear-gradient(45deg, rgba(255,255,255,.06) 0 0.04em, rgba(0,0,0,0) 0.04em 0.12em), repeating-linear-gradient(-45deg, rgba(0,0,0,.12) 0 0.04em, rgba(0,0,0,0) 0.04em 0.12em),
    linear-gradient(180deg, #2c4a7a, #1e3357); box-shadow: 0 0.12em 0.45em rgba(0,0,0,.5); }
.bp3ea-s-denim .bp3ea-media { border-radius: 0.2em; overflow: hidden; }
/* graffiti: brick wall with spray colours */
.bp3ea-s-graffiti { border-radius: 0.2em;
  background: radial-gradient(40% 70% at 10% 20%, rgba(236,72,153,.55), rgba(0,0,0,0) 70%), radial-gradient(40% 70% at 90% 85%, rgba(132,204,22,.5), rgba(0,0,0,0) 70%),
    linear-gradient(rgba(0,0,0,.35) 0.04em, rgba(0,0,0,0) 0.04em) 0 0 / 100% 0.45em, #3f3f46;
  box-shadow: 0 0.12em 0.45em rgba(0,0,0,.55); }
.bp3ea-s-graffiti .bp3ea-media { border-radius: 0.2em; overflow: hidden; }
/* ticket: cream stub with round notches and a dashed tear line */
.bp3ea-s-ticket { border-radius: 0.2em;
  background: radial-gradient(circle at 0 50%, rgba(0,0,0,0) 0.3em, #fef3c7 0.31em) left / 51% 100% no-repeat, radial-gradient(circle at 100% 50%, rgba(0,0,0,0) 0.3em, #fef3c7 0.31em) right / 51% 100% no-repeat;
  filter: drop-shadow(0 0.08em 0.15em rgba(0,0,0,.35)); }
.bp3ea-styled.bp3ea-s-ticket { padding-right: 1.6em; }
.bp3ea-s-ticket::before { content: ''; position: absolute; right: 1.1em; top: 0.25em; bottom: 0.25em; border-left: 0.05em dashed #b45309; z-index: 1; }
.bp3ea-s-ticket .bp3ea-media { border-radius: 0.15em; overflow: hidden; }
/* ---- themes added in v3.151. Decorations use ::before only (corners, never over the words); ::after is the one-time shine. ---- */
/* vinyl: black record grooves, red label in the corner */
.bp3ea-s-vinyl { border-radius: 0.5em; background: repeating-radial-gradient(circle at 100% 50%, #18181b 0 0.08em, #0a0a0a 0.08em 0.16em); border: 0.04em solid #3f3f46;
  box-shadow: 0 0.12em 0.45em rgba(0,0,0,.55); }
.bp3ea-s-vinyl::before { content: ''; position: absolute; right: -0.55em; top: 50%; width: 1.1em; height: 1.1em; margin-top: -0.55em; border-radius: 50%; background: radial-gradient(circle, #0a0a0a 0.08em, #ef4444 0.09em); z-index: 1; }
.bp3ea-s-vinyl .bp3ea-media { border-radius: 50%; overflow: hidden; box-shadow: 0 0 0 0.05em #ef4444; }
/* cassette: dark shell with an orange edge on the left and a warm glow in the corner */
.bp3ea-s-cassette { border-radius: 0.3em; background: radial-gradient(70% 140% at 100% 100%, rgba(249,115,22,.3), rgba(0,0,0,0) 70%), #27272a;
  border: 0.04em solid #52525b; border-left: 0.14em solid #f97316; box-shadow: 0 0.12em 0.45em rgba(0,0,0,.5); }
.bp3ea-s-cassette .bp3ea-media { border-radius: 0.2em; overflow: hidden; }
/* film: dark cinema screen with a soft spotlight and a film icon in the corner */
.bp3ea-s-film { border-radius: 0.2em; background: radial-gradient(70% 120% at 30% 0%, rgba(255,255,255,.12), rgba(0,0,0,0) 70%), #111111;
  border: 0.04em solid #3f3f46; box-shadow: 0 0.12em 0.45em rgba(0,0,0,.55); }
.bp3ea-s-film::before { content: '🎞️'; position: absolute; right: 0.18em; top: 0.08em; font-size: 0.5em; z-index: 1; }
.bp3ea-s-film .bp3ea-media { border-radius: 0.15em; overflow: hidden; }
/* chess: cream board with a faint checker pattern and a knight in the corner */
.bp3ea-s-chess { border-radius: 0.15em; background: conic-gradient(rgba(91,58,28,.09) 25%, rgba(0,0,0,0) 0 50%, rgba(91,58,28,.09) 0 75%, rgba(0,0,0,0) 0) 0 0 / 0.6em 0.6em, #f5e6c8;
  border: 0.05em solid #5b3a1c; box-shadow: 0 0.1em 0.3em rgba(0,0,0,.35); }
.bp3ea-s-chess::before { content: '♞'; position: absolute; right: 0.2em; bottom: 0.05em; font-size: 0.55em; color: #5b3a1c; z-index: 1; }
.bp3ea-s-chess .bp3ea-media { border-radius: 0.1em; overflow: hidden; box-shadow: 0 0 0 0.04em #5b3a1c; }
/* honey: amber with a faint hexagon pattern */
.bp3ea-s-honey { border-radius: 0.4em; background: radial-gradient(circle, rgba(255,255,255,.2) 30%, rgba(0,0,0,0) 32%) 0 0 / 0.5em 0.44em, linear-gradient(135deg, #fbbf24, #d97706);
  border: 0.05em solid #92400e; box-shadow: 0 0.12em 0.4em rgba(146,64,14,.45); }
.bp3ea-s-honey::before { content: '🍯'; position: absolute; right: 0.2em; bottom: 0.1em; font-size: 0.55em; z-index: 1; }
.bp3ea-s-honey .bp3ea-media { border-radius: 0.3em; overflow: hidden; }
/* matcha: green tea under a layer of milk foam */
.bp3ea-s-matcha { border-radius: 0.45em; background: linear-gradient(180deg, #f7f5ec 0 22%, #b5cc8e 22% 100%); border: 0.04em solid #6b8e3e; box-shadow: 0 0.12em 0.4em rgba(76,100,40,.35); }
.bp3ea-s-matcha .bp3ea-media { border-radius: 0.35em; overflow: hidden; }
/* boba: milk tea with a few pearls in the corner */
.bp3ea-s-boba { border-radius: 0.55em; background: radial-gradient(circle at calc(100% - 0.35em) calc(100% - 0.28em), #4a2c1a 0.09em, rgba(0,0,0,0) 0.1em),
    radial-gradient(circle at calc(100% - 0.6em) calc(100% - 0.2em), #4a2c1a 0.09em, rgba(0,0,0,0) 0.1em), radial-gradient(circle at calc(100% - 0.47em) calc(100% - 0.48em), #4a2c1a 0.09em, rgba(0,0,0,0) 0.1em),
    linear-gradient(#fdf4e3, #f1d9b5); border: 0.05em solid #c8a27a; box-shadow: 0 0.12em 0.4em rgba(124,74,45,.35); }
.bp3ea-s-boba .bp3ea-media { border-radius: 0.45em; overflow: hidden; }
/* tropical: fresh green with leaves in two corners */
.bp3ea-s-tropical { border-radius: 0.5em; background: radial-gradient(ellipse 14% 45% at 0% 100%, rgba(21,128,61,.4) 60%, rgba(0,0,0,0) 61%), radial-gradient(ellipse 12% 45% at 100% 0%, rgba(22,163,74,.5) 60%, rgba(0,0,0,0) 61%),
    linear-gradient(135deg, #ecfccb, #bbf7d0); border: 0.05em solid #15803d; box-shadow: 0 0.12em 0.4em rgba(0,0,0,.3); }
.bp3ea-s-tropical .bp3ea-media { border-radius: 0.4em; overflow: hidden; }
/* loykrathong: night river with a soft blue glow, gold edge, a lotus in the corner */
.bp3ea-s-loykrathong { border-radius: 0.45em; background: radial-gradient(60% 90% at 50% 130%, rgba(96,165,250,.45), rgba(0,0,0,0) 70%), linear-gradient(180deg, #0c1445, #1e3a8a);
  border: 0.04em solid #facc15; box-shadow: 0 0.12em 0.45em rgba(0,0,0,.5); }
.bp3ea-s-loykrathong::before { content: '🪷'; position: absolute; right: 0.18em; top: 0.08em; font-size: 0.55em; z-index: 1; }
.bp3ea-s-loykrathong .bp3ea-media { border-radius: 50%; overflow: hidden; box-shadow: 0 0 0 0.05em #facc15; }
/* muaythai: ring corner, red on the left and blue on the right */
.bp3ea-s-muaythai { border-radius: 0.2em; background: #18181b;
  border-left: 0.15em solid #dc2626; border-right: 0.15em solid #1d4ed8; box-shadow: 0 0.12em 0.45em rgba(0,0,0,.55); }
.bp3ea-s-muaythai::before { content: '🥊'; position: absolute; right: 0.15em; top: 0.08em; font-size: 0.5em; z-index: 1; }
.bp3ea-s-muaythai .bp3ea-media { border-radius: 0.2em; overflow: hidden; }
/* artdeco: black and gold with a double line */
.bp3ea-s-artdeco { border-radius: 0; background: #0b0b0b; border: 0.06em solid #d4af37; outline: 0.03em solid rgba(212,175,55,.55); outline-offset: -0.16em; box-shadow: 0 0.12em 0.45em rgba(0,0,0,.55); }
.bp3ea-s-artdeco .bp3ea-media { border-radius: 0; overflow: hidden; box-shadow: 0 0 0 0.04em #d4af37; }
/* western: wanted poster paper with a dark edge */
.bp3ea-s-western { border-radius: 0.1em; background: radial-gradient(ellipse at 50% 50%, #fde68a 55%, #d6a75a 100%); border: 0.07em solid #3b1d0b; box-shadow: 0 0.12em 0.35em rgba(0,0,0,.4); }
.bp3ea-s-western::before { content: '★'; position: absolute; right: 0.2em; top: 0.08em; font-size: 0.5em; color: #3b1d0b; z-index: 1; }
.bp3ea-s-western .bp3ea-media { border-radius: 0.1em; overflow: hidden; box-shadow: 0 0 0 0.05em #3b1d0b; }
/* pirate: old map paper with a dashed red route */
.bp3ea-s-pirate { border-radius: 0.3em; background: radial-gradient(ellipse at 20% 30%, rgba(124,45,18,.14), rgba(0,0,0,0) 60%), radial-gradient(ellipse at 80% 80%, rgba(124,45,18,.18), rgba(0,0,0,0) 55%), #f3e3bf;
  border: 0.05em dashed #7c2d12; box-shadow: inset 0 0 0.35em rgba(124,45,18,.3), 0 0.1em 0.3em rgba(0,0,0,.35); }
.bp3ea-s-pirate::before { content: '✕'; position: absolute; right: 0.22em; bottom: 0.1em; font-size: 0.5em; color: #b91c1c; font-weight: 900; z-index: 1; }
.bp3ea-s-pirate .bp3ea-media { border-radius: 0.2em; overflow: hidden; }
/* toxic: dark lab glass with a green glow */
.bp3ea-s-toxic { border-radius: 0.45em; background: radial-gradient(80% 120% at 100% 100%, rgba(132,204,22,.35), rgba(0,0,0,0) 60%), #14240f; border: 0.05em solid #84cc16;
  box-shadow: 0 0 0.4em rgba(132,204,22,.45); }
.bp3ea-s-toxic::before { content: '🧪'; position: absolute; right: 0.18em; top: 0.08em; font-size: 0.5em; z-index: 1; }
.bp3ea-s-toxic .bp3ea-media { border-radius: 0.35em; overflow: hidden; box-shadow: 0 0 0 0.05em #84cc16; }
/* amethyst: violet gem facets */
.bp3ea-s-amethyst { border-radius: 0.25em; background: linear-gradient(120deg, rgba(255,255,255,.18) 0 18%, rgba(0,0,0,0) 18% 40%, rgba(255,255,255,.1) 40% 52%, rgba(0,0,0,0) 52%), linear-gradient(135deg, #7e22ce, #3b0764);
  border: 0.05em solid #d8b4fe; box-shadow: 0 0.12em 0.45em rgba(88,28,135,.55); }
.bp3ea-s-amethyst .bp3ea-media { border-radius: 0.2em; overflow: hidden; box-shadow: 0 0 0 0.05em #d8b4fe; }
/* airmail: cream envelope with a red and blue corner */
.bp3ea-s-airmail { border-radius: 0.15em; background: linear-gradient(225deg, #dc2626 0 0.3em, #ffffff 0.3em 0.4em, #1d4ed8 0.4em 0.6em, rgba(0,0,0,0) 0.6em), #fffdf7;
  border: 0.05em solid #93c5fd; box-shadow: 0 0.1em 0.3em rgba(0,0,0,.35); }
.bp3ea-s-airmail .bp3ea-media { border-radius: 0.1em; overflow: hidden; }
/* notebook: lined paper with a red margin */
.bp3ea-s-notebook { border-radius: 0.1em; background: linear-gradient(90deg, rgba(0,0,0,0) 0.3em, #f87171 0.3em 0.35em, rgba(0,0,0,0) 0.35em), repeating-linear-gradient(#ffffff 0 0.48em, #bfdbfe 0.48em 0.51em);
  border: 0.03em solid #cbd5e1; box-shadow: 0.03em 0.08em 0.25em rgba(0,0,0,.25); }
.bp3ea-styled.bp3ea-s-notebook.bp3ea-l-left { padding-left: 0.55em; }
.bp3ea-s-notebook .bp3ea-media { border-radius: 0.08em; overflow: hidden; }
/* scoreboard: stadium board, amber lamp glow */
.bp3ea-s-scoreboard { border-radius: 0.15em; background: radial-gradient(circle, rgba(245,158,11,.14) 0.03em, rgba(0,0,0,0) 0.04em) 0 0 / 0.12em 0.12em, #0a0a0a; border: 0.06em solid #3f3f46;
  box-shadow: 0 0.12em 0.45em rgba(0,0,0,.6); }
.bp3ea-s-scoreboard .bp3ea-media { border-radius: 0.1em; overflow: hidden; box-shadow: 0 0 0 0.04em #f59e0b; }
/* tartan: red plaid with a gold thread */
.bp3ea-s-tartan { border-radius: 0.25em;
  background: linear-gradient(90deg, rgba(20,83,45,.55) 0.15em, rgba(0,0,0,0) 0.15em 0.55em, rgba(250,204,21,.5) 0.55em 0.58em, rgba(0,0,0,0) 0.58em) 0 0 / 0.8em 0.8em,
    linear-gradient(rgba(20,83,45,.55) 0.15em, rgba(0,0,0,0) 0.15em 0.55em, rgba(250,204,21,.5) 0.55em 0.58em, rgba(0,0,0,0) 0.58em) 0 0 / 0.8em 0.8em, #7f1d1d;
  border: 0.05em solid #facc15; box-shadow: 0 0.12em 0.45em rgba(0,0,0,.5); }
.bp3ea-s-tartan .bp3ea-media { border-radius: 0.2em; overflow: hidden; }
/* circus: red and white tent stripes on the left, a gold star */
.bp3ea-s-circus { border-radius: 0.35em; background: repeating-linear-gradient(90deg, #dc2626 0 0.18em, #ffffff 0.18em 0.36em) 0 0 / 0.5em 100% no-repeat, #fff7ed;
  border: 0.06em solid #dc2626; box-shadow: 0 0 0 0.04em #facc15, 0 0.12em 0.4em rgba(0,0,0,.35); }
.bp3ea-styled.bp3ea-s-circus.bp3ea-l-left { padding-left: 0.7em; }
.bp3ea-s-circus::before { content: '★'; position: absolute; right: 0.18em; top: 0.06em; font-size: 0.5em; color: #facc15; z-index: 1; }
.bp3ea-s-circus .bp3ea-media { border-radius: 0.25em; overflow: hidden; }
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
/* a long viewer message in a small box: one line that slides once (fitCard / startRoll) */
/* while fitCard measures: text animations off, so moving letters never count as overflow */
.bp3ea-fitting .bp3ea-text, .bp3ea-fitting .bp3ea-text * { animation: none !important; transform: none !important; }
.bp3ea-msg.bp3ea-msg-roll { white-space: nowrap; overflow: hidden; overflow-wrap: normal; text-align: left; width: 0; min-width: 100%; align-self: stretch; }   /* width 0: the long line never widens the card */
.bp3ea-msg-roll .bp3ea-roll { display: inline-block; white-space: nowrap; }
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
    const col = colorsFor(a, p.platform);
    const cs = CARD_STYLES.includes(a.cardStyle) ? a.cardStyle : 'none';
    if (cs !== 'none') {
      card.classList.add('bp3ea-styled', 'bp3ea-s-' + cs);
      card.style.setProperty('--ea-accent', col.accent);
      // one-time entrance touch: the pill unfolds, framed panels get a single shine (the ribbon is not clipped, so none)
      if (LIGHT_STYLES.includes(cs)) card.classList.add('bp3ea-light');
      if (!opts.still && !OPEN_STYLES.includes(cs)) card.classList.add(cs === 'unlock' ? 'bp3ea-unfold' : 'bp3ea-shine');
    }
    const k = num(opts.scale, 1);
    card.style.fontSize = num(a.fontSize, 40) * k + 'px';
    card.style.fontWeight = String(a.fontWeight || 700);
    card.dataset.dur = String(num(a.duration, 6));   // the message slide (fitCard) is timed to the alert
    if (opts.still) card.dataset.still = '1';
    card.style.color = col.title;
    if (FONT_STACKS[a.fontFamily]) card.style.fontFamily = FONT_STACKS[a.fontFamily] + ", 'BP3 Alert Thai', 'Segoe UI', sans-serif";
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
    const hl = col.name;
    const anim = (!opts.still && a.textAnim && a.textAnim !== 'none') ? a.textAnim : '';
    const target = a.animTarget || 'highlight';
    const perChar = anim === 'wave' && target === 'highlight';
    const title = buildLine(doc, String(a.title || '').trim() || L(meta.title), vals, hl, perChar, true);
    title.className = 'bp3ea-title'; text.append(title);
    const subTpl = String(a.subtitle || '').trim() || L(meta.subtitle) || '';
    if (subTpl) { const s = buildLine(doc, subTpl, vals, hl, false, false); if (s) { s.className = 'bp3ea-subtitle'; s.style.fontSize = num(a.subtitleSize, 26) * k + 'px'; s.style.color = col.sub; text.append(s); } }
    const message = String(p.text || '').trim();
    if (a.showMessage !== false && message) { const m = doc.createElement('div'); m.className = 'bp3ea-msg'; m.style.fontSize = num(a.messageSize, 24) * k + 'px'; m.style.color = col.msg; m.textContent = message.slice(0, 220); text.append(m); }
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

  /** A box made smaller than its text: shrink every text line together until the text fits inside the card.
   *  Sizes come back from the saved ones each time, so a box made bigger again gets the full size back.
   *  Runs once per draw (a few layout reads); nothing keeps running. Returns the factor used (1 = full size). */
  const FIT_MIN = 0.3, FIT_READABLE = 0.55;
  // what the fit depends on: card size, loaded fonts, image box size (a refit with the same inputs is skipped)
  function fitInputs(card) {
    let fonts = 0; try { card.ownerDocument.fonts.forEach((f) => { if (f.status === 'loaded') fonts++; }); } catch (_) {}
    const md = card.querySelector('.bp3ea-media');   // the image box's own size: a GIF that loads without changing it needs no refit
    return card.clientWidth + 'x' + card.clientHeight + '|' + fonts + '|' + (md ? md.offsetWidth + 'x' + md.offsetHeight : '');
  }
  function fitCard(card) {
    if (!card || !card.isConnected) return 1;
    const text = card.querySelector('.bp3ea-text'); if (!text) return 1;
    if (!card.clientHeight || !card.clientWidth) return 1;   // not laid out yet: fitCardSoon tries again
    const lines = [card, ...card.querySelectorAll('.bp3ea-subtitle, .bp3ea-msg')];
    for (const e of lines) if (!e.dataset.fs) e.dataset.fs = String(parseFloat(e.style.fontSize) || 0);
    const set = (f) => { for (const e of lines) if (+e.dataset.fs) e.style.fontSize = (+e.dataset.fs * f) + 'px'; };
    const view = card.ownerDocument.defaultView || window;
    const room = () => { const cs = view.getComputedStyle(card); return card.clientHeight - (parseFloat(cs.paddingTop) || 0) - (parseFloat(cs.paddingBottom) || 0); };
    // also where the text sits (the image above it in the top layout can push it down); offsets ignore animation transforms
    const top = () => text.offsetTop - (text.offsetParent === card ? 0 : card.offsetTop);
    const over = () => text.offsetHeight > room() + 1 || text.scrollWidth > text.clientWidth + 1 || top() < 0 || top() + text.offsetHeight > card.clientHeight + 0.5;
    // largest size that fits: step down to the first size that fits, then narrow it down between that and the last one that did not,
    // so the text follows the box smoothly while it is resized (no 7 % jumps)
    const shrink = (start, floor) => {
      set(start); if (!over()) return start;
      let hi = start, lo = start, fits = false;
      for (let i = 0; i < 14; i++) {
        // first steps jump close (text area grows with the square of the size), then small steps
        const jump = i < 2 ? Math.max(0.5, Math.min(0.95, Math.sqrt(Math.max(1, room()) / Math.max(1, text.offsetHeight)))) : 0.93;
        lo = Math.max(floor, lo * jump); set(lo);
        if (!over()) { fits = true; break; }
        hi = lo;
        if (lo <= floor) return lo;
      }
      if (!fits) return lo;
      for (let k = 0; k < 6; k++) { const mid = (lo + hi) / 2; set(mid); if (over()) hi = mid; else lo = mid; }
      set(lo); return lo;
    };
    // 1) everything shrinks together, but only down to a size that is still easy to read
    // 2) still too long: the viewer's message becomes one line that slides once so it can be read in full
    // 3) a really tiny box: everything shrinks further (the name and amount always stay in view)
    const msg = card.querySelector('.bp3ea-msg');
    if (msg) unrollMsg(msg);
    card.classList.add('bp3ea-fitting');   // measure the text at rest: animated letters (wave, bounce, pulse) are not overflow
    let f;
    try {
      f = shrink(1, FIT_READABLE);
      // one sliding line: keeps the size it had at the floor, so the text never jumps bigger when the slide starts
      if (over() && msg) { rollMsgLine(msg); f = shrink(FIT_READABLE, FIT_MIN); }
      else if (over()) f = shrink(f, FIT_MIN);
    } finally { card.classList.remove('bp3ea-fitting'); }
    if (msg && msg.classList.contains('bp3ea-msg-roll')) startRoll(card, msg);
    card.__fitInputs = fitInputs(card);
    return f;
  }
  function rollInner(msg) {
    let inner = msg.querySelector(':scope > .bp3ea-roll');
    if (!inner) { inner = msg.ownerDocument.createElement('span'); inner.className = 'bp3ea-roll'; inner.append(...Array.from(msg.childNodes)); msg.append(inner); }
    return inner;
  }
  function unrollMsg(msg) {
    const inner = msg.querySelector(':scope > .bp3ea-roll');
    if (inner && inner.__roll) { try { inner.__roll.cancel(); } catch (_) {} inner.__roll = null; }
    msg.classList.remove('bp3ea-msg-roll');
  }
  function rollMsgLine(msg) { rollInner(msg); msg.classList.add('bp3ea-msg-roll'); }
  /** one slide from the start of the message to its end, timed to the alert, then it stays at the end (no loop) */
  function startRoll(card, msg) {
    const inner = rollInner(msg);
    const dist = inner.offsetWidth - msg.clientWidth;
    if (dist <= 2 || card.dataset.still === '1' || typeof inner.animate !== 'function') return;
    const fs = parseFloat(msg.style.fontSize) || 20;
    const dur = Math.max(2, num(card.dataset.dur, 6)) * 1000;
    const delay = Math.min(1200, dur * 0.2);
    const natural = dist / (fs * 3.2) * 1000;                 // about 3 letters' height per second: comfortable to read
    const time = Math.max(800, Math.min(natural, dur - delay - 700));
    inner.__roll = inner.animate([{ transform: 'translateX(0)' }, { transform: 'translateX(' + (-dist) + 'px)' }],
      { duration: time, delay, easing: 'linear', fill: 'both', iterations: 1 });
  }
  /** fit now, and again once the web fonts are in (they change the text size) */
  // fit now and check again while the page around it settles (layout, fonts, the GIF); only refits when something it depends on changed
  function fitCardSoon(card) {
    fitCard(card);
    const view = card.ownerDocument.defaultView || window;
    const again = () => { if (card.isConnected && card.__fitInputs !== fitInputs(card)) fitCard(card); };
    try { view.requestAnimationFrame(() => view.requestAnimationFrame(again)); } catch (_) {}
    setTimeout(again, 300); setTimeout(again, 1200);
    try { const fs = card.ownerDocument.fonts; if (fs) { fs.ready.then(again); if (fs.addEventListener) fs.addEventListener('loadingdone', again, { once: true }); } } catch (_) {}
    for (const m of card.querySelectorAll('.bp3ea-media img, .bp3ea-media video')) { m.addEventListener('load', again, { once: true }); m.addEventListener('loadedmetadata', again, { once: true }); }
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
  // OBS: a browser source in a scene that is not on screen keeps running. Its alerts must stay silent, or a hidden
  // scene's alert sound (and its read-aloud) would play over the scene on air. OBS marks a source that is not showing
  // as a hidden page, and tells the page when the source goes on / off the program output.
  let obsActive = null;
  window.addEventListener('obsSourceActiveChanged', (e) => {
    let d = e && e.detail; if (typeof d === 'string') { try { d = JSON.parse(d); } catch (_) { d = null; } }
    if (d && typeof d.active === 'boolean') obsActive = d.active;
  });
  const offAir = () => !!window.obsstudio && (document.visibilityState === 'hidden' || obsActive === false);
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
    if (offAir()) return;   // this OBS scene is not on screen: no card, no sound, no read-aloud from here
    for (const w of widgets()) {
      // each widget follows its own alert page: on/off, minimum amount, look and sound
      const page = pageOf(w);
      if (p.alertPage != null && pageId(p.alertPage) !== page) continue;   // a test from one page's settings plays only there
      const a = alertCfg(key, page);
      if (!a.enabled && !p.demo) continue;
      if (!p.demo && !passesMin(key, a, p)) continue;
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
    if (!el.getClientRects().length || offAir()) { q.items.length = 0; return; }   // hidden canvas / scene left the screen: drop what waits
    const p = q.items.shift();
    q.busy = true;
    play(w, el, p, () => { q.busy = false; setTimeout(() => pump(wid), Math.max(0, num(config.global?.gap, 1)) * 1000 + 50); });
  }

  const START_LEAD_MS = 600;   // time for the main window to hear "alert starting" before the sound
  function play(w, el, p, done) {
    const key0 = p.platform + ':' + p.event, a0 = alertCfg(key0, pageOf(w)), id0 = String(p.id || '');
    if (String(a0.soundUrl || '').trim() || a0.ttsOn) {
      signal('EVENT_ALERT_START', { id: id0, key: key0 });
      setTimeout(() => playNow(w, el, p, done), START_LEAD_MS);
    } else playNow(w, el, p, done);
  }
  function playNow(w, el, p, done) {
    const doc = el.ownerDocument;
    ensureStyle(doc);
    const key = p.platform + ':' + p.event;
    const page = pageOf(w);
    const a = alertCfg(key, page);   // only this widget's page: another page's sound never plays here
    const sx = num(w.width, CANVAS_W) / CANVAS_W, sy = num(w.height, CANVAS_H) / CANVAS_H;
    const layer = doc.createElement('div'); layer.className = 'bp3ea-layer';
    const box = doc.createElement('div'); box.className = 'bp3ea-box';
    Object.assign(box.style, { left: a.x * sx + 'px', top: a.y * sy + 'px', width: a.w * sx + 'px', height: a.h * sy + 'px' });
    const composer = inComposer(el);
    const card = renderCard(doc, key, a, p, { mute: composer && !p.demo, scale: Math.min(sx, sy) });
    card.classList.add('bp3ea-in-' + (a.enterAnim || 'pop'));
    box.append(card); layer.append(box);
    el.replaceChildren(layer);
    fitCardSoon(card);
    const sound = String(a.soundUrl || '').trim();
    // read-aloud comes after the alert's own sound, so the two never overlap
    let spoke = false;
    const speak = () => { if (spoke) return; spoke = true; requestSpeech(key, p, page); };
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
      .then(c => { if (c && c.alerts) { const before = JSON.stringify(pages()); config = c; if (JSON.stringify(pages()) !== before) window.dispatchEvent(new Event('bp3:alert-pages')); } return config; })
      .catch(() => config).finally(() => { loading = null; });
    return loading;
  }
  function setConfig(c) { if (c && c.alerts) config = c; }

  /** Test alert: goes to every page through the bus (Composer canvas + OBS overlay). `which` = 'twitch:sub' or an event name. */
  function test(which, page) {
    let key = KEYS[which] ? which : Object.keys(KEYS).find(k => k.endsWith(':' + which)) || 'twitch:sub';
    const [platform, event] = key.split(':');
    const p = { id: 'demo-' + Date.now() + '-' + Math.random().toString(16).slice(2), event, platform, demo: true, ...Lsample(KEYS[key].sample) };
    if (page != null) p.alertPage = String(page);   // from one page's settings: only widgets on that alert page play it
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

  window.BP3EventAlert = { L, Lsample, show, test, speechFor, colorsFor, fitCard, fitCardSoon, CARD_STYLES, ttsDefault, spokenAmount, passesMin, KEYS, PLATFORM, CANVAS_W, CANVAS_H, defaultsFor, alertCfg, pages, pageOf, pageId, pageAlerts, renderCard, reloadConfig, setConfig, getConfig: () => config };
})();
