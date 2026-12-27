/* Character chat: the streamer adds pictures with short names, a viewer picks one in chat with "{jobchange:name}"
   ("!char name" works too) and keeps it until "{jobchange:reset}". Six jobs come with the program; a character may be a clip.
   The pictures are set in the Character Chat widget; the main window reads the commands and puts the picture on each message. */
(() => {
 'use strict';
 const SET='bp3_chat_characters_v1',PICK='bp3_chat_character_picks_v1',GIVEN='bp3_chat_character_given_v1',MAX_DEFAULTS=3,MAX=60,MAX_PICKS=5000,NAME_MAX=24;
 const COMMAND=/^!char(?:\s+(.+))?$/iu,OLD=/^\{jobchange:([^{}]+)\}$/iu;
 const picture=url=>typeof url==='string' && /^\/(?:assets\/jobs\/[a-z0-9-]+\.(?:png|webp|webm)|playroom-media\/[a-f0-9]{64}\.(?:png|jpe?g|webp|gif|bmp|mp4|webm))$/.test(url)?url:'';
 const headAt=v=>{v=Number(v);return v>=.02 && v<=.98?Math.round(v*100)/100:.5;};   // the head, from the left edge of the picture: the speech bubble points there
 const LOOKS=[['white','ขาวเรียบ','#0f172a'],['retro','เกมเรโทร','#ffffff'],['scroll','ม้วนคัมภีร์','#3b2412'],
  ['fantasy','แฟนตาซี','#f6efdc'],['novel','นิยายภาพ','#f4f5fb'],['pocket','เกมพกพา','#30363d'],['lcd','จอเขียว','#26361f'],['scifi','ไซไฟ','#e3edf5'],['farm','บ้านไร่','#4b2f17'],['stone','แผ่นหิน','#ffffff'],['manga','มังงะ','#1b1b1f'],['pastel','พาสเทล','#6b4350']],lookOf=v=>LOOKS.some(([id])=>id===v)?v:'white';   // the speech bubble
 const JOBS=Object.entries({knight:[.53,'retro'],'black-mage':[.56,'scroll'],whitemage:[.57,'white'],ranger:[.57,'white'],thief:[.51,'retro'],summoner:[.54,'scroll']}).map(([name,[head,look]])=>({id:'job-'+name,name,url:`/assets/jobs/${name}.webm`,head,look}));
 const moving=e=>{const j=JOBS.find(j=>e && e.url===j.url.replace('.webm','.png'));return j?{...e,url:j.url,head:j.head}:e;};   // a list saved while the jobs were still pictures
 // viewers without a job get one of these at random the first time, and keep it
 const NOVICES=[{id:'def-novice',url:'/assets/jobs/novice.webp',head:.51,look:'white'},{id:'def-novice2',url:'/assets/jobs/novice2.webp',head:.63,look:'white'}];
 const isClip=url=>/\.(?:mp4|webm)$/.test(url), command=name=>`{jobchange:${name}}`;
 const clean=value=>String(value ?? '').replace(/[{}<>\s]+/g,' ').trim().slice(0,NAME_MAX).trim();
 // viewers type names loosely: "Black Mage", "blackmage" and "black-mage" are the same one
 const plain=v=>v.normalize('NFC').toLowerCase().replace(/[\s_-]+/g,''), same=(a,b)=>plain(a)===plain(b);
 const load=key=>{try{return JSON.parse(localStorage.getItem(key)||'null') || {};}catch(_){return {};}};
 const readSet=()=>{const raw=load(SET);if(!Array.isArray(raw.entries))raw.entries=JOBS.map(j=>({...j}));   // never changed yet: the six jobs
  let defaults=(Array.isArray(raw.defaults)?raw.defaults:picture(raw.fallback)?[{id:'def-own',url:raw.fallback,head:raw.fallbackHead}]:NOVICES).filter(e=>e && typeof e.id==='string' && picture(e.url)).slice(0,MAX_DEFAULTS);if(!defaults.length)defaults=NOVICES;
  return {defaults:defaults.map(e=>({...e,head:headAt(e.head),look:lookOf(e.look)})),entries:raw.entries.map(moving).filter(e=>e && typeof e.id==='string' && plain(clean(e.name)) && picture(e.url)).slice(0,MAX).map(e=>({...e,head:headAt(e.head),look:lookOf(e.look || JOBS.find(j=>j.id===e.id)?.look)}))};};
 const readPicks=(key=PICK)=>{const raw=load(key);return new Map(Object.entries(raw).filter(([,id])=>typeof id==='string'));};
 let set=readSet(),picks=readPicks(),given=readPicks(GIVEN),givenTimer=0;const mounted=new Set();
 const keyOf=(username,platform)=>String(platform||'').trim().toLowerCase()+':'+String(username||'').replace(/^[@#]/,'').trim().toLowerCase();
 const byName=name=>set.entries.find(e=>same(e.name,name)) || null;
 const byId=id=>set.entries.find(e=>e.id===id) || null;
 const redraw=()=>{for(const m of [...mounted])if(m.host.isConnected)m.draw();else mounted.delete(m);};
 function saveSet(){localStorage.setItem(SET,JSON.stringify(set));redraw();}
 // another window may have saved a pick since: start from what is stored now
 function savePick(key,id){picks=readPicks();picks.delete(key);if(id)picks.set(key,id);while(picks.size>MAX_PICKS)picks.delete(picks.keys().next().value);try{localStorage.setItem(PICK,JSON.stringify(Object.fromEntries(picks)));}catch(_){}redraw();}
 const defaultById=id=>set.defaults.find(e=>e.id===id) || null, givenOf=key=>defaultById(given.get(key));
 function saveGiven(){clearTimeout(givenTimer);givenTimer=0;while(given.size>MAX_PICKS)given.delete(given.keys().next().value);try{localStorage.setItem(GIVEN,JSON.stringify(Object.fromEntries(given)));}catch(_){}}
 /** The default picture of one viewer: random the first time, then always the same one. */
 function giveDefault(key){
  let e=givenOf(key);if(!e){e=set.defaults[Math.floor(Math.random()*set.defaults.length)];given.delete(key);given.set(key,e.id);givenTimer ||= setTimeout(saveGiven,1000);}   // many new viewers at once: one save
  return e;
 }
 window.addEventListener('pagehide',()=>{if(givenTimer)saveGiven();});
 function parse(text){const t=String(text||'').trim(),m=t.match(COMMAND) || t.match(OLD);return m?{name:clean(m[1])}:null;}

 window.BP3ChatCharacters={
  isCommand:text=>!!parse(text),
  entries:()=>set.entries.map(e=>({...e})),
  defaults:()=>set.defaults.map(e=>({...e})),
  defaultOf:(username,platform)=>givenOf(keyOf(username,platform)),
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
   const key=keyOf(msg.username,msg.platform_key || msg.platform);let entry=byId(picks.get(key)),base;
   if(msg.demo){let n=0;for(const c of String(msg.username||''))n=(n*31+c.codePointAt(0))>>>0;if(!entry && set.entries.length)entry=set.entries[n%set.entries.length];base=set.defaults[n%set.defaults.length];}
   else base=giveDefault(key);
   return {character_look:(entry || base).look,...(entry?{character_image:entry.url,character_head:entry.head}:{}),character_default_image:base.url,character_default_head:base.head};
  },
  mount,fillProfile
 };
 window.addEventListener('storage',e=>{if(e.key===SET || e.key===null)set=readSet();if(e.key===PICK || e.key===null)picks=readPicks();if((e.key===GIVEN && !givenTimer) || e.key===null)given=readPicks(GIVEN);if([SET,PICK,'bp3_lang',null].includes(e.key))redraw();});

 async function upload(file){
  if(!/\.(png|jpe?g|webp|gif|bmp|mp4|webm)$/i.test(file.name))throw Error('รองรับภาพ PNG, JPG, WebP, GIF, BMP และคลิป MP4, WebM');
  if(file.size>30*1024*1024)throw Error('ไฟล์ต้องไม่เกิน 30 MB');
  const r=await fetch('/api/playroom/import',{method:'POST',headers:{'X-Filename':encodeURIComponent(file.name),'Content-Type':'application/octet-stream'},body:file});
  const data=await r.json().catch(()=>({}));if(!r.ok || !picture(data.url))throw Error('เพิ่มไฟล์ไม่สำเร็จ ลองอีกครั้ง');return data.url;
 }
 function freeName(wanted){
  let base=clean(String(wanted).replace(/_+/g,'-'));if(!plain(base))base='char';if(!byName(base) && !same(base,'reset'))return base;
  for(let n=2;;n++){const name=clean(base.slice(0,NAME_MAX-4))+'-'+n;if(!byName(name))return name;}
 }

 /** A still picture, or a silent clip. */
 function media(d,url){
  if(!isClip(url)){const i=d.createElement('img');i.alt='';i.src=url;return i;}
  const v=d.createElement('video');v.muted=true;v.loop=true;v.playsInline=true;v.preload='auto';v.src=url;return v;
 }

 /** The settings block inside the Character Chat widget. */
 function mount(host,w,save){
  const d=host.ownerDocument,make=(tag,cls,text)=>{const n=d.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
  const own=n=>{n.setAttribute('data-i18n-skip','');return n;};
  const card=make('section','comp-card-section chr');host.prepend(card);
  const button=(cls,text,title,click)=>{const b=make('button',cls,text);b.type='button';if(title){b.title=title;b.setAttribute('aria-label',title);}b.onclick=click;return b;};
  let note='',bad=false;const say=(text,isBad)=>{note=text;bad=!!isBad;draw();};
  function choose(many,done){const input=make('input');input.type='file';input.accept='.png,.jpg,.jpeg,.webp,.gif,.bmp,.mp4,.webm';input.multiple=many;input.hidden=true;card.append(input);
   input.addEventListener('change',async()=>{const files=[...input.files];if(!files.length)return;say('กำลังเพิ่มไฟล์...');try{await done(files);}catch(e){say(e.message || 'เพิ่มไฟล์ไม่สำเร็จ ลองอีกครั้ง',true);}});input.click();}
  const add=()=>choose(true,async files=>{for(const file of files){if(set.entries.length>=MAX)throw Error('ใส่ตัวละครได้ไม่เกิน 60 ตัว');const url=await upload(file);set.entries.push({id:crypto.randomUUID(),name:freeName(file.name.replace(/\.[^.]+$/,'')),url,head:.5,look:'white'});saveSet();}
   say('เพิ่มแล้ว ตั้งชื่อสั้น ๆ ให้พิมพ์ง่ายได้เลย');});
  const change=entry=>choose(false,async files=>{const url=await upload(files[0]);entry.url=url;entry.head=.5;saveSet();say('เปลี่ยนภาพแล้ว');});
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
   if(!plain(name))return say('ต้องมีชื่อ เพราะผู้ชมต้องพิมพ์ชื่อนี้',true);
   if(same(name,'reset'))return say('ใช้ชื่อ reset ไม่ได้ เพราะเป็นคำสั่งกลับไปใช้ภาพเริ่มต้น',true);
   if(other && other!==entry)return say('มีชื่อนี้แล้ว ใช้ชื่ออื่นนะครับ',true);
   entry.name=name;saveSet();say('บันทึกชื่อแล้ว');
  }
  /** The ▼ over a picture: slide it to the head. */
  function pointer(value,done){
   const wrap=make('div','chr-head'),range=make('input'),mark=make('span','chr-mark','▼'),box=make('div');range.type='range';range.min=2;range.max=98;range.value=Math.round(value*100);range.title='เลื่อน ▼ ให้ตรงหัว';range.setAttribute('aria-label',range.title);
   range.oninput=()=>place();range.onchange=()=>{done(headAt(range.value/100));saveSet();say('บันทึกตำแหน่งหัวแล้ว');};
   // the picture sits in the middle of its frame, so the mark follows the picture as drawn
   const place=()=>{const m=box.querySelector('img,video'),w=m?.naturalWidth || m?.videoWidth,h=m?.naturalHeight || m?.videoHeight;if(!w || !m.offsetWidth)return;const f=m.getBoundingClientRect(),o=wrap.getBoundingClientRect(),wide=w*Math.min(f.width/w,f.height/h),left=f.left-o.left+(f.width-wide)/2;mark.style.left=(left+wide*range.value/100)+'px';range.style.left=left+'px';range.style.width=wide+'px';};
   if(d.defaultView?.ResizeObserver)new d.defaultView.ResizeObserver(place).observe(wrap);
   wrap.append(range,mark);return {wrap,box,place};
  }
  function framed(url,title,click,value,done){
   const p=pointer(value,done),b=tile(url,title,click),m=b.querySelector('img,video');p.box.append(b);p.box.className='chr-frame';m.addEventListener(isClip(url)?'loadedmetadata':'load',p.place);
   const all=make('div','chr-top');all.append(p.wrap,p.box);requestAnimationFrame(p.place);return all;
  }
  /** By character: this one's own speech bubble. */
  function lookPick(value,done){
   const s=make('select','cwc-select chr-pick');s.setAttribute('aria-label','สไตล์กล่องคำพูด');for(const [id,name] of LOOKS){const o=make('option','',name);o.value=id;s.append(o);}
   s.value=value;s.onchange=()=>{done(s.value);saveSet();};return s;
  }
  function codeButton(entry){const b=button('chr-code','','คัดลอกคำสั่ง',()=>copy(command(entry.name)));b.append(own(make('span','',command(entry.name))));return b;}
  function tile(url,title,click){const b=button('chr-pic','',title,click),m=media(d,url);b.append(m);if(isClip(url)){b.onmouseenter=()=>m.play().catch(()=>{});b.onmouseleave=()=>{m.pause();m.currentTime=0;};}return b;}
  let waiting=false;
  function draw(){
   // leaving the name field by pressing a button: rebuild after the press, or the button is gone before its click
   if(card.matches(':active')){if(!waiting){waiting=true;d.addEventListener('pointerup',()=>setTimeout(()=>{waiting=false;draw();}),{once:true});}return;}
   const typing=card.contains(d.activeElement) && d.activeElement.matches('input[data-chr]')?d.activeElement.dataset.chr:'',text=typing?d.activeElement.value:'';
   card.replaceChildren();
   const head=make('div','comp-card-header');head.append(make('span','comp-card-title','🎭 ตัวละครของผู้ชม'));
   const body=make('div','comp-card-body');card.append(head,body);
   const steps=make('ol','chr-steps');for(const s of ['มีให้แล้ว 6 อาชีพ เพิ่มภาพหรือคลิปของคุณเองได้','ตั้งชื่อสั้น ๆ ใต้ภาพ ผู้ชมจะพิมพ์ชื่อนี้','เลื่อน ▼ เหนือภาพให้ตรงหัว กล่องคำพูดจะชี้ตรงนั้น','กดที่คำสั่งเพื่อคัดลอก แล้วบอกผู้ชมให้พิมพ์ในแชท โปรแกรมจะจำไว้ให้'])steps.append(make('li','',s));body.append(steps);
   const grid=make('div','chr-grid');
   const byJob=w?.character_bubble_mode==='job',base=make('div','chr-grid chr-bases');
   for(const entry of set.defaults){
    const box=make('div','chr-card chr-default');box.append(framed(entry.url,'เปลี่ยนภาพเริ่มต้น',()=>change(entry),entry.head,v=>{entry.head=v;}));
    if(byJob)box.append(lookPick(entry.look,v=>{entry.look=v;}));
    if(set.defaults.length>1)box.append(button('chr-x','✕','ลบภาพเริ่มต้นนี้',()=>{set.defaults=set.defaults.filter(e=>e!==entry);saveSet();say('ลบภาพเริ่มต้นแล้ว');}));base.append(box);
   }
   if(set.defaults.length<MAX_DEFAULTS){const more=button('chr-card chr-add chr-add-default','','เพิ่มภาพเริ่มต้น',()=>choose(false,async files=>{const url=await upload(files[0]);if(set.defaults.length<MAX_DEFAULTS)set.defaults.push({id:'def-'+Date.now().toString(36),url,head:.5,look:'white'});saveSet();say('เพิ่มภาพเริ่มต้นแล้ว');}));more.append(make('span','chr-plus','＋'),make('b','','เพิ่มภาพเริ่มต้น'));base.append(more);}
   const lost=NOVICES.filter(n=>!defaultById(n.id) || defaultById(n.id).url!==n.url);
   body.append(make('b','chr-sub','ภาพเริ่มต้น'),make('p','chr-tip','คนที่ยังไม่เลือกอาชีพจะได้สุ่มหนึ่งภาพตอนแชทครั้งแรก แล้วใช้ภาพนั้นตลอดจนกว่าจะเปลี่ยนอาชีพ ใส่ได้สูงสุด 3 ภาพ'),base);
   if(lost.length)body.append(button('btn-comp-demo-action chr-novice','กลับไปใช้ภาพเริ่มต้นของโปรแกรม','',()=>{set.defaults=NOVICES.map(e=>({...e}));saveSet();say('กลับไปใช้ภาพของโปรแกรมแล้ว');}));
   body.append(make('b','chr-sub','อาชีพ'));
   for(const entry of set.entries){
    const box=make('div','chr-card'),input=own(make('input','cwc-input chr-name'));input.type='text';input.maxLength=NAME_MAX;input.value=typing===entry.id?text:entry.name;input.dataset.chr=entry.id;input.setAttribute('aria-label','ชื่อตัวละคร');input.spellcheck=false;input.autocomplete='off';
    input.addEventListener('change',()=>rename(entry,input));input.addEventListener('keydown',e=>{if(e.key==='Enter')input.blur();});
    box.append(framed(entry.url,'เปลี่ยนภาพ',()=>change(entry),entry.head,v=>{entry.head=v;}),input,codeButton(entry),...(byJob?[lookPick(entry.look,v=>{entry.look=v;})]:[]),button('chr-x','✕','ลบตัวละครนี้',()=>remove(entry)));grid.append(box);
   }
   const more=button('chr-card chr-add','','เพิ่มภาพหรือคลิป',add);more.append(make('span','chr-plus','＋'),make('b','','เพิ่มภาพหรือคลิป'));grid.append(more);body.append(grid);
   if(w && save){
    const row=make('div','chr-size'),range=make('input'),value=own(make('b')),size=()=>Number(w.character_size) || 120;range.type='range';range.min=60;range.max=600;range.step=10;range.value=size();range.id='chrSize';value.textContent=size()+' px';
    const label=make('label','','ความสูงบนจอ');label.htmlFor='chrSize';range.oninput=()=>{value.textContent=range.value+' px';};range.onchange=()=>{w.character_size=Number(range.value);save();};row.append(label,range,value);body.append(row);
    const mode=['job','random'].includes(w.character_bubble_mode)?w.character_bubble_mode:'same',now=lookOf(w.character_bubble_style),modes=make('div','chr-modes'),looks=make('div','chr-looks');
    modes.setAttribute('role','group');modes.setAttribute('aria-label','ใช้สไตล์กล่องคำพูด');looks.setAttribute('role','group');looks.setAttribute('aria-label','สไตล์กล่องคำพูด');
    for(const [id,name] of [['same','เหมือนกันทุกคน'],['job','ตามอาชีพ'],['random','สุ่ม']]){const b=button('chr-mode'+(id===mode?' on':''),name,'',()=>{w.character_bubble_mode=id;save();draw();});b.dataset.mode=id;b.setAttribute('aria-pressed',String(id===mode));modes.append(b);}
    for(const [id,name,colour] of LOOKS){
     // one for all: a choice, and it brings its own readable text colour, which can be changed afterwards. Otherwise only a sample
     const pick=mode==='same',b=pick?button('chr-look'+(id===now?' on':''),'','',()=>{if(id===lookOf(w.character_bubble_style))return;w.character_bubble_style=id;w.charTextColor=colour;const c=d.getElementById('cwcCharTextColor');if(c)c.value=colour;save();draw();}):make('div','chr-look'),stage=make('span','chr-stage'),bubble=make('span','char-bubble');
     b.dataset.bubble=id;bubble.dataset.look=id;if(pick)b.setAttribute('aria-pressed',String(id===now));bubble.append(own(make('span','',window.BP3I18N?.lang==='en'?'Hello':'สวัสดี')));stage.append(bubble);b.append(stage,make('b','',name));looks.append(b);
    }
    // these two colours belong to the shared look
    const shown=(id,on)=>{const line=d.getElementById(id)?.closest('.cwc-row');if(line)line.style.display=on?'':'none';};shown('cwcCharBubbleBg',mode!=='same' || now==='white');shown('cwcCharTextColor',mode==='same');
    const hint={same:'',job:'เลือกสไตล์ได้ใต้ภาพแต่ละอาชีพด้านบน',random:'สุ่มใหม่ทุกครั้งที่ตัวละครขึ้นจอ'}[mode];
    body.append(make('b','chr-sub','สไตล์กล่องคำพูด'),modes,...(hint?[make('p','chr-tip',hint)]:[]),looks);
   }
   if(note){const n=make('p','chr-note'+(bad?' bad':''),note);n.setAttribute('role','status');body.append(n);}
   body.append(make('p','chr-tip','ใช้ได้ทั้งภาพนิ่ง GIF, WebM และ MP4 ถ้าเป็น PNG, GIF หรือ WebM พื้นหลังโปร่งใสจะสวยที่สุด ส่วน MP4 จะเห็นพื้นหลังของคลิปด้วย'));
   const gone=JOBS.filter(j=>!byId(j.id) && !byName(j.name));
   if(gone.length)body.append(button('btn-comp-demo-action chr-restore','เพิ่มอาชีพชุดเริ่มต้นกลับมา','',()=>{set.entries.push(...gone.map(j=>({...j})).slice(0,MAX-set.entries.length));saveSet();say('เพิ่มอาชีพชุดเริ่มต้นแล้ว');}));
   if(set.entries.length){
    const line=()=>{const names=set.entries.slice(0,12).map(e=>e.name).join(', '),one=command(set.entries[0].name),back=command('reset');return window.BP3I18N?.lang==='en'?`Pick your character: type ${one} . You can use: ${names} . Type ${back} for the default picture`:`เลือกตัวละครของคุณได้ พิมพ์ ${one} เลือกได้: ${names} กลับไปใช้ภาพเริ่มต้นพิมพ์ ${back}`;};
    const tell=make('div','chr-tell');tell.append(make('b','','ข้อความไว้บอกผู้ชม'),own(make('p','',line())),button('btn-comp-demo-action','คัดลอกข้อความ','',()=>copy(line())));body.append(tell);
    const n=[...picks.values()].filter(id=>byId(id)).length,count=make('p','chr-count');count.append(make('span','','ผู้ชมที่เลือกตัวละครแล้ว'),' ',own(make('b','',String(n))));body.append(count);
   }
   if(typing)card.querySelector(`input[data-chr="${typing}"]`)?.focus();
  }
  mounted.add({host:card,draw});draw();
 }

 /** The viewer's window: the streamer may pick the character too. Hidden until a character is added. */
 function fillProfile(d,username,platform){
  const row=d.getElementById('profCharacterRow'),select=d.getElementById('profCharacter'),box=d.getElementById('profCharacterImg');if(!row || !select)return;
  row.hidden=!set.entries.length;if(row.hidden)return;
  const show=()=>{const e=picked();const m=media(d,e?e.url:(givenOf(keyOf(username,platform)) || set.defaults[0]).url);if(isClip(m.src)){m.loop=true;m.autoplay=true;}box.replaceChildren(m);},picked=()=>byId(picks.get(keyOf(username,platform)));
  const first=d.createElement('option');first.value='';first.textContent='ภาพเริ่มต้น';
  select.replaceChildren(first,...set.entries.map(e=>{const o=d.createElement('option');o.value=e.id;o.textContent=e.name;o.setAttribute('data-i18n-skip','');return o;}));
  select.value=picked()?.id || '';show();
  select.onchange=()=>{savePick(keyOf(username,platform),select.value);show();window.showToast?.('บันทึกตัวละครแล้ว');};
 }
})();
