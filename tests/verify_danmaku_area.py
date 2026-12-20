"""Danmaku chat: the widget stays full screen; with "กำหนดพื้นที่แสดงเอง" on, the flying chat runs only inside the
owner's box. Checks: the OBS page puts the chat frame in that box (default: whole screen), the frame's own width is the
box (the chat's run and lanes follow it); in the Composer the box is drawn, moves by dragging, resizes by a corner,
stays inside the screen, the sliders follow, reset puts it back, the switch off gives the whole screen back, all saved.
usage: python tests/verify_danmaku_area.py"""
import json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-dmarea-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
DM = {'id': 'dm', 'type': 'chat', 'chatMode': 'danmaku', 'isDanmaku': True, 'title': 'แชทลอยหน้าจอ ดันมากุ', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'z': 3}
def save(extra):
    launch_dev._LAYOUT_CACHE = None
    launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': [{**DM, **extra}]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def wid():
    return json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'][0]
FR = "(()=>{const f=document.querySelector('iframe[data-legacy-chat]'),e=f&&f.closest('.composer-widget,[data-id]');if(!f)return null;const r=f.getBoundingClientRect(),q=e.getBoundingClientRect();return {f:[r.x,r.y,r.width,r.height].map(Math.round),w:[q.width,q.height].map(Math.round),iw:f.contentWindow?f.contentWindow.innerWidth:0}})()"
near = lambda a, b, t=2: all(abs(x - y) <= t for x, y in zip(a, b))
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    save({})
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    o = ctx.new_page()
    def obs():
        o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('iframe[data-legacy-chat]')", timeout=15000); o.wait_for_timeout(1200)
        return o.evaluate(FR)
    r = obs()
    check('OBS, area off: the chat frame fills the whole screen as before', r and near(r['f'], [0, 0, 1920, 1080]) and near(r['w'], [1920, 1080]), str(r))
    save({'dmArea': True, 'dmX': 200, 'dmY': 100, 'dmW': 800, 'dmH': 300})
    r = obs()
    check('OBS, area on: the widget is still full screen, the chat frame sits in the box', r and near(r['w'], [1920, 1080]) and near(r['f'], [200, 100, 800, 300]), str(r))
    check('OBS: inside the frame the screen is the box width (the chat runs across the box)', r and abs(r['iw'] - 800) <= 2, str(r and r['iw']))
    save({'dmArea': True, 'dmX': 1900, 'dmY': -50, 'dmW': 5000, 'dmH': 10})
    r = obs()
    check('OBS: odd numbers are kept inside the screen (width at most the screen, height at least 80)', r and near(r['f'], [0, 0, 1920, 80]), str(r))
    o.close()
    # Composer
    save({'dmArea': True, 'dmX': 200, 'dmY': 100, 'dmW': 800, 'dmH': 300})
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.wait_for_function("window.ComposerStudio && document.getElementById('widget-dm')", timeout=20000); cp.wait_for_timeout(1200)
    BOX = "(()=>{const b=document.querySelector('#widget-dm > .dm-area-box');if(!b)return null;const r=b.getBoundingClientRect(),s=document.getElementById('widget-dm').getBoundingClientRect(),k=1920/s.width;return {b:[(r.x-s.x)*k,(r.y-s.y)*k,r.width*k,r.height*k].map(Math.round),h:[...b.querySelectorAll('.dm-area-h')].filter(h=>getComputedStyle(h).display!=='none').length,pe:getComputedStyle(b).pointerEvents}})()"
    r = cp.evaluate(BOX)
    check('Composer: the box is drawn where it is saved; not selected = no handles, clicks pass through', r and near(r['b'], [200, 100, 800, 300], 3) and r['h'] == 0 and r['pe'] == 'none', str(r))
    cp.evaluate("ComposerStudio.selectWidget('dm')"); cp.evaluate("ComposerStudio.openWidgetSettings('dm')"); cp.wait_for_timeout(700)
    r = cp.evaluate(BOX)
    check('selected: 4 corner handles, the box takes the mouse', r and r['h'] == 4 and r['pe'] == 'auto', str(r))
    def scr(x, y):   # canvas point -> screen point
        return cp.evaluate(f"(()=>{{const s=document.getElementById('widget-dm').getBoundingClientRect(),k=s.width/1920;return [s.x+{x}*k,s.y+{y}*k]}})()")
    k = cp.evaluate("document.getElementById('widget-dm').getBoundingClientRect().width/1920")
    a = scr(600, 250); cp.mouse.move(*a); cp.mouse.down(); cp.mouse.move(a[0] + 300 * k, a[1] + 200 * k, steps=6); cp.mouse.up(); cp.wait_for_timeout(900)
    w = wid(); r = cp.evaluate(BOX)
    check('drag the box: it moves 300 right and 200 down, size kept, saved', abs(w['dmX'] - 500) <= 3 and abs(w['dmY'] - 300) <= 3 and w['dmW'] == 800 and w['dmH'] == 300 and r and near(r['b'], [500, 300, 800, 300], 4), f"{[w.get(x) for x in ('dmX','dmY','dmW','dmH')]} {r}")
    sl = cp.evaluate("['X','Y','W','H'].map(k=>+document.getElementById('cwcDm'+k).value)")
    check('the X / Y / width / height sliders follow the drag', near(sl, [w['dmX'], w['dmY'], w['dmW'], w['dmH']], 1), str(sl))
    a = scr(1300, 600); cp.mouse.move(*a); cp.mouse.down(); cp.mouse.move(a[0] + 200 * k, a[1] + 100 * k, steps=6); cp.mouse.up(); cp.wait_for_timeout(900)
    w = wid()
    check('drag the bottom-right corner: 200 wider, 100 taller, place kept', abs(w['dmW'] - 1000) <= 4 and abs(w['dmH'] - 400) <= 4 and abs(w['dmX'] - 500) <= 3 and abs(w['dmY'] - 300) <= 3, str([w.get(x) for x in ('dmX','dmY','dmW','dmH')]))
    a = scr(700, 400); cp.mouse.move(*a); cp.mouse.down(); cp.mouse.move(a[0] + 3000 * k, a[1] + 3000 * k, steps=6); cp.mouse.up(); cp.wait_for_timeout(900)
    w = wid()
    check('dragged far off: the box stops at the screen edge', w['dmX'] == 1920 - w['dmW'] and w['dmY'] == 1080 - w['dmH'], str([w.get(x) for x in ('dmX','dmY','dmW','dmH')]))
    check('the canvas widget itself stays full screen and in place', w['x'] == 0 and w['y'] == 0 and w['width'] == 1920 and w['height'] == 1080, str([w['x'], w['y'], w['width'], w['height']]))
    fr = cp.evaluate(FR)
    check('Composer: the chat frame follows the box', fr and abs(fr['iw'] - w['dmW']) <= 2, str(fr))
    cp.evaluate("(()=>{const s=document.getElementById('cwcDmW');s.value=600;s.dispatchEvent(new Event('input'));s.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(700)
    w = wid()
    check('width slider: 600, the box stays inside the screen', w['dmW'] == 600 and w['dmX'] + 600 <= 1920, str([w.get(x) for x in ('dmX','dmW')]))
    cp.evaluate("document.getElementById('cwcDmReset').click()"); cp.wait_for_timeout(700)
    w = wid(); r = cp.evaluate(BOX)
    check('reset: the box goes back to its starting size and place', all(x not in w for x in ('dmX', 'dmY', 'dmW', 'dmH')) and r and near(r['b'], [320, 60, 1280, 480], 3), f'{r}')
    cp.evaluate("(()=>{const c=document.getElementById('cwcDmArea');c.checked=false;c.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(700)
    w = wid(); fr = cp.evaluate(FR)
    check('switch off: no box, the chat frame fills the screen again, saved', not w.get('dmArea') and cp.evaluate(BOX) is None and fr and abs(fr['iw'] - 1920) <= 2, str(fr))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
