/* Alert settings window (#win-alerts): per platform + event look, sound and position of our own event alerts.
   Same dark three-panel look as Overlay Composer: settings (left) · 1920x1080 placement canvas (center) · events (right).
   Saves to /api/event-alerts/config (debounced autosave) and signals EVENT_ALERT_CONFIG so overlays reload. */
(() => {
  'use strict';
  if (window.BP3AlertStudio) return;
  const EA = () => window.BP3EventAlert;
  // Opened as a pop-out, this window shares the main window's relay client, and the relay never hands a client its own
  // events back: so settings, test alerts and "listen" are also delivered straight to the main window (which reads aloud).
  const mainWin = () => { try { const o = window.opener; return (o && o !== window && !o.closed && o.BP3_BUS && o.BP3_BUS !== window.BP3_BUS) ? o : null; } catch (_) { return null; } };
  function toMain(event, msg) {
    window.BP3_BUS?.emit?.(event, msg);
    const o = mainWin(); if (!o) return;
    for (const fn of (o.BP3_BUS.listeners && o.BP3_BUS.listeners[event]) || []) { try { fn(msg); } catch (_) {} }
  }
  function shareCfg() { const o = mainWin(); try { o && o.BP3EventAlert && o.BP3EventAlert.setConfig(JSON.parse(JSON.stringify(cfg))); } catch (_) {} }
  const W = 1920, H = 1080;
  const conns = { easydonate: { connected: false, state: 'disabled' }, streamlabs: { connected: false, state: 'disabled' }, hiwdo: { connected: false, state: 'disabled' }, men9ch: { enabled: false, connected: false, state: 'disabled' } };
  const connForm = {}; let connBusy = false;
  const CONN = {
    easydonate: { name: 'EasyDonate', api: '/api/easydonate', field: 'api_key', placeholder: 'ezdn_v1_...',
      intro: 'รับเฉพาะข้อมูลโดเนทจาก EasyDonate มาแสดงด้วยดีไซน์ของโปรแกรมนี้',
      how: 'สร้าง API Key ใน EasyDonate ที่หน้า นักพัฒนา › API Keys แล้วติ๊กสิทธิ์ "อ่านประวัติและสถิติการบริจาค" กับ "อ่านข้อมูลโปรไฟล์ของคุณ" ไม่ต้องติ๊กอันอื่น จากนั้นวางคีย์ที่นี่',
      link: 'https://easydonate.app/dashboard/developer?tab=apiKeys', linkLabel: 'เปิดหน้าสร้าง API key', pollNote: ' · เช็คโดเนทใหม่ทุก 10 วิ', test: true },
    hiwdo: { name: 'Hiwdo', api: '/api/hiwdo', field: 'secret', placeholder: 'hw_...',
      intro: 'รับเฉพาะข้อมูลโดเนทจาก Hiwdo มาแสดงด้วยดีไซน์ของโปรแกรมนี้ แจ้งเตือนขึ้นทันทีที่มีคนโดเนท',
      link: 'https://hiwdo.com/dashboard', linkLabel: 'เปิดหน้า Hiwdo', pollNote: '' },
    streamlabs: { name: 'Streamlabs', api: '/api/streamlabs', field: 'token', placeholder: 'Socket API Token',
      intro: 'เชื่อม Streamlabs ที่ผูก Twitch, Kick หรือ YouTube ไว้ เพื่อรับแจ้งเตือนผู้ติดตามใหม่ ซึ่งแชทไม่ได้บอก',
      // v3.154: no written steps; the owner's clip under the open-page button shows where to click (the page has no
      // link of its own for the API Tokens tab). The token box and 📋 paste show at once, no extra click.
      direct: true,
      link: 'https://streamlabs.com/dashboard#/settings/api-settings', linkLabel: 'เปิดหน้า API Settings', pollNote: '',
      // the owner's screen recording of where to click; plays in a box only while it is open
      howto: { label: 'วิธีก๊อป API Tokens', video: 'assets/streamlabs_token_howto.webm' } },
    // the owner's own site (men9ch.com): TrueMoney and transfer notices; hidden unless this PC has men9ch.enable
    men9ch: { name: 'men9ch', api: '/api/men9ch', field: 'secret', placeholder: 'รหัสลับ BP3 จาก men9ch',
      intro: 'รับโดเนท TrueMoney และแจ้งโอนจากเว็บ men9ch.com มาขึ้นแจ้งเตือน และใช้ยอดเป้าหมายจากเว็บในแถบ Goal',
      how: 'วางรหัสลับ BP3 จากหน้าแอดมินของ men9ch.com', direct: true, test: true, pollNote: ' · เช็คโดเนทใหม่ทุก 7 วิ' },
  };
  const needOf = (k) => (EA().KEYS[k] || {}).needs || (EA().PLATFORM[k.split(':')[0]]?.needsConnection ? k.split(':')[0] : '');
  // the donation alert opens once any donation service is connected
  const NEED_ANY = { easydonate: ['easydonate', 'hiwdo', 'men9ch'] };
  const needList = (n) => NEED_ANY[n] || [n];
  const lockedKey = (k) => { const n = needOf(k); return !!n && !needList(n).some(x => conns[x] && conns[x].connected); };
  const needName = (n) => needList(n).filter(x => x !== 'men9ch' || (conns.men9ch && conns.men9ch.enabled)).map(x => CONN[x].name).join(' / ');
  let zoomMode = 'fit', snapOn = true;
  try { snapOn = localStorage.getItem('bp3_alert_snap') !== '0'; } catch (_) {}
  const ZOOM_STEPS = [0.1, 0.15, 0.2, 0.25, 0.33, 0.4, 0.5, 0.67, 0.75, 0.9, 1, 1.25, 1.5, 2];
  let cfg = null, selected = 'twitch:sub', scale = 0.4, saveTimer = 0, saving = Promise.resolve(), root = null, built = false;

  const CSS = `
#win-alerts .floating-body.ast-body { padding: 0 !important; overflow: hidden !important; display: flex; }
.ast-root { position: relative; display: flex; flex: 1; min-height: 0; min-width: 0; background: #1e1f22; color: #dbdee1; font-size: 12.5px; }
.ast-left { width: 360px; flex-shrink: 0; background: #232428; border-right: 1px solid rgba(255,255,255,.08); display: flex; flex-direction: column; min-height: 0; }
.ast-right { width: 250px; flex-shrink: 0; background: #1e1f22; border-left: 1px solid rgba(255,255,255,.08); display: flex; flex-direction: column; min-height: 0; }
.ast-side-header { padding: 10px 14px; font-size: 12px; font-weight: 700; color: #dbdee1; background: #191a1d; border-bottom: 1px solid rgba(255,255,255,.06); display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-shrink: 0; }
.ast-scroll { flex: 1; overflow-y: auto; overflow-x: hidden; padding: 12px; display: flex; flex-direction: column; gap: 10px; }
.ast-scroll::-webkit-scrollbar { width: 6px; } .ast-scroll::-webkit-scrollbar-thumb { background: rgba(255,255,255,.15); border-radius: 3px; }
.ast-card { background: #2b2d31; border: 1px solid rgba(255,255,255,.06); border-radius: 6px; }
.ast-card-h { padding: 8px 12px; font-size: 12px; font-weight: 700; color: #f2f3f5; border-bottom: 1px solid rgba(255,255,255,.05); }
.ast-card-b { padding: 10px 12px; display: flex; flex-direction: column; gap: 8px; }
.ast-row { display: flex; align-items: center; gap: 8px; min-width: 0; }
.ast-row > label, .ast-lbl { flex: 0 0 96px; color: #b5bac1; font-size: 11.5px; }
.ast-row > .ast-grow { flex: 1; min-width: 0; }
.ast-in, .ast-sel { width: 100%; height: 28px; background: #141517; border: 1px solid rgba(255,255,255,.1); border-radius: 4px; color: #f2f3f5; padding: 2px 8px; font: inherit; font-size: 12px; box-sizing: border-box; }
.ast-in:focus, .ast-sel:focus { outline: none; border-color: var(--dc-blurple, #5865f2); }
.ast-num { width: 70px; flex: 0 0 70px; }
.ast-range { flex: 1; min-width: 0; accent-color: var(--dc-blurple, #5865f2); }
.ast-val { flex: 0 0 46px; text-align: right; font-family: 'JetBrains Mono', monospace; font-size: 11px; color: #b5bac1; }
.ast-color { width: 34px; height: 26px; padding: 0; border: 1px solid rgba(255,255,255,.15); border-radius: 4px; background: none; }
.ast-hint { font-size: 11px; color: #949ba4; line-height: 1.45; }
.ast-howto { display: block; margin: -5px 0 -3px; padding: 0; font: inherit; font-size: 11px; color: #fbbf24; background: none; border: 0; text-decoration: underline; cursor: pointer; }
.ast-howto:hover { color: #fde68a; }
.ast-vid-ov { position: absolute; inset: 0; z-index: 50; container-type: size; display: flex; align-items: center; justify-content: center; background: rgba(0,0,0,.72); }
.ast-vid-box { position: relative; max-width: 92cqw; max-height: 88cqh; padding: 10px; background: #1e1f22; border: 1px solid rgba(255,255,255,.1); border-radius: 8px; }
.ast-vid-box video { display: block; max-width: calc(92cqw - 20px); max-height: calc(88cqh - 20px); border-radius: 4px; }
.ast-vid-x { position: absolute; top: -12px; right: -12px; width: 28px; height: 28px; font-size: 14px; color: #fff; background: #2b2d31; border: 1px solid rgba(255,255,255,.2); border-radius: 50%; cursor: pointer; }
.ast-themes { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; margin: 4px 0 10px; }
.ast-theme { display: flex; flex-direction: column; gap: 3px; padding: 4px; border-radius: 6px; background: #1e1f22; border: 2px solid transparent; color: #b5bac1; font: inherit; font-size: 10.5px; cursor: pointer; min-width: 0; }
.ast-theme:hover { border-color: #4e5058; }
.ast-theme.on { border-color: #5865f2; color: #fff; }
.ast-theme > span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-align: center; }
.ast-theme-prev { position: relative; height: 40px; overflow: hidden; border-radius: 4px; background: #3a4250; pointer-events: none; }
.ast-theme-pager { display: flex; align-items: center; justify-content: center; gap: 4px; margin: -4px 0 10px; }
.ast-theme-pager button { min-width: 26px; height: 24px; padding: 0 6px; border-radius: 5px; border: 1px solid #3a3d44; background: #1e1f22; color: #b5bac1; font: inherit; font-size: 11px; cursor: pointer; }
.ast-theme-pager button:hover:not(:disabled) { border-color: #4e5058; color: #fff; }
.ast-theme-pager button.on { background: #5865f2; border-color: #5865f2; color: #fff; }
.ast-theme-pager button:disabled { opacity: .35; cursor: default; }
.ast-theme-gap { color: #6d7178; font-size: 11px; padding: 0 1px; }
.ast-theme-inner { position: absolute; left: 50%; top: 50%; width: 300px; height: 96px; display: flex; align-items: center; justify-content: center; transform: translate(-50%, -50%) scale(.34); }
.ast-colorrow { display: flex; align-items: center; gap: 8px; flex: 1; }
.ast-hint.ast-warn-text { color: #fbbf24; }
.ast-toast { position: fixed; left: 50%; bottom: 72px; transform: translateX(-50%); z-index: 2147483000; max-width: min(560px, calc(100vw - 32px)); padding: 8px 14px; border-radius: 8px; background: #111214; color: #e3e5e8; border: 1px solid rgba(255,255,255,.12); box-shadow: 0 6px 18px rgba(0,0,0,.45); font-size: 12px; line-height: 1.45; text-align: center; opacity: 0; pointer-events: none; transition: opacity .2s; overflow: hidden; cursor: pointer; }
.ast-toast.show { opacity: 1; pointer-events: auto; }
.ast-toast-bar { position: absolute; left: 0; right: 0; bottom: 0; height: 2px; background: #4ade80; transform-origin: left; }
.ast-toast.warn .ast-toast-bar { background: #fbbf24; }
.ast-toast.warn { background: #2a2210; border-color: rgba(251,191,36,.55); color: #fde68a; }
.ast-btn { display: inline-flex; align-items: center; justify-content: center; gap: 5px; padding: 4px 10px; font: inherit; font-size: 11.5px; font-weight: 600; color: #dbdee1; background: #2b2d31; border: 1px solid rgba(255,255,255,.08); border-radius: 5px; cursor: pointer; white-space: nowrap; }
.ast-btn:hover { background: rgba(255,255,255,.12); color: #fff; border-color: rgba(255,255,255,.2); }
.ast-btn.primary { background: var(--dc-blurple, #5865f2); border-color: var(--dc-blurple, #5865f2); color: #fff; }
.ast-btn.danger:hover { background: rgba(237,66,69,.2); border-color: #ed4245; }
.ast-media-prev { height: 84px; border-radius: 4px; background: #141517; border: 1px dashed rgba(255,255,255,.12); display: flex; align-items: center; justify-content: center; overflow: hidden; color: #949ba4; font-size: 11px; }
.ast-media-prev img, .ast-media-prev video { max-width: 100%; max-height: 100%; object-fit: contain; }
.ast-center { flex: 1; min-width: 0; display: flex; flex-direction: column; background: #101114; }
.ast-pages { display: flex; align-items: center; gap: 4px; padding: 6px 12px; background: #16171a; border-bottom: 1px solid rgba(255,255,255,.06); flex-wrap: wrap; }
.ast-page { padding: 5px 12px; border-radius: 5px; border: 1px solid rgba(255,255,255,.08); background: #232428; color: #b5bac1; font: inherit; font-size: 12px; cursor: pointer; }
.ast-page:hover { color: #fff; }
.ast-page.on { background: #5865f2; border-color: #5865f2; color: #fff; font-weight: 600; }
.ast-page-name { width: 140px; }
.ast-toolbar { display: flex; align-items: center; gap: 6px; padding: 8px 12px; background: #191a1d; border-bottom: 1px solid rgba(255,255,255,.06); flex-wrap: wrap; }
.ast-toolbar .ast-title { font-weight: 700; color: #f2f3f5; margin-right: auto; display: flex; align-items: center; gap: 8px; }
.ast-viewport { flex: 1; min-height: 0; position: relative; overflow: auto; }
.ast-zoom-pad { min-width: 100%; min-height: 100%; width: max-content; height: max-content; box-sizing: border-box; padding: 20px; display: flex; align-items: center; justify-content: center; }
.ast-center { position: relative; }
.ast-zoombar { position: absolute; right: 14px; bottom: 14px; z-index: 20; display: flex; align-items: center; gap: 4px; padding: 5px; background: #1e1f22; border: 1px solid rgba(255,255,255,.1); border-radius: 8px; box-shadow: 0 6px 18px rgba(0,0,0,.45); }
.ast-zoombar .ast-zoom-val { min-width: 48px; text-align: center; font-family: 'JetBrains Mono', monospace; font-size: 11px; color: #dbdee1; }
.ast-zoombar .ast-sep { width: 1px; height: 18px; background: rgba(255,255,255,.12); margin: 0 4px; }
.ast-btn.on { background: rgba(88,101,242,.2); border-color: var(--dc-blurple, #5865f2); color: #fff; }
.ast-stage-outer { position: relative; flex-shrink: 0; }
.ast-stage { width: 1920px; height: 1080px; position: absolute; left: 0; top: 0; transform-origin: top left; border-radius: 4px; overflow: hidden; user-select: none;
  box-shadow: 0 16px 48px rgba(0,0,0,.65), 0 0 0 1px rgba(255,255,255,.12); background-color: #121316;
  background-image: linear-gradient(45deg,#18191d 25%,transparent 25%),linear-gradient(-45deg,#18191d 25%,transparent 25%),linear-gradient(45deg,transparent 75%,#18191d 75%),linear-gradient(-45deg,transparent 75%,#18191d 75%);
  background-size: 24px 24px; background-position: 0 0,0 12px,12px -12px,-12px 0; }
.ast-guide { position: absolute; background: rgba(88,101,242,.8); pointer-events: none; display: none; }
.ast-guide.v { width: 2px; top: 0; bottom: 0; left: 959px; z-index: 6; } .ast-guide.h { height: 2px; left: 0; right: 0; top: 539px; z-index: 6; }
.ast-box { position: absolute; outline: 2px dashed rgba(148,163,184,.45); border-radius: 4px; cursor: move; box-sizing: border-box; }   /* outline, not border: the card gets the full box, same as on OBS */
.ast-box .ast-box-label { position: absolute; left: 0; top: -34px; font-size: 22px; font-weight: 700; color: #b5bac1; white-space: nowrap; background: rgba(16,17,20,.85); padding: 2px 10px; border-radius: 4px; }
.ast-box.off { opacity: .35; }
.ast-box.sel { outline: 3px solid var(--dc-blurple, #5865f2); z-index: 5; }
.ast-box.sel .ast-box-label { color: #fff; background: var(--dc-blurple, #5865f2); }
.ast-handle { position: absolute; right: -10px; bottom: -10px; width: 22px; height: 22px; background: var(--dc-blurple, #5865f2); border: 3px solid #fff; border-radius: 4px; cursor: nwse-resize; display: none; }
.ast-box.sel .ast-handle { display: block; }
.ast-plat { padding: 10px 12px 4px; font-size: 11px; font-weight: 700; color: #949ba4; letter-spacing: .04em; display: flex; align-items: center; gap: 6px; }
.ast-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.ast-item { display: flex; align-items: center; gap: 8px; margin: 2px 8px; padding: 7px 10px; background: #2b2d31; border: 1px solid rgba(255,255,255,.06); border-radius: 5px; cursor: pointer; user-select: none; }
.ast-item:hover { background: #35373c; }
.ast-item.sel { background: rgba(88,101,242,.2); border-color: var(--dc-blurple, #5865f2); }
.ast-item .ast-item-name { flex: 1; min-width: 0; color: #f2f3f5; }
.ast-item.off .ast-item-name { color: #80848e; text-decoration: line-through; }
.ast-status { font-size: 11px; color: #949ba4; }
.ast-sub { font-size: 11.5px; font-weight: 700; color: #dbdee1; }
.ast-divider { height: 1px; background: rgba(255,255,255,.07); margin: 4px 0; }
.ast-file { flex: 1; min-width: 0; height: 28px; display: flex; align-items: center; gap: 6px; padding: 0 9px; background: #141517; border: 1px solid rgba(255,255,255,.1); border-radius: 4px; font-size: 12px; color: #f2f3f5; overflow: hidden; }
.ast-file > span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ast-file small { color: #949ba4; font-size: 11px; white-space: nowrap; }
.ast-file.off { color: #80848e; }
.ast-btn.icon { width: 30px; padding: 4px 0; }
.ast-btn:disabled { opacity: .45; cursor: default; }
.ast-btn.busy, .ast-btn.busy:disabled { opacity: 1; cursor: default; background: rgba(88,101,242,.2); border-color: var(--dc-blurple, #5865f2); color: #fff; }
.ast-secret { -webkit-text-security: disc; }
.ast-check { display: flex; align-items: center; gap: 6px; cursor: pointer; font-size: 11.5px; color: #b5bac1; white-space: nowrap; }
.ast-grid { width: 100%; min-width: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 6px 10px; }
.ast-grid .ast-row .ast-hint { flex: 0 0 34px; }
.ast-box:not(.sel):hover { outline-color: rgba(148,163,184,.85); }
`;
  const CARD_STYLES = [['none', 'ไม่มีกรอบ'], ['trophy', 'ถ้วยรางวัล'], ['unlock', 'ปลดล็อกความสำเร็จ'], ['gold', 'กรอบทอง'], ['neon', 'นีออน'], ['ribbon', 'ริบบิ้น'],
    ['cyber', 'ไซเบอร์'], ['pixel', 'พิกเซล'], ['carbon', 'คาร์บอน'], ['fire', 'เพลิง'], ['galaxy', 'กาแล็กซี่'], ['aurora', 'ออโรรา'], ['minimal', 'มินิมอล'], ['pastel', 'พาสเทล'], ['sakura', 'ซากุระ'], ['candy', 'ลูกกวาด'], ['bubble', 'ฟองคำพูด'], ['comic', 'การ์ตูน'],
    ['royal', 'รอยัล'], ['ocean', 'มหาสมุทร'], ['forest', 'ป่าเขียว'], ['sunset', 'อาทิตย์อัสดง'], ['ice', 'น้ำแข็ง'], ['glass', 'กระจกใส'], ['chrome', 'โครเมียม'], ['esports', 'อีสปอร์ต'], ['hud', 'HUD'], ['terminal', 'เทอร์มินัล'], ['vaporwave', 'เวเปอร์เวฟ'], ['paper', 'กระดาษโน้ต'], ['chalk', 'กระดานชอล์ก'], ['wood', 'ลายไม้'], ['halloween', 'ฮาโลวีน'], ['christmas', 'คริสต์มาส'], ['thai', 'ไทยแดงทอง'], ['love', 'หัวใจ'],
    ['arcade', 'อาร์เคด'], ['rpg', 'เกม RPG'], ['scifi', 'ไซไฟ'], ['circuit', 'แผงวงจร'], ['blueprint', 'พิมพ์เขียว'], ['lcd', 'จอ LCD'], ['lava', 'ลาวา'], ['rain', 'สายฝน'], ['thunder', 'สายฟ้า'], ['snow', 'หิมะ'], ['desert', 'ทะเลทราย'], ['moon', 'แสงจันทร์'], ['cookie', 'คุกกี้'], ['mint', 'มิ้นต์'], ['lemon', 'เลมอน'], ['peach', 'พีช'], ['grape', 'องุ่น'], ['cloud', 'ก้อนเมฆ'], ['marble', 'หินอ่อน'], ['platinum', 'แพลทินัม'], ['ruby', 'ทับทิม'], ['emerald', 'มรกต'], ['sapphire', 'ไพลิน'], ['rosegold', 'โรสโกลด์'], ['newspaper', 'หนังสือพิมพ์'], ['photo', 'รูปถ่าย'], ['sticker', 'สติกเกอร์'], ['denim', 'ยีนส์'], ['graffiti', 'กราฟฟิตี้'], ['ticket', 'ตั๋ว'],
    ['vinyl', 'แผ่นเสียง'], ['cassette', 'เทปคาสเซ็ท'], ['film', 'ฟิล์มภาพยนตร์'], ['chess', 'กระดานหมากรุก'], ['honey', 'รวงผึ้ง'], ['matcha', 'มัทฉะลาเต้'], ['boba', 'ชานมไข่มุก'], ['tropical', 'ใบไม้เขตร้อน'], ['loykrathong', 'ลอยกระทง'], ['muaythai', 'มวยไทย'], ['artdeco', 'อาร์ตเดโค'], ['western', 'คาวบอยตะวันตก'], ['pirate', 'แผนที่โจรสลัด'], ['toxic', 'เมือกพิษ'], ['amethyst', 'อเมทิสต์'], ['airmail', 'ซองจดหมายแอร์เมล'], ['notebook', 'สมุดเส้นบรรทัด'], ['scoreboard', 'ป้ายคะแนนสนาม'], ['tartan', 'ลายสก๊อต'], ['circus', 'ละครสัตว์']];
  const FONTS = [['', 'Noto Sans Thai'], ['leelawadee', 'Leelawadee UI'], ['tahoma', 'Tahoma'], ['angsana', 'Angsana New'], ['cordia', 'Cordia New'], ['browallia', 'Browallia New']];
  const LAYOUTS = [['left', 'ภาพซ้าย ข้อความขวา'], ['right', 'ภาพขวา ข้อความซ้าย'], ['top', 'ภาพบน ข้อความล่าง'], ['over', 'ข้อความทับภาพ']];
  const ENTERS = [['pop', 'เด้งขึ้น'], ['fade', 'ค่อยๆ ปรากฏ'], ['slide-up', 'เลื่อนขึ้น'], ['slide-down', 'เลื่อนลง'], ['slide-left', 'เลื่อนจากขวา'], ['slide-right', 'เลื่อนจากซ้าย']];
  const TEXT_ANIMS = [['wave', 'คลื่น'], ['bounce', 'เด้ง'], ['shake', 'สั่น'], ['float', 'ค่อยๆ ลอยขึ้นลง'], ['pulse', 'ขยายเบาๆ'], ['wiggle', 'ส่าย'], ['none', 'นิ่ง']];
  const ANIM_TARGETS = [['highlight', 'ชื่อและยอด'], ['title', 'ข้อความหลักทั้งบรรทัด'], ['text', 'ตัวหนังสือทุกบรรทัด']];
  const EXITS = [['fade', 'ค่อยๆ จางหาย'], ['shrink', 'หดหาย'], ['slide-up', 'เลื่อนขึ้น'], ['slide-down', 'เลื่อนลง'], ['slide-left', 'เลื่อนไปซ้าย'], ['slide-right', 'เลื่อนไปขวา']];
  const WEIGHTS = [[400, 'ปกติ'], [500, 'กลาง'], [600, 'หนา'], [700, 'หนามาก'], [800, 'หนาพิเศษ']];
  const STYLE_KEYS = ['cardStyle', 'fontFamily', 'titleColor', 'nameColor', 'subtitleColor', 'messageColor', 'layout', 'enterAnim', 'exitAnim', 'duration', 'fontSize', 'subtitleSize', 'messageSize', 'fontWeight', 'textColor', 'highlightColor', 'textAnim', 'animTarget', 'showMessage', 'mediaSize'];

  const el = (doc, tag, cls, text) => { const e = doc.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  // alert pages: '' = page 1 (cfg.alerts), else an id in cfg.extraPages. Everything below edits the open page.
  let curPage = '';
  const extraOf = (id) => (id && cfg && Array.isArray(cfg.extraPages)) ? cfg.extraPages.find(x => x && x.id === id) : null;
  const AL = () => { const pg = extraOf(curPage); return pg ? pg.alerts : cfg.alerts; };
  const MAX_PAGES = 10;
  function pageList() {
    const list = [{ id: '', name: String(cfg.mainName || '').trim() || 'หน้า 1' }];
    (cfg.extraPages || []).forEach((pg, i) => list.push({ id: pg.id, name: String(pg.name || '').trim() || 'หน้า ' + (i + 2) }));
    return list;
  }
  const cur = () => AL()[selected];
  const platOf = (k) => k.split(':')[0];

  // ---- persistence ----------------------------------------------------------------------------
  async function load() {
    try { const r = await fetch('/api/event-alerts/config', { cache: 'no-store' }); if (r.ok) cfg = await r.json(); } catch (_) {}
    if (!cfg || !cfg.alerts) cfg = { rev: 0, global: { gap: 1 }, alerts: {} };
    if (!Array.isArray(cfg.extraPages)) cfg.extraPages = [];
    for (const set of [cfg.alerts, ...cfg.extraPages.map(pg => (pg.alerts = pg.alerts || {}))])
      for (const k of Object.keys(EA().KEYS)) set[k] = { ...EA().defaultsFor(k), ...(set[k] || {}) };
    // open on the page the Composer widget asked for (its ⚙️ button), else the page used last
    let want = curPage;
    try { const w = localStorage.getItem('bp3_alert_page_open'); if (w != null) { want = w; localStorage.removeItem('bp3_alert_page_open'); } } catch (_) {}
    curPage = extraOf(want) ? want : '';
    EA().setConfig(cfg);
  }
  function setStatus(t) { const s = root && root.querySelector('#astStatus'); if (s) s.textContent = t; }
  function scheduleSave() {
    EA().setConfig(cfg); shareCfg();
    setStatus('กำลังบันทึก...');
    clearTimeout(saveTimer);
    saveTimer = setTimeout(flush, 500);
  }
  function flush() {
    clearTimeout(saveTimer); saveTimer = 0;
    saving = saving.then(async () => {
      try {
        const r = await fetch('/api/event-alerts/config', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cfg) });
        const out = await r.json();
        if (!r.ok || !out.alerts) throw Error(out.error || 'save failed');
        cfg.rev = out.rev;
        shareCfg();
        toMain('EVENT_ALERT_CONFIG', { rev: out.rev });
        setStatus('บันทึกแล้ว');
      } catch (e) { setStatus('บันทึกไม่สำเร็จ'); }
    });
    return saving;
  }
  // "reading over" (EVENT_ALERT_SPOKEN) from the main window, which reads aloud; one listener per main window
  const spokenWait = new Map();
  function hookSpoken() {
    const bus = (mainWin() || window).BP3_BUS;
    if (!bus || typeof bus.on !== 'function' || hookSpoken.bus === bus) return;
    hookSpoken.bus = bus;
    bus.on('EVENT_ALERT_SPOKEN', (m) => { const r = spokenWait.get(String((m && m.id) || '')); if (r) r(); });
  }
  function waitSpokenOf(id, ms) {
    hookSpoken();
    return new Promise((resolve) => {
      const t = setTimeout(done, ms);
      function done() { clearTimeout(t); spokenWait.delete(id); resolve(); }
      spokenWait.set(id, done);
    });
  }
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  /** Show on the button that it worked, until the alert (and its reading) is over. */
  async function busy(btn, label, work) {
    if (!btn || btn.classList.contains('busy')) return;
    const old = btn.textContent; btn.classList.add('busy'); btn.disabled = true; btn.textContent = label;
    try { await work(); } catch (_) {} finally { btn.classList.remove('busy'); btn.disabled = false; btn.textContent = old; }
  }
  const showMs = (k) => (0.6 + Math.max(2, Math.min(30, Number(AL()[k]?.duration) || 6)) + 0.5) * 1000;   // lead + on screen + exit
  function runTest(k) { const o = mainWin(); return String((o && o.BP3EventAlert ? o.BP3EventAlert : EA()).test(k, curPage) || ''); }   // from the main window: it also reads aloud when no OBS page is open
  async function testAlert(key, btn) {
    await busy(btn, '⏳ กำลังเล่น...', async () => {
      if (saveTimer) await flush(); else await saving;
      hookSpoken();
      afterTest();
      const id = runTest(key), ms = showMs(key);
      await Promise.all([sleep(ms), AL()[key]?.ttsOn ? waitSpokenOf(id, ms + 25000) : null]);
    });
  }
  async function testAll(btn) {
    await busy(btn, '⏳ กำลังเล่นทั้งหมด...', async () => {
      if (saveTimer) await flush(); else await saving;
      hookSpoken();
      const keys = Object.keys(EA().KEYS).filter((k) => AL()[k].enabled && !lockedKey(k));
      if (!keys.length) return;
      const gap = Math.max(0, Number(cfg.global?.gap ?? 1)) * 1000;
      const total = keys.reduce((s, k) => s + showMs(k) + gap, 0);
      afterTest();
      let lastId = ''; for (const k of keys) lastId = runTest(k);
      await Promise.all([sleep(total), waitSpokenOf(lastId, total + 30000)]);
    });
  }

  // ---- canvas ---------------------------------------------------------------------------------
  function fitScale() {
    const vp = root.querySelector('.ast-viewport');
    return Math.max(0.1, Math.min((vp.clientWidth - 40) / W, (vp.clientHeight - 40) / H));
  }
  /** Zoom only the canvas. `at` = {x, y} client point that should stay put (mouse wheel), else the view centre. */
  function applyZoom(next, at) {
    const vp = root.querySelector('.ast-viewport'), outer = root.querySelector('.ast-stage-outer'), stage = root.querySelector('.ast-stage');
    if (!vp || !vp.clientWidth) return;
    if (next !== undefined) zoomMode = next;
    const old = scale, r = vp.getBoundingClientRect(), o = outer.getBoundingClientRect();
    const px = at ? at.x : r.left + r.width / 2, py = at ? at.y : r.top + r.height / 2;
    const cx = (px - o.left) / old, cy = (py - o.top) / old;          // canvas point under the cursor
    scale = zoomMode === 'fit' ? fitScale() : Math.max(0.1, Math.min(2, zoomMode));
    stage.style.transform = `scale(${scale})`;
    outer.style.width = W * scale + 'px'; outer.style.height = H * scale + 'px';
    if (next !== undefined && zoomMode !== 'fit') {
      const o2 = outer.getBoundingClientRect();
      vp.scrollLeft += (o2.left + cx * scale) - px; vp.scrollTop += (o2.top + cy * scale) - py;
    }
    const val = root.querySelector('#astZoomVal'); if (val) val.textContent = Math.round(scale * 100) + '%';
    root.querySelector('#astZoomFit')?.classList.toggle('on', zoomMode === 'fit');
  }
  function stepZoom(dir, at) {
    const cur = scale;
    const next = dir > 0 ? (ZOOM_STEPS.find(z => z > cur + 0.001) ?? 2) : ([...ZOOM_STEPS].reverse().find(z => z < cur - 0.001) ?? 0.1);
    applyZoom(next, at);
  }
  function fitStage() { applyZoom(); }
  function renderStage() {
    const doc = root.ownerDocument, stage = root.querySelector('.ast-stage');
    stage.querySelectorAll('.ast-box').forEach(b => b.remove());
    const keys = [selected];   // only the selected alert is drawn; pick others from the list on the right
    for (const k of keys) {
      const a = AL()[k], meta = EA().KEYS[k], plat = EA().PLATFORM[platOf(k)];
      const box = el(doc, 'div', 'ast-box' + (k === selected ? ' sel' : '') + (a.enabled ? '' : ' off'));
      box.dataset.key = k;
      Object.assign(box.style, { left: a.x + 'px', top: a.y + 'px', width: a.w + 'px', height: a.h + 'px' });
      if (k === selected) {   // only the selected event shows its full preview; others are outlines (they often share a spot)
        const sample = { platform: platOf(k), event: k.split(':')[1], ...(window.BP3EventAlert && window.BP3EventAlert.Lsample ? window.BP3EventAlert.Lsample(meta.sample) : meta.sample) };
        box.append(EA().renderCard(doc, k, a, sample, { mute: true, loop: true }));
      }
      const label = el(doc, 'div', 'ast-box-label', `${plat.name} · ${meta.label}`); box.append(label);
      box.append(el(doc, 'div', 'ast-handle'));
      stage.append(box);
      const c = box.querySelector('.bp3ea-card'); if (c && EA().fitCardSoon) EA().fitCardSoon(c);   // a small box shrinks the text to fit
    }
  }
  function bindDrag() {
    const stage = root.querySelector('.ast-stage');
    const gv = stage.querySelector('.ast-guide.v'), gh = stage.querySelector('.ast-guide.h');
    stage.addEventListener('pointerdown', (ev) => {
      const box = ev.target.closest('.ast-box'); if (!box) return;
      const key = box.dataset.key;
      if (key !== selected) { select(key); return; }
      ev.preventDefault();
      const a = cur(), resize = ev.target.classList.contains('ast-handle');
      const start = { x: ev.clientX, y: ev.clientY, ax: a.x, ay: a.y, aw: a.w, ah: a.h };
      box.setPointerCapture(ev.pointerId);
      // snap lines: canvas edges + centre, and edges/centres of the other alert boxes
      const xs = [0, W / 2, W], ys = [0, H / 2, H];
      for (const k of Object.keys(AL())) {
        if (k === selected) continue; const o = AL()[k]; if (!o.enabled) continue;
        xs.push(o.x, o.x + o.w / 2, o.x + o.w); ys.push(o.y, o.y + o.h / 2, o.y + o.h);
      }
      const TH = 10 / Math.max(scale, 0.25) * 0.5 + 4;                 // ~ the same screen distance at any zoom
      const nearest = (vals, lines) => { let best = null; for (const v of vals) for (const l of lines) { const d = l - v.at; if (Math.abs(d) <= TH && (!best || Math.abs(d) < Math.abs(best.d))) best = { d, line: l }; } return best; };
      const move = (e) => {
        const dx = (e.clientX - start.x) / scale, dy = (e.clientY - start.y) / scale;
        const on = snapOn && !e.ctrlKey;
        const grid = (v) => on ? Math.round(v / 10) * 10 : Math.round(v);
        let gx = null, gy = null;
        if (resize) {
          let w = start.aw + dx, h = start.ah + dy;
          if (on) {
            const sx = nearest([{ at: a.x + w }], xs), sy = nearest([{ at: a.y + h }], ys);
            if (sx) { w += sx.d; gx = sx.line; } else w = grid(w);
            if (sy) { h += sy.d; gy = sy.line; } else h = grid(h);
          }
          a.w = Math.round(Math.max(120, Math.min(W - a.x, w)));
          a.h = Math.round(Math.max(60, Math.min(H - a.y, h)));
        } else {
          let x = start.ax + dx, y = start.ay + dy;
          if (on) {
            const sx = nearest([{ at: x }, { at: x + a.w / 2 }, { at: x + a.w }], xs), sy = nearest([{ at: y }, { at: y + a.h / 2 }, { at: y + a.h }], ys);
            if (sx) { x += sx.d; gx = sx.line; } else x = grid(x);
            if (sy) { y += sy.d; gy = sy.line; } else y = grid(y);
          }
          a.x = Math.round(Math.max(0, Math.min(W - a.w, x))); a.y = Math.round(Math.max(0, Math.min(H - a.h, y)));
        }
        gv.style.display = gx !== null ? 'block' : 'none'; if (gx !== null) gv.style.left = Math.min(W - 2, Math.max(0, gx - 1)) + 'px';
        gh.style.display = gy !== null ? 'block' : 'none'; if (gy !== null) gh.style.top = Math.min(H - 2, Math.max(0, gy - 1)) + 'px';
        Object.assign(box.style, { left: a.x + 'px', top: a.y + 'px', width: a.w + 'px', height: a.h + 'px' });
        if (resize) { const c = box.querySelector('.bp3ea-card'); if (c && EA().fitCard) EA().fitCard(c); }   // text follows the box while resizing
      };
      const up = () => {
        box.removeEventListener('pointermove', move); box.removeEventListener('pointerup', up); box.removeEventListener('pointercancel', up);
        gv.style.display = gh.style.display = 'none';
        renderSettings(); scheduleSave();
      };
      box.addEventListener('pointermove', move); box.addEventListener('pointerup', up); box.addEventListener('pointercancel', up);
    });
  }

  // ---- event list -----------------------------------------------------------------------------
  function renderList() {
    const doc = root.ownerDocument, list = root.querySelector('#astList');
    list.replaceChildren();
    const byPlat = {};
    for (const k of Object.keys(EA().KEYS)) (byPlat[platOf(k)] = byPlat[platOf(k)] || []).push(k);
    for (const [p, keys] of Object.entries(byPlat)) {
      const plat = EA().PLATFORM[p];
      const h = el(doc, 'div', 'ast-plat'); const dot = el(doc, 'span', 'ast-dot'); dot.style.background = plat.color; h.append(dot, plat.name); list.append(h);
      if (p === 'easydonate') h.append(hint(doc, 'alerts.donations'));
      for (const k of keys) {
        const a = AL()[k], meta = EA().KEYS[k];
        const it = el(doc, 'div', 'ast-item' + (k === selected ? ' sel' : '') + (a.enabled ? '' : ' off')); it.dataset.key = k;
        const locked = lockedKey(k), need = needOf(k);
        if (locked) it.classList.add('off');
        const cb = el(doc, 'input'); cb.type = 'checkbox'; cb.checked = !locked && a.enabled !== false; cb.disabled = locked;
        cb.title = locked ? 'เชื่อมต่อ ' + needName(need) + ' ก่อนจึงจะเปิดใช้ได้' : 'เปิด/ปิดแจ้งเตือนนี้';
        cb.addEventListener('click', e => e.stopPropagation());
        cb.addEventListener('change', () => { a.enabled = cb.checked; renderAll(); scheduleSave(); });
        it.append(cb, el(doc, 'span', null, meta.icon), el(doc, 'span', 'ast-item-name', meta.label));
        if (need && need !== p) it.append(el(doc, 'span', 'ast-hint', locked ? '🔒 ' + needName(need) : needName(need)));
        it.addEventListener('click', () => select(k));
        list.append(it);
      }
      if (p === 'easydonate') list.append(renderConn(doc, 'easydonate'), renderHiwdo(doc));   // both donation services, one alert
      if (p === 'easydonate' && conns.men9ch && conns.men9ch.enabled) list.append(renderConn(doc, 'men9ch'));   // the owner's own site: only on the PC that has men9ch.enable
    }
    const h = el(doc, 'div', 'ast-plat'); const dot = el(doc, 'span', 'ast-dot'); dot.style.background = '#80f5d2'; h.append(dot, 'Streamlabs', hint(doc, 'alerts.followers')); list.append(h);
    list.append(renderConn(doc, 'streamlabs'));
  }

  // ---- connections (EasyDonate, Streamlabs) ---------------------------------------------------
  async function refreshConns() {
    await Promise.all(Object.keys(CONN).map(async (kind) => {
      try { const r = await fetch(CONN[kind].api + '/status', { cache: 'no-store' }); if (r.ok) conns[kind] = await r.json(); } catch (_) {}
    }));
  }
  async function waitLogin(kind) {
    for (let i = 0; i < 220; i++) {
      await new Promise(r => setTimeout(r, 1500));
      try { const r = await fetch(CONN[kind].api + '/status', { cache: 'no-store' }); if (r.ok) conns[kind] = await r.json(); } catch (_) {}
      if (conns[kind].state !== 'authorizing') { renderAll(); return; }
    }
  }
  // how-to clip in a box over the window: loops muted while open, and is removed (stops, frees the file) when closed
  function showHowto(doc, src) {
    doc.querySelectorAll('.ast-vid-ov').forEach(o => o.remove());
    const ov = el(doc, 'div', 'ast-vid-ov'), bx = el(doc, 'div', 'ast-vid-box');
    ov.dataset.escOwn = '1';   // the app's Esc-closes-windows key leaves this to us
    const v = el(doc, 'video'); v.src = src; v.autoplay = true; v.loop = true; v.muted = true; v.playsInline = true;
    const x = el(doc, 'button', 'ast-vid-x', '✕'); x.type = 'button'; x.title = 'ปิด';
    const win = doc.defaultView || window;   // window, capture: runs before the app's own Escape handlers
    const close = () => { v.pause(); v.removeAttribute('src'); v.load(); ov.remove(); win.removeEventListener('keydown', onKey, true); };
    // Esc: closes the box. If its window was closed some other way the box is hidden: drop it quietly and let Esc
    // do its usual job for the other windows
    const onKey = (e) => {
      if (e.key !== 'Escape') return;
      const shown = ov.getClientRects().length > 0;
      close();
      if (shown) { e.stopPropagation(); e.preventDefault(); }
    };
    ov.addEventListener('click', (e) => { if (e.target === ov) close(); });
    x.addEventListener('click', close);
    win.addEventListener('keydown', onKey, true);
    bx.append(v, x); ov.append(bx); (root || doc.body).append(ov);   // inside the alert window: covers it, under other app windows
  }

  // men9ch: which goal is open on the site, or a warning to make one first, with a button to look again
  function men9chGoalInfo(doc, st) {
    const wrap = el(doc, 'div', 'ast-m9-goal'); wrap.dataset.m9Goal = '1';
    const g = st.goal;
    const baht = (n) => '฿' + Number(n || 0).toLocaleString('en-US');
    const line = el(doc, 'div', 'ast-hint');
    if (g) {
      line.append(el(doc, 'span', null, 'เป้าหมายบนเว็บ'), el(doc, 'span', null, `: ${g.title || ''} ${baht(g.raised)} / ${baht(g.target)}`));
      if (st.pending) line.append(el(doc, 'span', null, ' · '), el(doc, 'span', null, 'รออนุมัติ'), el(doc, 'span', null, ' ' + baht(st.pending)));
    } else line.textContent = st.has_goal_info ? 'ยังไม่มีเป้าหมายบนเว็บ men9ch ไปสร้างเป้าหมายที่เว็บก่อน แล้วกดรีเฟรชหาเป้าหมาย' : 'กำลังหาเป้าหมายบนเว็บ';
    if (!g && st.has_goal_info) { line.style.color = '#fbbf24'; line.dataset.m9NoGoal = '1'; }
    const btn = el(doc, 'button', 'ast-btn', '🔄 รีเฟรชหาเป้าหมาย'); btn.type = 'button'; btn.dataset.m9Refresh = '1';
    btn.addEventListener('click', async () => {
      btn.disabled = true;
      try { const r = await fetch('/api/men9ch/refresh', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); const out = await r.json().catch(() => ({})); if (r.ok) conns.men9ch = out; } catch (_) {}
      btn.disabled = false; renderAll();
    });
    wrap.append(line, btn);
    return wrap;
  }

  function hint(doc, spot) { const q = el(doc, 'button', 'tu-hint', '?'); q.type = 'button'; q.title = 'อธิบายส่วนนี้'; q.setAttribute('aria-label', q.title); q.dataset.tuHint = spot; return q; }
  function renderConn(doc, kind) {
    const C = CONN[kind], st = conns[kind] || {};
    const box = el(doc, 'div', 'ast-card-b'); box.id = 'astConn-' + kind; box.style.margin = '2px 8px 6px'; box.style.padding = '8px 10px';
    box.style.background = '#232428'; box.style.border = '1px solid rgba(255,255,255,.06)'; box.style.borderRadius = '5px';
    if (st.connected) {
      const ok = st.state !== 'error';
      box.append(el(doc, 'div', 'ast-hint', ok ? `เชื่อมต่อ ${C.name} แล้ว${st.account ? ' · ' + st.account : ''}${C.pollNote}` : `เชื่อมต่อ ${C.name} มีปัญหา: ${st.error || ''}`));
      const off = el(doc, 'button', 'ast-btn danger', 'ตัดการเชื่อมต่อ'); off.type = 'button'; off.dataset.connOff = kind;
      off.addEventListener('click', async () => { await fetch(C.api + '/disconnect', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }).then(r=>r.text()).catch(() => {}); await refreshConns(); renderAll(); });
      if (kind === 'men9ch') box.append(men9chGoalInfo(doc, st));
      if (!C.test) { box.append(off); return box; }
      // test button: a sample donation alert on OBS to check its place and look (the key is still checked once)
      const msg = el(doc, 'div', 'ast-hint'); msg.dataset.connMsg = kind;
      const test = el(doc, 'button', 'ast-btn', 'ส่งทดสอบ'); test.type = 'button'; test.dataset.connTest = kind;
      test.title = 'ส่งแจ้งเตือนโดเนทตัวอย่างไปที่ OBS เพื่อดูตำแหน่งและหน้าตา';
      test.addEventListener('click', async () => {
        if (connBusy) return; connBusy = true; msg.style.color = ''; msg.textContent = 'กำลังตรวจสอบ...';
        try {
          const r = await fetch(C.api + '/test', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
          const out = await r.json().catch(() => ({}));
          if (!r.ok) throw Error(out.error || 'ส่งทดสอบไม่สำเร็จ');
          msg.textContent = ''; afterTest();
        } catch (e) { msg.textContent = e.message; msg.style.color = '#f87171'; }
        finally { connBusy = false; }
      });
      const row = el(doc, 'div', 'ast-row'); row.append(test, off); box.append(row, msg);
      return box;
    }
    if (st.state === 'authorizing') {
      box.append(el(doc, 'div', 'ast-hint', `กำลังรอเข้าสู่ระบบ ${C.name} ในเบราว์เซอร์... กดอนุญาตแล้วกลับมาที่โปรแกรมได้เลย`));
      if (!C.direct) return box;   // the token steps stay below, in case the login never comes back
    }
    if (!connForm[kind] && !C.direct) {
      box.append(el(doc, 'div', 'ast-hint', C.intro));
      if (st.login_available) {
        // one-click: log in on the service's own site, it sends the user back to the app
        const login = el(doc, 'button', 'ast-btn primary', '🔌 เข้าสู่ระบบ ' + C.name); login.type = 'button'; login.dataset.connLogin = kind;
        login.addEventListener('click', async () => {
          try {
            const r = await fetch(C.api + '/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
            const out = await r.json(); if (!r.ok) throw Error(out.error || 'เข้าสู่ระบบไม่สำเร็จ');
            conns[kind] = out; renderList(); waitLogin(kind);
          } catch (e) { conns[kind] = { ...conns[kind], error: e.message }; renderList(); }
        });
        const manual = el(doc, 'button', 'ast-btn', 'ใช้ token แทน'); manual.type = 'button'; manual.dataset.connOpen = kind;
        manual.addEventListener('click', () => { connForm[kind] = true; renderList(); });
        box.append(login, manual);
      } else {
        const b = el(doc, 'button', 'ast-btn primary', '🔌 เชื่อมต่อ ' + C.name); b.type = 'button'; b.dataset.connOpen = kind;
        b.addEventListener('click', () => { connForm[kind] = true; renderList(); });
        box.append(b);
      }
      if (st.error) { const er = el(doc, 'div', 'ast-hint', st.error); er.style.color = '#f87171'; box.append(er); }
      return box;
    }
    if (C.direct) box.append(el(doc, 'div', 'ast-hint', C.intro));
    if (C.steps) {
      const ol = el(doc, 'ol', 'ast-steps'); ol.style.margin = '4px 0 6px'; ol.style.paddingLeft = '20px';
      C.steps.forEach(s => {
        const li = el(doc, 'li', 'ast-hint', typeof s === 'string' ? s : s.t); li.style.margin = '2px 0';
        if (s.hi) { li.style.color = '#fbbf24'; li.style.fontWeight = '700'; li.dataset.stepHi = '1'; }
        ol.append(li);
      });
      box.append(ol);
    } else if (C.how) box.append(el(doc, 'div', 'ast-hint', C.how));
    const link = el(doc, 'button', 'ast-btn', C.linkLabel); link.type = 'button'; link.dataset.connLink = kind;
    link.addEventListener('click', () => fetch('/api/open-external', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url: C.link }) }).then(r=>r.text()).catch(() => {}));
    const key = el(doc, 'input', 'ast-in ast-secret'); key.type = 'text'; key.dataset.connKey = kind; key.placeholder = C.placeholder; key.autocomplete = 'off';
    key.spellcheck = false; key.setAttribute('autocapitalize', 'off'); key.setAttribute('data-lpignore', 'true'); key.setAttribute('data-1p-ignore', '');   // text field drawn as dots: no "save password" prompt
    const msg = el(doc, 'div', 'ast-hint'); msg.dataset.connMsg = kind;
    const go = el(doc, 'button', 'ast-btn primary', 'เชื่อมต่อ'); go.type = 'button'; go.dataset.connGo = kind;
    const cancel = el(doc, 'button', 'ast-btn', 'ยกเลิก'); cancel.type = 'button';
    cancel.addEventListener('click', () => { connForm[kind] = false; renderList(); });
    // 📋 paste and connect: read the copied token, put it in the box and connect in one press
    const paste = el(doc, 'button', 'ast-btn primary', '📋 วางและเชื่อมต่อ'); paste.type = 'button'; paste.dataset.connPaste = kind;
    paste.addEventListener('click', async () => {
      let text = '';
      try { text = String(await (doc.defaultView || window).navigator.clipboard.readText() || '').trim(); } catch (_) {}
      if (!text || /\s/.test(text) || text.length > 4096) { msg.style.color = ''; msg.textContent = 'คลิกช่องด้านล่างแล้วกด Ctrl+V ได้เลย'; key.focus(); return; }
      key.value = text; go.click();
    });
    // a token pasted into the box connects by itself
    key.addEventListener('paste', () => setTimeout(() => { if (key.value.trim()) go.click(); }, 0));
    go.addEventListener('click', async () => {
      if (!key.value.trim()) { msg.style.color = ''; msg.textContent = 'วาง token ก่อนแล้วกดเชื่อมต่อ'; return; }
      if (connBusy) return; connBusy = true; msg.style.color = ''; msg.textContent = 'กำลังตรวจสอบ...';
      try {
        const r = await fetch(C.api + '/connect', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ [C.field]: key.value.trim() }) });
        const out = await r.json();
        if (!r.ok) throw Error(out.error || 'เชื่อมต่อไม่สำเร็จ');
        conns[kind] = out; connForm[kind] = false; key.value = ''; renderAll();
      } catch (e) { msg.textContent = e.message; msg.style.color = '#f87171'; }
      finally { connBusy = false; }
    });
    const row = el(doc, 'div', 'ast-row'); row.append(go); if (!C.direct) row.append(cancel);
    if (C.link) box.append(link);
    if (C.howto) {
      const how = el(doc, 'button', 'ast-howto', C.howto.label); how.type = 'button'; how.dataset.connHowto = kind;
      how.addEventListener('click', () => showHowto(doc, C.howto.video));
      box.append(how);
    }
    box.append(paste, key, row, msg);
    if (C.direct && st.error && st.state !== 'authorizing') { const er = el(doc, 'div', 'ast-hint', st.error); er.style.color = '#f87171'; box.append(er); }
    // v3.147: no Streamlabs login button any more (the owner: pasting the token is the one way)
    return box;
  }

  // Hiwdo: webhook only, through the BP3 relay. Step 1 makes this PC's webhook link, step 2 takes the Hiwdo secret.
  async function hiwdoPost(action, body) {
    const r = await fetch('/api/hiwdo/' + action, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
    const out = await r.json().catch(() => ({}));
    if (!r.ok) throw Error(out.error || 'เชื่อมต่อไม่สำเร็จ');
    return out;
  }
  function copyText(doc, text, btn) {
    const label = btn.textContent;
    const done = () => { btn.textContent = 'คัดลอกแล้ว'; setTimeout(() => { btn.textContent = label; }, 1500); };
    const fallback = () => {
      const ta = doc.createElement('textarea'); ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0'; doc.body.append(ta); ta.select();
      try { if (doc.execCommand('copy')) done(); } catch (_) {}
      ta.remove();
    };
    try { (doc.defaultView || window).navigator.clipboard.writeText(text).then(done, fallback); } catch (_) { fallback(); }
  }
  function hiwdoUrlRow(doc, url) {
    const row = el(doc, 'div', 'ast-row');
    const inp = el(doc, 'input', 'ast-in ast-grow'); inp.type = 'text'; inp.readOnly = true; inp.value = url; inp.dataset.hiwdoUrl = '1';
    inp.addEventListener('focus', () => inp.select());
    const cp = el(doc, 'button', 'ast-btn', 'คัดลอก'); cp.type = 'button'; cp.dataset.hiwdoCopy = '1';
    cp.addEventListener('click', () => copyText(doc, url, cp));
    row.append(inp, cp); return row;
  }
  function renderHiwdo(doc) {
    const C = CONN.hiwdo, st = conns.hiwdo || {};
    const box = el(doc, 'div', 'ast-card-b'); box.id = 'astConn-hiwdo'; box.style.margin = '2px 8px 6px'; box.style.padding = '8px 10px';
    box.style.background = '#232428'; box.style.border = '1px solid rgba(255,255,255,.06)'; box.style.borderRadius = '5px';
    const msg = el(doc, 'div', 'ast-hint'); msg.dataset.connMsg = 'hiwdo';
    const run = async (fn) => {
      if (connBusy) return; connBusy = true; msg.style.color = ''; msg.textContent = 'กำลังตรวจสอบ...';
      try { await fn(); } catch (e) { msg.textContent = e.message; msg.style.color = '#f87171'; } finally { connBusy = false; }
    };
    if (st.state === 'unavailable') { box.append(el(doc, 'div', 'ast-hint', 'ส่วนเชื่อม Hiwdo ใช้ไม่ได้ในเครื่องนี้')); return box; }
    if (st.connected) {
      const bad = st.state === 'error';
      const line = el(doc, 'div', 'ast-hint', bad ? `เชื่อมต่อ ${C.name} มีปัญหา: ${st.error || ''}` : 'เชื่อมต่อ Hiwdo แล้ว · แจ้งเตือนขึ้นทันทีที่มีคนโดเนท');
      if (bad) line.style.color = '#f87171';
      box.append(line);
      if (!st.last_donation && !bad) box.append(el(doc, 'div', 'ast-hint', 'ยังไม่เคยได้รับโดเนทจาก Hiwdo ลองกด ส่งทดสอบ ในหน้า Webhook ของ Hiwdo ถ้าไม่ขึ้น ให้เช็คว่าเปิดสวิตช์และกดบันทึกแล้ว'));
      box.append(el(doc, 'div', 'ast-hint', 'ลิงก์ Webhook ของเครื่องนี้'), hiwdoUrlRow(doc, st.webhook_url || ''));
      const test = el(doc, 'button', 'ast-btn', 'ส่งทดสอบ'); test.type = 'button'; test.dataset.hiwdoTest = '1';
      test.title = 'ส่งโดเนทตัวอย่างผ่านเซิร์ฟเวอร์รับโดเนทกลับมาที่โปรแกรม เพื่อเช็คว่าเชื่อมต่อครบ';
      test.addEventListener('click', () => run(async () => {
        await hiwdoPost('test');
        msg.textContent = ''; afterTest();
        setTimeout(async () => { await refreshConns(); renderList(); }, 3000);
      }));
      const off = el(doc, 'button', 'ast-btn danger', 'ตัดการเชื่อมต่อ'); off.type = 'button'; off.dataset.connOff = 'hiwdo';
      off.addEventListener('click', () => run(async () => { conns.hiwdo = await hiwdoPost('disconnect'); connForm.hiwdo = false; renderAll(); }));
      const row = el(doc, 'div', 'ast-row'); row.append(test, off); box.append(row, msg);
      return box;
    }
    if (!connForm.hiwdo && !st.webhook_url) {
      box.append(el(doc, 'div', 'ast-hint', C.intro));
      const b = el(doc, 'button', 'ast-btn primary', '🔌 เชื่อมต่อ Hiwdo'); b.type = 'button'; b.dataset.connOpen = 'hiwdo';
      b.addEventListener('click', () => { connForm.hiwdo = true; renderList(); });
      box.append(b);
      if (st.error) { const er = el(doc, 'div', 'ast-hint', st.error); er.style.color = '#f87171'; box.append(er); }
      return box;
    }
    const cancel = el(doc, 'button', 'ast-btn', 'ยกเลิก'); cancel.type = 'button'; cancel.dataset.hiwdoCancel = '1';
    cancel.addEventListener('click', () => run(async () => {
      if (st.webhook_url) conns.hiwdo = await hiwdoPost('disconnect');
      connForm.hiwdo = false; connForm.hiwdoServer = false; renderAll();
    }));
    if (!st.webhook_url) {
      // step 1: this PC's webhook link. The relay address is built in once the owner's relay is up; it can also be typed.
      box.append(el(doc, 'div', 'ast-hint', 'ขั้นที่ 1: สร้างลิงก์ Webhook ของเครื่องนี้'));
      const server = el(doc, 'input', 'ast-in'); server.type = 'text'; server.dataset.hiwdoServer = '1'; server.placeholder = 'https://...';
      server.value = st.relay_url || ''; server.spellcheck = false; server.autocomplete = 'off';
      if (!st.default_relay_url || connForm.hiwdoServer) box.append(el(doc, 'div', 'ast-hint', 'เซิร์ฟเวอร์รับโดเนท'), server);
      const make = el(doc, 'button', 'ast-btn primary', 'สร้างลิงก์ Webhook'); make.type = 'button'; make.dataset.hiwdoPrepare = '1';
      make.addEventListener('click', () => run(async () => { conns.hiwdo = await hiwdoPost('prepare', { relay_url: server.value.trim() }); connForm.hiwdo = true; renderList(); }));
      const row = el(doc, 'div', 'ast-row'); row.append(make, cancel); box.append(row);
      if (st.default_relay_url && !connForm.hiwdoServer) {
        const other = el(doc, 'button', 'ast-btn', 'เปลี่ยนเซิร์ฟเวอร์'); other.type = 'button'; other.dataset.hiwdoOther = '1';
        other.addEventListener('click', () => { connForm.hiwdoServer = true; renderList(); });
        box.append(other);
      }
      box.append(msg);
      return box;
    }
    // step 2: paste the link into Hiwdo, bring the secret back
    box.append(el(doc, 'div', 'ast-hint', 'ขั้นที่ 2: คัดลอกลิงก์นี้ไปใส่ใน Hiwdo'), hiwdoUrlRow(doc, st.webhook_url));
    box.append(el(doc, 'div', 'ast-hint', 'ใน Hiwdo ไปที่เมนู นักพัฒนา › Webhook กด เพิ่ม Webhook URL วางลิงก์ เปิดสวิตช์ แล้วกดบันทึก จากนั้นคัดลอก Secret ที่ขึ้นต้นด้วย hw_ มาวางที่นี่'));
    const link = el(doc, 'button', 'ast-btn', C.linkLabel); link.type = 'button';
    link.addEventListener('click', () => fetch('/api/open-external', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url: C.link }) }).then(r => r.text()).catch(() => {}));
    const key = el(doc, 'input', 'ast-in ast-secret'); key.type = 'text'; key.dataset.connKey = 'hiwdo'; key.placeholder = C.placeholder; key.autocomplete = 'off';
    key.spellcheck = false; key.setAttribute('autocapitalize', 'off'); key.setAttribute('data-lpignore', 'true'); key.setAttribute('data-1p-ignore', '');
    const go = el(doc, 'button', 'ast-btn primary', 'เชื่อมต่อ'); go.type = 'button'; go.dataset.connGo = 'hiwdo';
    go.addEventListener('click', () => run(async () => { conns.hiwdo = await hiwdoPost('connect', { secret: key.value.trim() }); connForm.hiwdo = false; key.value = ''; renderAll(); }));
    const row = el(doc, 'div', 'ast-row'); row.append(go, cancel);
    box.append(link, key, row, msg);
    return box;
  }

  // ---- settings panel -------------------------------------------------------------------------
  function field(doc, label, control) { const r = el(doc, 'div', 'ast-row'); r.append(el(doc, 'label', null, label), control); return r; }
  function select_(doc, opts, value, onChange) { const s = el(doc, 'select', 'ast-sel ast-grow'); for (const [v, t] of opts) { const o = el(doc, 'option', null, t); o.value = v; s.append(o); } s.value = String(value); s.addEventListener('change', () => onChange(s.value)); return s; }
  function range(doc, min, max, step, value, unit, onChange) {
    const w = el(doc, 'div', 'ast-row ast-grow'); const r = el(doc, 'input', 'ast-range'); Object.assign(r, { type: 'range', min, max, step }); r.value = value;
    const v = el(doc, 'span', 'ast-val', value + unit);
    r.addEventListener('input', () => { v.textContent = r.value + unit; onChange(Number(r.value), false); });
    r.addEventListener('change', () => onChange(Number(r.value), true));
    w.append(r, v); return w;
  }
  function text(doc, value, placeholder, onChange) { const i = el(doc, 'input', 'ast-in ast-grow'); i.type = 'text'; i.value = value || ''; i.placeholder = placeholder || ''; i.addEventListener('input', () => onChange(i.value)); return i; }
  function card(doc, title) { const c = el(doc, 'div', 'ast-card'); c.append(el(doc, 'div', 'ast-card-h', title)); const b = el(doc, 'div', 'ast-card-b'); c.append(b); return [c, b]; }
  function upload(doc, accept, done) {
    const picker = doc.createElement('input'); picker.type = 'file'; picker.accept = accept; picker.hidden = true; doc.body.append(picker);
    picker.onchange = async () => {
      try {
        const file = picker.files[0]; if (!file) return;
        setStatus('กำลังอัปโหลด...');
        const r = await fetch('/api/playroom/import', { method: 'POST', headers: { 'Content-Type': 'application/octet-stream', 'X-Filename': encodeURIComponent(file.name) }, body: file });
        const out = await r.json(); if (!r.ok) throw Error(out.error || 'upload failed');
        done(out);
      } catch (e) { setStatus('อัปโหลดไม่สำเร็จ: ' + e.message); } finally { picker.remove(); }
    };
    picker.click();
  }
  const THEMES_PER_PAGE = 6;   // 2 rows of 3: the theme picker stays small
  let themePage = 0, themePageFor = null;   // page shown; reset to the selected theme's page when another event is opened
  // "ใช้แบบเดียวกับ": copy one group of settings from another alert in one pick
  const ANIM_COPY = ['enterAnim', 'textAnim', 'animTarget', 'exitAnim', 'duration'];
  const TEXT_COPY = ['fontSize', 'subtitleSize', 'messageSize', 'fontWeight', 'fontFamily', 'titleColor', 'nameColor', 'subtitleColor', 'messageColor', 'textColor', 'highlightColor'];
  function copyPicker(doc, kind, keys, describe) {
    const a = cur();
    const s = el(doc, 'select', 'ast-sel ast-grow'); s.dataset.copyFrom = kind;
    const ph = el(doc, 'option', null, 'เลือกแจ้งเตือน'); ph.value = ''; s.append(ph);
    for (const k of Object.keys(EA().KEYS)) {
      if (k === selected || lockedKey(k)) continue;
      const o = AL()[k]; if (!o) continue;
      const op = el(doc, 'option', null, `${EA().PLATFORM[platOf(k)].name} · ${EA().KEYS[k].label}` + (describe ? ' · ' + describe(o) : '')); op.value = k; s.append(op);
    }
    s.value = '';
    s.addEventListener('change', () => {
      const o = AL()[s.value]; if (!o) return;
      for (const k of keys) if (o[k] !== undefined) a[k] = o[k];
      changed(true);
    });
    return s;
  }
  const changed = (redrawSettings) => { renderStage(); if (redrawSettings) renderSettings(); scheduleSave(); };

  function renderSettings() {
    const doc = root.ownerDocument, box = root.querySelector('#astSettings');
    const a = cur(), meta = EA().KEYS[selected], plat = EA().PLATFORM[platOf(selected)];
    const keepScroll = box.scrollTop;
    box.replaceChildren();
    root.querySelector('#astSelTitle').textContent = `${plat.name} · ${meta.label}`;

    // media
    const [mc, mb] = card(doc, '🖼️ ภาพ / GIF / วิดีโอ');
    const prev = el(doc, 'div', 'ast-media-prev');
    if (a.mediaUrl && a.mediaType === 'video') { const v = el(doc, 'video'); v.src = a.mediaUrl; v.muted = true; v.preload = 'metadata'; prev.append(v); }
    else if (a.mediaUrl) { const im = el(doc, 'img'); im.src = a.mediaUrl; im.alt = ''; prev.append(im); }
    else prev.textContent = 'ยังไม่ได้เลือก ใช้ไอคอน ' + meta.icon;
    mb.append(prev);
    const mr = el(doc, 'div', 'ast-row');
    const pick = el(doc, 'button', 'ast-btn ast-grow', 'เลือกไฟล์จากเครื่อง'); pick.type = 'button';
    pick.addEventListener('click', () => upload(doc, 'image/*,video/mp4,video/webm,.gif,.mp4,.webm', out => {
      if (out.type !== 'image' && out.type !== 'video') { setStatus('ไฟล์นี้ไม่ใช่ภาพหรือวิดีโอ'); return; }
      a.mediaUrl = out.url; a.mediaType = out.type; changed(true);
    }));
    const clear = el(doc, 'button', 'ast-btn danger', 'ลบ'); clear.type = 'button';
    clear.addEventListener('click', () => { a.mediaUrl = ''; a.mediaType = 'image'; changed(true); });
    mr.append(pick, clear); mb.append(mr);
    if (a.mediaUrl) {
      // background removal (green / blue / black screen or a picked colour)
      mb.append(el(doc, 'div', 'ast-divider'));
      mb.append(el(doc, 'div', 'ast-sub', 'ตัดพื้นหลัง'));
      mb.append(field(doc, 'พื้นหลัง', select_(doc, [['none', 'ไม่ตัด'], ['green', 'ฉากเขียว'], ['blue', 'ฉากน้ำเงิน'], ['black', 'ฉากดำ'], ['custom', 'เลือกสีเอง']], a.keyMode || 'none', v => { a.keyMode = v; changed(true); })));
      if (a.keyMode === 'custom') {
        const row = el(doc, 'div', 'ast-row ast-grow');
        const kc = el(doc, 'input', 'ast-color'); kc.type = 'color'; kc.value = a.keyColor || '#00ff00';
        const hex = el(doc, 'span', 'ast-hint', (a.keyColor || '#00ff00').toUpperCase());
        kc.addEventListener('input', () => { a.keyColor = kc.value; hex.textContent = kc.value.toUpperCase(); renderStage(); scheduleSave(); });
        row.append(kc, hex);
        const view = doc.defaultView;
        if (view.EyeDropper) {
          const pick = el(doc, 'button', 'ast-btn', 'ดูดสีจากจอ'); pick.type = 'button'; pick.title = 'คลิกแล้วเลือกสีพื้นหลังจากภาพในพรีวิว';
          pick.addEventListener('click', async () => { try { const r = await new view.EyeDropper().open(); a.keyColor = r.sRGBHex.length === 7 ? r.sRGBHex : a.keyColor; changed(true); } catch (_) {} });
          row.append(pick);
        }
        mb.append(field(doc, 'สีพื้นหลัง', row));
      }
      if (a.keyMode && a.keyMode !== 'none') {
        const black = a.keyMode === 'black';
        mb.append(field(doc, black ? 'ความมืดที่ตัด' : 'ความใกล้เคียงสี', range(doc, 0, 100, 1, a.keySimilarity ?? 40, '', (v, fin) => { a.keySimilarity = v; renderStage(); if (fin) scheduleSave(); })));
        mb.append(field(doc, 'ความนุ่มของขอบ', range(doc, 0, 100, 1, a.keySmoothness ?? 10, '', (v, fin) => { a.keySmoothness = v; renderStage(); if (fin) scheduleSave(); })));
        if (!black) mb.append(field(doc, 'ลดสีเลอะที่ขอบ', range(doc, 0, 100, 1, a.keySpill ?? 50, '', (v, fin) => { a.keySpill = v; renderStage(); if (fin) scheduleSave(); })));
        mb.append(el(doc, 'div', 'ast-hint', 'ดูผลในพรีวิวตรงกลาง พื้นตารางหมากรุกคือส่วนที่โปร่งใส'));
      }
      mb.append(el(doc, 'div', 'ast-divider'));
    }
    if (a.layout !== 'over') mb.append(field(doc, 'ขนาดภาพ', range(doc, 20, 100, 5, a.mediaSize, '%', (v, fin) => { a.mediaSize = v; renderStage(); if (fin) scheduleSave(); })));
    box.append(mc);

    // layout
    const [lc, lb] = card(doc, '🧩 รูปแบบ');
    // themes: small still previews (the event's icon instead of its GIF), 6 per page
    const grid = el(doc, 'div', 'ast-themes'), pager = el(doc, 'div', 'ast-theme-pager');
    const tileSample = { platform: platOf(selected), event: selected.split(':')[1], ...(window.BP3EventAlert && window.BP3EventAlert.Lsample ? window.BP3EventAlert.Lsample(meta.sample) : meta.sample) };
    const pages = Math.ceil(CARD_STYLES.length / THEMES_PER_PAGE);
    if (themePageFor !== selected) {   // open on the page that holds this event's theme
      themePageFor = selected;
      themePage = Math.floor(Math.max(0, CARD_STYLES.findIndex(([v]) => v === (a.cardStyle || 'none'))) / THEMES_PER_PAGE);
    }
    // paging redraws only the tiles (same height), so the settings column does not move
    const drawThemes = () => {
      themePage = Math.min(Math.max(0, themePage), pages - 1);
      grid.replaceChildren();
      for (const [v, name] of CARD_STYLES.slice(themePage * THEMES_PER_PAGE, (themePage + 1) * THEMES_PER_PAGE)) {
        const t = el(doc, 'button', 'ast-theme' + ((a.cardStyle || 'none') === v ? ' on' : '')); t.type = 'button'; t.dataset.theme = v; t.title = name;
        const prev = el(doc, 'div', 'ast-theme-prev'), inner = el(doc, 'div', 'ast-theme-inner');
        try { inner.append(EA().renderCard(doc, selected, { ...a, cardStyle: v, mediaUrl: '', textAnim: 'none', showMessage: false }, tileSample, { scale: 0.42, still: true })); } catch (_) {}
        prev.append(inner); t.append(prev, el(doc, 'span', null, name));
        t.addEventListener('click', () => { a.cardStyle = v; changed(true); });
        grid.append(t);
      }
      pager.replaceChildren();
      const go = (n) => { themePage = n; drawThemes(); };
      const back = el(doc, 'button', null, '‹'); back.type = 'button'; back.title = 'หน้าก่อน'; back.disabled = themePage === 0; back.dataset.themePage = 'prev';
      back.addEventListener('click', () => go(themePage - 1));
      pager.append(back);
      // many pages: first, last and the pages next to this one, with … for the rest (the row fits the narrow column)
      const shown = [...new Set([0, pages - 1, themePage - 1, themePage, themePage + 1])].filter(n => n >= 0 && n < pages).sort((x, y) => x - y);
      shown.forEach((n, i) => {
        if (i && n - shown[i - 1] > 1) pager.append(el(doc, 'span', 'ast-theme-gap', '…'));
        const b = el(doc, 'button', n === themePage ? 'on' : null, String(n + 1)); b.type = 'button'; b.dataset.themePage = String(n);
        b.addEventListener('click', () => go(n)); pager.append(b);
      });
      const next = el(doc, 'button', null, '›'); next.type = 'button'; next.title = 'หน้าถัดไป'; next.disabled = themePage >= pages - 1; next.dataset.themePage = 'next';
      next.addEventListener('click', () => go(themePage + 1));
      pager.append(next);
    };
    drawThemes();
    lb.append(el(doc, 'div', 'ast-sub', 'ธีม'), grid, pager);
    lb.append(field(doc, 'การจัดวาง', select_(doc, LAYOUTS, a.layout, v => { a.layout = v; changed(true); })));
    box.append(lc);

    const [nc, nb] = card(doc, '🎬 อนิเมชั่น');
    nb.append(field(doc, 'ตอนเข้ามา', select_(doc, ENTERS, a.enterAnim, v => { a.enterAnim = v; changed(false); })));
    nb.append(field(doc, 'ระหว่างแสดง', select_(doc, TEXT_ANIMS, a.textAnim, v => { a.textAnim = v; changed(true); })));
    if (a.textAnim !== 'none') nb.append(field(doc, 'ใช้กับ', select_(doc, ANIM_TARGETS, a.animTarget || 'highlight', v => { a.animTarget = v; changed(false); })));
    nb.append(field(doc, 'ตอนออก', select_(doc, EXITS, a.exitAnim || 'fade', v => { a.exitAnim = v; scheduleSave(); })));
    nb.append(field(doc, 'แสดงนาน', range(doc, 2, 30, 1, a.duration, ' วิ', (v, fin) => { a.duration = v; if (fin) scheduleSave(); })));
    nb.append(field(doc, 'ใช้แบบเดียวกับ', copyPicker(doc, 'anim', ANIM_COPY, (o) => (TEXT_ANIMS.find(([v]) => v === (o.textAnim || 'none')) || [, ''])[1])));
    nb.append(el(doc, 'div', 'ast-hint', 'อนิเมชั่นระหว่างแสดงจะเล่นจนแจ้งเตือนหมดเวลาแล้วหยุด กด ▶ ทดสอบอีเวนต์นี้ เพื่อดูทั้งตอนเข้า ระหว่างแสดง และตอนออก'));
    box.append(nc);

    // text
    const [tc, tb] = card(doc, '✏️ ข้อความ');
    tb.append(field(doc, 'ข้อความหลัก', text(doc, a.title, meta.title, v => { a.title = v; renderStage(); scheduleSave(); })));
    tb.append(field(doc, 'บรรทัดรอง', text(doc, a.subtitle, meta.subtitle || 'เว้นว่างได้', v => { a.subtitle = v; renderStage(); scheduleSave(); })));
    tb.append(el(doc, 'div', 'ast-hint', 'ใส่ได้: {name} ชื่อ · {amount} ยอด · {count} จำนวนซับ · {months} เดือน · {viewers} ผู้ชม · {platform} แพลตฟอร์ม — บรรทัดรองจะซ่อนเองถ้าไม่มีค่า เช่น ซับเดือนแรก'));
    const sm = el(doc, 'input'); sm.type = 'checkbox'; sm.checked = a.showMessage !== false; sm.addEventListener('change', () => { a.showMessage = sm.checked; changed(false); });
    const smRow = el(doc, 'label', 'ast-row'); smRow.style.cursor = 'pointer'; smRow.append(sm, el(doc, 'span', null, 'แสดงข้อความที่ผู้ชมแนบมา')); tb.append(smRow);
    tb.append(field(doc, 'ขนาดข้อความหลัก', range(doc, 14, 120, 1, a.fontSize, 'px', (v, fin) => { a.fontSize = v; renderStage(); if (fin) scheduleSave(); })));
    tb.append(field(doc, 'ขนาดบรรทัดรอง', range(doc, 10, 120, 1, a.subtitleSize ?? 26, 'px', (v, fin) => { a.subtitleSize = v; renderStage(); if (fin) scheduleSave(); })));
    tb.append(field(doc, 'ขนาดข้อความผู้ชม', range(doc, 10, 120, 1, a.messageSize ?? 24, 'px', (v, fin) => { a.messageSize = v; renderStage(); if (fin) scheduleSave(); })));
    tb.append(field(doc, 'ความหนา', select_(doc, WEIGHTS, a.fontWeight, v => { a.fontWeight = Number(v); changed(false); })));
    tb.append(field(doc, 'ฟอนต์', select_(doc, FONTS, a.fontFamily || '', v => { a.fontFamily = v; changed(false); })));
    // colours per line: ticked = the theme's colour (follows a theme change); unticked = the colour picked here
    const used = EA().colorsFor(a, platOf(selected));
    const colorRow = (label, k, now) => {
      const r = el(doc, 'div', 'ast-colorrow');
      const c = el(doc, 'input', 'ast-color'); c.type = 'color'; c.value = a[k] || now; c.dataset.colorKey = k;
      const hex = el(doc, 'span', 'ast-hint', (a[k] || now).toUpperCase());
      const tick = el(doc, 'input'); tick.type = 'checkbox'; tick.checked = !a[k]; tick.dataset.themeTick = k;
      const sync = () => { c.disabled = tick.checked; c.style.opacity = tick.checked ? '.5' : ''; };
      c.addEventListener('input', () => { a[k] = c.value; hex.textContent = c.value.toUpperCase(); renderStage(); scheduleSave(); });
      tick.addEventListener('change', () => { a[k] = tick.checked ? '' : c.value; changed(true); });
      sync();
      const tl = el(doc, 'label', 'ast-check'); tl.append(tick, el(doc, 'span', null, 'สีธีม'));
      r.append(c, hex, tl); tb.append(field(doc, label, r));
    };
    colorRow('สีข้อความหลัก', 'titleColor', used.title);
    colorRow('สีชื่อและยอด', 'nameColor', used.name);
    colorRow('สีบรรทัดรอง', 'subtitleColor', used.sub);
    colorRow('สีข้อความผู้ชม', 'messageColor', used.msg);
    tb.append(el(doc, 'div', 'ast-hint', 'ติ๊ก สีธีม เพื่อใช้สีของธีมที่เลือก เอาติ๊กออกเพื่อเลือกสีเอง'));
    tb.append(field(doc, 'ใช้แบบเดียวกับ', copyPicker(doc, 'text', TEXT_COPY, (o) => (o.fontSize || 40) + 'px')));
    tb.append(el(doc, 'div', 'ast-hint', 'ลอกขนาด ฟอนต์ ความหนา และสีตัวอักษรจากแจ้งเตือนที่เลือก ข้อความที่พิมพ์ไว้ไม่เปลี่ยน'));
    box.append(tc);

    // sound
    const [sc, sb] = card(doc, '🔊 เสียง');
    const DEFAULT_SOUND = EA().defaultsFor(selected).soundUrl;
    sb.append(el(doc, 'div', 'ast-sub', 'เสียงตอนแจ้งเตือนเข้ามา'));
    const fileRow = el(doc, 'div', 'ast-row');
    const file = el(doc, 'div', 'ast-file' + (a.soundUrl ? '' : ' off'));
    const fname = el(doc, 'span', null, !a.soundUrl ? 'ไม่ใช้เสียง' : a.soundUrl === DEFAULT_SOUND ? 'alert.mp3' : (a.soundName || 'ไฟล์ที่เลือกเอง'));
    file.append(el(doc, 'span', null, a.soundUrl ? '🎵' : '🔇'), fname);
    if (a.soundUrl === DEFAULT_SOUND) file.append(el(doc, 'small', null, 'เสียงเริ่มต้น'));
    const splay = el(doc, 'button', 'ast-btn icon', '▶'); splay.type = 'button'; splay.title = 'ฟังเสียง'; splay.disabled = !a.soundUrl;
    splay.addEventListener('click', () => { if (!a.soundUrl) return; try { const au = new Audio(a.soundUrl); au.volume = a.volume / 100; au.play().catch(() => {}); } catch (_) {} });
    fileRow.append(file, splay); sb.append(fileRow);
    const btnRow = el(doc, 'div', 'ast-row');
    const spick = el(doc, 'button', 'ast-btn ast-grow', 'เลือกไฟล์เสียง'); spick.type = 'button';
    spick.addEventListener('click', () => upload(doc, 'audio/*,.mp3,.wav,.ogg,.m4a', out => { if (out.type !== 'audio') { setStatus('ไฟล์นี้ไม่ใช่เสียง'); return; } a.soundUrl = out.url; a.soundName = String(out.name || '').slice(0, 120); changed(true); }));
    btnRow.append(spick);
    if (a.soundUrl !== DEFAULT_SOUND) {
      const sdef = el(doc, 'button', 'ast-btn', 'ใช้เสียงเริ่มต้น'); sdef.type = 'button';
      sdef.addEventListener('click', () => { a.soundUrl = DEFAULT_SOUND; a.soundName = ''; changed(true); });
      btnRow.append(sdef);
    }
    if (a.soundUrl) {
      const sclear = el(doc, 'button', 'ast-btn danger', 'ไม่ใช้เสียง'); sclear.type = 'button';
      sclear.addEventListener('click', () => { a.soundUrl = ''; a.soundName = ''; changed(true); });
      btnRow.append(sclear);
    }
    sb.append(btnRow);
    if (a.soundUrl) sb.append(field(doc, 'ความดัง', range(doc, 0, 100, 5, a.volume, '%', (v, fin) => { a.volume = v; if (fin) scheduleSave(); })));
    sb.append(el(doc, 'div', 'ast-divider'));
    sb.append(el(doc, 'div', 'ast-sub', 'เสียงของวิดีโอ'));
    if (a.mediaType === 'video') sb.append(field(doc, 'ความดัง', range(doc, 0, 100, 5, a.videoVolume, '%', (v, fin) => { a.videoVolume = v; if (fin) scheduleSave(); })));
    else sb.append(el(doc, 'div', 'ast-hint', 'ปรับได้เมื่อใช้วิดีโอ MP4 เป็นภาพแจ้งเตือน'));
    box.append(sc);

    // read aloud (TTS) after the alert sound
    const [rc, rb] = card(doc, '🗣️ อ่านออกเสียง');
    const ron = el(doc, 'input'); ron.type = 'checkbox'; ron.checked = !!a.ttsOn;
    ron.addEventListener('change', () => { a.ttsOn = ron.checked; changed(true); });
    const ronRow = el(doc, 'label', 'ast-check'); ronRow.append(ron, el(doc, 'span', null, 'อ่านแจ้งเตือนนี้ออกเสียงหลังเสียงแจ้งเตือนจบ')); rb.append(ronRow);
    if (a.ttsOn) {
      const sample = { platform: platOf(selected), event: selected.split(':')[1], ...(window.BP3EventAlert && window.BP3EventAlert.Lsample ? window.BP3EventAlert.Lsample(meta.sample) : meta.sample) };
      const said = el(doc, 'div', 'ast-hint');
      const noName = el(doc, 'div', 'ast-hint ast-warn-text');
      const paintSaid = () => {
        said.textContent = 'ตัวอย่างที่จะอ่าน: ' + (EA().speechFor(selected, sample, { ...a, ttsOn: true, ttsMin: 0 }) || '-');
        // a typed sentence without {name} is read word for word for every viewer
        const t = String(a.ttsText || '').trim();
        noName.hidden = !t || t.includes('{name}');
        noName.textContent = '⚠️ ข้อความนี้ไม่มี {name} จึงจะอ่านตามที่พิมพ์ทุกครั้ง ไม่อ่านชื่อผู้ชมที่ส่งมาจริง';
      };
      rb.append(field(doc, 'ข้อความที่อ่าน', text(doc, a.ttsText, EA().ttsDefault(selected), v => { a.ttsText = v; paintSaid(); scheduleSave(); })));
      rb.append(noName);
      rb.append(el(doc, 'div', 'ast-hint', 'ใส่ได้: {name} ชื่อ · {amount} ยอดพร้อมหน่วย เช่น 100 บาท · {message} ข้อความที่ผู้ชมแนบมา · {count} · {months} · {viewers} — เว้นว่างเพื่อใช้ข้อความเริ่มต้น'));
      if (meta.min) {
        const mi = el(doc, 'input', 'ast-in ast-num'); mi.type = 'number'; mi.min = 0; mi.value = a.ttsMin || 0;
        mi.addEventListener('change', () => { a.ttsMin = Math.max(0, Math.round(Number(mi.value) || 0)); mi.value = a.ttsMin; scheduleSave(); });
        const row = el(doc, 'div', 'ast-row ast-grow'); row.append(mi, el(doc, 'span', 'ast-hint', '0 = อ่านทุกยอด'));
        rb.append(field(doc, 'อ่านเมื่อยอดตั้งแต่', row));
      }
      rb.append(field(doc, 'ความดังเสียงอ่าน', range(doc, 0, 100, 5, a.ttsVolume ?? 100, '%', (v, fin) => { a.ttsVolume = v; if (fin) scheduleSave(); })));
      paintSaid(); rb.append(said);
      const listen = el(doc, 'button', 'ast-btn', '▶ ฟังตัวอย่างเสียงอ่าน'); listen.type = 'button';
      listen.addEventListener('click', () => busy(listen, '⏳ กำลังอ่าน...', async () => {
        if (saveTimer) await flush(); else await saving;
        hookSpoken();
        const id = 'demo-tts-' + Date.now(), done = waitSpokenOf(id, 20000);
        toMain('EVENT_ALERT_SPEAK', { id, key: selected, payload: { ...sample, demo: true }, page: curPage });
        await Promise.all([done, sleep(800)]);
      }));
      rb.append(listen);
      rb.append(el(doc, 'div', 'ast-hint', 'ใช้เสียง ความเร็ว และตัวกรองคำเดียวกับการอ่านแชท ถ้าปิดเสียงอ่านหลักไว้จะไม่อ่าน'));
    }
    box.append(rc);

    // conditions + position
    const [pc, pb] = card(doc, '📐 ตำแหน่งและเงื่อนไข');
    if (meta.min) {
      const mi = el(doc, 'input', 'ast-in ast-num'); mi.type = 'number'; mi.min = 0; mi.value = a.minAmount || 0;
      mi.addEventListener('change', () => { a.minAmount = Math.max(0, Math.round(Number(mi.value) || 0)); mi.value = a.minAmount; scheduleSave(); });
      pb.append(field(doc, meta.minLabel, mi));
    }
    const pos = el(doc, 'div', 'ast-grid');
    for (const [k, lab] of [['x', 'X'], ['y', 'Y'], ['w', 'กว้าง'], ['h', 'สูง']]) {
      const cell = el(doc, 'label', 'ast-row'); cell.append(el(doc, 'span', 'ast-hint', lab));
      const i = el(doc, 'input', 'ast-in'); i.type = 'number'; i.value = a[k]; i.title = lab; cell.append(i);
      i.addEventListener('change', () => {
        let v = Math.round(Number(i.value) || 0);
        if (k === 'w') v = Math.max(120, Math.min(W - a.x, v)); else if (k === 'h') v = Math.max(60, Math.min(H - a.y, v));
        else v = Math.max(0, Math.min((k === 'x' ? W - a.w : H - a.h), v));
        a[k] = v; i.value = v; renderStage(); scheduleSave();
      });
      pos.append(cell);
    }
    pb.append(pos);
    // copy the place and size of another alert in one pick
    const same = el(doc, 'select', 'ast-sel ast-grow'); same.dataset.samePos = '1';
    const ph = el(doc, 'option', null, 'เลือกแจ้งเตือน'); ph.value = ''; same.append(ph);
    for (const k of Object.keys(EA().KEYS)) {
      if (k === selected || lockedKey(k)) continue;
      const o = AL()[k]; if (!o) continue;
      const op = el(doc, 'option', null, `${EA().PLATFORM[platOf(k)].name} · ${EA().KEYS[k].label} · ${o.w}×${o.h}`); op.value = k; same.append(op);
    }
    same.value = '';
    same.addEventListener('change', () => {
      const o = AL()[same.value]; if (!o) return;
      a.w = Math.max(120, Math.min(W, Math.round(o.w))); a.h = Math.max(60, Math.min(H, Math.round(o.h)));
      a.x = Math.max(0, Math.min(W - a.w, Math.round(o.x))); a.y = Math.max(0, Math.min(H - a.h, Math.round(o.y)));
      changed(true);
    });
    pb.append(field(doc, 'ใช้ตำแหน่งเดียวกับ', same));
    pb.append(el(doc, 'div', 'ast-hint', 'ลากกรอบบนจอเพื่อย้าย ลากมุมขวาล่างเพื่อปรับขนาด ค้าง Ctrl ระหว่างลากเพื่อไม่ให้ดูดเข้าเส้น'));
    box.append(pc);

    // apply to all / reset
    const [ac, ab] = card(doc, '🧰 อื่นๆ');
    const all = el(doc, 'button', 'ast-btn', 'ใช้รูปแบบนี้กับทุกอีเวนต์'); all.type = 'button';
    all.title = 'คัดลอกการจัดวาง อนิเมชั่น ระยะเวลา ตัวอักษร และสี ไปทุกอีเวนต์ (ไม่รวมภาพ เสียง ข้อความ และตำแหน่ง)';
    all.addEventListener('click', () => { for (const k of Object.keys(AL())) if (k !== selected) for (const s of STYLE_KEYS) AL()[k][s] = a[s]; changed(false); setStatus('ใช้รูปแบบกับทุกอีเวนต์แล้ว'); });
    const reset = el(doc, 'button', 'ast-btn danger', 'คืนค่าเริ่มต้นของอีเวนต์นี้'); reset.type = 'button';
    reset.addEventListener('click', () => { AL()[selected] = { ...EA().defaultsFor(selected), enabled: a.enabled }; changed(true); });
    ab.append(all, reset);
    box.append(ac);
    box.scrollTop = keepScroll;
  }

  /** Is there a visible alert widget in the Composer layout? true / false, or null when it could not be checked. */
  async function checkWidget() {
    const warn = root && root.querySelector('#astNoWidget');
    try {
      const r = await fetch('/api/composer/layout', { cache: 'no-store' }); if (!r.ok) return null;
      const layout = await r.json();
      const multi = cfg && (cfg.extraPages || []).length > 0;
      const pageOfW = (w) => (extraOf(w.alertPage) ? String(w.alertPage) : '');
      const has = (layout.pages || []).some(pg => (pg.widgets || []).some(w => w && w.type === 'event_alert' && !w.hidden && (!multi || pageOfW(w) === curPage)));
      if (warn) {
        warn.hidden = has;
        warn.textContent = multi ? '⚠️ ยังไม่มีวิดเจ็ต 🔔 แจ้งเตือนที่ใช้หน้านี้ใน Overlay Composer แจ้งเตือนหน้านี้จะยังไม่ขึ้นบนจอ OBS'
          : '⚠️ ยังไม่มีวิดเจ็ต 🔔 แจ้งเตือนใน Overlay Composer แจ้งเตือนจะยังไม่ขึ้นบนจอ OBS';
      }
      return has;
    } catch (_) { return null; }
  }
  /** Small note at the bottom of this window for 10 s with a shrinking countdown line (one transition, no looping
   *  animation). A click closes it at once. */
  const TOAST_MS = 10000;
  let toastTimer = null;
  function toast(text, warn) {
    const doc = root && root.ownerDocument; if (!doc) return;
    let t = doc.getElementById('astToast');
    if (!t) {
      t = el(doc, 'div', 'ast-toast'); t.id = 'astToast'; t.setAttribute('role', 'status'); t.title = 'คลิกเพื่อปิด';
      t.append(el(doc, 'span', 'ast-toast-text'), el(doc, 'i', 'ast-toast-bar'));
      t.addEventListener('click', () => { clearTimeout(toastTimer); t.classList.remove('show'); });
      doc.body.append(t);
    }
    t.querySelector('.ast-toast-text').textContent = text; t.classList.toggle('warn', !!warn);
    const bar = t.querySelector('.ast-toast-bar');
    bar.style.transition = 'none'; bar.style.transform = 'scaleX(1)'; void bar.offsetWidth;   // restart the countdown
    t.classList.add('show');
    bar.style.transition = `transform ${TOAST_MS}ms linear`; bar.style.transform = 'scaleX(0)';
    clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('show'), TOAST_MS);
  }
  /** After any test button: tell where to look, or that the overlay has no alert widget yet. */
  async function afterTest() {
    const has = await checkWidget();
    if (has === false) toast('ยังไม่มีวิดเจ็ตแจ้งเตือนใน Overlay แจ้งเตือนจะไม่ขึ้นบน OBS ให้เพิ่มวิดเจ็ต 🔔 แจ้งเตือน ใน Overlay Composer ก่อน', true);
    else toast('ส่งแจ้งเตือนทดสอบแล้ว ตรวจผลที่ OBS Overlay');
  }
  function select(key) { selected = key; renderAll(); }
  function renderAll() { renderPages(); renderList(); renderStage(); renderSettings(); }

  // ---- alert pages: tabs above the canvas -----------------------------------------------------
  let renaming = false;
  function switchPage(id) { if (id === curPage) return; curPage = id; renaming = false; renderAll(); checkWidget(); }
  function renderPages() {
    const box = root && root.querySelector('#astPages'); if (!box) return;
    const doc = box.ownerDocument, list = pageList();
    box.replaceChildren();
    for (const pg of list) {
      const on = pg.id === curPage;
      if (on && renaming) {
        const inp = el(doc, 'input', 'ast-in ast-page-name'); inp.value = pg.name; inp.maxLength = 40; inp.dataset.alertPageName = pg.id || 'main';
        let done = false;
        const commit = (keep) => {
          if (done) return; done = true; renaming = false;
          const v = inp.value.replace(/\s+/g, ' ').trim().slice(0, 40);
          if (keep && v) { if (pg.id) extraOf(pg.id).name = v; else cfg.mainName = v; scheduleSave(); }
          renderPages();
        };
        inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') commit(true); else if (e.key === 'Escape') commit(false); });
        inp.addEventListener('blur', () => commit(true));
        box.append(inp); setTimeout(() => { inp.focus(); inp.select(); }, 0);
        continue;
      }
      const tab = el(doc, 'button', 'ast-page' + (on ? ' on' : ''), pg.name); tab.type = 'button'; tab.dataset.alertPage = pg.id || 'main';
      tab.title = on ? 'ดับเบิลคลิกเพื่อเปลี่ยนชื่อ' : '';
      tab.addEventListener('click', () => switchPage(pg.id));
      tab.addEventListener('dblclick', () => { renaming = true; renderPages(); });
      box.append(tab);
    }
    if (list.length < MAX_PAGES) {
      const add = el(doc, 'button', 'ast-btn', '＋ เพิ่มหน้า'); add.type = 'button'; add.id = 'astPageAdd';
      add.title = 'สร้างแจ้งเตือนอีกชุด โดยคัดลอกจากหน้าที่เปิดอยู่';
      add.addEventListener('click', () => {
        const id = 'p' + Date.now().toString(36);
        cfg.extraPages.push({ id, name: 'หน้า ' + (list.length + 1), alerts: JSON.parse(JSON.stringify(AL())) });
        curPage = id; renderAll(); scheduleSave(); checkWidget();
        toast('สร้างหน้าใหม่แล้ว เลือกใช้หน้านี้ได้ที่วิดเจ็ต 🔔 แจ้งเตือนใน Overlay Composer');
      });
      box.append(add);
    }
    const ren = el(doc, 'button', 'ast-btn', '✎ เปลี่ยนชื่อ'); ren.type = 'button'; ren.id = 'astPageRename';
    ren.addEventListener('click', () => { renaming = true; renderPages(); });
    box.append(ren);
    if (curPage) {
      const del = el(doc, 'button', 'ast-btn danger', '🗑 ลบหน้านี้'); del.type = 'button'; del.id = 'astPageDelete';
      del.addEventListener('click', async () => {
        const page = curPage;
        const name = (list.find(x => x.id === curPage) || {}).name || '';
        if (!await BP3Dialog.confirm(`ลบแจ้งเตือน "${name}" ใช่ไหมครับ วิดเจ็ตที่ใช้หน้านี้จะกลับไปใช้หน้าแรก`, { win: doc.defaultView, ok: 'ลบ', danger: true }) || curPage !== page) return;
        cfg.extraPages = cfg.extraPages.filter(x => x.id !== curPage);
        curPage = ''; renderAll(); scheduleSave(); checkWidget();
      });
      box.append(del);
    }
  }

  // ---- build ----------------------------------------------------------------------------------
  function build(win) {
    const doc = win.ownerDocument;
    if (!doc.getElementById('bp3-alert-studio-style')) { const st = el(doc, 'style'); st.id = 'bp3-alert-studio-style'; st.textContent = CSS; doc.head.append(st); }
    const body = win.querySelector('#alertStudioBody');
    root = el(doc, 'div', 'ast-root');
    root.innerHTML = `
      <div class="ast-left">
        <div class="ast-side-header"><span id="astSelTitle"></span></div>
        <div class="ast-scroll" id="astSettings"></div>
      </div>
      <div class="ast-center">
        <div class="ast-pages" id="astPages"></div>
        <div class="ast-toolbar">
          <span class="ast-title">จอ Overlay 1920×1080 <span class="ast-status" id="astStatus"></span></span>
          <span class="ast-hint" id="astNoWidget" hidden style="color:#fbbf24;">⚠️ ยังไม่มีวิดเจ็ต 🔔 แจ้งเตือนใน Overlay Composer แจ้งเตือนจะยังไม่ขึ้นบนจอ OBS</span>
          <button type="button" class="ast-btn primary" id="astTest">▶ ทดสอบอีเวนต์นี้</button>
          <button type="button" class="ast-btn" id="astTestAll">ทดสอบทุกอีเวนต์</button>
        </div>
        <div class="ast-zoombar">
            <button type="button" class="ast-btn icon" id="astZoomOut" title="ซูมออก (Ctrl −)">−</button>
            <span class="ast-zoom-val" id="astZoomVal">100%</span>
            <button type="button" class="ast-btn icon" id="astZoomIn" title="ซูมเข้า (Ctrl +)">+</button>
            <button type="button" class="ast-btn" id="astZoom100" title="ขนาดจริง (Ctrl 0)">100%</button>
            <button type="button" class="ast-btn" id="astZoomFit" title="ย่อให้พอดีหน้าต่าง">พอดีจอ</button>
            <span class="ast-sep"></span>
            <button type="button" class="ast-btn" id="astSnap" title="ดูดเข้าขอบจอ กึ่งกลาง ตาราง 10px และกรอบแจ้งเตือนอื่น (ค้าง Ctrl ระหว่างลากเพื่อปิดชั่วคราว)">🧲 ดูดตำแหน่ง</button>
          </div>
        <div class="ast-viewport"><div class="ast-zoom-pad"><div class="ast-stage-outer"><div class="ast-stage"><div class="ast-guide v"></div><div class="ast-guide h"></div></div></div></div></div>
      </div>
      <div class="ast-right">
        <div class="ast-side-header"><span style="display:inline-flex;align-items:center;gap:8px">อีเวนต์ <button type="button" class="tu-hint" data-tu-hint="win.alerts" title="อธิบายส่วนนี้" aria-label="อธิบายส่วนนี้">?</button></span></div>
        <div class="ast-scroll" id="astList" style="padding:4px 0 10px; gap:0;"></div>
        <div class="ast-card-b" style="border-top:1px solid rgba(255,255,255,.06);">
          <div class="ast-row"><span class="ast-lbl" style="flex-basis:auto;">เว้นระยะระหว่างแจ้งเตือน</span></div>
          <div id="astGap"></div>
          <div class="ast-hint">ต้องเพิ่มวิดเจ็ต 🔔 แจ้งเตือน ในหน้า Overlay Composer ด้วย แจ้งเตือนถึงจะขึ้นบนจอ OBS</div>
        </div>
      </div>`;
    body.replaceChildren(root);
    root.querySelector('#astTest').addEventListener('click', (e) => testAlert(selected, e.currentTarget));
    root.querySelector('#astTestAll').addEventListener('click', (e) => testAll(e.currentTarget));
    root.querySelector('#astGap').append(range(doc, 0, 10, 1, cfg.global?.gap ?? 1, ' วิ', (v, fin) => { cfg.global = { ...(cfg.global || {}), gap: v }; if (fin) scheduleSave(); }));
    bindDrag();
    const view = doc.defaultView;
    root.querySelector('#astZoomIn').addEventListener('click', () => stepZoom(1));
    root.querySelector('#astZoomOut').addEventListener('click', () => stepZoom(-1));
    root.querySelector('#astZoom100').addEventListener('click', () => applyZoom(1));
    root.querySelector('#astZoomFit').addEventListener('click', () => applyZoom('fit'));
    const snapBtn = root.querySelector('#astSnap');
    const paintSnap = () => snapBtn.classList.toggle('on', snapOn);
    snapBtn.addEventListener('click', () => { snapOn = !snapOn; paintSnap(); try { localStorage.setItem('bp3_alert_snap', snapOn ? '1' : '0'); } catch (_) {} });
    paintSnap();
    // re-check the "no alert widget" warning whenever the layout is saved or the window comes back
    window.BP3_BUS?.on?.('CANVAS_LAYOUT_SAVED', () => checkWidget());
    view.addEventListener('focus', () => checkWidget());
    doc.addEventListener('visibilitychange', () => { if (!doc.hidden) checkWidget(); });
    view.addEventListener('bp3:remote-event', (e) => { if (e.detail && e.detail.event === 'CANVAS_LAYOUT_SAVED') checkWidget(); });
    const isPopout = /[?&]popout=alerts\b/.test(view.location.search);
    let pointerInside = false;
    win.addEventListener('pointerenter', () => { pointerInside = true; });
    win.addEventListener('pointerleave', () => { pointerInside = false; });
    const ours = () => win.classList.contains('active') && !win.classList.contains('minimized') && (isPopout || pointerInside || win.contains(doc.activeElement));
    view.addEventListener('keydown', (e) => {
      if (!(e.ctrlKey || e.metaKey) || e.altKey || !ours()) return;
      const k = e.key, c = e.code;
      let act = null;
      if (k === '+' || k === '=' || c === 'NumpadAdd' || c === 'Equal') act = 'in';
      else if (k === '-' || k === '_' || c === 'NumpadSubtract' || c === 'Minus') act = 'out';
      else if (k === '0' || c === 'Numpad0' || c === 'Digit0') act = 'reset';
      if (!act) return;
      e.preventDefault(); e.stopPropagation();                         // never zoom the whole page
      if (act === 'in') stepZoom(1); else if (act === 'out') stepZoom(-1); else applyZoom(1);
    }, true);
    root.addEventListener('wheel', (e) => {
      if (!(e.ctrlKey || e.metaKey)) return;                          // plain wheel scrolls the zoomed canvas
      e.preventDefault();
      const overCanvas = e.target.closest('.ast-viewport');
      stepZoom(e.deltaY < 0 ? 1 : -1, overCanvas ? { x: e.clientX, y: e.clientY } : undefined);
    }, { passive: false });
    if (view.ResizeObserver) new view.ResizeObserver(fitStage).observe(root.querySelector('.ast-viewport'));
    view.addEventListener('resize', fitStage);
    built = true;
  }

  async function open() {
    const win = document.getElementById('win-alerts');
    if (!win || !EA()) return;
    await load();
    await refreshConns();
    if (!built) build(win);
    renderAll();
    fitStage(); setTimeout(fitStage, 60);
    checkWidget();
    setStatus('');
  }

  function watch() {
    const win = document.getElementById('win-alerts');
    if (!win) return;
    const check = () => { if (win.classList.contains('active') && !win.classList.contains('minimized') && !watch.opened) { watch.opened = true; open(); } if (!win.classList.contains('active')) watch.opened = false; };
    new MutationObserver(check).observe(win, { attributes: true, attributeFilter: ['class', 'style'] });
    check();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watch, { once: true }); else watch();
  window.addEventListener('beforeunload', () => { if (saveTimer) { try { navigator.sendBeacon?.('/api/event-alerts/config', new Blob([JSON.stringify(cfg)], { type: 'application/json' })); } catch (_) {} } });

  window.BP3AlertStudio = { open, flush, select, getConfig: () => cfg };
})();
