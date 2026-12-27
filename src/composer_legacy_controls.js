/* Actual legacy avatar and donation controls; values remain profile-compatible. */
(()=>{'use strict';const VIEWER_THEMES=[["default", "⚪ Default (น้ำเงิน)"], ["neon", "🌈 Neon (ฟ้าเรืองแสง)"], ["glass", "🪟 Glass (กระจก)"], ["pill", "💊 Pill (ยาวกลม)"], ["dark", "🖤 Dark (เข้ม)"], ["cyberpunk", "🌃 Cyberpunk"], ["gold", "✨ Gold (ทอง)"], ["retro", "📺 Retro"], ["aqua", "💧 Aqua (ฟ้าน้ำทะเล)"], ["magma", "🌋 Magma (แดงส้ม)"], ["forest", "🌲 Forest (เขียวเข้ม)"], ["sapphire", "💎 Sapphire (น้ำเงินกลม)"], ["neon-purple", "🟣 Neon Purple"], ["sunset-orange", "🌅 Sunset Orange"], ["mono", "⬜ Mono (ขาวดำ)"], ["rainbow", "🏳️ Rainbow (สายรุ้ง)"], ["carbon", "🪨 Carbon (คาร์บอน)"], ["vapor", "💜 Vaporwave"], ["ice", "🧊 Ice (น้ำแข็ง)"], ["rose-gold", "🌹 Rose Gold (ทองกุหลาบ)"], ["emerald", "💚 Emerald (มรกต)"], ["sakura", "🌸 Sakura (ซากุระ)"], ["toxic", "☣️ Toxic (พิษเรืองแสง)"], ["blood-moon", "🌑 Blood Moon (จันทร์เลือด)"], ["chrome", "⚙️ Chrome (โครเมียม)"], ["coral", "🪸 Coral (ปะการัง)"], ["galaxy", "🌌 Galaxy (กาแล็กซี่)"], ["amber", "🟠 Amber (อำพัน)"], ["live-badge", "📺 ป้าย LIVE"], ["on-air", "🔴 ไฟ ON AIR"], ["speech", "💬 กล่องคำพูด"], ["ticket", "🎟️ ตั๋ว"], ["ribbon", "🎀 ริบบิ้น"], ["hexagon", "⬢ หกเหลี่ยม"], ["two-tone", "🟩 บล็อกสองสี"], ["arcade", "🕹️ ตู้เกม"], ["led-board", "🟧 ป้ายไฟ LED"], ["stat-card", "📊 การ์ดสถิติ"], ["caption", "📝 มีคำบรรยาย"], ["round-icon", "🔵 ไอคอนวงกลม"], ["comic", "💥 การ์ตูน"], ["sticker", "🏷️ สติกเกอร์"], ["block-3d", "🧱 บล็อก 3D"], ["keycap", "⌨️ ปุ่มคีย์บอร์ด"], ["terminal", "💻 เทอร์มินัล"], ["app-window", "🪟 หน้าต่างโปรแกรม"], ["hud", "🎯 กรอบเล็งเป้า"], ["sci-fi", "🚀 ไซไฟ"], ["caution", "🚧 เทประวัง"], ["chalkboard", "🧑‍🏫 กระดานชอล์ก"], ["gold-coin", "🪙 เหรียญทอง"], ["underline", "➖ ขีดเส้นใต้"], ["rainbow-ring", "🌈 ขอบไล่สี"], ["glitch", "📼 กลิตช์"], ["candy", "🍬 ลูกอม"], ["pixel", "👾 พิกเซล 8 บิต"], ["marquee", "💡 ป้ายไฟโรงละคร"], ["circle", "⭕ วงกลม"]];
window.BP3LegacyControls={mount(body,w,save){
 if(!['avatar','donate_goal','viewer'].includes(w.type))return;
 const d=body.ownerDocument;let panel;
 function section(title){const card=d.createElement('section');card.className='comp-card-section';const header=d.createElement('div');header.className='comp-card-header';const text=d.createElement('span');text.className='comp-card-title';text.textContent=title;header.append(text);panel=d.createElement('div');panel.className='comp-card-body';card.append(header,panel);body.append(card);}
 section(w.type==='viewer'?'👥 รูปแบบยอดผู้ชม':w.type==='avatar'?'😊 ตัวละครและเสียง':'🎯 เป้าหมายโดเนต');
 function field(key,label,type='text',fallback='',options,id){
  const row=d.createElement('div');row.className='comp-field-row';const text=d.createElement('label');text.className='comp-field-label';text.textContent=label;row.append(text);
  const input=d.createElement(options?'select':'input');input.id=id || 'compLegacy_'+key;text.htmlFor=input.id;input.className=options?'cwc-select':type==='color'?'cwc-color-pick':'cwc-input';
  if(options)for(const [value,text] of options.map(x=>Array.isArray(x)?x:[x,x])){const o=d.createElement('option');o.value=value;o.textContent=text;input.append(o);}
  else input.type=type;
  if(options && w[key]!=null && ![...input.options].some(option=>option.value===String(w[key]))){const option=d.createElement('option');option.value=String(w[key]);option.textContent=String(w[key]);input.append(option);}
  if(type==='checkbox')input.checked=w[key] ?? fallback;else input.value=w[key] ?? fallback;
  input.onchange=()=>{const value=type==='checkbox'?input.checked:type==='number'?Number(input.value):input.value;w[key]=value;const aliases={showIcon:'viewer_show_icon',iconSize:'viewer_icon_size',strokeColor:'text_stroke_color'};const raw=aliases[key] || key.replace(/[A-Z]/g,c=>'_'+c.toLowerCase());w[raw]=value;if(key==='strokeColor')w.textStrokeColor=value;save();};
  if(type==='checkbox'){const toggle=d.createElement('label');toggle.className='cwc-switch';const slider=d.createElement('span');slider.className='cwc-switch-slider';toggle.append(input,slider);row.append(toggle);}else row.append(input);panel.append(row);return row;
 }
 if(w.type==='viewer'){
  const themeRow=field('viewerTheme','ธีม','text','default',VIEWER_THEMES,'compViewerTheme');
  // a picture of every style, so the owner can pick by look; the list above stays and follows the tiles
  {const sel=themeRow.querySelector('select'),gal=d.createElement('div');gal.className='vw-gal';gal.id='compViewerThemeGallery';
   const icon='<svg viewBox="0 0 24 24" fill="currentColor" style="width:100%;height:100%"><path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg>';
   const esc=t=>String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
   const mark=()=>gal.querySelectorAll('.vw-tile').forEach(t=>t.classList.toggle('on',t.dataset.vwTheme===sel.value));
   for(const [value,name] of [...VIEWER_THEMES].reverse().slice(0,30).reverse().concat(VIEWER_THEMES.slice(0,VIEWER_THEMES.length-30))){
    const tile=d.createElement('button');tile.type='button';tile.className='vw-tile';tile.dataset.vwTheme=value;tile.title=name;
    tile.innerHTML=`<span class="vw-stage"><span class="composer-widget-inner widget-type-viewer viewer-theme-${esc(value)}"><span class="viewer-total"><span style="display:inline-flex;align-items:center;width:18px;height:18px;flex-shrink:0">${icon}</span><span class="viewer-ticker" style="font-family:'Kanit',sans-serif;font-weight:600;font-size:17px;color:#ffffff">1,234</span></span></span></span><span class="vw-name">${esc(name)}</span>`;
    tile.onclick=()=>{sel.value=value;sel.onchange();mark();};gal.append(tile);
   }
   themeRow.after(gal);sel.addEventListener('change',mark);mark();}
  section('💬 จำนวนคอมเมนต์');
  {const on=field('viewerComments','แสดงจำนวนคอมเมนต์','checkbox',false,null,'compViewerComments').querySelector('input');
   const hint=d.createElement('p');hint.className='comp-settings-hint';hint.textContent='นับคอมเมนต์จากทุกแพลตฟอร์มที่เชื่อมต่ออยู่ ตั้งแต่เปิดโปรแกรม';panel.append(hint);
   const names=[["bubble", "กล่องแชท"],["dots", "แชทสามจุด"],["lines", "แชทมีข้อความ"],["forum", "สองกล่องแชท"],["round", "แชทกลม"],["heart", "แชทหัวใจ"],["quote", "เครื่องหมายคำพูด"],["talk", "คนพูด"],["outline", "กล่องแชทเส้น"]],icons=window.BP3_VW_COMMENT_ICONS || (window.opener && window.opener.BP3_VW_COMMENT_ICONS) || {};
   const iconRow=d.createElement('div');iconRow.className='comp-field-row comp-field-row-stack';const lab=d.createElement('span');lab.className='comp-field-label';lab.textContent='ไอคอน';
   const grid=d.createElement('div');grid.className='vw-cicons';grid.id='compViewerCommentIcons';
   const markIcon=()=>grid.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.vwIcon===(w.viewerCommentIcon || 'bubble')));
   for(const [k,n] of names){const b=d.createElement('button');b.type='button';b.className='vw-cicon';b.dataset.vwIcon=k;b.title=n;b.innerHTML=`<svg viewBox="0 0 24 24" fill="currentColor" fill-rule="evenodd"><path d="${icons[k] || ''}"/></svg>`;
    b.onclick=()=>{w.viewerCommentIcon=k;markIcon();save();};grid.append(b);}
   iconRow.append(lab,grid);panel.append(iconRow);markIcon();
   const colRow=field('viewerCommentColor','สีไอคอน','color','#ffffff',null,'compViewerCommentColor');
   const reset=d.createElement('button');reset.type='button';reset.className='btn-comp-demo-action';reset.id='compViewerCommentColorReset';reset.textContent='↺ ใช้สีตามธีม';
   reset.onclick=()=>{delete w.viewerCommentColor;delete w.viewer_comment_color;colRow.querySelector('input').value='#ffffff';save();};colRow.append(reset);
   const sideRow=field('viewerCommentSide','ตำแหน่ง','text','right',[['left','ซ้ายสุด ก่อนยอดผู้ชม'],['right','ขวาสุด']],'compViewerCommentSide');
   const show=()=>{[hint,iconRow,colRow,sideRow].forEach(r=>r.style.display=on.checked?'':'none');};on.addEventListener('change',show);show();}
  section('👥 รูปแบบยอดผู้ชม');
  field('viewerMode','แสดงยอด','text','both',[['both','รวมและรายแพลตฟอร์ม'],['total','ยอดรวม'],['per_platform','รายแพลตฟอร์ม']],'compViewerMode');
  field('viewerDirection','ทิศทาง','text','horizontal',[['horizontal','แนวนอน'],['vertical','แนวตั้ง']],'compViewerDirection');
  field('viewerAlign','จัดวาง','text','left',[['left','ซ้าย'],['center','กลาง'],['right','ขวา']],'compViewerAlign');
  field('showIcon','แสดงไอคอน','checkbox',true,null,'compViewerShowIcon');field('iconSize','ขนาดไอคอน','number',20,null,'compViewerIconSize');
  section('🔤 ตัวอักษร');field('fontFamily','ฟอนต์','text','Kanit',["Kanit", "Noto Sans Thai Looped", "Sarabun", "Prompt", "Mitr", "Chonburi", "Mali", "Bai Jamjuree", "Krub", "Taviraj", "Pattaya", "Itim", "Pridi", "Athiti", "Chakra Petch", "Kavivanar", "Charmonman", "Sriracha", "KoHo", "Fahkwang", "Roboto", "Inter", "Outfit", "Fredoka", "Bebas Neue", "Montserrat", "Poppins", "Open Sans", "Press Start 2P", "Arial", "Tahoma", "Segoe UI"],'compViewerFontFamily');field('fontSize','ขนาดตัวอักษร','number',18,null,'compViewerFontSize');field('fontWeight','ความหนา','text','600',['400','500','600','700','800'],'compViewerFontWeight');field('fontColor','สีตัวอักษร','color','#ffffff',null,'compViewerFontColor');
  section('✨ เส้นขอบและเงา');field('textStroke','เส้นขอบข้อความ','checkbox',false,null,'compViewerTextStroke');field('textStrokeWidth','ความหนาเส้นขอบ','number',2,null,'compViewerTextStrokeWidth');field('strokeColor','สีเส้นขอบ','color','#000000',null,'compViewerTextStrokeColor');field('textShadow','เงาข้อความ','checkbox',true,null,'compViewerTextShadow');field('textShadowBlur','ความฟุ้งเงา','number',3,null,'compViewerTextShadowBlur');field('textShadowColor','สีเงา','color','#000000',null,'compViewerTextShadowColor');
  section('📡 แพลตฟอร์มที่เชื่อมต่อ');const status=d.createElement('p');status.className='comp-settings-hint';status.textContent='แสดงเฉพาะแพลตฟอร์มที่เชื่อมต่อแชทอยู่โดยอัตโนมัติ';panel.append(status);
  const hint=d.createElement('p');hint.className='comp-settings-hint';hint.textContent='ปุ่มทดสอบเปลี่ยนเฉพาะตัวอย่างใน Composer กด “กลับไปใช้ยอดจริง” เพื่อยกเลิก เมื่อมีข้อมูลสดเข้ามาจะกลับเป็นยอดจริงอัตโนมัติ';panel.append(hint);
 }else if(w.type==='donate_goal'){
  /* EasyDonate setup hidden until planned; saved credentials retained. */field('dg_goal_title','ชื่อเป้าหมาย','text','เป้าหมายโดเนต');
  field('dg_goal_amount','ยอดเป้าหมาย','number',1000);field('dg_start_amount','ยอดเริ่มต้น','number',0);field('dg_currency','สกุลเงิน','text','฿');
  section('🎨 รูปแบบและสี');field('dg_theme','รูปแบบ','text','neon',['neon','minimal','cute','liquid','segment']);
  for(const [key,label,color] of [['bar','สีแถบ','#10b981'],['bg','สีพื้น','#1a1a2e'],['font','สีข้อความ','#e5e7eb'],['current','สียอดปัจจุบัน','#10b981'],['goal','สียอดเป้าหมาย','#9ca3af']])field('dg_'+key+'_color',label,'color',color);
  field('dg_font_size','ขนาดตัวอักษร','number',16);field('dg_opacity','ความทึบ (0–100)','number',100);field('dg_title_align','ตำแหน่งชื่อ','text','left',['left','center','right']);field('dg_show_donor','แสดงผู้โดเนตล่าสุด','checkbox',true);
 }else{
  field('avatar_preset','ตัวละคร','text','',[['','รูปภาพของฉัน'],[w.avatar_preset==='man'?'man':'girl','หญิง'],['boy','ชาย']]/* 'man' = saved with the old default, shows the female set too */);
  field('avatar_mode','ตอบสนองเสียง','text','tts',[['tts','TTS'],['mic','ไมโครโฟน']]);
  section('🖼️ ภาพตัวละคร');for(const [role,label] of [['idle','ปกติ'],['talk','พูด'],['blink_idle','หลับตาปกติ'],['blink_talk','หลับตาพูด']]){
   const key='avatar_'+role+'_url',row=field(key,label);row.classList.add('comp-field-row-stack');const button=d.createElement('button');button.type='button';button.textContent='เลือกไฟล์';button.className='btn-comp-demo-action';button.id='compLegacyUpload_'+role;row.append(button);
   button.onclick=()=>{const picker=d.createElement('input');picker.type='file';picker.accept='image/*';picker.style.display='none';body.append(picker);picker.onchange=async()=>{try{const file=picker.files?.[0];if(!file)return;const response=await fetch('/api/playroom/import',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Filename':encodeURIComponent(file.name)},body:file});const data=await response.json();if(!response.ok || !data.url)throw Error(data.error || 'นำเข้าไม่สำเร็จ');w[key]=data.url;w.avatar_preset='';d.getElementById('compLegacy_'+key).value=data.url;d.getElementById('compLegacy_avatar_preset').value='';save();}catch(error){window.showToast?.(error.message);}finally{picker.remove();}};picker.click();};
  }
  section('⚙️ ภาพและการขยับ');field('avatar_fit_mode','การจัดภาพ','text','contain',['contain','cover','fill']);field('avatar_blink_rate','ช่วงกระพริบตา (วินาที)','number',4);
  field('avatar_mic_threshold','ระดับตรวจจับไมค์ (dB)','number',-35);field('avatar_mic_gain','ความดังไมค์ (%)','number',100);field('avatar_mic_device','อุปกรณ์ไมค์ (ว่าง = ค่าเริ่มต้น)');
  for(const [key,label,fallback] of [['bounce','ขยับเมื่อพูด',true],['breathing','หายใจ',true],['sway','โยกตัว',true],['flip_h','กลับภาพแนวนอน',false],['flip_v','กลับภาพแนวตั้ง',false]])field('avatar_'+key,label,'checkbox',fallback);
 }
},polish(body,type){
 if(!['avatar','donate_goal','viewer','image','video','alert','webcam'].includes(type))return;
 const d=body.ownerDocument;
 for(const panel of body.querySelectorAll('.comp-card-section')){
  let header=panel.querySelector(':scope > .comp-card-header'),content=panel.querySelector(':scope > .comp-card-body');
  if(!header)continue;if(!header.querySelector('.comp-card-title')){const title=d.createElement('span');title.className='comp-card-title';title.textContent=header.textContent;header.replaceChildren(title);}
  if(!content){content=d.createElement('div');content.className='comp-card-body';for(const node of [...panel.childNodes])if(node!==header)content.append(node);panel.append(content);}
  for(const field of [...content.children]){
   if(field.matches('input,select')){const row=d.createElement('div');row.className='comp-field-row'+(field.type==='text'?' comp-field-row-stack':'');const label=d.createElement('label');label.className='comp-field-label';label.htmlFor=field.id;label.textContent=field.tagName==='SELECT'?'การจัดภาพ':field.type==='text'?'URL ไฟล์หรือหน้าเว็บ':'ค่า';field.before(row);row.append(label,field);field.classList.add(field.tagName==='SELECT'?'cwc-select':'cwc-input');}
   else if(field.matches('label') && !field.querySelector('.comp-field-label')){field.className='comp-field-row';field.removeAttribute('style');const text=[...field.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join('').trim();[...field.childNodes].filter(n=>n.nodeType===3).forEach(n=>n.remove());const label=d.createElement('span');label.className='comp-field-label';label.textContent=text;field.prepend(label);const input=field.querySelector('input,select');if(input){input.className=input.tagName==='SELECT'?'cwc-select':input.type==='color'?'cwc-color-pick':'cwc-input';if(input.type==='checkbox'){const toggle=d.createElement('span');toggle.className='cwc-switch';input.before(toggle);toggle.append(input);const slider=d.createElement('span');slider.className='cwc-switch-slider';toggle.append(slider);}}}
   else if(field.tagName==='BUTTON')field.classList.add('comp-file-import-button');
  }
 }
}};
})();
