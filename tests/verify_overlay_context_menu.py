import os,sys,tempfile,threading
from pathlib import Path
os.environ['BP3_EDITION']='lite';sys.path.insert(0,str(Path(__file__).resolve().parents[1]));sys.dont_write_bytecode=True
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
import launch_dev
with tempfile.TemporaryDirectory() as tmp:
 launch_dev.LAYOUT_FILE=str(Path(tmp)/'layout.json');launch_dev._LAYOUT_CACHE=None;launch_dev.save_layout({'activePageId':'a','pages':[{'id':'a','widgets':[]}]})
 server=ThreadingHTTPServer(('127.0.0.1',0),launch_dev.QuietHandler);threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch();ctx=browser.new_context(viewport={'width':1600,'height':900});page=ctx.new_page();page.goto(base+'/index.html')
   # v3.57 removed the topbar Overlay button and its right-click menu; the same two actions now live in Composer (live test) and Settings > OBS.
   with ctx.expect_page() as opened:page.locator('#btnRailComposer').click()
   composer=opened.value;composer.wait_for_load_state('domcontentloaded')
   with ctx.expect_page() as opened:composer.locator('#btnCompTestBrowser').click()
   preview=opened.value;preview.wait_for_load_state();assert preview.url==base+'/?p=1&test=1',preview.url;preview.close()
   with ctx.expect_page() as opened:page.locator('#btnRailSettings').click()
   settings=opened.value;settings.wait_for_load_state();settings.wait_for_function("[...document.querySelectorAll('.settings-section-pane')].some(e=>getComputedStyle(e).display!=='none')");settings.locator('#nav-sec-obs').click();settings.locator('#sec-obs').wait_for(state='visible');print('PASS Composer live test opens active server preview and OBS settings');browser.close()
 finally:server.shutdown();server.server_close()
