"""Answer the app's own question boxes (src/app_dialog.js) in tests by pressing their real buttons."""
# Playwright runs init scripts only in a popup's first, blank document, so every page also arms the tool windows it opened.
JS = """(()=>{const arm=w=>{let d;try{if(!w||w.closed)return;d=w.document}catch(_){return}
 if(!d.__dlgWatch){d.__dlgWatch=1;
  new w.MutationObserver(ms=>{for(const m of ms)for(const n of m.addedNodes)if(n.classList&&n.classList.contains('bp3dlg'))setTimeout(async()=>{
   const a=await w.bp3TestAnswer(n.querySelector('.bp3dlg-msg').textContent,n.dataset.kind);
   if(a===null&&n.dataset.kind!=='alert'){n.querySelector('.no').click();return;}
   const i=n.querySelector('input');if(i&&typeof a==='string')i.value=a;n.querySelector('.ok').click();},30)}).observe(d,{childList:true,subtree:true});}
 for(const p of Object.values(w._popoutWindows||{}))arm(p);};
arm(window);if(!window.__dlgArm)window.__dlgArm=setInterval(()=>arm(window),100)})()"""


def auto_answer(target, fn):
    """target: a page or a context. fn(message, kind) returns the text to type, True for OK, None to cancel."""
    target.expose_binding('bp3TestAnswer', lambda source, message, kind: fn(message, kind))
    target.add_init_script(JS)
    for page in (target.pages if hasattr(target, 'pages') else [target]):
        page.evaluate(JS)
