/* Character chat: the streamer adds pictures with short names, a viewer picks one in chat with "!char name"
   ("{jobchange:name}" from the old version works too) and keeps it until "!char reset".
   The pictures are set in the Character Chat widget; the main window reads the commands and puts the picture on each message. */
(() => {
 'use strict';
 const SET='bp3_chat_characters_v1',PICK='bp3_chat_character_picks_v1',MAX=60,MAX_PICKS=5000,NAME_MAX=24;
 const COMMAND=/^!char(?:\s+(.+))?$/iu,OLD=/^\{jobchange:([^{}]+)\}$/iu;
 const picture=url=>typeof url==='string' && /^\/playroom-media\/[a-f0-9]{64}\.(?:png|jpe?g|webp|gif|bmp)$/.test(url)?url:'';
 const clean=value=>String(value ?? '').replace(/[{}<>\s]+/g,' ').trim().slice(0,NAME_MAX).trim();
 const same=(a,b)=>a.normalize('NFC').toLowerCase()===b.normalize('NFC').toLowerCase();
 const load=key=>{try{return JSON.parse(localStorage.getItem(key)||'null') || {};}catch(_){return {};}};
 const readSet=()=>{const raw=load(SET);return {fallback:picture(raw.fallback),entries:(Array.isArray(raw.entries)?raw.entries:[]).filter(e=>e && typeof e.id==='string' && clean(e.name) && picture(e.url)).slice(0,MAX)};};
 const readPicks=()=>{const raw=load(PICK);return new Map(Object.entries(raw).filter(([,id])=>typeof id==='string'));};
 let set=readSet(),picks=readPicks();const mounted=new Set();
 const keyOf=(username,platform)=>String(platform||'').trim().toLowerCase()+':'+String(username||'').replace(/^[@#]/,'').trim().toLowerCase();
 const byName=name=>set.entries.find(e=>same(e.name,name)) || null;
 const byId=id=>set.entries.find(e=>e.id===id) || null;
 const redraw=()=>{for(const m of [...mounted])if(m.host.isConnected)m.draw();else mounted.delete(m);};
 function saveSet(){localStorage.setItem(SET,JSON.stringify(set));redraw();}
 // another window may have saved a pick since: start from what is stored now
 function savePick(key,id){picks=readPicks();picks.delete(key);if(id)picks.set(key,id);while(picks.size>MAX_PICKS)picks.delete(picks.keys().next().value);try{localStorage.setItem(PICK,JSON.stringify(Object.fromEntries(picks)));}catch(_){}redraw();}
 function parse(text){const t=String(text||'').trim(),m=t.match(COMMAND) || t.match(OLD);return m?{name:clean(m[1])}:null;}

 window.BP3ChatCharacters={
  isCommand:text=>!!parse(text),
  entries:()=>set.entries.map(e=>({...e})),
  fallback:()=>set.fallback,
  pickOf:(username,platform)=>byId(picks.get(keyOf(username,platform))),
  choose(username,platform,id){savePick(keyOf(username,platform),byId(id)?id:'');},
  /** A chat line in the main window. An unknown name changes nothing. */
  handle(msg){
   const cmd=parse(msg.raw_text || msg.text);if(!cmd || !cmd.name || !msg.username)return false;
   const reset=same(cmd.name,'reset'),entry=reset?null:byName(cmd.name);if(!reset && !entry)return false;
   savePick(keyOf(msg.username,msg.platform_key || msg.platform),entry?entry.id:'');return true;
  },
  /** What the overlay needs for one message; test messages show the added characters in turn. */
  pictures(msg){
   let entry=this.pickOf(msg.username,msg.platform_key || msg.platform);
   if(!entry && msg.demo && set.entries.length){let n=0;for(const c of String(msg.username||''))n=(n*31+c.codePointAt(0))>>>0;entry=set.entries[n%set.entries.length];}
   return {...(entry?{character_image:entry.url}:{}),...(set.fallback?{character_default_image:set.fallback}:{})};
  },
  mount,fillProfile
 };
 window.addEventListener('storage',e=>{if(e.key===SET || e.key===null)set=readSet();if(e.key===PICK || e.key===null)picks=readPicks();if([SET,PICK,'bp3_lang',null].includes(e.key))redraw();});

 async function upload(file){
  if(!/\.(png|jpe?g|webp|gif|bmp)$/i.test(file.name))throw Error('รองรับภาพ PNG, JPG, WebP, GIF และ BMP');
  if(file.size>20*1024*1024)throw Error('ภาพต้องไม่เกิน 20 MB');
  const r=await fetch('/api/playroom/import',{method:'POST',headers:{'X-Filename':encodeURIComponent(file.name),'Content-Type':'application/octet-stream'},body:file});
  const data=await r.json().catch(()=>({}));if(!r.ok || !picture(data.url))throw Error('เพิ่มภาพไม่สำเร็จ ลองอีกครั้ง');return data.url;
 }
 function freeName(wanted){
  const base=clean(String(wanted).replace(/[_-]+/g,' ')) || 'char';if(!byName(base) && !same(base,'reset'))return base;
  for(let n=2;;n++){const name=clean(base.slice(0,NAME_MAX-4))+' '+n;if(!byName(name))return name;}
 }

 /** The settings block inside the Character Chat widget. */
 function mount(host){
  const d=host.ownerDocument,make=(tag,cls,text)=>{const n=d.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
  const own=n=>{n.setAttribute('data-i18n-skip','');return n;};
  const card=make('section','comp-card-section chr');host.prepend(card);
  const button=(cls,text,title,click)=>{const b=make('button',cls,text);b.type='button';if(title){b.title=title;b.setAttribute('aria-label',title);}b.onclick=click;return b;};
  let note='',bad=false;const say=(text,isBad)=>{note=text;bad=!!isBad;draw();};
  function choose(many,done){const input=make('input');input.type='file';input.accept='.png,.jpg,.jpeg,.webp,.gif,.bmp';input.multiple=many;input.hidden=true;card.append(input);
   input.addEventListener('change',async()=>{const files=[...input.files];if(!files.length)return;say('กำลังเพิ่มภาพ...');try{await done(files);}catch(e){say(e.message || 'เพิ่มภาพไม่สำเร็จ ลองอีกครั้ง',true);}});input.click();}
  const add=()=>choose(true,async files=>{for(const file of files){if(set.entries.length>=MAX)throw Error('ใส่ตัวละครได้ไม่เกิน 60 ตัว');const url=await upload(file);set.entries.push({id:crypto.randomUUID(),name:freeName(file.name.replace(/\.[^.]+$/,'')),url});saveSet();}
   say('เพิ่มแล้ว ตั้งชื่อสั้น ๆ ให้พิมพ์ง่ายได้เลย');});
  const change=entry=>choose(false,async files=>{const url=await upload(files[0]);if(entry)entry.url=url;else set.fallback=url;saveSet();say('เปลี่ยนภาพแล้ว');});
  async function copy(text){
   try{await d.defaultView.navigator.clipboard.writeText(text);}catch(_){const t=make('textarea');t.value=text;card.append(t);t.select();d.execCommand('copy');t.remove();}
   say('คัดลอกแล้ว');
  }
  async function remove(entry){
   const users=[...picks.values()].filter(id=>id===entry.id).length;
   if(users && !await window.BP3Dialog.confirm('มีผู้ชมใช้ตัวละครนี้อยู่ ลบแล้วจะกลับไปใช้ภาพเริ่มต้น ลบเลยไหม?',{win:d.defaultView}))return;
   set.entries=set.entries.filter(e=>e.id!==entry.id);picks=readPicks();for(const [k,id] of [...picks])if(id===entry.id)picks.delete(k);localStorage.setItem(PICK,JSON.stringify(Object.fromEntries(picks)));saveSet();say('ลบแล้ว');
  }
  function rename(entry,input){
   const name=clean(input.value);if(name===entry.name){input.value=name;return;}
   const other=name && byName(name);
   if(!name)return say('ต้องมีชื่อ เพราะผู้ชมต้องพิมพ์ชื่อนี้',true);
   if(same(name,'reset'))return say('ใช้ชื่อ reset ไม่ได้ เพราะเป็นคำสั่งกลับไปใช้ภาพเริ่มต้น',true);
   if(other && other!==entry)return say('มีชื่อนี้แล้ว ใช้ชื่ออื่นนะครับ',true);
   entry.name=name;saveSet();say('บันทึกชื่อแล้ว');
  }
  function codeButton(entry){const b=button('chr-code','','คัดลอกคำสั่ง',()=>copy('!char '+entry.name));b.append(own(make('span','','!char '+entry.name)));return b;}
  function tile(url,title,click){const b=button('chr-pic','',title,click),img=make('img');img.alt='';img.src=url;b.append(img);return b;}
  let waiting=false;
  function draw(){
   // leaving the name field by pressing a button: rebuild after the press, or the button is gone before its click
   if(card.matches(':active')){if(!waiting){waiting=true;d.addEventListener('pointerup',()=>setTimeout(()=>{waiting=false;draw();}),{once:true});}return;}
   const typing=card.contains(d.activeElement) && d.activeElement.matches('input[data-chr]')?d.activeElement.dataset.chr:'',text=typing?d.activeElement.value:'';
   card.replaceChildren();
   const head=make('div','comp-card-header');head.append(make('span','comp-card-title','🎭 ตัวละครของผู้ชม'));
   const body=make('div','comp-card-body');card.append(head,body);
   const steps=make('ol','chr-steps');for(const s of ['ใส่ภาพตัวละคร เลือกทีเดียวหลายภาพได้','ตั้งชื่อสั้น ๆ ใต้ภาพ ผู้ชมจะพิมพ์ชื่อนี้','กดที่คำสั่งเพื่อคัดลอก แล้วบอกผู้ชมให้พิมพ์ในแชท โปรแกรมจะจำไว้ให้'])steps.append(make('li','',s));body.append(steps);
   const grid=make('div','chr-grid');
   const first=make('div','chr-card chr-default');first.append(tile(set.fallback || '/character/default','เปลี่ยนภาพเริ่มต้น',()=>change(null)),make('b','','ภาพเริ่มต้น'),make('small','','สำหรับคนที่ยังไม่เลือก'));
   if(set.fallback)first.append(button('chr-x','✕','กลับไปใช้ภาพของโปรแกรม',()=>{set.fallback='';saveSet();say('กลับไปใช้ภาพของโปรแกรมแล้ว');}));grid.append(first);
   for(const entry of set.entries){
    const box=make('div','chr-card'),input=own(make('input','cwc-input chr-name'));input.type='text';input.maxLength=NAME_MAX;input.value=typing===entry.id?text:entry.name;input.dataset.chr=entry.id;input.setAttribute('aria-label','ชื่อตัวละคร');input.spellcheck=false;input.autocomplete='off';
    input.addEventListener('change',()=>rename(entry,input));input.addEventListener('keydown',e=>{if(e.key==='Enter')input.blur();});
    box.append(tile(entry.url,'เปลี่ยนภาพ',()=>change(entry)),input,codeButton(entry),button('chr-x','✕','ลบตัวละครนี้',()=>remove(entry)));grid.append(box);
   }
   const more=button('chr-card chr-add','','เพิ่มภาพตัวละคร',add);more.append(make('span','chr-plus','＋'),make('b','','เพิ่มภาพตัวละคร'));grid.append(more);body.append(grid);
   if(note){const n=make('p','chr-note'+(bad?' bad':''),note);n.setAttribute('role','status');body.append(n);}
   body.append(make('p','chr-tip','ภาพ PNG พื้นหลังโปร่งใสแบบเห็นเต็มตัวจะสวยที่สุด'));
   if(set.entries.length){
    const line=()=>{const names=set.entries.slice(0,8).map(e=>'!char '+e.name).join(' , ');return window.BP3I18N?.lang==='en'?`Pick your character: type ${names} , or !char reset for the default picture`:`เลือกตัวละครของคุณได้ พิมพ์ ${names} หรือ !char reset เพื่อกลับไปใช้ภาพเริ่มต้น`;};
    const tell=make('div','chr-tell');tell.append(make('b','','ข้อความไว้บอกผู้ชม'),own(make('p','',line())),button('btn-comp-demo-action','คัดลอกข้อความ','',()=>copy(line())));body.append(tell);
    const n=[...picks.values()].filter(id=>byId(id)).length,count=make('p','chr-count');count.append(make('span','','ผู้ชมที่เลือกตัวละครแล้ว'),' ',own(make('b','',String(n))));body.append(count);
   }
   if(typing)card.querySelector(`input[data-chr="${typing}"]`)?.focus();
  }
  mounted.add({host:card,draw});draw();
 }

 /** The viewer's window: the streamer may pick the character too. Hidden until a character is added. */
 function fillProfile(d,username,platform){
  const row=d.getElementById('profCharacterRow'),select=d.getElementById('profCharacter'),img=d.getElementById('profCharacterImg');if(!row || !select)return;
  row.hidden=!set.entries.length;if(row.hidden)return;
  const show=()=>{const e=picked();img.src=e?e.url:(set.fallback || '/character/default');},picked=()=>byId(picks.get(keyOf(username,platform)));
  const first=d.createElement('option');first.value='';first.textContent='ภาพเริ่มต้น';
  select.replaceChildren(first,...set.entries.map(e=>{const o=d.createElement('option');o.value=e.id;o.textContent=e.name;o.setAttribute('data-i18n-skip','');return o;}));
  select.value=picked()?.id || '';show();
  select.onchange=()=>{savePick(keyOf(username,platform),select.value);show();window.showToast?.('บันทึกตัวละครแล้ว');};
 }
})();
