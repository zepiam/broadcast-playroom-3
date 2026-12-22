"""Input Display widget (input_display): keyboard keys, mouse buttons, wheel, mouse direction and game controller.
Server: the stream refuses other websites, sends each page only the keys its widgets show, stops reading once no page
listens; the real Windows reader starts and stops cleanly (it is never fed keys by this test).
OBS page: every layout drawn, held keys light up in the chosen colour and go dark when let go, fast taps flicker, the
wheel flashes once, the mouse circle's line points the way the mouse moves and settles back, Xbox and PlayStation pads
(buttons, triggers, sticks, the pad drawing follows the pad plugged in), no never-ending animations.
Composer: the button in the decoration group, the folding cards, every setting saved, English.
The test fakes the input inside its own server: it never reads the owner's keyboard, mouse or pad.
usage: python tests/verify_input_display.py"""
import json, os, socket, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
import input_monitor as IM
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from dialog_helper import auto_answer
tmp = Path(tempfile.mkdtemp(prefix='bp3-input-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)

# ── the real reader: starts its hidden window, stops when the last listener leaves ──
real = IM.InputMonitor()
l = real.subscribe(['W'], True, False); first = l.q.get(timeout=3); time.sleep(0.8)
alive = bool(real._hwnd) and real._kb_thread.is_alive() and not real.error
real.unsubscribe(l); real._kb_thread.join(3)
check('the Windows reader starts with the first listener and stops with the last', alive and not real._kb_thread.is_alive() and real._hwnd is None and first == {'k': [], 'm': []}, real.error)

# ── a fake reader for everything else ──
M = IM.monitor
def ensure():
    if not (M._send_thread and M._send_thread.is_alive()):
        M._stop.clear(); M._send_thread = threading.Thread(target=M._sender, daemon=True); M._send_thread.start()
M._ensure_running = ensure
PSID = 'j:054c:09cc'
def fake(keys=(), mouse=(), wheel=0, move=None, pad=None, pads=None, last=None):
    if pads is None:   # one pad, as the first Xbox slot
        pads = {'x0': pad} if pad else {}; last = 'x0' if pad else None
    names = {'x0': 'Xbox Controller 1', 'x1': 'Xbox Controller 2', PSID: 'Wireless Controller'}
    with M.lock:
        M.down = set(keys); M.mdown = set(mouse); M.wheel = wheel
        M.pads = pads; M.pad_last = last; M.pad = pads.get(last) if last else None
        M.pad_list = [{'id': k, 'name': names.get(k, k), 'kind': v['kind']} for k, v in pads.items()]
        if move: M.move = [float(move[0]), float(move[1])]
    M._push()

srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
def status(headers):
    try:
        r = urllib.request.urlopen(urllib.request.Request(B + '/api/input/stream?keys=W', headers=headers), timeout=3); r.close(); return r.status
    except urllib.error.HTTPError as e:
        return e.code
check('other websites are refused', status({'Origin': 'http://evil.example'}) == 403 and status({'Origin': 'http://localhost:1'}) == 403 and status({'Sec-Fetch-Site': 'cross-site'}) == 403)
time.sleep(0.3)
# raw stream: only the keys asked for come through
s = socket.create_connection(('127.0.0.1', srv.server_port), timeout=3)
s.sendall(f'GET /api/input/stream?keys=W,SPACE&mouse=0 HTTP/1.1\r\nHost: 127.0.0.1:{srv.server_port}\r\n\r\n'.encode())
time.sleep(0.4); fake(keys=['W', 'Q', 'H']); time.sleep(0.4)
raw = b''
try:
    while b'"W"' not in raw: raw += s.recv(4096)
except socket.timeout:
    pass
s.close()
msgs = [json.loads(x[6:]) for x in raw.decode('utf-8', 'replace').split('\n') if x.startswith('data: ')]
check('a page gets only the keys it asked for, and no mouse when it did not ask', msgs and msgs[-1] == {'k': ['W']} and b'200 OK' in raw, str(msgs))
fake()
t0 = time.time()
while M.listeners and time.time() - t0 < 6: time.sleep(0.2)
t_stop = time.time() - t0
check('the reader stops within a few seconds once nobody listens', not M.listeners and M._stop.is_set(), f'{t_stop:.1f} s')

def save(widgets):
    launch_dev._LAYOUT_CACHE = None
    launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': widgets}]})
def layout_widgets():
    return json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets']
W = lambda i, y, **k: {'id': i, 'type': 'input_display', 'x': 0, 'y': y, 'width': 600, 'height': 180, **k}
XPAD = {'kind': 'xbox', 'b': ['A', 'LB', 'UP'], 'lt': 0.5, 'rt': 0.0, 'lx': 1.0, 'ly': 0.0, 'rx': 0.0, 'ry': -1.0}
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    # ── OBS page ──
    save([W('f', 0), W('w', 190, idLayout='wasd', idMouse=False, idStyle='light', idAcc='#ef4444'), W('m', 380, idLayout='mouse', idLine=False, idStyle='glass'),
          W('x', 570, idLayout='pad', idPad='xbox'), W('a', 760, idLayout='pad'), W('p', 950, idLayout='pad', idPad='ps', idStyle='outline'),
          W('r', 950, idLayout='arrows', idMouse=False), W('u', 950, idLayout='fps_plus'), W('k', 1140, idLayout='pad', idPad='arcade'), W('d', 1140, idLayout='pad', idPadDev=PSID)])
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function("document.querySelectorAll('.id-host').length===10", timeout=15000)
    t0 = time.time()
    while not M.listeners and time.time() - t0 < 8: time.sleep(0.2)
    time.sleep(0.5)
    L = list(M.listeners)
    want = {'TAB', 'Q', 'W', 'E', 'R', 'SHIFT', 'A', 'S', 'D', 'F', 'CTRL', 'SPACE', 'V', 'UP', 'DOWN', 'LEFT', 'RIGHT',
            'ESC', '1', '2', '3', '4', '5', '6', 'T', 'CAPS', 'G', 'Z', 'X', 'C', 'B', 'ALT', 'M'}
    check('one stream for the page, asking only for the keys on its widgets, with mouse and pad', len(L) == 1 and L[0].keys == want and L[0].mouse and L[0].pad, str(L and sorted(L[0].keys)))
    Q = "id=>{const h=document.querySelector('.id-host[data-id-w=\"'+id+'\"]');return {keys:[...h.querySelectorAll('g.id-k[data-k]')].map(g=>g.dataset.k).filter(Boolean),ring:!!h.querySelector('.id-ring'),line:!!h.querySelector('.id-line'),pk:[...h.querySelectorAll('g[data-pk]')].map(g=>g.dataset.pk),text:h.textContent,cls:h.className}}"
    g = {k: o.evaluate(Q, k) for k in 'fwmxapru'}
    check('FPS layout: the FPS keys plus the mouse with its direction circle and line',
          g['f']['keys'][:13] == ['TAB', 'Q', 'W', 'E', 'R', 'SHIFT', 'A', 'S', 'D', 'F', 'CTRL', 'SPACE', 'V'] and {'M1', 'M2', 'M3', 'M4', 'M5', 'WU', 'WD'} <= set(g['f']['keys']) and g['f']['ring'] and g['f']['line'], str(g['f']['keys']))
    check('WASD without the mouse', g['w']['keys'] == ['W', 'A', 'S', 'D', 'SPACE'] and not g['w']['ring'], str(g['w']['keys']))
    check('mouse only, the circle without its line when switched off', set(g['m']['keys']) == {'M1', 'M2', 'M3', 'M4', 'M5', 'WU', 'WD'} and g['m']['ring'] and not g['m']['line'])
    check('arrow keys and the full FPS layout', g['r']['keys'] == ['UP', 'SPACE', 'LEFT', 'DOWN', 'RIGHT'] and len(g['u']['keys']) == 29 + 7, f"{g['r']['keys']} {len(g['u']['keys'])}")
    pk = {'A', 'B', 'X', 'Y', 'LB', 'RB', 'BACK', 'START', 'LS', 'RS', 'UP', 'DOWN', 'LEFT', 'RIGHT', 'HOME'}
    check('Xbox pad and PlayStation pad drawn with every button', set(g['x']['pk']) == pk and set(g['p']['pk']) == pk | {'PAD'} and 'Y' in g['x']['text'] and '✕' in g['p']['text'] and '△' in g['p']['text'])
    check('the four styles', 'id-s-dark' in g['f']['cls'] and 'id-s-light' in g['w']['cls'] and 'id-s-glass' in g['m']['cls'] and 'id-s-outline' in g['p']['cls'])
    # held keys
    fake(keys=['W', 'SPACE'], mouse=['M1']); o.wait_for_function("document.querySelector('.id-host[data-id-w=\"f\"] g[data-k=\"W\"]').classList.contains('on')", timeout=3000)
    o.wait_for_timeout(250)
    st = o.evaluate("""(()=>{const on=[...document.querySelectorAll('g.id-k.on')].map(g=>g.closest('.id-host').dataset.idW+':'+g.dataset.k).sort();
       const f=(id,k)=>getComputedStyle(document.querySelector('.id-host[data-id-w=\"'+id+'\"] g[data-k=\"'+k+'\"] .id-cap')).fill;
       return {on,fw:f('f','W'),ww:f('w','W'),fq:f('f','Q')}})()""")
    check('held keys and mouse buttons light up on every widget that has them, nothing else',
          st['on'] == sorted(['f:W', 'f:SPACE', 'f:M1', 'w:W', 'w:SPACE', 'm:M1', 'u:W', 'u:SPACE', 'u:M1', 'r:SPACE']), str(st['on']))
    check('in the chosen colour (cyan by default, red where set)', st['fw'] == 'rgb(34, 211, 238)' and st['ww'] == 'rgb(239, 68, 68)' and st['fq'] != st['fw'], str(st))
    fake(); o.wait_for_function("!document.querySelector('g.id-k.on')", timeout=3000)
    check('let go: every key goes dark', True)
    # fast taps flicker
    o.evaluate("window.__fl=0;window.__mo=new MutationObserver(m=>m.forEach(r=>{if(r.target.classList.contains('on'))window.__fl++})).observe(document.querySelector('.id-host[data-id-w=\"f\"] g[data-k=\"F\"]'),{attributes:true,attributeFilter:['class']})")
    for _ in range(5):
        fake(keys=['F']); time.sleep(0.07); fake(); time.sleep(0.07)
    o.wait_for_timeout(300)
    fl = o.evaluate("window.__fl")
    check('tapping a key fast makes it flicker', fl >= 4, f'{fl} of 5 taps')
    # wheel
    fake(wheel=1); o.wait_for_function("document.querySelector('.id-host[data-id-w=\"f\"] g[data-k=\"WU\"]').classList.contains('on')", timeout=3000)
    o.wait_for_timeout(400)
    check('the wheel flashes once and goes dark by itself', not o.evaluate("!!document.querySelector('g[data-k=\"WU\"].on,g[data-k=\"WD\"].on')"))
    # mouse direction
    LN = "(()=>{const g=document.querySelector('.id-host[data-id-w=\"f\"] .id-move'),l=g.querySelector('.id-line');return {dx:+l.getAttribute('x2')-g.dataset.cx,dy:+l.getAttribute('y2')-g.dataset.cy,r:+g.dataset.r,mv:g.classList.contains('moving')}})()"
    fake(move=(60, 0)); o.wait_for_timeout(100); right = o.evaluate(LN)
    o.wait_for_timeout(2000); rest = o.evaluate(LN)
    fake(move=(-20, -40)); o.wait_for_timeout(100); upleft = o.evaluate(LN)
    check('the line in the mouse circle points the way the mouse moves', right['dx'] > right['r'] * 0.3 and abs(right['dy']) < 1 and right['mv'] and upleft['dx'] < 0 and upleft['dy'] < 0 and upleft['dy'] < upleft['dx'], f'{right} {upleft}')
    check('and settles back to the middle when the mouse stops', abs(rest['dx']) < 0.5 and abs(rest['dy']) < 0.5 and not rest['mv'], str(rest))
    o.wait_for_timeout(2000)
    # controller
    fake(pad=XPAD); o.wait_for_function("document.querySelector('.id-host[data-id-w=\"x\"] g[data-pk=\"A\"]').classList.contains('on')", timeout=3000)
    pd = o.evaluate("""id=>{const h=document.querySelector('.id-host[data-id-w=\"'+id+'\"]');return {on:[...h.querySelectorAll('g[data-pk].on')].map(g=>g.dataset.pk).sort(),
        lt:h.querySelector('g[data-pt=\"lt\"] .id-fill').getAttribute('width'),rt:h.querySelector('g[data-pt=\"rt\"] .id-fill').getAttribute('width'),
        ls:h.querySelector('g[data-ps=\"l\"] .id-stick-top').getAttribute('transform'),rs:h.querySelector('g[data-ps=\"r\"] .id-stick-top').getAttribute('transform'),nopad:h.classList.contains('id-nopad'),text:h.textContent}}""", 'x')
    check('pad buttons, the trigger pulled halfway and both sticks show', pd['on'] == ['A', 'LB', 'UP'] and pd['lt'] == '35' and pd['rt'] == '0' and pd['ls'] == 'translate(15.1 0.0)' and pd['rs'] == 'translate(0.0 -14.3)' and not pd['nopad'], str(pd))
    # every pad part (d-pad, sticks at full tilt, face and middle buttons) sits inside the pad's body
    INSIDE = """id=>{const h=document.querySelector('.id-host[data-id-w="'+id+'"]'),body=h.querySelector('.id-pad .id-body'),out=[];
      h.querySelectorAll('.id-pad g[data-pk], .id-pad .id-stick-base').forEach(e=>{const k=e.dataset.pk||'stick';if(k==='LB'||k==='RB')return;const b=e.getBBox();
        const tr=e.dataset.pk==='LS'||e.dataset.pk==='RS'?Number(e.closest('.id-stick').dataset.t):0;
        [[b.x-tr,b.y-tr],[b.x+b.width+tr,b.y-tr],[b.x-tr,b.y+b.height+tr],[b.x+b.width+tr,b.y+b.height+tr]].forEach(([x,y])=>{const pt=h.querySelector('svg').createSVGPoint();pt.x=x;pt.y=y;if(!body.isPointInFill(pt))out.push(k)})});
      return [...new Set(out)]}"""
    check('Xbox, PlayStation and arcade pads: every part stays inside the body', o.evaluate(INSIDE, 'x') == [] and o.evaluate(INSIDE, 'p') == [] and o.evaluate(INSIDE, 'k') == [], f"{o.evaluate(INSIDE, 'x')} {o.evaluate(INSIDE, 'p')} {o.evaluate(INSIDE, 'k')}")
    auto_x = o.evaluate("document.querySelector('.id-host[data-id-w=\"a\"]').textContent")
    fake(pad={**XPAD, 'kind': 'ps', 'b': ['A', 'PAD']}); o.wait_for_function("document.querySelector('.id-host[data-id-w=\"a\"]').textContent.includes('✕')", timeout=3000)
    o.wait_for_timeout(200)
    auto = o.evaluate("[...document.querySelectorAll('.id-host[data-id-w=\"a\"] g[data-pk].on')].map(g=>g.dataset.pk).sort()")
    fixed = o.evaluate("document.querySelector('.id-host[data-id-w=\"x\"]').textContent.includes('✕')")
    check('a pad set to follow the connected one turns into a PlayStation pad, keeping the pressed buttons; a fixed Xbox pad stays', '✕' not in auto_x and auto == ['A', 'PAD'] and not fixed, str(auto))
    # two pads plugged in: "auto" follows the one used last, a widget set to one pad stays on it
    PSPAD = {'kind': 'ps', 'b': ['B'], 'lt': 0.0, 'rt': 0.0, 'lx': 0.0, 'ly': 0.0, 'rx': 0.0, 'ry': 0.0}
    ON = "id=>[...document.querySelectorAll('.id-host[data-id-w=\"'+id+'\"] g[data-pk].on')].map(g=>g.dataset.pk).sort()"
    TX = "id=>document.querySelector('.id-host[data-id-w=\"'+id+'\"]').textContent"
    fake(pads={'x0': {**XPAD, 'b': ['A']}, PSID: PSPAD}, last='x0'); o.wait_for_timeout(500)
    two_a = [o.evaluate(ON, 'a'), '✕' in o.evaluate(TX, 'a'), o.evaluate(ON, 'd'), '○' in o.evaluate(TX, 'd')]
    fake(pads={'x0': {**XPAD, 'b': []}, PSID: PSPAD}, last=PSID); o.wait_for_timeout(500)
    two_b = [o.evaluate(ON, 'a'), '✕' in o.evaluate(TX, 'a'), o.evaluate(ON, 'd')]
    check('two pads: auto shows the one used last, a widget set to one pad stays on it', two_a == [['A'], False, ['B'], True] and two_b == [['B'], True, ['B']], f'{two_a} {two_b}')
    fake(pads={'x0': XPAD}, last='x0'); o.wait_for_timeout(500)
    check('the chosen pad unplugged: that widget dims, the others go on', o.evaluate("document.querySelector('.id-host[data-id-w=\"d\"]').classList.contains('id-nopad')") and not o.evaluate("document.querySelector('.id-host[data-id-w=\"a\"]').classList.contains('id-nopad')"))
    # arcade stick: lever follows the d-pad, 8 buttons, RT / LT light as buttons
    fake(pads={'x0': {'kind': 'xbox', 'b': ['RIGHT', 'DOWN', 'X'], 'lt': 0.0, 'rt': 1.0, 'lx': 0.0, 'ly': 0.0, 'rx': 0.0, 'ry': 0.0}}, last='x0'); o.wait_for_timeout(500)
    ar = o.evaluate("""(()=>{const h=document.querySelector('.id-host[data-id-w="k"]');return {on:[...h.querySelectorAll('g[data-pk].on,g[data-pb].on')].map(g=>g.dataset.pk||g.dataset.pb).sort(),
      ball:h.querySelector('.id-ball').getAttribute('transform'),lever:h.querySelector('[data-lv]').classList.contains('on'),btns:h.querySelectorAll('.id-arcade circle.id-cap:not(.id-stick-base):not(.id-ball)').length,text:h.textContent}})()""")
    fake(pads={PSID: {**PSPAD, 'b': ['LEFT']}}, last=PSID); o.wait_for_timeout(500)
    ar2 = o.evaluate("(()=>{const h=document.querySelector('.id-host[data-id-w=\"k\"]');return [h.querySelector('.id-ball').getAttribute('transform'),h.textContent]})()")
    check('arcade stick: lever leans with the d-pad, buttons and RT light, names follow the pad', ar['on'] == ['X', 'rt'] and ar['ball'] == 'translate(25.5 25.5)' and ar['lever'] and ar['btns'] == 11
          and 'RB' in ar['text'] and ar2[0] == 'translate(-36.0 0.0)' and '□' in ar2[1] and 'R1' in ar2[1], f'{ar} {ar2}')
    fake(pad=None); o.wait_for_timeout(500)
    check('no pad connected: the pad drawing dims', o.evaluate("document.querySelector('.id-host[data-id-w=\"x\"]').classList.contains('id-nopad')"))
    anim = o.evaluate("document.getAnimations().filter(a=>a.effect&&a.effect.target&&a.effect.target.closest&&a.effect.target.closest('.id-host')).length")
    inf = o.evaluate("[...document.querySelectorAll('.id-host *')].filter(e=>getComputedStyle(e).animationIterationCount==='infinite').length")
    check('nothing moves while idle, no never-ending animations', anim == 0 and inf == 0, f'{anim} {inf}')
    o.evaluate("document.querySelectorAll('.id-host').forEach(h=>h.remove())")
    t0 = time.time()
    while M.listeners and time.time() - t0 < 10: time.sleep(0.3)
    check('widgets gone from the page: the page stops listening within a few seconds', not M.listeners, f'{time.time() - t0:.1f} s')
    o.close()
    # ── Composer ──
    save([])
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.set_viewport_size({'width': 1500, 'height': 1000}); cp.wait_for_timeout(2500)
    rail0 = app.evaluate("getComputedStyle(document.getElementById('btnRailInputDisplay')).display")
    check('no Input Display widget yet: no rail button', rail0 == 'none', rail0)
    grp = cp.evaluate("(()=>{const b=document.querySelector('.btn-add-widget[data-widget-type=\"input_display\"]');return b&&[b.closest('.comp-wgroup').querySelector('.comp-wgroup-lab').textContent,b.textContent.trim()]})()")
    check('Input Display button in the decoration group', grp and grp[0] == 'ตกแต่ง' and 'Input Display' in grp[1], str(grp))
    cp.click('.btn-add-widget[data-widget-type="input_display"]'); cp.wait_for_timeout(2500)
    app.wait_for_timeout(500); rail1 = app.evaluate("getComputedStyle(document.getElementById('btnRailInputDisplay')).display")
    check('widget added: the rail button shows straight away', rail1 != 'none', rail1)
    w = [x for x in layout_widgets() if x['type'] == 'input_display']
    check('a new widget: FPS keys, dark, 640 x 240', len(w) == 1 and w[0].get('idLayout') == 'fps' and w[0].get('idStyle') == 'dark' and w[0]['width'] == 640 and w[0]['height'] == 240, str(w))
    wid = w[0]['id']
    cp.evaluate(f"ComposerStudio.selectWidget('{wid}'); ComposerStudio.openWidgetSettings('{wid}')"); cp.wait_for_timeout(900)
    acc = cp.evaluate("[...document.querySelectorAll('.mk-sec[data-id-sec]')].map(x=>[x.dataset.idSec,x.classList.contains('open')])")
    check('4 folding cards (saved sets first), the keys card open first', acc == [['sets', False], ['layout', True], ['theme', False], ['look', False]], str(acc))
    lay = cp.evaluate("[...document.querySelectorAll('#idLayout [data-id-v]')].map(b=>b.dataset.idV)")
    check('layout list: keyboards, mouse, own layout, Xbox pad, PlayStation pad, connected pad', lay == ['fps', 'fps_plus', 'wasd', 'arrows', 'mouse', 'custom', 'pad:xbox', 'pad:ps', 'pad:arcade', 'pad:leverless', 'pad:auto'], str(lay))
    fake(keys=['W']); cp.wait_for_function(f"document.querySelector('#widget-{wid} g[data-k=\"W\"]').classList.contains('on')", timeout=4000); fake()
    check('the canvas lights up too', True)
    cp.locator('label:has(#idLine)').click(); cp.wait_for_timeout(300)
    cp.locator('label:has(#idMouse)').click(); cp.wait_for_timeout(300)
    cp.click('#idLayout [data-id-v="pad:ps"]'); cp.wait_for_timeout(500)
    has_pad_seg = cp.evaluate("!document.getElementById('idMouse') && document.querySelector('#idLayout .active').dataset.idV==='pad:ps'")
    def opn(k):
        cp.evaluate("k=>{const s=document.querySelector('[data-id-sec=\"'+k+'\"]');if(!s.classList.contains('open'))s.querySelector('[data-id-acc-sec]').click()}", k); cp.wait_for_timeout(200)
    opn('theme')
    tiles = cp.evaluate("[...document.querySelectorAll('#idThemes [data-id-theme]')].map(t=>[t.dataset.idTheme,!!t.querySelector('svg .id-pad'),getComputedStyle(t.querySelector('.id-host-demo')).getPropertyValue('--id-acc').trim()])")
    check('16 theme tiles, 20 controller skins (on the controller layout) and 16 skins, each a small picture of this widget in that theme', len(tiles) == 52 and all(t[1] for t in tiles) and len({t[2] for t in tiles}) >= 10, str(tiles[:3]))
    cp.click('#idThemes [data-id-theme="neon"]'); cp.wait_for_timeout(400)
    opn('look')
    cp.click('#idShape [data-id-v="square"]'); cp.wait_for_timeout(300)
    cp.click('#idPress [data-id-v="sink"]'); cp.wait_for_timeout(300)
    cp.select_option('#idFont', 'Orbitron'); cp.wait_for_timeout(400)
    opn('look')
    cp.evaluate("(()=>{const e=document.getElementById('idCap');e.value='#123456';e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(400)
    w1 = [x for x in layout_widgets() if x['id'] == wid][0]
    cv1 = cp.evaluate(f"(()=>{{const h=document.querySelector('#widget-{wid} .id-host');return [h.className,h.style.getPropertyValue('--id-cap'),h.style.getPropertyValue('--id-font'),h.querySelector('g[data-pk=\"PAD\"] rect').getAttribute('rx'),document.querySelector('#widget-{wid} .id-host .id-pad .id-body')?1:0]}})()")
    check('theme, key shape, press look, font and own key colour saved and shown', w1.get('idStyle') == 'neon' and w1.get('idShape') == 'square' and w1.get('idPress') == 'sink' and w1.get('idFont') == 'Orbitron' and w1.get('idCap') == '#123456'
          and 'id-s-neon' in cv1[0] and 'id-p-sink' in cv1[0] and 'id-depth' in cv1[0] and cv1[1] == '#123456' and 'Orbitron' in cv1[2], f'{w1} {cv1}')
    cp.click('#idResetCol'); cp.wait_for_timeout(400)
    check('↺ puts the theme colours back', 'idCap' not in [x for x in layout_widgets() if x['id'] == wid][0])
    opn('theme')
    cp.click('#idThemes [data-id-theme="glass"]'); cp.wait_for_timeout(400)
    opn('look')
    cp.click('#idAccs [data-id-acc="#facc15"]'); cp.wait_for_timeout(400)
    cp.evaluate("(()=>{const e=document.getElementById('idBgOp');e.value=40;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(700)
    w = [x for x in layout_widgets() if x['id'] == wid][0]
    check('every setting saved', w.get('idMouse') is False and w.get('idLine') is False and w.get('idLayout') == 'pad' and w.get('idPad') == 'ps' and w.get('idStyle') == 'glass' and w.get('idAcc') == '#facc15' and w.get('idBgOp') == 40 and has_pad_seg, str(w))
    cv = cp.evaluate(f"(()=>{{const h=document.querySelector('#widget-{wid} .id-host');return [h.className,h.style.getPropertyValue('--id-acc'),h.textContent.includes('△')]}})()")
    check('the canvas follows: PlayStation pad, glass style, yellow', 'id-s-glass' in cv[0] and cv[1] == '#facc15' and cv[2], str(cv))
    # pick a pad and name it
    opn('layout')
    nop = cp.evaluate("[document.querySelectorAll('#idPadDev option').length, document.querySelectorAll('[data-pad-name]').length]")
    fake(pads={'x0': XPAD, PSID: {'kind': 'ps', 'b': [], 'lt': 0.0, 'rt': 0.0, 'lx': 0.0, 'ly': 0.0, 'rx': 0.0, 'ry': 0.0}}, last=PSID)
    cp.wait_for_function("document.querySelectorAll('[data-pad-name]').length===2", timeout=5000); cp.wait_for_timeout(300)
    lit = cp.evaluate("[...document.querySelectorAll('[data-pad-row].active')].map(r=>r.dataset.padRow)")
    cp.fill(f'[data-pad-name="{PSID}"]', 'จอยน้องแมว'); cp.dispatch_event(f'[data-pad-name="{PSID}"]', 'change'); cp.wait_for_timeout(200)
    opts = cp.evaluate("[...document.querySelectorAll('#idPadDev option')].map(o=>o.textContent)")
    cp.select_option('#idPadDev', PSID); cp.wait_for_timeout(600)
    wp = [x for x in layout_widgets() if x['id'] == wid][0]
    kept = cp.evaluate("[document.querySelector('#idPadDev').value, JSON.parse(localStorage.getItem('bp3_pad_names')||'{}')]")
    check('settings: no pad yet says so; two pads listed, the one pressed lights up, rename it and pick it', nop == [1, 0] and lit == [PSID] and opts == ['อัตโนมัติ: ตัวที่กดล่าสุด', 'Xbox Controller 1', 'จอยน้องแมว']
          and wp.get('idPadDev') == PSID and kept[0] == PSID and kept[1].get(PSID) == 'จอยน้องแมว', f'{nop} {lit} {opts} {wp.get("idPadDev")} {kept}')
    cp.click('#idLayout [data-id-v="pad:arcade"]'); cp.wait_for_timeout(500)
    arc = cp.evaluate(f"!!document.querySelector('#widget-{wid} .id-arcade') && [...document.querySelectorAll('#idThemes [data-id-theme] svg')].every(s=>s.querySelector('.id-arcade'))")
    check('arcade stick picked: canvas and theme tiles draw it', arc and [x for x in layout_widgets() if x['id'] == wid][0].get('idPad') == 'arcade')
    cp.select_option('#idPadDev', ''); cp.wait_for_timeout(400); fake()
    # ── own layout: the key editor page ──
    opn('layout') if False else None
    cp.evaluate("(()=>{const s=document.querySelector('[data-id-sec=\"layout\"]');if(!s.classList.contains('open'))s.querySelector('[data-id-acc-sec]').click()})()"); cp.wait_for_timeout(200)
    cp.click('#idLayout [data-id-v="fps"]'); cp.wait_for_timeout(500)
    with cp.expect_popup() as info: cp.click('#idOpenEditor')
    ed = info.value; ed.wait_for_load_state('domcontentloaded'); ed.set_viewport_size({'width': 1360, 'height': 860}); ed.wait_for_timeout(1500)
    auto_answer(ed, lambda m, k: True)
    CU = lambda: [x for x in layout_widgets() if x['id'] == wid][0]
    w2 = CU()
    check('the editor opens from the settings and starts from what the widget showed', w2.get('idLayout') == 'custom' and [k['k'] for k in w2['idCustom']['keys']] == ['TAB', 'Q', 'W', 'E', 'R', 'SHIFT', 'A', 'S', 'D', 'F', 'CTRL', 'SPACE', 'V'] and w2['idCustom']['mouse'] is None
          and ed.evaluate("document.querySelectorAll('#ov .hit').length") == 13 and ed.evaluate("document.querySelectorAll('#prev .id-k[data-k]').length") == 13, str(w2.get('idCustom'))[:200])
    used = ed.evaluate("[...document.querySelectorAll('.kb.used')].map(b=>b.dataset.add).sort()")
    check('the add-key list marks the keys already there', used == sorted(['TAB', 'Q', 'W', 'E', 'R', 'SHIFT', 'A', 'S', 'D', 'F', 'CTRL', 'SPACE', 'V']) and ed.evaluate("document.querySelectorAll('.kb').length") == 68, str(used))
    def idx(k): return [x['k'] for x in CU()['idCustom']['keys']].index(k)
    def centre(sel):
        b = ed.evaluate("s=>{const r=document.querySelector(s).getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}", sel); return b
    def scale(): return ed.evaluate("(()=>{const m=document.getElementById('ov').getScreenCTM();return m.a})()")
    # remove Q
    c = centre(f'#ov .hit[data-i="{idx("Q")}"]'); ed.mouse.click(c[0], c[1]); ed.wait_for_timeout(200); ed.keyboard.press('Delete'); ed.wait_for_timeout(700)
    w3 = CU()
    check('select a key and press Delete: it is taken off the widget and the canvas', 'Q' not in [k['k'] for k in w3['idCustom']['keys']] and not cp.evaluate(f"!!document.querySelector('#widget-{wid} g[data-k=\"Q\"]')"))
    # move W right by 40 units and resize it from the corner
    i = idx('W'); k0 = [k for k in w3['idCustom']['keys'] if k['k'] == 'W'][0]; sc = scale()
    c = centre(f'#ov .hit[data-i="{i}"]'); ed.mouse.move(c[0], c[1]); ed.mouse.down(); ed.mouse.move(c[0] + 20 * sc, c[1], steps=4); ed.mouse.move(c[0] + 40 * sc, c[1], steps=4); ed.mouse.up(); ed.wait_for_timeout(700)
    h = centre('#ov .hd'); ed.mouse.move(h[0], h[1]); ed.mouse.down(); ed.mouse.move(h[0] + 60 * sc, h[1] + 20 * sc, steps=6); ed.mouse.up(); ed.wait_for_timeout(700)
    k1 = [k for k in CU()['idCustom']['keys'] if k['k'] == 'W'][0]
    check('drag a key to move it, drag its corner to resize it (snapped to the grid)', k1['x'] == k0['x'] + 40 and k1['y'] == k0['y'] and k1['w'] == 120 and k1['h'] == 80, f'{k0} {k1}')
    # add G, give it a Thai label, undo and redo
    ed.click('.kb[data-add="G"]'); ed.wait_for_timeout(600)
    ed.fill('#pl', 'ยิง'); ed.wait_for_timeout(700)
    g = [k for k in CU()['idCustom']['keys'] if k['k'] == 'G']
    shown = cp.evaluate(f"(document.querySelector('#widget-{wid} g[data-k=\"G\"] text')||{{}}).textContent")
    check('add a key from the list and write your own text on it', g and g[0]['l'] == 'ยิง' and shown == 'ยิง', f'{g} {shown}')
    ed.click('body', position={'x': 5, 'y': 5}); ed.keyboard.press('Control+z'); ed.wait_for_timeout(700)
    after_undo = [k['l'] for k in CU()['idCustom']['keys'] if k['k'] == 'G']
    ed.keyboard.press('Control+z'); ed.wait_for_timeout(700)
    gone = 'G' not in [k['k'] for k in CU()['idCustom']['keys']]
    ed.click('#redo'); ed.wait_for_timeout(700)
    back = [k['k'] for k in CU()['idCustom']['keys']].count('G') == 1
    check('undo and redo', after_undo == ['G'] and gone and back, f'{after_undo} {gone} {back}')
    # mouse block
    ed.click('#mouseToggle'); ed.wait_for_timeout(600)
    ed.evaluate("(()=>{const e=document.getElementById('ms');e.value=150;e.dispatchEvent(new Event('input'))})()"); ed.wait_for_timeout(800)
    m = CU()['idCustom']['mouse']
    check('add the mouse with its direction circle and make it bigger', m and m['s'] == 1.5 and cp.evaluate(f"!!document.querySelector('#widget-{wid} .id-move .id-ring')") and cp.evaluate(f"document.querySelector('#widget-{wid} .id-host').dataset.idMouse") == '1', str(m))
    # lights on the canvas follow the own layout
    fake(keys=['G'], mouse=['M1'])
    try: cp.wait_for_function(f"document.querySelector('#widget-{wid} g[data-k=\"G\"]').classList.contains('on') && document.querySelector('#widget-{wid} g[data-k=\"M1\"]').classList.contains('on')", timeout=6000)
    except Exception: print('   listeners:', [(sorted(l.keys), l.mouse, l.pad) for l in M.listeners])
    lit = cp.evaluate(f"[...document.querySelectorAll('#widget-{wid} g.id-k.on')].map(g=>g.dataset.k).sort()"); fake()
    check('pressed keys light up on the own layout, mouse included', lit == ['G', 'M1'], str(lit))
    # OBS draws the same own layout
    ob = ctx.new_page(); ob.goto(B + '/overlay.html'); ob.wait_for_function("document.querySelector('.id-host[data-id-layout=\"custom\"]')", timeout=15000); ob.wait_for_timeout(800)
    obk = ob.evaluate("[...document.querySelectorAll('.id-host g.id-k[data-k]')].map(g=>g.dataset.k).filter(k=>!/^(M\\d|WU|WD)$/.test(k)).sort()")
    check('the OBS page shows the own layout', obk == sorted([k['k'] for k in CU()['idCustom']['keys']]), str(obk))
    ob.close()
    # start again from a set
    ed.click('#presets [data-preset="wasd"]'); ed.wait_for_timeout(800)
    w4 = CU()['idCustom']
    check('start again from a set (after asking)', [k['k'] for k in w4['keys']] == ['W', 'A', 'S', 'D', 'SPACE'] and w4['mouse'] is not None, str(w4)[:160])
    cm = ed.evaluate("(()=>{const r=[];for(const el of [document.body,document.getElementById('ov'),document.getElementById('pl')||document.body]){const e=new MouseEvent('contextmenu',{bubbles:true,cancelable:true});el.dispatchEvent(e);r.push(e.defaultPrevented)}return r})()")
    check('right-click on the editor shows no browser menu', cm == [True, True, True], str(cm))
    ed.evaluate("BP3I18N.setLang('en')"); ed.wait_for_timeout(900)
    eh = ed.evaluate("[document.querySelector('h1').textContent,document.getElementById('done').textContent,document.querySelector('#groups .lab').textContent]")
    ed.evaluate("BP3I18N.setLang('th')"); ed.wait_for_timeout(300)
    check('editor page in English', 'Arrange Input Display keys' in eh[0] and 'Done' in eh[1] and eh[2] == 'Letters A–Z', str(eh))
    ed.click('#done'); cp.wait_for_timeout(500)
    check('✓ Done closes the editor', ed.is_closed())
    lone = ctx.new_page(); lone.goto(B + '/input_layout_editor.html?w=gone'); lone.wait_for_timeout(1500)
    check('opened on its own with an old widget id: it opens the one widget there is', lone.evaluate("document.querySelectorAll('#ov .hit').length") == len(CU()['idCustom']['keys']) + 1)
    lone.close()
    cp.evaluate("BP3I18N.setLang('en')"); cp.wait_for_timeout(800)
    en = cp.evaluate("[...document.querySelectorAll('[data-id-sec] .comp-card-title')].map(x=>x.textContent)")
    hint = cp.evaluate("(document.querySelector('[data-id-sec=\"layout\"] .pi-hint')||{}).textContent||''")
    cp.evaluate("BP3I18N.setLang('th')"); cp.wait_for_timeout(300)
    check('English settings', en == ['📚 Saved sets', '⌨️ Keys shown', '🖼 Theme', '🎨 Colours and shape'] and 'anti-cheat' in hint, f'{en} {hint[:60]}')
    # ── the mouse button on the main window's left rail ──
    rb = app.evaluate("(()=>{const b=document.getElementById('btnRailInputDisplay');return b&&[b.title,!!b.querySelector('svg rect'),b.getBoundingClientRect().width>0]})()")
    check('left rail: a mouse button for the key editor', rb and 'Input Display' in rb[0] and rb[1] and rb[2], str(rb))
    def rail_open():
        with app.expect_popup() as info: app.click('#btnRailInputDisplay')
        e = info.value; e.wait_for_load_state('domcontentloaded'); e.set_viewport_size({'width': 1360, 'height': 820}); return e
    n0 = len(ctx.pages)
    e1 = rail_open(); e1.wait_for_selector('#ov', timeout=6000)
    keys1 = e1.evaluate("[...document.querySelectorAll('#ov .hit')].length")
    check('one widget: the rail button opens its editor straight away, and nothing else', keys1 > 0 and len(ctx.pages) == n0 + 1, f'{keys1} {len(ctx.pages) - n0}')
    e1.close()
    RB = "getComputedStyle(document.getElementById('btnRailInputDisplay')).display"
    cp.evaluate(f"ComposerStudio.deleteWidget('{wid}')"); cp.wait_for_timeout(1500)
    rail2 = app.evaluate(RB)
    app.reload(); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(2000)
    rail3 = app.evaluate(RB)
    check('every Input Display widget deleted: the rail button goes away, also after a restart', rail2 == 'none' and rail3 == 'none' and not [x for x in layout_widgets() if x['type'] == 'input_display'], f'{rail2} {rail3}')
    cp.close()
    # like the owner's set-up: 4 widgets on two Composer pages, Composer closed
    launch_dev._LAYOUT_CACHE = None
    launch_dev.save_layout({'activePageId': 'p', 'pages': [
        {'id': 'p', 'name': 'ฉากเกม', 'widgets': [W('p1', 0, idLayout='fps'), W('p2', 190, idLayout='wasd'), W('p3', 380, idLayout='pad')]},
        {'id': 'q', 'name': 'ฉากพัก', 'widgets': [W('q1', 0, idLayout='arrows', idMouse=False)]}]})
    app.reload(); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(2000)
    n0 = len(ctx.pages)
    e2 = rail_open(); e2.wait_for_selector('[data-pick]', timeout=6000)
    picks = e2.evaluate("[...document.querySelectorAll('[data-pick]')].map(b=>b.textContent)")
    e2.click('[data-pick="3"]'); e2.wait_for_selector('#ov .hit', timeout=6000); e2.wait_for_timeout(500)
    no_cp = not [pg for pg in ctx.pages if 'popout=composer' in pg.url] and len(ctx.pages) == n0 + 1
    c = e2.evaluate("(()=>{const r=document.querySelector('#ov .hit[data-i=\"0\"]').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()")
    e2.mouse.click(c[0], c[1]); e2.wait_for_timeout(200); e2.keyboard.press('Delete'); e2.wait_for_timeout(1000)
    lay2 = json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())
    q1 = lay2['pages'][1]['widgets'][0]
    check('4 widgets on two pages, Composer closed: it lists all 4 with their page, opens one on the 2nd page and saves it, no Composer window',
          len(picks) == 4 and 'ฉากพัก' in picks[3] and no_cp and q1.get('idLayout') == 'custom' and sorted(k['k'] for k in q1['idCustom']['keys']) == ['DOWN', 'LEFT', 'RIGHT', 'SPACE'], f'{picks} {no_cp} {q1.get("idLayout")} {q1.get("idCustom")}')
    e2.click('#done'); app.wait_for_timeout(500)
    # the Composer open at the same time takes the change, and its own next save keeps it
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp2 = info.value; cp2.wait_for_load_state('domcontentloaded'); cp2.set_viewport_size({'width': 1500, 'height': 1000}); cp2.wait_for_timeout(3000)
    e3 = rail_open(); e3.wait_for_selector('[data-pick]', timeout=6000); e3.click('[data-pick="0"]'); e3.wait_for_selector('#ov .hit', timeout=6000)
    e3.click('.kb[data-add="G"]'); e3.wait_for_timeout(1200)
    on_canvas = cp2.evaluate("!!document.querySelector('#widget-p1 g[data-k=\"G\"]')")
    cp2.evaluate("ComposerStudio.selectWidget('p1'); ComposerStudio.openWidgetSettings('p1')"); cp2.wait_for_timeout(800)
    cp2.evaluate("(()=>{const s=document.querySelector('[data-id-sec=\"theme\"]');if(!s.classList.contains('open'))s.querySelector('[data-id-acc-sec]').click()})()"); cp2.wait_for_timeout(200)
    cp2.click('#idThemes [data-id-theme="neon"]'); cp2.wait_for_timeout(1500)
    p1 = [x for x in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if x['id'] == 'p1'][0]
    e3.wait_for_timeout(800)
    neon = e3.evaluate("!!document.querySelector('#prev .id-s-neon')")
    check('with the Composer open: the canvas takes the change, the Composer saving later keeps it, and the editor follows the new theme',
          on_canvas and p1.get('idStyle') == 'neon' and 'G' in [k['k'] for k in p1['idCustom']['keys']] and neon, f'{on_canvas} {p1.get("idStyle")} {neon}')
    e3.close()
    app.evaluate("BP3I18N.setLang('en')"); app.wait_for_timeout(800)
    rt = app.evaluate("document.getElementById('btnRailInputDisplay').title")
    app.evaluate("BP3I18N.setLang('th')")
    check('rail button in English', 'Arrange Input Display keys' in rt, rt)
    br.close()
check('no page errors', not errors, str(errors[:3]))
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED', f'({sum(res)}/{len(res)})')
sys.exit(0 if all(res) else 1)
