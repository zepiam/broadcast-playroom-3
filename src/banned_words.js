/* Local profanity filtering; emote segments are preserved. */
(() => {
 const key='bp3_banned_words_v1';let saved;
 try{saved=JSON.parse(localStorage.getItem(key)||'null');}catch(_){saved=null;}
 const parse=saved=>({words:typeof saved?.words==='string'?saved.words:'ควย',display:saved?.display==='censor'?'censor':'hide',tts:saved?.tts==='remove'?'remove':'skip'});
 let state=parse(saved);
 function persist(){localStorage.setItem(key,JSON.stringify(state));window.BP3SyncBotBlocklist?.();}
 function pattern(){const words=state.words.split(/\r?\n/).map(x=>x.trim()).filter(Boolean).sort((a,b)=>b.length-a.length);return words.length?new RegExp(words.map(w=>w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|'),'giu'):null;}
 function refresh(){const root=window._toolWindowNodes?.settings || document;const get=id=>root.querySelector?.('#'+id), list=get('bannedWordsList');if(!list)return;
  if(list.value!==state.words)list.value=state.words;
  get('bannedDisplayCensor').checked=state.display==='censor';get('bannedDisplayHide').checked=state.display==='hide';
  get('bannedMuteAll').checked=state.tts==='skip';get('bannedMuteRow').hidden=state.display==='hide';   // a hidden message is never read, so there is nothing to choose
 }
 window.BP3BannedWords={
  words(){return state.words.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);},
  apply(msg){
   const speech=window.BP3ChatContent.speakable(msg), re=pattern();
   if(!re || (msg.event && msg.event!=='message') || !re.test(speech))return {display:msg,hide:false,speech};
   const remove=value=>String(value || '').replace(re,' '), mask=value=>String(value || '').replace(re,'***');
   const spoken=state.tts==='remove'?remove(speech).replace(/\s+/g,' ').trim():'';
   if(state.display==='hide')return {display:msg,hide:true,speech:spoken,matched:true};
   const segments=window.BP3ChatContent.parts(msg).map(part=>part.type==='text'?{...part,content:mask(part.content)}:part.type==='emoji'?{type:'emoji',char:part.content}:part);
   const display={...msg,segments,text:mask(msg.text),raw_text:mask(msg.raw_text),original_text:mask(msg.original_text),is_translated:!!msg.is_translated};
   return {display,hide:false,speech:spoken,matched:true};
  },
  importLegacy(tools){
   if(!Array.isArray(tools?.banned_words) || localStorage.getItem(key))return;
   state.words=tools.banned_words.map(String).join('\n');persist();refresh();
  }
 };
 function init(){
  const on=(id,type,change)=>document.getElementById(id)?.addEventListener(type,e=>{change(e.target);persist();refresh();});
  on('bannedWordsList','input',el=>{state.words=el.value;});
  on('bannedDisplayCensor','change',()=>{state.display='censor';});on('bannedDisplayHide','change',()=>{state.display='hide';});
  on('bannedMuteAll','change',el=>{state.tts=el.checked?'skip':'remove';});
  refresh();
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
 // Settings opens as its own window: take its saved changes here at once (the main window reads chat aloud)
 window.addEventListener('storage',e=>{if(e.key!==key)return;let next=null;try{next=JSON.parse(e.newValue||'null');}catch(_){}state=parse(next);refresh();window.BP3SyncBotBlocklist?.();});
})();
