import sys,json,tempfile,threading,hashlib,time
from pathlib import Path
sys.dont_write_bytecode=True;root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
import launch_dev
out=Path(sys.argv[1]);results=[];errors=[]
def check(name,ok):
 print(name,ok,flush=True);results.append({'test':name,'status':'PASS' if ok else 'FAIL'});assert ok,name
original=Path(launch_dev.LAYOUT_FILE);digest=hashlib.sha256(original.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix='bp3-cursor-skin-') as folder:
 launch_dev.LAYOUT_FILE=str(Path(folder)/'layout.json');launch_dev._LAYOUT_CACHE=None;launch_dev.save_layout({'pages':[{'id':'cursor','widgets':[]}],'activePageId':'cursor'})
 server=ThreadingHTTPServer(('127.0.0.1',0),launch_dev.QuietHandler);threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as play:
   browser=play.chromium.launch(headless=True,args=['--window-position=100,100']);context=browser.new_context(viewport={'width':1400,'height':850});context.route('https://**/*',lambda r:r.abort());context.on('page',lambda p:p.on('pageerror',lambda e:errors.append(str(e))));app=context.new_page();app.set_default_timeout(8000);app.goto(base+'/index.html');app.wait_for_load_state('load');app.bring_to_front()
   # The Ragnarok cursor skin was removed on purpose (WORKLOG 2026-10-31 'Return all cursor visuals to Windows defaults': loader removed from the app and popouts,
   # assets/cursors excluded from dist). The animated-frame checks no longer apply; this now verifies every surface keeps native Windows cursors.
   check('Main app loads no custom cursor skin',app.evaluate("!window.BP3CursorSkin && !document.getElementById('bp3-cursor-skin-style') && !document.querySelector('script[src*=ragnarok_cursor_skin]')"))
   app.evaluate("""()=>{const area=document.createElement('div');area.id='cursorAuditArea';area.style.cssText='position:fixed;left:100px;top:150px;width:1000px;height:400px;z-index:999999;background:#222';for(const [id,cursor] of Object.entries({normal:'default',link:'pointer',vertical:'ns-resize',horizontal:'ew-resize',diagonal:'nwse-resize',otherDiagonal:'nesw-resize',text:'text',wait:'wait',grab:'grab'})){const e=document.createElement('div');e.id='cursorAudit_'+id;e.textContent=id;e.style.cssText='display:inline-block;width:100px;height:100px;cursor:'+cursor;area.append(e);}const input=document.createElement('input');input.id='cursorAudit_input';input.value='Windows text cursor';area.append(input);document.body.append(area);} """)
   for role,keyword in [('normal','default'),('link','pointer'),('vertical','ns-resize'),('horizontal','ew-resize'),('diagonal','nwse-resize'),('otherDiagonal','nesw-resize'),('text','text'),('wait','wait'),('grab','grab')]:
    item=app.locator('#cursorAudit_'+role);item.hover();app.wait_for_timeout(150);check(keyword+' stays native Windows cursor',item.evaluate('e=>getComputedStyle(e).cursor')==keyword and app.locator('[data-bp3-cursor]').count()==0)
   app.locator('#cursorAudit_input').hover();app.wait_for_timeout(80);check('Text input retains Windows I-beam',app.locator('#cursorAudit_input').get_attribute('data-bp3-cursor') is None and app.locator('#cursorAudit_input').evaluate('e=>getComputedStyle(e).cursor') in ('text','auto'))
   app.evaluate("document.getElementById('cursorAuditArea').remove()")
   with app.expect_popup() as info:app.locator('#btnRailAsk').click()
   popup=info.value;popup.set_default_timeout(8000);popup.wait_for_load_state('domcontentloaded');button=popup.locator('#askFooterIdle button.primary[onclick="startAskPoll()"]');button.hover();popup.wait_for_timeout(150);check('Detached tool button uses native pointer, no skin',button.evaluate("e=>getComputedStyle(e).cursor==='pointer'") and popup.evaluate("!window.BP3CursorSkin && !document.querySelector('[data-bp3-cursor]')"))
   popup.locator('#askQuestion').hover();popup.wait_for_timeout(80);check('Detached tool text input stays native',popup.locator('#askQuestion').get_attribute('data-bp3-cursor') is None);popup.close(run_before_unload=True)
   overlay=context.new_page();overlay.goto(base+'/?p=1');check('OBS Overlay has no custom skin script or markers',overlay.evaluate("!window.BP3CursorSkin && !document.querySelector('[data-bp3-cursor]')"));check('No JavaScript errors',not errors);browser.close()
 finally:
  server.shutdown();server.server_close();check('Production profile unchanged',hashlib.sha256(original.read_bytes()).hexdigest()==digest);(out/'cursor-skin.json').write_text(json.dumps({'results':results,'errors':errors,'scope':'Native CSS cursor keywords in Chromium (skin removed 2026-10-31); no physical Windows cursor capture assertion.'},ensure_ascii=False,indent=2),encoding='utf-8')
