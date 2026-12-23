"""Plugins can add their own section to the OBS Dock: a page of another program on this PC (127.0.0.1).
usage: python tests/verify_plugin_dock.py (after npm run build)"""
import json, os, sys, tempfile, threading, socket
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
tmp = Path(tempfile.mkdtemp(prefix='bp3-plgdock-')); os.environ.update(BP3_TEST_ISOLATE='1', BP3_DATA_DIR=str(tmp))
import launch_dev as L
from plugin_manager import plugin_manager as PM
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from playwright.sync_api import sync_playwright
L.LAYOUT_FILE = str(tmp / 'l.json'); L._LAYOUT_CACHE = None
L.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': []}]})
PM.plugins_dir = tmp / 'plugins'; PM.plugins_dir.mkdir()   # never the owner's own plugins
srv = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_port}'
res, errs, hits = [], [], []
def check(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d != '' and not ok else ''), flush=True)
s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
class Prog(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        hits.append(self.path); b = b"<!doctype html><button id=b onclick=\"this.textContent='clicked'\">Smile</button><script>parent.postMessage({type:'dock-height',height:77},'*');window.got=[];addEventListener('message',e=>{if(e.source===parent)got.push(e.data)});try{parent.document.title='x';document.body.dataset.r='in'}catch(e){document.body.dataset.r='out'}</script>"
        self.send_response(200); self.send_header('Content-Type', 'text/html'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
class Srv(ThreadingHTTPServer):
    allow_reuse_address = True
    def handle_error(self, *a): pass   # the browser dropped a page it no longer needs
def prog(): x = Srv(('127.0.0.1', PORT), Prog); threading.Thread(target=x.serve_forever, daemon=True).start(); return x
def plugin(pid, dock, perms=('dock_page',)):
    d = PM.plugins_dir / pid; d.mkdir(exist_ok=True); (d / 'plugin.json').write_text(json.dumps({'id': pid, 'name': pid, 'api_version': 1, 'permissions': list(perms), 'dock': dock}, ensure_ascii=False), encoding='utf-8')
def status(pid): return next(i for i in json.loads(PM.handle_http('GET', '/api/plugins', '', None, {})[2])['plugins'] if i['id'] == pid)
def docks(host=B[7:]): return json.loads(PM.handle_http('GET', '/api/plugins/dock', '', None, {'Host': host})[2])['docks']
def switch(pid, on): return json.loads(PM.handle_http('POST', '/api/plugins/enable', '', json.dumps({'id': pid, 'enabled': on, 'granted': ['dock_page']}).encode(), {'X-BP3-Plugin': '1'})[2])
U = f'http://127.0.0.1:{PORT}/dock?embed=1'
bad = ['https://example.com/', 'http://example.com:5000/', 'http://localhost:5000/', 'http://127.0.0.1/', 'http://127.0.0.1:80/', 'http://127.0.0.1:99999/', 'http://127.0.0.1:5000@example.com/', 'http://127.0.0.1:5000.example.com/', 'javascript:alert(1)', U + '#"><script>', U + '\n', None, 5]
for i, u in enumerate(bad): plugin(f'bad{i}', {'url': u})
plugin('badtype', 'x'); plugin('noperm', {'url': U}, ())
check('only a program on this PC is accepted', all(status(f'bad{i}')['status'] == 'invalid' for i in range(len(bad))), [bad[i] for i in range(len(bad)) if status(f'bad{i}')['status'] != 'invalid'])
check('a wrong dock entry or a missing permission is refused with a reason', all(status(k)['status'] == 'invalid' and status(k)['reason'] for k in ('badtype', 'noperm')))
for i in range(len(bad)): (PM.plugins_dir / f'bad{i}' / 'plugin.json').unlink(); (PM.plugins_dir / f'bad{i}').rmdir()
for k in ('badtype', 'noperm'): (PM.plugins_dir / k / 'plugin.json').unlink(); (PM.plugins_dir / k).rmdir()
plugin('panel', {'url': U, 'title': 'แผงทดสอบ', 'title_en': 'Test panel'}); plugin('own', {'url': f'{B}/index.html'})
check('off by default: nothing in the Dock', docks() == [] and status('panel')['status'] == 'disabled')
switch('own', True); check("the app's own port is never shown", docks() == [])
CARD = '#mod_plg_panel'
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    def ctx(lang):
        c = br.new_context(viewport={'width': 420, 'height': 900}); c.add_init_script("try{if(!localStorage.bp3_lang)localStorage.setItem('bp3_lang','%s');localStorage.setItem('bp3_master_tts','false')}catch(e){}" % lang)
        c.on('page', lambda g: g.on('pageerror', lambda e: errs.append(str(e)[:200]))); return c
    c = ctx('th'); d = c.new_page(); d.goto(B + '/dock.html'); d.wait_for_timeout(1200)
    base = d.evaluate("()=>[...document.querySelectorAll('#dockContainer>.section-card')].map(e=>e.dataset.module)")
    check('no plugin on: no extra section', d.locator(CARD).count() == 0 and not any(x.startswith('plg_') for x in base))
    # switched on the way a user does it
    a = c.new_page(); a.goto(B + '/index.html'); a.wait_for_function("typeof openToolWindow==='function'"); a.wait_for_timeout(1500)
    a.evaluate("openToolWindow('settings','plugins')"); a.wait_for_selector('#plgList [data-plg-toggle]', state='attached', timeout=9000)
    a.evaluate("()=>{const i=[...document.querySelectorAll('#plgList .section-card')].findIndex(x=>x.textContent.includes('panel'));const t=document.querySelectorAll('#plgList [data-plg-toggle]')[i];t.checked=true;t.dispatchEvent(new Event('change',{bubbles:true}))}"); a.wait_for_timeout(300)
    ask = a.evaluate("document.getElementById('plgApprove').textContent"); check('the user is asked first', 'แสดงหน้าของโปรแกรมอื่นในเครื่องนี้ใน Dock ของ OBS' in ask, ask)
    a.evaluate("document.getElementById('plgYes').click()"); d.bring_to_front(); d.wait_for_selector(CARD, timeout=20000); a.close()
    check('program not running: one short line, no page', d.locator(CARD + ' .plg-dock-off').is_visible() and d.locator(CARD + ' iframe').count() == 0 and 'ยังไม่เปิด' in d.locator(CARD).inner_text())
    P = prog(); d.wait_for_selector(CARD + ' iframe', timeout=12000); d.wait_for_timeout(600); f = d.frame_locator(CARD + ' iframe')
    check('program started: its page appears by itself, line gone', f.locator('#b').is_visible() and not d.locator(CARD + ' .plg-dock-off').is_visible())
    check('language is passed on', hits and 'lang=th' in hits[-1] and 'embed=1' in hits[-1], hits[-1:])
    check('height follows the page', d.locator(CARD + ' iframe').bounding_box()['height'] == 77, d.locator(CARD + ' iframe').bounding_box())
    f.locator('#b').click(); check('its buttons work', f.locator('#b').inner_text() == 'clicked')
    check('the page cannot reach into the Dock', f.locator('body').get_attribute('data-r') == 'out')
    d.evaluate("()=>window.postMessage({height:999},'*')"); d.wait_for_timeout(200); check('height from anyone else is ignored', d.locator(CARD + ' iframe').bounding_box()['height'] == 77)
    n = len(hits); d.evaluate("()=>{toggleModuleVisibility('ask',false);toggleModuleVisibility('ask',true)}"); d.wait_for_timeout(5500); check('it does not reload while the Dock is used', len(hits) == n and f.locator('#b').inner_text() == 'clicked', len(hits) - n)
    names = d.evaluate("()=>[...document.querySelectorAll('#settingsModuleList .module-setting-label')].map(e=>e.textContent.trim())"); check('listed in the Dock settings', 'แผงทดสอบ' in names, names)
    # to the top, fold, then reload the Dock
    d.evaluate("()=>{let i;while((i=_moduleState.findIndex(m=>m.key==='plg_panel'))>0)moveModule(i,-1)}"); d.locator(CARD + ' .plg-dock-title').click(); d.wait_for_timeout(300)
    top = "()=>[...document.querySelectorAll('#dockContainer>.section-card')].map(e=>e.dataset.module).filter(k=>k!=='giveaway')[0]"
    d.reload(); d.wait_for_selector(CARD, state='attached', timeout=9000); d.wait_for_timeout(500)
    check('place and fold are kept after a reload', d.evaluate(top) == 'plg_panel' and 'collapsed' in d.locator(CARD).get_attribute('class'), d.evaluate(top)); d.locator(CARD + ' .plg-dock-title').click()
    d.locator('#mod_status .section-title').click(button='right'); check('the right-click menu is a full menu', d.locator('#dockContextMenu').bounding_box()['height'] > 25, d.locator('#dockContextMenu').bounding_box()); d.keyboard.press('Escape'); d.mouse.click(5, 5)
    d.locator(CARD + ' .plg-dock-title').click(button='right'); d.locator('#dockContextMenu >> text=ซ่อน').first.click(); d.wait_for_timeout(300); check('right-click hides it', not d.locator(CARD).is_visible())
    d.evaluate("()=>toggleModuleVisibility('plg_panel',true)")
    switch('panel', False); d.wait_for_selector(CARD, state='detached', timeout=9000); check('plugin off: the section is gone, the others stay', sorted(d.evaluate("()=>[...document.querySelectorAll('#dockContainer>.section-card')].map(e=>e.dataset.module)")) == sorted(base))
    d.evaluate("()=>{moveModule(0,1);moveModule(1,-1)}"); switch('panel', True); d.wait_for_selector(CARD, timeout=20000); d.wait_for_timeout(500); check('on again: back in its old place', d.evaluate(top) == 'plg_panel', d.evaluate(top))
    d.wait_for_selector(CARD + ' iframe', timeout=9000); P.shutdown(); P.server_close(); d.wait_for_selector(CARD + ' iframe', state='detached', timeout=12000); check('program closed: the line is back', d.locator(CARD + ' .plg-dock-off').is_visible())
    c.close(); c = ctx('en'); d = c.new_page(); d.goto(B + '/dock.html'); d.wait_for_selector(CARD, timeout=9000); d.evaluate("BP3I18N.setLang('en')"); d.wait_for_timeout(700)
    t = d.locator(CARD).inner_text(); check('English: title and line', 'test panel' in t.lower() and "This section's program isn't running" in t, t)
    P = prog(); d.wait_for_selector(CARD + ' iframe', timeout=12000); d.wait_for_timeout(500); check('English: the page gets lang=en', 'lang=en' in hits[-1], hits[-1])
    # the Dock's theme: colours reach the page, it is not reloaded, and a page without color-scheme stays see-through
    fr = next(f for f in d.frames if f.url.startswith(f'http://127.0.0.1:{PORT}')); n = len(hits); bad_t = []; seen = set()
    rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    from PIL import Image; import io
    for th in d.evaluate("()=>DOCK_THEMES.map(t=>t[0])"):
        d.evaluate("t=>applyDockTheme(t)", th); d.wait_for_timeout(350); m = fr.evaluate("got[got.length-1]"); c2 = m['colors']; seen.add(c2['bg'])
        card = d.evaluate("s=>getComputedStyle(document.querySelector(s)).backgroundColor", CARD); shot = Image.open(io.BytesIO(d.locator(CARD + ' iframe').screenshot())).convert('RGB'); px = shot.getpixel((shot.width - 6, shot.height - 6))
        lum = lambda h: sum(a * b for a, b in zip(rgb(h), (.299, .587, .114)))
        ok = m['type'] == 'bp3-theme' and m['theme'] == th and 'rgb(%d, %d, %d)' % rgb(c2['bg']) == card and max(abs(a - b) for a, b in zip(px, rgb(c2['bg']))) <= 2 and (m['scheme'] == 'light') == (th in ('light', 'system')) and abs(lum(c2['text']) - lum(c2['panel'])) > 90 and all(len(v) == 7 for v in c2.values())
        if not ok: bad_t.append((th, m, card, px))
    check('all 8 themes: right colours, see-through page', not bad_t and len(seen) == 8, bad_t[:2]); check('a theme change does not reload the page', len(hits) == n)
    k = fr.evaluate("()=>{const k=got.length;parent.postMessage({type:'bp3-theme?'},'*');return k}"); d.wait_for_timeout(300); check('the page can ask for the colours', fr.evaluate("got.length") == k + 1)
    d.evaluate("()=>applyDockTheme('default')"); br.close()
check('no page errors', not errs, errs[:3]); print('ALL PASS' if all(res) else 'SOME FAILED', len(res)); sys.stdout.flush(); os._exit(0 if all(res) else 1)
