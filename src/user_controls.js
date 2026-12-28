/* Real viewer roster, profile blocking and CSV export. */

(()=>{

'use strict';

const read=(key,fallback)=>{try{return JSON.parse(localStorage.getItem(key)) ?? fallback;}catch{return fallback;}};

const rawRoster = read('bp3_user_roster', []);
const validPeople = Array.isArray(rawRoster)
  ? rawRoster.filter(p => p && (p.username || p.name)).map(p => {
      const u = String(p.username || p.name).trim();
      const plat = String(p.platform || 'Twitch').trim();
      return [plat.toLowerCase() + ':' + u.toLowerCase(), { ...p, username: u, platform: plat }];
    })
  : [];
const people = new Map(validPeople);

// Remove sample/test viewers left by the old "simulate activity" button (never real viewers).
(function purgeMockViewers(){
  const MOCK=new Set(['twitch:loyalsub','tiktok:somchaichatter','tiktok:tiktokliker','youtube:ytfan','tiktok:newfollower','youtube:superdonor','tiktok:giftsender','youtube:nutthapon','tiktok:nongbaitoei_tt','youtube:somchai gamer','tiktok:aomam_channel','youtube:bigfan_th','tiktok:korn_ch','twitch:viewervip','youtube:meng_host','twitch:nightbot','twitch:viewersecond','twitch:testviewer','twitch:alexgamer','twitch:kittenlover','twitch:prostreamer99','twitch:richwhale','twitch:speedrunnerth','twitch:newwatcher','youtube:somsak studio','youtube:animefanatic','youtube:gamingchannel','tiktok:ploy_charming','tiktok:megasupporter','tiktok:user123456','tiktok:tiktoklover','kick:kickchampion','promptpay:นายกิตติคุณ (ไม่ประสงค์ออกนาม)','truemoney:น้องมิว สายเปย์']);
  let removed=false;
  for(const [key,person] of [...people.entries()]){
    if(MOCK.has(key) && Number(person.count||0)<=3){people.delete(key);removed=true;}
  }
  if(removed){try{localStorage.setItem('bp3_user_roster',JSON.stringify([...people.values()]));}catch(_){}}
})();

const CHAT_RETENTION_MS=7*24*60*60*1000;

function pruneViewerChatHistory(now=Date.now()){

 let changed=false;

 for(const person of people.values()){

  if(!Array.isArray(person.history))continue;

  const retained=person.history.filter(item=>item?.event && item.event!=='message' || item?.time==null || !Number.isFinite(Number(item.time)) || Number(item.time)>=now-CHAT_RETENTION_MS);

  if(retained.length!==person.history.length){person.history=retained;changed=true;}

 }

 if(changed){try{localStorage.setItem('bp3_user_roster',JSON.stringify([...people.values()]));}catch{}}

}

window.pruneViewerChatHistory = pruneViewerChatHistory;

pruneViewerChatHistory();

// prune once at startup only (above); no hourly timer

window._blockedUsers=read('bp3_blocked_users',{});

const isBlocked=name=>Object.values(window.BP3Blacklist.classify({username:name}).rule).some(Boolean);

let query='',category='all',renderTimer=null,saveTimer=null;

const tool=()=>window._toolWindowNodes?.['user-manager'] || getToolDocument('user-manager').getElementById('win-user-manager');

function getActiveManagerRoots() {
 const roots = [];
 const mainWin = document.getElementById('win-user-manager');
 if (mainWin && mainWin.classList.contains('active') && !mainWin.classList.contains('minimized')) {
  roots.push(mainWin);
 }
 try {
  const popup = window._popoutWindows?.['user-manager'];
  if (popup && !popup.closed && popup.document) {
   const popWin = popup.document.getElementById('win-user-manager');
   if (popWin && !roots.includes(popWin)) roots.push(popWin);
  }
 } catch (_) {}
 try {
  const t = (typeof tool === 'function') ? tool() : null;
  // Only a manager that is actually on screen: rendering the hidden table on every chat message rebuilt a row
  // (with an avatar image) for every viewer ever seen. Opening the manager renders it (index.html openToolWindow).
  if (t && !roots.includes(t) && t.isConnected && t.getClientRects().length > 0) roots.push(t);
 } catch (_) {}
 return roots;
}

if (typeof BroadcastChannel !== 'undefined' && !window._userRosterChannel) {
 window._userRosterChannel = new BroadcastChannel('bp3_user_roster_channel');
 window._userRosterChannel.onmessage = (e) => {
  if (e?.data?.action === 'roster_updated' && Array.isArray(e.data.roster) && e.data.roster.length > 0) {
   let changed = false;
   for (const person of e.data.roster) {
    if (!person || !person.username) continue;
    const key = (person.platform || 'Twitch').toLowerCase() + ':' + person.username.toLowerCase();
    const existing = people.get(key);
    if (!existing || (person.lastSeen || 0) >= (existing.lastSeen || 0)) {
     people.set(key, person);
     changed = true;
    }
   }
   if (changed) {
    try{localStorage.setItem('bp3_user_roster',JSON.stringify([...people.values()]));}catch(_){}
    render();
   }
  }
 };
}

function writeRosterLocal(rosterList){
 try{localStorage.setItem('bp3_user_roster',JSON.stringify(rosterList));}catch{
  try{localStorage.setItem('bp3_user_roster',JSON.stringify(rosterList.map(person=>({...person,history:(person.history || []).slice(-1)}))));}catch{}
 }
}
// Viewers changed since the last delta save (chat messages, giveaway check-ins).
const dirtyKeys=new Set();
let localWriteTimer=null;
const ROSTER_LOCAL_MS=10000;
// Frequent save during chat: send ONLY the changed viewers to the backend and popouts (both merge per viewer),
// and rewrite the full localStorage copy at most every ROSTER_LOCAL_MS. Posting/cloning the whole roster (often
// MBs) every few seconds was the main reason the page's memory kept growing during a stream.
function saveDelta(){
 const delta=[...dirtyKeys].map(key=>people.get(key)).filter(Boolean);
 dirtyKeys.clear();
 if(!localWriteTimer)localWriteTimer=setTimeout(()=>{localWriteTimer=null;writeRosterLocal([...people.values()]);},ROSTER_LOCAL_MS);
 if(!delta.length)return;
 if(typeof fetch==='function'){
  fetch('/api/user-roster',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({roster:delta})}).then(r=>r.text()).catch(()=>{});
 }
 if(window._userRosterChannel){
  try{window._userRosterChannel.postMessage({action:'roster_updated',roster:delta});}catch(_){}
 }
}
const save=()=>{
 const rosterList = [...people.values()];
 if (!rosterList.length) return;
 dirtyKeys.clear();
 writeRosterLocal(rosterList);
 if(typeof fetch==='function'){
  fetch('/api/user-roster',{
   method:'POST',
   headers:{'Content-Type':'application/json'},
   body:JSON.stringify({roster:rosterList})
  }).then(r=>r.text()).catch(()=>{});
 }
 if (window._userRosterChannel) {
  try {
   window._userRosterChannel.postMessage({ action: 'roster_updated', roster: rosterList });
  } catch(_) {}
 }
};

async function syncRosterFromBackend(){
 try{
  const res = await fetch('/api/user-roster');
  if (res.ok) {
   const data = await res.json();
   const serverRoster = data.roster || data;
   let changed = false;
   if (Array.isArray(serverRoster) && serverRoster.length > 0) {
    for (const person of serverRoster) {
     if (!person || !person.username) continue;
     const key = (person.platform || 'Twitch').toLowerCase() + ':' + person.username.toLowerCase();
     const existing = people.get(key);
     if (!existing) {
      people.set(key, person);
      changed = true;
     } else {
      let personUpdated = false;
      const mergedCount = Math.max(Number(existing.count || 0), Number(person.count || 0));
      if (mergedCount !== existing.count) { existing.count = mergedCount; personUpdated = true; }
      const mergedJoin = Math.max(Number(existing.joinCount || 0), Number(person.joinCount || 0));
      if (mergedJoin !== existing.joinCount) { existing.joinCount = mergedJoin; personUpdated = true; }
      const mergedLastSeen = Math.max(Number(existing.lastSeen || 0), Number(person.lastSeen || 0));
      if (mergedLastSeen !== existing.lastSeen) { existing.lastSeen = mergedLastSeen; personUpdated = true; }
      if (!existing.avatar && person.avatar) { existing.avatar = person.avatar; personUpdated = true; }
      if (!existing.nickname && person.nickname) { existing.nickname = person.nickname; personUpdated = true; }
      if (!existing.isVip && person.isVip) { existing.isVip = true; personUpdated = true; }
      const hMap = new Map();
      for (const h of (existing.history || [])) {
       if (h && (h.text || h.time)) hMap.set(String(h.time)+':'+String(h.text), h);
      }
      for (const h of (person.history || [])) {
       if (h && (h.text || h.time)) hMap.set(String(h.time)+':'+String(h.text), h);
      }
      const newHistory = [...hMap.values()].sort((a,b) => (a.time || 0) - (b.time || 0)).slice(-250);
      if (newHistory.length !== (existing.history || []).length) {
       existing.history = newHistory;
       personUpdated = true;
      }
      if (personUpdated) changed = true;
     }
    }
   }
   if (changed || people.size > 0) {
    try{localStorage.setItem('bp3_user_roster',JSON.stringify([...people.values()]));}catch(_){}
    render();
    if (people.size > (Array.isArray(serverRoster) ? serverRoster.length : 0) || changed) {
     save();
    }
   }
  }
 }catch(err){
  console.warn('Could not sync user roster from backend:', err);
 }
}

if (typeof window !== 'undefined') {
  const flushRoster = () => {
    try {
      const list = [...people.values()];
      if (list.length > 0) {
        localStorage.setItem('bp3_user_roster', JSON.stringify(list));
        if (typeof navigator !== 'undefined' && navigator.sendBeacon) {
          const blob = new Blob([JSON.stringify({ roster: list })], { type: 'application/json' });
          navigator.sendBeacon('/api/user-roster', blob);
        }
      }
    } catch(_) {}
  };
  window.addEventListener('beforeunload', flushRoster);
  window.addEventListener('pagehide', flushRoster);
}
syncRosterFromBackend();

const cell=(doc,value)=>{const td=doc.createElement('td');td.textContent=String(value ?? '');return td;};

function render(){
 const roots = getActiveManagerRoots();
 if (!roots.length) return;
 const list=[...people.values()].sort((a,b)=>(b.lastSeen || 0)-(a.lastSeen || 0));
 const counts={
  all:list.length,
  vip:list.filter(person=>person.isVip).length,
  blocked:list.filter(person=>isBlocked(person.username)).length,
  active:list.filter(person=>(Date.now()-(person.lastSeen || 0))<5*60*1000).length
 };

 for (const root of roots) {
  const doc = root.ownerDocument, body = root.querySelector('#userRosterBody');
  if (!body) continue;
  body.replaceChildren();

  const matches = list.filter(person => {
   const blocked = isBlocked(person.username);
   const text = [person.username, getEffectiveAuthorName(person.username, person.platform), person.platform].join(' ').toLowerCase();
   return text.includes(query) && (category==='blocked'?blocked:category==='vip'?person.isVip:category==='active'?(Date.now()-(person.lastSeen || 0))<5*60*1000:true);
  });

  const fragment = doc.createDocumentFragment();
  for (const person of matches) {
   const row = doc.createElement('tr');
   row.className = 'user-row';
   row.dataset.name = person.username.toLowerCase();
   row.dataset.vip = String(!!person.isVip);

   const name = cell(doc, '');
   name.style.cursor = 'pointer';
   const wrap = doc.createElement('div');
   wrap.style.display = 'flex';
   wrap.style.alignItems = 'center';
   wrap.style.gap = '8px';
   if (isBlocked(person.username)) {
    const bi = doc.createElement('span');
    bi.title = 'ถูกบล็อก';
    bi.style.cssText = 'color:#ef4444;display:inline-flex;flex-shrink:0;font-size:16px;';
    bi.innerHTML = '<svg class="lci" aria-hidden="true"><use href="#lci-user-round-x"/></svg>';
    wrap.append(bi);
   }
   if (person.avatar) {
    const img = doc.createElement('img');
    img.src = person.avatar;
    img.style.width = '24px';
    img.style.height = '24px';
    img.style.borderRadius = '50%';
    img.style.objectFit = 'cover';
    img.onerror = () => { img.style.display = 'none'; };
    wrap.append(img);
   }
   const strong = doc.createElement('strong');
   strong.textContent = person.username;
   strong.style.color = person.isVip ? '#f87171' : '#f2f3f5';
   wrap.append(strong);
   name.append(wrap);
   name.onclick = () => openAuthorModal(person.username, person.platform, person.avatar, getEffectiveAuthorName(person.username, person.platform), person.isVip);

   const effNick = getEffectiveAuthorName(person.username, person.platform);
   const nickname = cell(doc, (effNick && effNick !== person.username) ? effNick : '-');
   nickname.style.color = '#38bdf8';
   nickname.style.cursor = 'pointer';
   nickname.onclick = () => editUserNickname(person.username, person.platform);

   const blocked = isBlocked(person.username);
   const statusCell = cell(doc, blocked ? 'ถูกบล็อก' : person.isVip ? 'VIP' : 'คนดูทั่วไป');
   if (blocked) statusCell.style.color = '#ef4444';
   else if (person.isVip) statusCell.style.color = '#eab308';
   else statusCell.style.color = '#94a3b8';

   const lastSeenStr = person.lastSeen ? new Date(person.lastSeen).toLocaleDateString('th-TH', { day: 'numeric', month: 'short', year: 'numeric' }) : '-';   // date only here; the profile shows date and time

   row.append(name, nickname, cell(doc, person.platform || 'Twitch'), cell(doc, person.count || 1), statusCell, cell(doc, lastSeenStr));

   const action = doc.createElement('button');
   action.className = 'btn-topbar-action';
   action.textContent = 'โปรไฟล์';
   action.onclick = name.onclick;
   const actions = cell(doc, '');
   actions.append(action);
   row.append(actions);
   fragment.append(row);
  }
  body.append(fragment);

  for (const [cat, id, label] of [['all','btnFilterAll','ทั้งหมด'],['vip','btnFilterVip','🌟 ผู้สนับสนุน'],['blocked','btnFilterBlocked','🛑 ถูกบล็อก'],['active','btnFilterActive','🟢 ล่าสุด']]) {
   const button = root.querySelector('#' + id);
   if (button) button.textContent = label + ' (' + counts[cat] + ')';
  }

  root.querySelectorAll('.win-tabs .win-tab-btn').forEach(button => button.classList.remove('active'));
  root.querySelector('#' + ({all:'btnFilterAll',vip:'btnFilterVip',blocked:'btnFilterBlocked',active:'btnFilterActive'}[category] || 'btnFilterAll'))?.classList.add('active');
 }
}

// Roster persistence is throttled: the whole roster is serialised (localStorage + backend + popouts) at most once
// per ROSTER_SAVE_MS. A busy chat used to postpone it forever and paid a full serialisation per message instead.
const ROSTER_SAVE_MS=2000;
function schedule(){
 if(!saveTimer)saveTimer=setTimeout(()=>{saveTimer=null;saveDelta();},ROSTER_SAVE_MS);
 if(renderTimer)return;
 renderTimer=setTimeout(()=>{
  renderTimer=null;
  render();
 },150);
}

window.BP3RegisterUserToRoster = function(msg){
  if (!msg || typeof msg !== 'object') return;

  // STRICT GUARD: Only genuine live viewers from real live broadcasts are recorded!
  // Any demo, mockup, simulated, test buttons, preview, sample, or local program host message is strictly forbidden!
  if (
    msg.demo || msg.is_demo || msg.test || msg.is_test ||
    msg.mock || msg.is_mock || msg.simulated || msg.is_simulated ||
    msg.sample || msg.is_sample || msg.preview || msg.sent_from_program ||
    msg.is_self || msg.extra?.is_test || msg.extra?.demo || msg.extra?.simulated
  ) {
    return;
  }

  const rawUsername = String(msg.username || '').trim();
  if (!rawUsername) return;

  const reservedNames = ['คุณ', 'HOST', 'Host', 'host', 'ระบบ', 'System', 'system', 'BOT', 'Bot', 'bot'];
  if (reservedNames.includes(rawUsername) || rawUsername.startsWith('[DEMO]')) return;

  const platform=String(msg.platform || 'Twitch'),key=platform.toLowerCase()+':'+msg.username.toLowerCase();

  const previous=people.get(key);

  const extra=msg.extra || {};

  const isEvent=Boolean(msg.event && msg.event!=='message');

  let eventsList=[...(previous?.events || [])];

  if(isEvent){
    // Platform readers keep the structured numbers in extra.detail (months, count, viewers, amount_display, is_gifter, recipient).
    const d=(extra.detail && typeof extra.detail==='object') ? extra.detail : ((msg.event_details && typeof msg.event_details==='object') ? msg.event_details : {});
    const ev=String(msg.event).toLowerCase();
    const plat=platform.toLowerCase();
    const isGift=ev==='subgift';
    const received=isGift && (d.is_gifter===false || extra.is_gifter===false);
    const evRecord={
      event:received ? 'subgift_received' : msg.event,
      platform:plat,
      amount:msg.amount!=null ? msg.amount : extra.amount,
      amountText:d.amount_display || ((ev==='superchat' || ev==='supersticker') ? (msg.system_text || '') : ''),
      currency:msg.currency || d.currency || extra.currency,
      gift_name:msg.gift_name || extra.gift_name,
      count:isGift && !received ? Math.max(1, Number(d.count || msg.gift_count || msg.count || extra.gift_count || extra.count || msg.amount) || 1) : (msg.gift_count || msg.count || extra.gift_count || extra.count),
      months:d.months || d.cumulative_months || msg.months || extra.months,
      viewers:d.viewers || msg.viewers || extra.viewers,
      recipients:isGift && !received ? [].concat(d.recipients || (d.recipient ? [d.recipient] : [])).filter(Boolean).slice(0,50) : undefined,
      gifter:received ? (d.gifter || '') : undefined,
      details:typeof (msg.event_details || extra.event_details)==='string' ? (msg.event_details || extra.event_details) : undefined,
      // gift notices only carry the reader's own wording, never a viewer message
      text:isGift ? '' : String(msg.text || '').trim(),
      time:Date.now()
    };
    const last=eventsList[eventsList.length-1];
    if(isGift && !received && last && last.event==='subgift' && Date.now()-last.time<15000){
      // Twitch sends one notice per gifted sub: a burst from the same gifter becomes ONE record with the total.
      last.count=(Number(last.count)||1)+evRecord.count;
      last.recipients=[...(last.recipients||[]),...(evRecord.recipients||[])].slice(0,50);
      last.time=evRecord.time;
    } else {
      eventsList.push(evRecord);
    }
    if (eventsList.length > 100) eventsList = eventsList.slice(-100);
    // Twitch names the recipient on the gifter's notice: note it on the recipient's profile too (only for viewers we already know).
    if(isGift && !received && d.recipient){
      const rKey=plat+':'+String(d.recipient).toLowerCase(), r=people.get(rKey);
      if(r && rKey!==key){
        const rEvents=[...(r.events||[]),{event:'subgift_received',platform:plat,gifter:msg.username,text:'',time:Date.now()}].slice(-100);
        people.set(rKey,{...r,events:rEvents}); dirtyKeys.add(rKey);
      }
    }
  }

  const historyList=[...(previous?.history || []),{

    text:window.BP3ChatContent.historyText(msg),

    event:msg.event || 'message',

    amount:msg.amount!=null ? msg.amount : extra.amount,

    time:Date.now()

  }].slice(-250);



  dirtyKeys.add(key);
  people.set(key,{

    username:msg.username,

    platform,

    avatar:msg.avatar || previous?.avatar || '',

    isVip:previous?.isVip || !!msg.isVip,

    count:(previous?.count || 0)+1,

    lastSeen:Date.now(),

    joinCount:previous?.joinCount || 0,

    events:eventsList,

    history:historyList

  });

  // Saved by schedule() (at most every ROSTER_SAVE_MS) instead of serialising the whole roster on every message.
  schedule();

};

function renderBlockedSettings(){

 const doc=getToolDocument('settings'),body=doc.getElementById('blockedViewerList');if(!body)return;

 body.replaceChildren();

 const botNames=new Set(window.BP3Blacklist.botNames());

 const names=[...new Set([...Object.keys(window._blockedUsers).filter(name=>window._blockedUsers[name]),...botNames])].sort((a,b)=>a.localeCompare(b));

 for(const name of names){

  const row=doc.createElement('tr');row.append(cell(doc,name));

  for(const [field,label] of [['tts','TTS'],['overlay','Overlay'],['replie','คำสั่งแชท'],['all','ทุกส่วน']]){

   const td=cell(doc,''),checkbox=doc.createElement('input');checkbox.type='checkbox';checkbox.setAttribute('aria-label','บล็อก '+label+' '+name);checkbox.checked=window.BP3Blacklist.classify({username:name}).rule[field];

   checkbox.addEventListener('change',()=>{const rule={...window.BP3Blacklist.classify({username:name}).rule};rule[field]=checkbox.checked;window._blockedUsers[name]=rule;localStorage.setItem('bp3_blocked_users',JSON.stringify(window._blockedUsers));window.BP3SyncBotBlocklist?.();window.BP3PruneBlockedSpeech?.();render();});td.append(checkbox);row.append(td);

  }

  const action=cell(doc,''),button=doc.createElement('button');button.className='btn-topbar-action';button.textContent=botNames.has(name)?'คืนค่าเริ่มต้น':'ปลดบล็อก';button.onclick=()=>{delete window._blockedUsers[name];localStorage.setItem('bp3_blocked_users',JSON.stringify(window._blockedUsers));window.BP3SyncBotBlocklist?.();window.BP3PruneBlockedSpeech?.();renderBlockedSettings();render();};action.append(button);row.append(action);body.append(row);

 }

}

window.BP3RefreshBlockedSettings=renderBlockedSettings;
// Settings opens as its own window: a block/unblock made there takes effect here at once (the main window reads chat aloud)
window.addEventListener('storage',e=>{if(e.key!=='bp3_blocked_users')return;window._blockedUsers=read('bp3_blocked_users',{});window.BP3SyncBotBlocklist?.();window.BP3PruneBlockedSpeech?.();renderBlockedSettings();render();});

window.blockViewerFromSettings=function(){

 const doc=getToolDocument('settings'),field=doc.getElementById('blockedViewerName'),name=String(field?.value || '').trim().toLowerCase();

 if(!name){BP3Dialog.alert('กรุณาพิมพ์ชื่อคนดูที่ต้องการบล็อก',{win:doc.defaultView});return;}

 window._blockedUsers[name]=true;localStorage.setItem('bp3_blocked_users',JSON.stringify(window._blockedUsers));window.BP3SyncBotBlocklist?.();window.BP3PruneBlockedSpeech?.();field.value='';renderBlockedSettings();render();

};

window.registerUserToRoster = window.BP3RegisterUserToRoster;

window.BP3FilterUserRoster = value => { query = String(value || '').toLowerCase().trim(); render(); };
window.filterUserRoster = window.BP3FilterUserRoster;

window.BP3FilterUserCategory = value => { category = value; render(); };
window.filterUserCategory = window.BP3FilterUserCategory;

window.BP3RenderUserRoster = render;
window.BP3GetRosterPerson = key => { const p = people.get(key); return p ? JSON.parse(JSON.stringify(p)) : null; };
window.BP3SyncRosterFromBackend = syncRosterFromBackend;

window.blockUserFromProfile=function(){
 const name=window._activeUserRecord?.username || (typeof _activeUserRecord !== 'undefined' ? _activeUserRecord?.username : null);
 if(!name)return;
 if(typeof window.openBlockUserModal === 'function'){
   window.openBlockUserModal(name);
 } else if(window.opener && typeof window.opener.openBlockUserModal === 'function'){
   window.opener.openBlockUserModal(name);
 } else if(window.parent && typeof window.parent.openBlockUserModal === 'function'){
   window.parent.openBlockUserModal(name);
 }
};



window.exportUserRosterCsv=function(){

 const rows=[['ชื่อผู้ชม','ชื่อเรียก','แพลตฟอร์ม','จำนวนข้อความ','สถานะ','ใช้งานล่าสุด'],...[...people.values()].map(person=>[person.username,getEffectiveAuthorName(person.username,person.platform),person.platform,person.count,isBlocked(person.username)?'บล็อก':person.isVip?'VIP':'คนดูทั่วไป',new Date(person.lastSeen).toLocaleString()])];

 const csv='\ufeff'+rows.map(row=>row.map(value=>'"'+String(value ?? '').replace(/^(?=[=+\-\t\r]|@.*\()(?![+-]?[\d.,]+$)/,"'").replace(/"/g,'""')+'"').join(',')).join('\r\n');const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));

 const doc=getToolDocument('user-manager'),link=doc.createElement('a');link.href=url;link.download='viewers-'+Date.now()+'.csv';doc.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);

};

window.exportUserChatHistory = function(targetUsername, targetPlatform) {

  const username = targetUsername || _activeUserRecord?.username;

  const platform = targetPlatform || _activeUserRecord?.platform || 'Twitch';

  if (!username) {

    if (window.showToast) showToast('⚠️ ไม่พบข้อมูลคนดูที่ต้องการส่งออก');

    return;

  }



  const key = String(platform).toLowerCase() + ':' + String(username).toLowerCase();

  const person = people.get(key) || [...people.values()].find(p => p.username.toLowerCase() === username.toLowerCase());

  const effectiveName = getEffectiveAuthorName(username, platform);



  const history = person?.history || [];

  const events = person?.events || [];



  if (history.length === 0 && events.length === 0) {

    if (window.showToast) showToast(`ℹ️ ไม่พบประวัติข้อความแชทของ ${effectiveName || username}`);

    return;

  }



  // Combine chat messages and events chronologically

  const allLogs = [];

  history.forEach(item => {

    allLogs.push({

      time: item.time || Date.now(),

      type: 'CHAT',

      content: item.text || ''

    });

  });



  events.forEach(item => {

    const detailParts = [

      item.event,

      item.amount ? `ยอด: ${item.amount}` : '',

      item.gift_name ? `ของขวัญ: ${item.gift_name}${item.count ? ' x' + item.count : ''}` : '',

      item.months ? `${item.months} เดือน` : '',

      item.viewers ? `${item.viewers} ผู้ชม` : '',

      item.details ? `รายละเอียด: ${item.details}` : '',

      item.text ? `ข้อความ: "${item.text}"` : ''

    ].filter(Boolean).join(' | ');

    allLogs.push({

      time: item.time || Date.now(),

      type: 'EVENT',

      content: detailParts

    });

  });



  allLogs.sort((a, b) => a.time - b.time);



  let fileContent = `====================================================\r\n`;

  fileContent += `ประวัติข้อความแชทและกิจกรรม: ${username} (${effectiveName})\r\n`;

  fileContent += `แพลตฟอร์ม: ${platform}\r\n`;

  fileContent += `ข้อความทั้งหมด: ${person?.count || history.length} ข้อความ\r\n`;

  fileContent += `กิจกรรมทั้งหมด: ${events.length} กิจกรรม\r\n`;

  fileContent += `วันที่ส่งออกข้อมูล: ${new Date().toLocaleString('th-TH')}\r\n`;

  fileContent += `====================================================\r\n\r\n`;



  allLogs.forEach(entry => {

    const timeStr = new Date(entry.time).toLocaleString('th-TH');

    fileContent += `[${timeStr}] [${entry.type}] ${entry.content}\r\n`;

  });



  const blob = new Blob([fileContent], { type: 'text/plain;charset=utf-8' });

  const url = URL.createObjectURL(blob);

  const doc = getToolDocument('author-profile') || document;

  const a = doc.createElement('a');

  const safeName = username.replace(/[^a-zA-Z0-9_\u0E00-\u0E7F-]/g, '_');

  a.href = url;

  a.download = `chat_${safeName}_${Date.now()}.txt`;

  doc.body.appendChild(a);

  a.click();

  a.remove();

  setTimeout(() => URL.revokeObjectURL(url), 1000);



  if (window.showToast) {

    showToast(`📥 ส่งออกประวัติแชทของ ${effectiveName || username} เรียบร้อยแล้ว`);

  }

};



try {

  if (!window._authorProfileChannel) {

    window._authorProfileChannel = new BroadcastChannel('bp3_author_profile_sync');

  }

  window._authorProfileChannel.onmessage = (e) => {

    if (e.data && e.data.action === 'openAuthor' && e.data.payload) {

      const p = e.data.payload;

      if (typeof window.openAuthorModal === 'function') {

        window._isHandlingProfileSync = true;

        try {

          window.openAuthorModal(p.username, p.platform, p.avatarUrl, p.nickname, p.isVip);

        } finally {

          window._isHandlingProfileSync = false;
        }
      }
    } else if (e.data && e.data.action === 'avatarChanged') {
      const { username, avatarUrl } = e.data;
      if (window._customUserAvatars) {
        window._customUserAvatars[username] = avatarUrl;
      }
      if (typeof window.syncChatRowAvatars === 'function') {
        window.syncChatRowAvatars(username, avatarUrl);
      }
      if (window._activeUserRecord && window._activeUserRecord.username?.toLowerCase() === username?.toLowerCase()) {
        window._activeUserRecord.avatar = avatarUrl;
        const img = (typeof getToolDocument === 'function' ? getToolDocument('author-profile') : document)?.getElementById('profAvatarImg');
        if (img) img.src = avatarUrl;
      }
    }

  };

} catch (_) {}



window.syncAuthorProfile = function() {
  try {
    const raw = localStorage.getItem('bp3_active_author_profile');
    if (raw) {
      const p = JSON.parse(raw);
      if (p.username && typeof window.openAuthorModal === 'function') {
        window.openAuthorModal(p.username, p.platform, p.avatarUrl, p.nickname, p.isVip);
      }
    }
  } catch (_) {}
};

const profile=window.openAuthorModal;

window.openAuthorModal=function(username,platform,avatar,nickname,isVip){

 try {

   localStorage.setItem('bp3_active_author_profile', JSON.stringify({ username, platform: platform || 'Twitch', avatarUrl: avatar, nickname, isVip: !!isVip }));

   if (!window._isHandlingProfileSync) {

     window._authorProfileChannel?.postMessage({ action: 'openAuthor', payload: { username, platform: platform || 'Twitch', avatarUrl: avatar, nickname, isVip: !!isVip } });

   }

 } catch (_) {}

 window.pruneViewerChatHistory = pruneViewerChatHistory;

 // (removed) prune only runs once at startup

 const rosterKey=String(platform || 'Twitch').toLowerCase()+':'+String(username).toLowerCase();
 // this window's copy of the roster can be up to ~12 s old (saved to storage in batches): take the freshest record from the windows that opened it
 let person=people.get(rosterKey);
 try{for(let w=window.opener,i=0;w && i<3;w=w.opener,i++){const other=w.BP3GetRosterPerson?.(rosterKey);if(other && (!person || (other.lastSeen||0)>(person.lastSeen||0) || (other.count||0)>(person.count||0))){person=other;people.set(rosterKey,{...other});}}}catch(_){}



 profile(username,platform,avatar,nickname,person?.isVip ?? isVip);



 // Layering: If User Manager is running in a popout window, mount author-profile directly inside userMgrPop!

 const userMgrPop = window._popoutWindows?.['user-manager'];

 if (userMgrPop && !userMgrPop.closed) {

   if (window.mountAuthorProfileInPopout) {

     window.mountAuthorProfileInPopout(userMgrPop);

   }

 } else {

   const mainWin = document.getElementById('win-author-profile');

   if (mainWin) {

     window.highestZ = Math.max(window.highestZ || 500, 2500) + 100;

     mainWin.style.zIndex = window.highestZ;

   }

 }



 setTimeout(()=>{

  if(_activeUserRecord.username!==username)return;

  const doc=getToolDocument('author-profile');

  const set=(id,text)=>{const element=doc.getElementById(id);if(element)element.textContent=text;};

  set('profMsgCount',(person?.count || 0)+' ข้อความ');

  set('profGwCount',(person?.joinCount || 0)+' ครั้ง');

  set('profLastSeen',person?.lastSeen?new Date(person.lastSeen).toLocaleString('th-TH',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})+' น.':'ยังไม่มีข้อมูล');



  // Tab 1: Chat History

  const pane1 = doc.getElementById('paneProfTab1');

  if (pane1) {

    pane1.replaceChildren();

    const chats = (person?.history || []).filter(item => !item.event || item.event === 'message');

    if (chats.length === 0) {

      const empty = doc.createElement('div');

      empty.style.cssText = 'text-align:center; padding:20px; color:var(--dc-text-dim); font-size:12px;';

      empty.textContent = 'ยังไม่มีประวัติแชท';

      pane1.append(empty);

    } else {

      for (const item of chats) {

        const row = doc.createElement('div');

        row.style.cssText = 'background:#1e1f22; padding:8px 12px; border-radius:6px; font-size:12px; border:1px solid rgba(255,255,255,0.04);';

        const t = doc.createElement('div');

        t.style.cssText = 'font-size:10.5px; color:var(--dc-text-dim); margin-bottom:2px;';

        t.textContent = new Date(item.time).toLocaleTimeString('th-TH') + ' • ' + (person?.platform || 'Live');

        const c = doc.createElement('div');

        c.style.cssText = 'color:#e2e8f0; word-break:break-word;';

        c.textContent = item.text || '';

        row.append(t, c);

        pane1.append(row);

      }

    }

  }



  // Tab 2: Events History (PERMANENT - จดจำตลอด ห้ามลบ)

  const pane2 = doc.getElementById('paneProfTab2');

  if (pane2) {

    pane2.replaceChildren();

    const eventLabels = {

      bits: 'เชียร์ Bits', cheer: 'เชียร์ Bits', sub: 'สมัครสมาชิก', resub: 'ต่ออายุสมาชิก',

      subgift: 'มอบสมาชิกให้ผู้อื่น', gift: 'ส่งของขวัญ', superchat: 'ส่ง Super Chat',

      super_chat: 'ส่ง Super Chat', supersticker: 'ส่ง Super Sticker', member: 'สมัครสมาชิกช่อง',

      membership: 'สมัครสมาชิกช่อง', follow: 'กดติดตาม', like: 'กดถูกใจไลฟ์',

      share: 'แชร์ไลฟ์สด', raid: 'Raid เข้ามาที่ช่อง', donation: 'โดเนท', donate: 'โดเนท',

      tip: 'ส่งทิปโดเนท', stars: 'ส่งดาว', giveaway_winner: 'ชนะ Giveaway', subgift_received: 'ได้รับซับของขวัญ', balloon: 'ส่งบอลลูน', adballoon: 'ส่งแอดบอลลูน'

    };

    const eventIcons = {

      bits: '💎', cheer: '💎', sub: '👑', resub: '👑', subgift: '🎁', gift: '🎁',

      superchat: '💰', super_chat: '💰', supersticker: '✨', member: '👑', membership: '👑',

      follow: '⭐', like: '❤️', share: '📢', raid: '🚀', donation: '💵', donate: '💵',

      tip: '💵', stars: '⭐', giveaway_winner: '🎉', subgift_received: '🎁', balloon: '🎈', adballoon: '🎈'

    };



    const userEvents = [...(person?.events || [])].sort((a, b) => b.time - a.time);

    if (userEvents.length === 0) {

      const empty = doc.createElement('div');

      empty.style.cssText = 'text-align:center; padding:20px; color:var(--dc-text-dim); font-size:12px;';

      empty.textContent = 'ยังไม่มีประวัติกิจกรรม (เช่น โดเนท, ซับ, บิต, ของขวัญ, ติดตาม)';

      pane2.append(empty);

    } else {

      for (const item of userEvents) {

        const evKey = String(item.event || '').toLowerCase();

        const row = doc.createElement('div');

        row.style.cssText = 'background:#1e1f22; padding:8px 12px; border-radius:6px; font-size:12px; border:1px solid rgba(255,255,255,0.04); display:flex; flex-direction:column; gap:3px;';



        const topRow = doc.createElement('div');

        topRow.style.cssText = 'display:flex; align-items:center; justify-content:space-between; gap:6px;';



        const labelBox = doc.createElement('div');

        labelBox.style.cssText = 'font-weight:700; color:#38bdf8; display:flex; align-items:center; gap:5px;';

        const icon = eventIcons[evKey] || '⚡';

        const labelText = eventLabels[evKey] || item.event;

        labelBox.innerHTML = `<span>${icon}</span> <span></span>`; labelBox.lastElementChild.textContent = labelText;



        const evPlat = String(item.platform || person?.platform || '').toLowerCase();
        if (evKey === 'bits' && evPlat === 'kick') labelBox.lastElementChild.textContent = 'ส่ง KICKs';
        if ((evKey === 'donation' || evKey === 'donate') && (evPlat === 'easydonate' || evPlat === 'hiwdo')) labelBox.lastElementChild.textContent = `โดเนทผ่าน ${evPlat === 'hiwdo' ? 'Hiwdo' : 'EasyDonate'}`;
        let amtStr = '';
        if (item.amountText) amtStr = String(item.amountText);
        else if (evKey === 'bits' || evKey === 'cheer') amtStr = item.amount ? `${Number(item.amount).toLocaleString()} ${evPlat === 'kick' ? 'KICKs' : 'Bits'}` : '';
        else if (evKey === 'subgift') amtStr = `${item.count || 1} ซับ`;
        else if (evKey === 'balloon' || evKey === 'adballoon') amtStr = `${Number(item.count || item.amount || 0).toLocaleString()} ลูก`;
        else if (evKey === 'subgift_received') amtStr = item.gifter ? `จาก ${item.gifter}` : '';
        else if (evKey === 'raid') amtStr = (item.viewers || item.amount) ? `${item.viewers || item.amount} ผู้ชม` : '';
        else if (['sub', 'resub', 'member', 'membership'].includes(evKey)) amtStr = Number(item.months) > 1 ? `ครบ ${item.months} เดือน` : '';
        else if (item.amount) amtStr = item.currency ? `${item.amount} ${item.currency}` : String(item.amount);
        else if (item.gift_name) amtStr = `${item.gift_name}${item.count ? ' x' + item.count : ''}`;
        else if (item.months) amtStr = `${item.months} เดือน`;
        else if (item.viewers) amtStr = `${item.viewers} ผู้ชม`;
        else if (typeof item.details === 'string') amtStr = item.details;

        if (amtStr) {
          const badge = doc.createElement('span');
          badge.style.cssText = 'background:rgba(234,179,8,0.16); color:#facc15; border:1px solid rgba(234,179,8,0.3); padding:1px 6px; border-radius:4px; font-size:11px; margin-left:4px;';
          badge.textContent = amtStr;
          labelBox.append(' ', badge);
        }



        const timeSpan = doc.createElement('div');

        timeSpan.style.cssText = 'font-size:10.5px; color:var(--dc-text-dim);';

        timeSpan.textContent = new Date(item.time).toLocaleString('th-TH');



        topRow.append(labelBox, timeSpan);

        row.append(topRow);



        if (item.text) {

          const msgDiv = doc.createElement('div');

          msgDiv.style.cssText = 'color:#cbd5e1; font-style:italic; font-size:11.5px; margin-top:2px;';

          msgDiv.textContent = `"${item.text}"`;

          row.append(msgDiv);

        }

        pane2.append(row);

      }

    }

  }



  // Tab 3: Notes

  const key=String(username).toLowerCase(),notes=read('bp3_user_notes',{}),pane=doc.getElementById('paneProfTab3'),field=pane?.querySelector('textarea');

  if(field){

    field.value=notes[key] || '';

    const button=doc.querySelector('.floating-footer-right .primary');

    if(button){

      button.id='btnSaveUserNotes';

      button.onclick=()=>{

        const current=read('bp3_user_notes',{});

        current[key]=field.value;

        localStorage.setItem('bp3_user_notes',JSON.stringify(current));

        showToast('บันทึกโน้ตแล้ว');

        closeToolWindow('author-profile');

      };

    }

  }



  const block=doc.querySelector('[onclick="blockUserFromProfile()"]');

  if(block)block.textContent='🛑 ตั้งค่าการบล็อก';



  const expBtn = doc.getElementById('btnExportUserChat');

  if (expBtn) {

    expBtn.onclick = () => window.exportUserChatHistory(username, platform);

  }

 },60);

};

const entry=window.checkRealGwEntry;window.checkRealGwEntry=function(msg,name){

 const find=()=>window._gwParticipants.find(person=>person && String(person.username||'').toLowerCase()===String(name).toLowerCase() && String(person.platform || 'Twitch').toLowerCase()===String(msg?.platform || 'Twitch').toLowerCase());

 const previous=find();const before=previous?(previous.checkins || [1]).length:0;entry(msg,name);const after=find();

 if(after && (after.checkins || [1]).length>before){const person=people.get(String(msg.platform || 'Twitch').toLowerCase()+':'+String(msg.username || name).toLowerCase());if(person){person.joinCount=(person.joinCount || 0)+1;dirtyKeys.add(String(person.platform || 'Twitch').toLowerCase()+':'+String(person.username || '').toLowerCase());schedule();}}

};

const open=window.openToolWindow;window.openToolWindow=function(name, section){const fn=open || window.openToolWindowBase;const win=document.getElementById(`win-${name}`);if(fn)fn(name, section);else if(win){win.classList.add('active');win.classList.remove('minimized');if(name==='settings' && section && typeof switchSettingsSection==='function')switchSettingsSection(section);}if(name==='user-manager')setTimeout(()=>{render();const root=tool();const exportButton=root && [...root.querySelectorAll('button')].find(button=>button.textContent.includes('Export CSV'));if(exportButton){exportButton.id='btnUserRosterExport';exportButton.onclick=exportUserRosterCsv;}},100);};

const vip=window.toggleUserVip;window.toggleUserVip=function(){vip();for(const person of people.values())if(_activeUserRecord?.username && String(person.username||'').toLowerCase()===String(_activeUserRecord.username).toLowerCase() && String(person.platform||'Twitch').trim().toLowerCase()===String(_activeUserRecord.platform||'Twitch').trim().toLowerCase())person.isVip=_activeUserRecord.isVip;/* VIP is per platform: the same name elsewhere can be someone else */save();render();};

const nickname=window.editUserNickname;window.editUserNickname=async function(name){await nickname(name);render();};

function init(){render();renderBlockedSettings();const root=tool();const button=root && [...root.querySelectorAll('button')].find(button=>button.textContent.includes('Export CSV'));if(button){button.id='btnUserRosterExport';button.onclick=exportUserRosterCsv;}}

window.addEventListener('pagehide',save);

if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();

})();




// EasyDonate / Hiwdo donations and Streamlabs follows come from the backend (not from a chat reader): save each one to the donor's User Manager entry.
// Only the main window records them, so pop-out windows never add the same donation twice.
(() => {
  let isMain = true;
  try { isMain = !new URLSearchParams(location.search).get('popout') && !/overlay|composer\.html|dock\.html/.test(location.pathname); } catch (_) {}
  if (!isMain) return;
  const seen = new Set();
  // A donation in the live chat: the same short event row as chat events (bits, Super Chat...). Not read aloud here:
  // the donation alert already reads it.
  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  function donationChatRow(svc, p, test) {
    const list = document.getElementById('chatList');
    if (!list || typeof window.appendLiveChatRow !== 'function') return;
    const key = svc.toLowerCase(), amount = String(p.amountText || (p.amount != null ? '฿' + p.amount : '')).trim();
    const row = document.createElement('div');
    row.className = 'chat-row chat-event-item chat-donation-item';
    row.dataset.messageId = String(p.id || ''); row.dataset.username = String(p.username || ''); row.dataset.platform = svc;
    if (test) row.dataset.test = '1';
    row.style.cssText = 'padding:3px 10px; margin:2px 0; display:flex; flex-wrap:wrap; align-items:center; gap:2px 6px; font-size:11px; color:var(--dc-text-muted,#94a3b8); background:rgba(255,255,255,0.02); border-radius:6px; min-height:24px; border-left:2px solid ' + (key === 'hiwdo' ? 'rgba(255,77,109,0.6)' : 'rgba(245,179,1,0.6)') + ';';
    const time = new Date().toLocaleTimeString('th-TH', { hour: '2-digit', minute: '2-digit' });
    const msg = String(p.text || '').trim();
    row.innerHTML = `
      <span style="font-size:12px; display:inline-flex; align-items:center;">💵</span>
      <img src="./assets/${key}.svg" alt="${svc}" title="${svc}" style="width:12px; height:12px; border-radius:50%;" onerror="this.style.display='none'">
      <span style="display:inline-flex; align-items:center; gap:4px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; min-width:0;">
        <strong class="chat-event-username" style="color:#cbd5e1; font-weight:500; cursor:${test ? 'default' : 'pointer'};">${esc(p.username)}</strong>
        <span class="chat-event-action" style="color:#94a3b8;">${esc(`โดเนท ${amount} ผ่าน ${svc}`)}</span>
        ${test ? `<span class="chat-event-test" style="font-size:10px; padding:0 5px; border-radius:4px; background:rgba(148,163,184,0.18); color:#cbd5e1;">${esc('ทดสอบ')}</span>` : ''}
      </span>
      <span class="chat-timestamp" style="margin-left:auto; font-size:10px; color:#64748b; white-space:nowrap;">${time}</span>
      ${msg ? `<div class="chat-event-msg" style="flex-basis:100%; padding:1px 0 2px 38px; color:#e2e8f0; font-size:12.5px; line-height:1.4; white-space:normal; overflow-wrap:anywhere;">${esc(msg)}</div>` : ''}`;
    if (!test) row.querySelector('.chat-event-username')?.addEventListener('click', () => window.openAuthorModal?.(String(p.username), svc));
    window.appendLiveChatRow(list, row);
  }
  // A new follower from Streamlabs in the live chat: the same row as a follow the chat itself reports (TikTok)
  function followChatRow(platform, p) {
    const list = document.getElementById('chatList');
    if (!list || typeof window.appendLiveChatRow !== 'function') return;
    const row = document.createElement('div');
    row.className = 'chat-row chat-event-item chat-follow-item';
    row.dataset.messageId = String(p.id || ''); row.dataset.username = String(p.username); row.dataset.platform = platform;
    row.style.cssText = 'padding:3px 10px; margin:2px 0; display:flex; flex-wrap:wrap; align-items:center; gap:2px 6px; font-size:11px; color:var(--dc-text-muted,#94a3b8); background:rgba(255,255,255,0.02); border-radius:6px; min-height:24px; border-left:2px solid #38bdf8;';
    row.innerHTML = `
      <span style="font-size:12px; display:inline-flex; align-items:center;">⭐</span>
      <img src="/logo/${encodeURIComponent(p.platform)}" alt="${platform}" title="${platform}" style="width:12px; height:12px; border-radius:2px; opacity:0.75;" onerror="this.style.display='none'">
      <span style="display:inline-flex; align-items:center; gap:4px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; min-width:0;">
        <strong class="chat-event-username" style="color:#cbd5e1; font-weight:500; cursor:pointer;">${esc(p.username)}</strong>
        <span class="chat-event-action" style="color:#94a3b8;">กดติดตาม</span>
      </span>
      <span class="chat-timestamp" style="margin-left:auto; font-size:10px; color:#64748b; white-space:nowrap;">${new Date().toLocaleTimeString('th-TH', { hour: '2-digit', minute: '2-digit' })}</span>`;
    row.querySelector('.chat-event-username').addEventListener('click', () => window.openAuthorModal?.(String(p.username), platform));
    window.appendLiveChatRow(list, row);
  }
  window.addEventListener('bp3:remote-event', (e) => {
    const d = e.detail || {};
    if (d.event !== 'EVENT_ALERT') return;
    const p = d.payload || {};
    if (p.demo || !p.username || seen.has(p.id)) return;
    if (p.platform === 'easydonate') {   // donation alerts: EasyDonate, or Hiwdo (source: 'hiwdo')
      seen.add(p.id);
      // test donations (the test buttons in BP3 or on the service) only show on OBS: not in the activity list, chat or viewers
      if (p.test) return;
      const svc = p.source === 'hiwdo' ? 'Hiwdo' : 'EasyDonate', test = false;
      window.BP3RegisterUserToRoster?.({ username: String(p.username), platform: svc, event: 'donation', amount: p.amount, text: String(p.text || ''),
        extra: { detail: { amount_display: p.amountText || '', currency: 'THB' } } });
      // the home page's activity list and the live chat, labelled with the service it came through (only the streamer sees these)
      try { window.appendActivityEvent?.({ event: 'donation', platform: svc, platform_key: svc.toLowerCase(), username: String(p.username), amount: p.amountText || p.amount, text: String(p.text || ''), timestamp: Date.now(), test }); } catch (_) {}
      try { donationChatRow(svc, p, test); } catch (_) {}
      return;
    }
    if (p.test) return;
    if (p.source === 'streamlabs' && p.event === 'follow') {
      // follows / YouTube subscribers relayed by Streamlabs (our chat readers cannot see them)
      seen.add(p.id);
      const platform = { twitch: 'Twitch', kick: 'Kick', youtube: 'Youtube' }[p.platform];
      if (!platform) return;
      window.BP3RegisterUserToRoster?.({ username: String(p.username), platform, event: 'follow', text: '' });
      // the home page's activity list and the live chat (only the streamer sees these; the follow alert does the sound)
      try { window.appendActivityEvent?.({ event: 'follow', platform, platform_key: p.platform, username: String(p.username), text: '', timestamp: Date.now() }); } catch (_) {}
      try { followChatRow(platform, p); } catch (_) {}
    }
  });
})();
