// First-time setup for new users (v3.178): a dark green button in the middle of the live chat, shown after the language
// question on a brand-new install, and the short setup it opens (read aloud, voice, platforms, translation).
// localStorage bp3_first_setup: 'ask' = show the button; removed when the setup is finished, "ไม่ต้องการ" is pressed,
// or the user fills in a platform on their own.
// Nothing is applied until the last question is answered; closing halfway leaves the program as it was.
(function () {
  const KEY = 'bp3_first_setup';
  const DISCORD = 'https://discord.com/invite/nj4KNs6b92';
  const VOICES = [['ชาย', ['male', 'male2', 'male3', 'male4']], ['หญิง', ['female', 'female2', 'female3']]];   // same list as the voice settings
  const PLATS = [
    { k: 'twitch', name: 'Twitch', ph: 'เช่น streamer_pro', help: 'กรอกชื่อช่อง คือคำที่อยู่หลัง twitch.tv/ ในลิงก์ช่องของคุณ' },
    { k: 'youtube', name: 'YouTube', ph: 'เช่น @Channel', help: 'กรอก @ชื่อช่อง ที่เห็นใต้ชื่อในหน้าช่องของคุณ หรือวางลิงก์ไลฟ์ก็ได้' },
    { k: 'kick', name: 'KICK', ph: 'เช่น streamer_kick', help: 'กรอกชื่อช่อง คือคำที่อยู่หลัง kick.com/ ในลิงก์ช่องของคุณ' },
    { k: 'tiktok', name: 'TikTok', ph: 'เช่น @streamer_th', help: 'กรอกชื่อผู้ใช้ TikTok ที่ขึ้นต้นด้วย @ ไม่ใช่ชื่อเล่นที่แสดงบนโปรไฟล์' },
    { k: 'mylive', name: 'MyLive', ph: 'เช่น Men9CH', help: 'กรอก Username ของ MyLive หรือวางลิงก์ห้องไลฟ์ก็ได้' },
    { k: 'soop', name: 'SOOP', ph: 'เช่น men9ch', help: 'กรอก BJ ID คือคำที่อยู่หลัง play.sooplive.co.kr/ ในลิงก์ช่องของคุณ' }
  ];
  let bg = null;   // the open setup page
  const plat = (k) => PLATS.find((p) => p.k === k);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const get = () => { try { return localStorage.getItem(KEY); } catch (_) { return null; } };
  const clear = () => { try { localStorage.removeItem(KEY); } catch (_) {} };
  const isPopout = () => { try { return !!(window.opener || new URLSearchParams(location.search).has('popout')); } catch (_) { return false; } };

  function css() {
    if (document.getElementById('fsCss')) return;
    const s = document.createElement('style'); s.id = 'fsCss';
    s.textContent = `
#chatEmptyState.fs-on > :not(#firstSetupBox){display:none!important}
#firstSetupBox{display:flex;flex-direction:column;align-items:center;gap:12px;text-align:center}
#firstSetupBox button{font-family:inherit;cursor:pointer}
.fs-start{position:relative;overflow:hidden;min-height:60px;padding:0 38px;border:1px solid #2f9e5f;border-radius:0;background:linear-gradient(180deg,#17703c,#0f5a2e);color:#fff;font-size:21px;font-weight:800;text-shadow:0 1px 2px rgba(0,30,12,.5);box-shadow:0 8px 26px rgba(15,90,46,.5)}
.fs-start:hover{filter:brightness(1.15)}
.fs-start::after{content:"";position:absolute;top:-20%;bottom:-20%;left:0;width:46px;background:linear-gradient(90deg,transparent,rgba(255,255,255,.45),transparent);transform:translateX(-90px) skewX(-20deg);animation:fsShine 2.6s ease-in-out infinite;pointer-events:none}
@keyframes fsShine{0%{transform:translateX(-90px) skewX(-20deg)}55%,100%{transform:translateX(420px) skewX(-20deg)}}
.fs-note{font-size:14px;color:#dbdee1;line-height:1.5}
.fs-no{border:0;background:none;padding:6px 12px;font-size:12px;color:#949ba4}
.fs-no:hover{color:#dbdee1;text-decoration:underline}
.fs-bg{position:fixed;inset:0;z-index:2147482000;display:flex;align-items:center;justify-content:center;padding:16px;background:rgba(5,8,16,.76);font-family:var(--font-family,inherit)}
.fs-win{position:relative;display:flex;flex-direction:column;width:min(620px,100%);max-height:100%;box-sizing:border-box;padding:24px 28px 26px;border-radius:18px;background:#1e1f22;border:1px solid rgba(255,255,255,.14);box-shadow:0 20px 60px rgba(0,0,0,.6);color:#f2f3f5}
.fs-win button,.fs-win input{font-family:inherit}
.fs-win button{cursor:pointer}
.fs-win button:focus-visible,.fs-start:focus-visible,.fs-no:focus-visible{outline:2px solid #86dba8;outline-offset:2px}
.fs-top{display:flex;align-items:center;justify-content:space-between;font-size:13px;color:#b5bac1;min-height:32px}
.fs-x{width:32px;height:32px;border:0;border-radius:8px;background:none;color:#b5bac1;font-size:17px}
.fs-x:hover{background:rgba(255,255,255,.08);color:#fff}
.fs-bar{flex:none;height:10px;margin:8px 0 24px;border-radius:99px;background:#35373c;overflow:hidden}
.fs-bar i{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,#1a7f45,#35b56c);transition:width .3s ease-out}
.fs-body{overflow-y:auto;min-height:0;margin:0 -6px;padding:2px 6px}
.fs-q{font-size:21px;font-weight:800;line-height:1.45;text-align:center;margin-bottom:8px;text-wrap:balance}
.fs-sub{font-size:14px;color:#b5bac1;line-height:1.6;text-align:center}
.fs-opts{display:flex;gap:14px;margin-top:22px}
.fs-opt{flex:1 1 0;min-width:0;display:flex;align-items:stretch;border-radius:14px;border:2px solid #4e5058;background:#2b2d31;overflow:hidden}
.fs-opt:hover,.fs-opt.sel{border-color:#2f9e5f}
.fs-opt.sel{background:#1f3529}
.fs-pick{flex:1;min-width:0;min-height:64px;padding:8px 14px;border:0;background:none;color:#f2f3f5;font-size:17px;font-weight:700}
.fs-say{flex:none;width:60px;border:0;border-left:1px solid rgba(255,255,255,.12);background:none;color:#86dba8;display:flex;align-items:center;justify-content:center}
.fs-say:hover:not(:disabled){background:rgba(47,158,95,.22)}
.fs-say:disabled{cursor:not-allowed;color:#6d7079}
.fs-say.play:disabled{color:#fff;background:#17703c}
.fs-say svg{width:24px;height:24px}
.fs-eq{display:none;align-items:center;gap:3px;height:22px}
.fs-say.play svg{display:none}.fs-say.play .fs-eq{display:flex}
.fs-eq b{width:4px;height:100%;border-radius:2px;background:#fff;transform:scaleY(.3);animation:fsEq .7s ease-in-out infinite alternate}
.fs-eq b:nth-child(2){animation-delay:-.45s}.fs-eq b:nth-child(3){animation-delay:-.2s}
@keyframes fsEq{to{transform:scaleY(1)}}
.fs-voices{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:20px}
.fs-voices>div{display:flex;flex-direction:column;gap:10px}
.fs-voices .fs-opt{flex:none}
.fs-voices .fs-pick{min-height:50px;font-size:16px}
.fs-err{min-height:20px;margin-top:10px;font-size:13px;color:#fca5a5;text-align:center}
.fs-icons{display:flex;flex-wrap:wrap;justify-content:center;gap:10px;margin-top:18px}
.fs-plat{width:84px;min-height:84px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;border-radius:14px;border:2px solid #4e5058;background:#2b2d31;color:#f2f3f5;font-size:12.5px;font-weight:600}
.fs-plat:hover,.fs-add:hover{border-color:#2f9e5f}
.fs-plat img{width:34px;height:34px;object-fit:contain}
.fs-row{margin-top:14px;padding:14px;border-radius:14px;background:#2b2d31;border:1px solid #3f4147}
.fs-row-h{display:flex;align-items:center;gap:10px;font-size:15px;font-weight:700}
.fs-row-h img{width:24px;height:24px;object-fit:contain}
.fs-row-h .fs-x{margin-left:auto}
.fs-row-d{margin:4px 0 10px;font-size:13px;color:#b5bac1;line-height:1.55}
.fs-row input{width:100%;box-sizing:border-box;height:42px;padding:0 12px;border-radius:10px;border:1px solid #5c5f66;background:#1e1f22;color:#fff;font-size:15px}
.fs-row input:focus{outline:2px solid #2f9e5f;outline-offset:0;border-color:transparent}
.fs-row input::placeholder{color:#949ba4}
.fs-more{margin-top:18px;font-size:13px;color:#b5bac1;text-align:center}
.fs-adds{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin-top:8px}
.fs-add{display:flex;align-items:center;gap:6px;height:42px;padding:0 12px;border-radius:12px;border:1px dashed #6d7079;background:none;color:#f2f3f5;font-size:18px;font-weight:700}
.fs-add img{width:22px;height:22px;object-fit:contain}
.fs-foot{flex:none;display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:24px;min-height:46px}
.fs-back{height:42px;padding:0 14px;border:0;border-radius:10px;background:none;color:#b5bac1;font-size:14px}
.fs-back:hover{background:rgba(255,255,255,.07);color:#fff}
.fs-next{height:46px;margin-left:auto;padding:0 30px;border:0;border-radius:12px;background:#17703c;color:#fff;font-size:16px;font-weight:800}
.fs-next:hover:not(:disabled){background:#1d8549}
.fs-next:disabled{background:#3f4147;color:#949ba4;cursor:not-allowed}
.fs-done{padding:10px 0 0;text-align:center}
.fs-done .fs-ok{width:72px;height:72px;margin:0 auto 16px;border-radius:50%;background:#1f8b4c;display:flex;align-items:center;justify-content:center}
.fs-done .fs-ok svg{width:38px;height:38px}
.fs-done .fs-q{font-size:26px;margin-bottom:6px}
.fs-done .fs-sub{font-size:15px}
.fs-dc{border:0;background:none;padding:0;color:#4ade80;font-size:inherit;font-weight:700;text-decoration:underline;text-underline-offset:3px}
.fs-dc:hover{color:#86efac}
.fs-done .fs-next{margin:26px auto 0;display:block}
@media (max-width:520px){.fs-win{padding:18px 16px 20px}.fs-opts{flex-direction:column}.fs-q{font-size:18px}}`;
    document.head.appendChild(s);
  }

  /* ---- the button in the live chat ---- */
  // a channel typed in Settings, on a platform card or restored from the saved settings: this user is already set up
  function ownChannel() {
    try { if (PLATS.some((p) => (localStorage.getItem('bp3_channel_' + p.k) || '').trim())) return true; } catch (_) {}
    return Object.values(window._platformStates || {}).some((s) => s && (s.connected || s.pending));
  }
  let watch = 0;   // Settings may save from its own window or from this one, so look once a second, only while the button shows
  function paintBox() {
    if (!bg && get() === 'ask' && ownChannel()) clear();
    if (get() !== 'ask') { clearInterval(watch); watch = 0; } else if (!watch && !isPopout()) watch = setInterval(paintBox, 1000);
    const host = document.getElementById('chatEmptyState');
    if (!host) return;
    let box = document.getElementById('firstSetupBox');
    const on = get() === 'ask' && !isPopout();
    host.classList.toggle('fs-on', on);
    if (!on) { if (box) box.remove(); return; }
    if (box) return;
    css();
    box = document.createElement('div'); box.id = 'firstSetupBox';
    box.innerHTML = `<button type="button" class="fs-start">ตั้งค่าครั้งแรก</button>
      <div class="fs-note">สำหรับผู้ใช้งานใหม่ ที่ยังไม่รู้ว่าจะเริ่มยังไงดี</div>
      <button type="button" class="fs-no">ไม่ต้องการ</button>`;
    box.querySelector('.fs-start').addEventListener('click', open);
    box.querySelector('.fs-no').addEventListener('click', () => { clear(); paintBox(); });
    host.appendChild(box);
  }

  /* ---- the setup ---- */
  let step = 1, ans = null, audio = null, audioTimer = 0;
  function stopVoice() {
    clearTimeout(audioTimer);
    if (audio) { const a = audio; audio = null; a.onended = a.onerror = null; try { a.pause(); a.removeAttribute('src'); a.load(); } catch (_) {} }
    if (bg) bg.querySelectorAll('.fs-say').forEach((b) => { b.disabled = false; b.classList.remove('play'); });
  }
  function say(btn) {
    if (audio) return;
    const err = bg.querySelector('.fs-err'); err.textContent = '';
    const a = audio = new Audio('./assets/voices/' + btn.dataset.g + '.mp3');
    try { a.volume = window.getTtsProsodyForPreview().volume; } catch (_) { a.volume = 0.8; }
    bg.querySelectorAll('.fs-say').forEach((b) => { b.disabled = true; });
    btn.classList.add('play');
    const fail = () => { if (audio !== a) return; stopVoice(); err.textContent = 'เล่นเสียงตัวอย่างไม่ได้ ลองอีกครั้ง'; };
    a.onended = () => { if (audio === a) stopVoice(); };
    a.onerror = fail;
    audioTimer = setTimeout(fail, 25000);
    a.play().catch(fail);
  }
  function close() {
    stopVoice();
    document.removeEventListener('keydown', onKey, true);
    if (bg) { bg.remove(); bg = null; }
    paintBox();
    const b = document.querySelector('#firstSetupBox .fs-start'); if (b) b.focus();
  }
  function onKey(e) {
    if (!bg) return;
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); return; }
    if (e.key !== 'Tab') return;
    const f = [...bg.querySelectorAll('button:not(:disabled),input')].filter((x) => x.getClientRects().length);
    if (!f.length) return;
    const i = f.indexOf(document.activeElement);
    if (e.shiftKey ? i <= 0 : i === f.length - 1 || i < 0) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus(); }
  }
  function open() {
    if (bg) return;
    css();
    step = 1; ans = { tts: null, gender: null, plats: [], translate: null };
    bg = document.createElement('div'); bg.className = 'fs-bg'; bg.id = 'firstSetup';
    bg.setAttribute('data-esc-own', '');   // Esc closes only this page (the app-wide Esc handler skips while it is open)
    bg.innerHTML = '<div class="fs-win" role="dialog" aria-modal="true" aria-label="ตั้งค่าครั้งแรก"></div>';
    document.body.appendChild(bg);
    document.addEventListener('keydown', onKey, true);
    draw();
  }
  const go = (n) => { stopVoice(); step = n; draw(); };
  const optHtml = (v, label, sel, g) => `<div class="fs-opt${sel ? ' sel' : ''}"><button type="button" class="fs-pick" data-v="${v}">${label}</button>${g ? `<button type="button" class="fs-say" data-g="${g}" title="ฟังเสียงตัวอย่าง" aria-label="ฟังเสียงตัวอย่าง"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M18.5 5.5a9 9 0 0 1 0 13"/></svg><span class="fs-eq" aria-hidden="true"><b></b><b></b><b></b></span></button>` : ''}</div>`;

  function draw() {
    const win = bg.querySelector('.fs-win');
    const pct = step === 5 ? 100 : (step - 1) * 25;
    let body = '';
    if (step === 1) {
      body = `<div class="fs-q">ต้องการใช้ระบบอ่านออกเสียงข้อความหรือไม่?</div>
        <div class="fs-opts">${optHtml('1', 'ต้องการใช้', ans.tts === true)}${optHtml('0', 'ไม่ต้องการใช้', ans.tts === false)}</div>`;
    } else if (step === 2) {
      body = `<div class="fs-q">อยากให้เสียงไหนอ่านแชท?</div>
        <div class="fs-sub">กดปุ่มลำโพงเพื่อลองฟังเสียง</div>
        <div class="fs-voices">${VOICES.map(([t, l]) => `<div>${l.map((g, i) => optHtml(g, t + ' v' + (i + 1), ans.gender === g, g)).join('')}</div>`).join('')}</div>
        <div class="fs-err" role="alert"></div>`;
    } else if (step === 3) {
      const left = PLATS.filter((p) => !ans.plats.some((x) => x.k === p.k));
      const img = (p) => `<img src="./assets/${p.k}.png" alt="">`;
      body = `<div class="fs-q">ต้องการถ่ายทอดสดที่แพลตฟอร์มใด</div>`;
      if (!ans.plats.length) {
        body += `<div class="fs-sub">กดเลือกแพลตฟอร์มที่คุณใช้ เพิ่มได้หลายแพลตฟอร์ม</div>
          <div class="fs-icons">${left.map((p) => `<button type="button" class="fs-plat" data-add="${p.k}">${img(p)}<span>${p.name}</span></button>`).join('')}</div>`;
      } else {
        body += ans.plats.map((x) => { const p = plat(x.k); return `<div class="fs-row" data-k="${p.k}"><div class="fs-row-h">${img(p)}<span>${p.name}</span><button type="button" class="fs-x" data-del="${p.k}" title="เอาออก" aria-label="เอาออก">✕</button></div>
          <div class="fs-row-d">${p.help}</div><input type="text" name="bp3-fs-${p.k}" value="${esc(x.v)}" placeholder="${p.ph}" aria-label="${p.name}" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="300"></div>`; }).join('');
        if (left.length) body += `<div class="fs-more">เพิ่มแพลตฟอร์มอื่น</div><div class="fs-adds">${left.map((p) => `<button type="button" class="fs-add" data-add="${p.k}" title="${p.name}" aria-label="${p.name}">+ ${img(p)}</button>`).join('')}</div>`;
      }
    } else if (step === 4) {
      body = `<div class="fs-q">อยากให้ระบบแชทแปลภาษาแชทต่างชาติไหม?</div>
        <div class="fs-sub">หากใช้ระบบอ่านแชทก็จะอ่านคำแปลให้ด้วย</div>
        <div class="fs-opts">${optHtml('1', 'ต้องการ', ans.translate === true)}${optHtml('0', 'ไม่ต้องการ', ans.translate === false)}</div>`;
    } else {
      body = `<div class="fs-done"><div class="fs-ok"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 10 17.5 19 7.5"/></svg></div>
        <div class="fs-q">ยินดีด้วย!</div>
        <div class="fs-sub">คุณตั้งค่าเบื้องต้นสำเร็จแล้ว</div>
        <div class="fs-sub" style="margin-top:14px"><span>หากสงสัยอยากสอบถาม สามารถถามได้ที่</span> <button type="button" class="fs-dc">Discord</button></div>
        <button type="button" class="fs-next fs-end">เริ่มใช้งาน</button></div>`;
    }
    win.innerHTML = `<div class="fs-top"><span>ตั้งค่าครั้งแรก</span><button type="button" class="fs-x fs-close" title="ปิด" aria-label="ปิด">✕</button></div>
      <div class="fs-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${win.dataset.pct || 0}%"></i></div>
      <div class="fs-body">${body}</div>
      ${step > 1 && step < 5 ? `<div class="fs-foot"><button type="button" class="fs-back">ก่อนหน้า</button>${step === 3 ? '<button type="button" class="fs-next">ถัดไป</button>' : ''}</div>` : ''}`;
    void win.offsetWidth;   // the bar grows from where the last page left it
    win.querySelector('.fs-bar i').style.width = pct + '%'; win.dataset.pct = pct;

    const $ = (q) => win.querySelector(q);
    $('.fs-close').addEventListener('click', close);
    $('.fs-back')?.addEventListener('click', () => go(step === 3 && !ans.tts ? 1 : step - 1));
    win.querySelectorAll('.fs-pick').forEach((b) => b.addEventListener('click', () => {
      const v = b.dataset.v;
      if (step === 1) { ans.tts = v === '1'; go(ans.tts ? 2 : 3); }          // no reading: only the voice question is skipped (owner)
      else if (step === 2) { ans.gender = v; go(3); }
      else if (step === 4) { ans.translate = v === '1'; finish(); }
    }));
    win.querySelectorAll('.fs-say').forEach((b) => b.addEventListener('click', () => say(b)));
    if (step === 3) {
      const next = $('.fs-next');
      const check = () => { next.disabled = !ans.plats.length || ans.plats.some((x) => !x.v.trim()); };
      win.querySelectorAll('[data-add]').forEach((b) => b.addEventListener('click', () => {
        ans.plats.push({ k: b.dataset.add, v: '' }); draw();
        const inp = bg.querySelector(`.fs-row[data-k="${b.dataset.add}"] input`); inp.focus(); inp.scrollIntoView({ block: 'nearest' });
      }));
      win.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', () => { ans.plats = ans.plats.filter((x) => x.k !== b.dataset.del); draw(); }));
      win.querySelectorAll('.fs-row input').forEach((inp) => {
        inp.addEventListener('input', () => { ans.plats.find((x) => x.k === inp.closest('.fs-row').dataset.k).v = inp.value; check(); });
        inp.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !next.disabled) next.click(); });
      });
      next.addEventListener('click', () => go(4));
      check();
    }
    $('.fs-dc')?.addEventListener('click', () => window.openExternalUrl(DISCORD));
    $('.fs-end')?.addEventListener('click', close);
    ($('.fs-opt.sel .fs-pick') || $('.fs-pick') || $('.fs-plat') || $('.fs-end') || $('.fs-close')).focus({ preventScroll: true });
  }

  // KICK and TikTok only know a name: take it out of a pasted link
  function channelName(k, v) {
    v = v.trim();
    if (k === 'kick' || k === 'tiktok') {
      const m = v.match(/^(?:https?:\/\/)?(?:www\.|m\.)?(?:kick|tiktok)\.com\/([^/?#]+)/i);
      if (m) v = m[1];
    }
    return v;
  }
  // the home page keeps only the platforms that were filled in, and those connect by themselves from now on
  function keepOnly(chosen) {
    const on = chosen.map((x) => x.k), hidden = PLATS.map((p) => p.k).filter((k) => !on.includes(k));
    const save = { hidden_platforms: hidden };
    window._hiddenPlatforms = hidden;
    try { localStorage.setItem('bp3_hidden_platforms', JSON.stringify(hidden)); } catch (_) {}
    on.forEach((k) => { save['auto_connect_' + k] = true; try { localStorage.setItem('bp3_auto_connect_' + k, 'true'); } catch (_) {} });
    window.broadcastPlatformHiddenState(); window.applyPlatformHiddenState();   // cards here, and Settings when it is open
    window.bindPlatformAutoInputs(document);
    fetch('/api/platform/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(save) }).then((r) => r.text()).catch(() => {});
  }
  async function finish() {
    const a = ans;
    clear();
    if (window._masterTtsEnabled !== a.tts) window.toggleMasterTts();
    if (a.tts) window.selectVoiceGender(null, a.gender, false);
    window.setTranslateMode(a.translate ? 'translate' : 'multilang', true);
    keepOnly(a.plats);
    go(5);
    for (const x of a.plats) {   // one at a time: six at once would fill the browser's connection limit
      const st = window._platformStates[x.k];
      window.setPlatformChannel(x.k, channelName(x.k, x.v));
      if (st && !st.connected && !st.pending) { try { await window.togglePlatformConnect(x.k, plat(x.k).name); } catch (_) {} }
    }
  }

  window.BP3FirstSetup = { open };
  window.addEventListener('bp3:first-setup', paintBox);   // the language question was just answered (i18n.js)
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', paintBox, { once: true }); else paintBox();
})();
