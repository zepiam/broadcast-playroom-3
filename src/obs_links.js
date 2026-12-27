/* OBS links use the active local server, including when settings opens in a separate window. */
(() => {
  const base = new URL('/', window.location.href);
  const urls = { composer: base.href, dock: new URL('dock.html', base).href };
  function refresh() {
    const root = window._toolWindowNodes?.settings || document;
    for (const [id, value] of [['inpSettingsObsOverlayUrl', urls.composer], ['inpSettingsObsDockUrl', urls.dock]]) {
      const input = root.querySelector?.('#' + id);
      if (input) input.value = value;
    }
    const status = document.getElementById('localServerStatus');
    if (status) status.textContent = `เซิร์ฟเวอร์ในเครื่อง: ${base.host}`;
  }
  window.openObsPage = function (kind) { if (urls[kind]) window.open(urls[kind], '_blank'); };
  window.copyObsDockUrl = async function () {
    try { await navigator.clipboard.writeText(urls.dock); }
    catch (_) { BP3Dialog.alert('คัดลอกไม่สำเร็จ กรุณาคัดลอกลิงก์จากช่อง OBS Dock'); }
  };
  let obsInitialized = false;
  // A saved password shows as ******** in a locked box, so the page never looks as if nothing was filled in.
  // The real password stays in the app; an unchanged box sends an empty text, which means "use the saved one".
  function showObsPassword(root, saved) {
    const box = root.querySelector('#obsWsPassword'), button = root.querySelector('#obsWsPassChange'), clear = root.querySelector('#obsWsClearRow');
    if (!box) return;
    box.dataset.saved = saved ? '1' : ''; box.disabled = !!saved; box.value = saved ? '********' : '';
    if (button) { button.style.setProperty('display', saved ? 'inline-flex' : 'none', 'important'); button.textContent = 'เปลี่ยนรหัส'; }
    if (clear) clear.style.display = saved ? 'flex' : 'none';
  }
  const typedObsPassword = root => { const box = root.querySelector('#obsWsPassword'); return box.dataset.saved ? '' : box.value; };
  window.toggleObsPassword = function () {
    const doc = typeof getToolDocument === 'function' ? getToolDocument('settings') : document;
    const box = doc.querySelector('#obsWsPassword'), button = doc.querySelector('#obsWsPassChange');
    if (!box.dataset.saved) { showObsPassword(doc, true); return; }
    box.dataset.saved = ''; box.disabled = false; box.value = ''; button.textContent = 'ใช้รหัสเดิม'; box.focus();
  };
  function showObsState(root, state) {
    const box = root.querySelector?.('#obsWsState'); if (!box) return;
    const scene = state.scene?.scene_name || '', en = window.BP3I18N?.lang === 'en';
    const [title, text] = state.state === 'connected' ? ['เชื่อมต่อ OBS แล้ว', scene ? (en ? 'Scene now: ' : 'Scene ตอนนี้: ') + scene : '']
      : state.state === 'disabled' ? ['ยังไม่ได้เปิดใช้งาน', 'ติ๊กเปิดใช้งานด้านล่าง แล้วกดบันทึกการเชื่อมต่อ OBS']
      : state.state === 'error' ? ['อ่านการตั้งค่าไม่ได้', 'กรอกข้อมูลใหม่ แล้วกดบันทึกการเชื่อมต่อ OBS']
      : state.reason === 'password' ? ['ยังเชื่อมต่อไม่ได้', 'OBS เปิดอยู่ แต่รหัสผ่านไม่ตรง']
      : state.reason === 'offline' ? ['ยังเชื่อมต่อไม่ได้', 'ไม่พบ OBS ตรวจว่าเปิด OBS และเปิด WebSocket แล้ว']
      : ['กำลังเชื่อมต่อ', ''];
    const kind = state.state === 'waiting' && !state.reason ? 'checking' : state.state;
    if (box.dataset.state !== kind) box.dataset.state = kind;
    // first-time steps, plus one line saying why this page opened when the Composer's "Add to OBS" button sent the owner here
    const help = root.querySelector('#obsWsHelp'), on = state.state === 'connected';
    if (help) {
      let asked = 0; try { asked = Number(localStorage.getItem('bp3_obs_add_wait')) || 0; if (on && asked) localStorage.removeItem('bp3_obs_add_wait'); } catch (_) {}
      help.style.display = on ? 'none' : 'block';
      help.querySelector('.obs-ws-need').style.display = Date.now() - asked < 600000 ? 'block' : 'none';
    }
    const b = box.querySelector('b'), span = box.querySelector('span');
    if (b.dataset.th !== title) { b.dataset.th = title; b.textContent = title; }
    if (span.dataset.th !== text) { span.dataset.th = text; span.toggleAttribute('data-i18n-skip', state.state === 'connected'); span.textContent = text; }
  }
  async function updateObsStatus() {
    try {
      const response = await fetch('/api/obs/status'); if (!response.ok) return;
      const state = await response.json();
      const status = document.getElementById('obsConnectionStatus');
      const label = {disabled:'ปิดใช้งาน', waiting:'รอเชื่อมต่อ', connected:'เชื่อมต่อแล้ว', error:'อ่านการตั้งค่าไม่ได้'};
      if (status) status.textContent = 'OBS WebSocket: ' + (label[state.state] || 'ยังไม่ได้ตรวจสอบ');
      const root = window._toolWindowNodes?.settings || document;
      const host = root.querySelector?.('#obsWsHost');
      if (host) showObsState(root, state);
      if (!obsInitialized && host) {
        showObsPassword(root, state.has_password);
        host.value=state.host;root.querySelector('#obsWsPort').value=state.port;root.querySelector('#obsWsEnabled').checked=state.enabled;
        obsInitialized=true;
      }
    } catch (_) {}
  }
  window.saveObsConnection = async function () {
    const doc = typeof getToolDocument === 'function' ? getToolDocument('settings') : document;
    const data={enabled:doc.getElementById('obsWsEnabled').checked,host:doc.getElementById('obsWsHost').value.trim(),port:Number(doc.getElementById('obsWsPort').value),password:typedObsPassword(doc),clear_password:doc.getElementById('obsWsClearPassword').checked};
    try {
      const response=await fetch('/api/obs/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
      const result=await response.json();if(!response.ok)throw Error(result.error || 'บันทึกไม่สำเร็จ');
      doc.getElementById('obsWsPassword').value='';doc.getElementById('obsWsClearPassword').checked=false;
      showObsPassword(doc, result.has_password);
      await updateObsStatus();for(const ms of [700,1500,2300])setTimeout(updateObsStatus,ms);BP3Dialog.alert('บันทึกการตั้งค่า OBS แล้ว',{win:doc.defaultView});
    } catch(error){BP3Dialog.alert(error.message || 'บันทึกการตั้งค่า OBS ไม่สำเร็จ',{win:doc.defaultView});}
  };
  updateObsStatus();setInterval(updateObsStatus,3000);
  window.testObsConnection = async function () {
    const doc = typeof getToolDocument === 'function' ? getToolDocument('settings') : document;
    const host = doc.getElementById('obsWsHost').value.trim();
    const port = Number(doc.getElementById('obsWsPort').value);
    const password = typedObsPassword(doc);
    if (!host || !Number.isInteger(port) || port < 1 || port > 65535) { BP3Dialog.alert('กรุณาตรวจสอบ IP และพอร์ต OBS',{win:doc.defaultView}); return; }
    try {
      const response = await fetch('/api/obs/test', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({host, port, password, clear_password:doc.getElementById('obsWsClearPassword').checked}) });
      const result = await response.json();
      BP3Dialog.alert(result.message || 'ทดสอบการเชื่อมต่อไม่สำเร็จ',{win:doc.defaultView});
      const status = document.getElementById('obsConnectionStatus');
      if (status && !obsInitialized) status.textContent = result.ok ? 'OBS WebSocket: ทดสอบเชื่อมต่อสำเร็จ' : 'OBS WebSocket: ทดสอบไม่สำเร็จ';
    } catch (_) { BP3Dialog.alert('ติดต่อโปรแกรมเพื่อทดสอบ OBS ไม่สำเร็จ',{win:doc.defaultView}); }
  };
  let clipHotkeyMessage = '';
  async function pollClipHotkey() {
    try {
      const response=await fetch('/api/clip-hotkey/status');if(!response.ok)return;
      const state=await response.json(),button=document.querySelector('.split-btn-main[onclick*=markClip]');
      if(button)button.title='มาร์กคลิป'+(state.active?' ('+state.shortcut.toUpperCase()+')':'');
      if(state.message && state.message!==clipHotkeyMessage){clipHotkeyMessage=state.message;const status=document.getElementById('clipMarkerStatus');if(status){status.textContent=state.message;status.title=state.message;}}
    } catch (_) {}
  }
  window.configureClipHotkey = async function () {
    try {
      const response=await fetch('/api/clip-hotkey/status');const state=await response.json();
      const shortcut=await BP3Dialog.prompt('ปุ่มลัดมาร์กคลิป เช่น f9 หรือ ctrl+shift+m (เว้นว่างเพื่อปิด)',state.shortcut || '');if(shortcut===null)return;
      const result=await fetch('/api/clip-hotkey',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({shortcut})});const data=await result.json();
      if(!result.ok)throw Error(data.error || 'ตั้งปุ่มลัดไม่สำเร็จ');await pollClipHotkey();BP3Dialog.alert(data.active?'ตั้งปุ่มลัดมาร์กคลิปแล้ว':'ปิดปุ่มลัดมาร์กคลิปแล้ว');
    } catch(error){BP3Dialog.alert(error.message || 'ตั้งปุ่มลัดไม่สำเร็จ');}
  };
  // Clip Marker is temporarily suspended; no hotkey status polling.
  window.clipMarkerAction = async function (action) {
    if (action === 'clear' && !await BP3Dialog.confirm('ล้างประวัติมาร์กคลิปทั้งหมดใช่ไหม?',{danger:true})) return;
    try {
      const response = await fetch('/api/clip-markers', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({action})});
      const result = await response.json();
      const status = document.getElementById('clipMarkerStatus');
      if (status) { status.textContent = result.message || ''; status.title = result.message || ''; }
      if (!result.ok) BP3Dialog.alert(result.message || 'ทำรายการไม่สำเร็จ');
    } catch (_) { BP3Dialog.alert('ติดต่อโปรแกรมไม่สำเร็จ'); }
  };
  window.markClip = () => window.clipMarkerAction('mark');
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', refresh);
  else refresh();
})();
