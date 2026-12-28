import sys,json,tempfile,threading,hashlib
from pathlib import Path
sys.dont_write_bytecode=True;root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
import launch_dev
out=Path(sys.argv[1]);results=[];errors=[]
def check(name,ok):
 print(name,ok,flush=True);results.append({'test':name,'status':'PASS' if ok else 'FAIL'});assert ok,name
original=Path(launch_dev.LAYOUT_FILE);digest=hashlib.sha256(original.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix='bp3-cursor-') as folder:
 launch_dev.LAYOUT_FILE=str(Path(folder)/'layout.json');launch_dev._LAYOUT_CACHE=None;launch_dev.save_layout({'pages':[{'id':'cursor','widgets':[]}],'activePageId':'cursor'})
 server=ThreadingHTTPServer(('127.0.0.1',0),launch_dev.QuietHandler);threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as play:
   browser=play.chromium.launch(headless=True);context=browser.new_context(viewport={'width':1920,'height':1080});context.route('https://**/*',lambda r:r.abort());context.on('page',lambda p:p.on('pageerror',lambda e:errors.append(str(e))));app=context.new_page();app.set_default_timeout(8000);app.goto(base+'/index.html')
   # Giveaway rail is gated (src/index.html bp3-giveaway-gate): 20 clicks on the local status dot turn it on.
   for _ in range(20):app.locator('#statusDotLocal').click()
   app.locator('#btnRailGw').wait_for(state='visible')
   for rail in ['#btnRailAsk','#btnRailGw','#btnRailRandomizer','#btnRailPopupInfo','#btnRailSettings']:  # #btnRailPlayroom dropped: hidden in shipped UI (display:none !important, no other entry)
    with app.expect_popup() as info:app.locator(rail).click()
    popup=info.value;popup.set_default_timeout(8000);popup.wait_for_load_state('domcontentloaded');popup.locator('.win-resize-handle').first.wait_for(state='attached')
    check('Detached tool hides embedded resize grip '+rail,popup.locator('.win-resize-handle').count()>0 and not popup.locator('.win-resize-handle').first.is_visible())
    popup.locator('.win-resize-handle').first.dispatch_event('pointerdown',{'button':0,'pointerId':1,'buttons':1});popup.mouse.up()
    check('Detached grip cannot lock parent cursor '+rail,app.evaluate("!document.body.classList.contains('win-is-resizing') && !document.body.style.cursor"))
    popup.close(run_before_unload=True)
   # Docked (embedded) tool-window checks removed: tools always open as pop-outs now (src/index.html `_autoPopoutWindows = true; // All tools open in separate windows.`),
   # and the dock-back button .btn-popout-toggle no longer exists in any window (dockBackToolWindow() has no caller), so the embedded resize grip is unreachable for users.
   check('No JavaScript errors',not errors);browser.close()
 finally:
  server.shutdown();server.server_close();check('Production profile unchanged',hashlib.sha256(original.read_bytes()).hexdigest()==digest);(out/'cursor-windows.json').write_text(json.dumps({'results':results,'errors':errors},ensure_ascii=False,indent=2),encoding='utf-8')
