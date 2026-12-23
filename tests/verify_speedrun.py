"""Speedrun timer widget: the run on the server, the widget on the OBS page, Composer settings, the OBS Dock module and
the keyboard shortcuts.
usage: python tests/verify_speedrun.py [store] [overlay] [composer] [dock] [keys] [--shots FOLDER]   (no names = all)"""
import json, os, sys, tempfile, threading, time, urllib.error, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
args = sys.argv[1:]; SHOTS = None
if '--shots' in args: i = args.index('--shots'); SHOTS = Path(args[i + 1]); SHOTS.mkdir(parents=True, exist_ok=True); del args[i:i + 2]
parts = set(args) or {'store', 'overlay', 'composer', 'dock', 'keys'}
import speedrun_store
from speedrun_store import SpeedrunStore, SpeedrunKeys
tmp = Path(tempfile.mkdtemp(prefix='bp3-speedrun-'))
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''), flush=True)
STY = ['classic', 'glass', 'neon', 'pixel', 'hud', 'paper', 'pastel', 'lcd', 'esports', 'minimal']
def refused(fn):
    try: fn(); return False
    except ValueError: return True

if 'store' in parts:
    class T:
        now = 1000.0
        def __call__(self): return self.now
    ck, wl = T(), T(); f = tmp / 's.json'
    def go(sec): ck.now += sec; wl.now += sec
    s = SpeedrunStore(lambda: f, ck, wl); a = lambda x, **k: s.act({'action': x, **k})
    st = a('game_edit', name='  My   Game ', cat='Any%'); gid = st['cur']
    st = a('splits', game=gid, list=[{'name': 'A', 'goal': 60000}, {'name': 'B', 'goal': 120000}, {'name': 'C', 'goal': 200000}])
    ids = [x['id'] for x in st['game']['splits']]
    check('points and name are kept', st['game']['name'] == 'My Game' and [x['goal'] for x in st['game']['splits']] == [60000, 120000, 200000], str(st)[:300])
    a('split'); go(.1); st = a('split')
    check('a second press within 0.3 s is a bounce', st['game']['run']['i'] == 0)
    go(49.9); st = a('split'); check('first point at 50.0 s', st['game']['run']['times'][ids[0]] == 50000, str(st['game']['run']))
    a('pause'); go(500); a('pause'); go(80); st = a('split')
    check('a pause does not count', st['game']['run']['times'][ids[1]] == 130000, str(st['game']['run']))
    st = a('undo'); check('undo takes the point back', st['game']['run']['i'] == 1 and ids[1] not in st['game']['run']['times'])
    go(5); st = a('split'); go(65); st = a('split'); r = st['game']['run']
    check('the last point ends the run', r['state'] == 'done' and r['el'] == 200000, str(r))
    go(7); st = a('undo'); check('undoing the finish loses no time', st['game']['run']['state'] == 'run' and st['game']['run']['el'] == 207000, str(st['game']['run']))
    go(1); a('split'); st = a('split'); check('a finished run ignores more presses', st['game']['run']['el'] == 208000)
    st = a('reset'); g = st['game']
    check('leaving a finished run files it as the best', g['pbTotal'] == 208000 and g['pb'][ids[0]] == 50000 and g['gold'][ids[1]] == 85000 and (g['tries'], g['done']) == (1, 1), str(g))
    a('split'); go(40); a('split'); go(100); a('split'); st = a('reset'); g = st['game']
    check('an unfinished run keeps the best total, takes better stretches', g['pbTotal'] == 208000 and g['gold'][ids[0]] == 40000 and g['gold'][ids[1]] == 85000 and (g['tries'], g['done']) == (2, 1), str(g))
    a('split'); go(10); st = a('skip'); check('skip: no time for that point', st['game']['run']['i'] == 1 and st['game']['run']['times'][ids[0]] is None)
    go(20); a('split'); st = a('skip'); check('the last point cannot be skipped', st['game']['run']['i'] == 2 and st['game']['run']['state'] == 'run')
    st = a('reset'); check('the stretch after a skipped point is not a best stretch', st['game']['gold'][ids[1]] == 85000, str(st['game']['gold']))
    # editing while running
    a('split'); go(10); a('split'); L = [{'id': ids[0], 'name': 'A2', 'goal': 1000}, {'id': ids[1], 'name': 'B', 'goal': None}, {'id': ids[2], 'name': 'C'}, {'name': 'D'}]
    st = a('splits', game=gid, list=L); check('points can be added and renamed during a run', len(st['game']['splits']) == 4 and st['game']['splits'][0]['name'] == 'A2')
    check('a passed point cannot be moved or removed during a run', refused(lambda: a('splits', game=gid, list=L[1:])) and refused(lambda: a('splits', game=gid, list=L[:1])))
    check('bad requests are refused', refused(lambda: a('nuke')) and refused(lambda: a('_load')) and refused(lambda: a('splits', game='x', list=[])) and refused(lambda: a('cmp', cmp='z')) and refused(lambda: a('game_del', id='x')))
    # closed and opened again
    go(100); s._save(); el = s.state()['game']['run']['el']; go(60)
    st = SpeedrunStore(lambda: f, ck, wl).state()['game']['run']; check('app back after a minute: the clock never stopped', st['state'] == 'run' and abs(st['el'] - el - 60000) < 5, str(st))
    go(4000); st = SpeedrunStore(lambda: f, ck, wl).state()['game']['run']; check('app back much later: paused where it was', st['state'] == 'pause' and abs(st['el'] - el) < 5, str(st))
    # games
    s = SpeedrunStore(lambda: f, ck, wl); st = a('game_add', name='Two'); two = st['cur']; a('split'); go(3); a('game_sel', id=gid); go(50); st = a('game_sel', id=two)
    check('each game keeps its own run, paused while another is on', st['game']['run']['state'] == 'pause' and st['game']['run']['el'] == 3000, str(st['game']['run']))
    a('split'); go(2); st = a('split'); check('no points: a plain stopwatch, the second press stops it', st['game']['run']['state'] == 'done' and st['game']['run']['el'] == 5000)
    a('game_del', id=two); st = a('game_del', id=gid); check('deleting the last game leaves an empty one', len(st['games']) == 1 and st['game']['splits'] == [])
    # shortcut presses
    a('split'); go(100); s.key('reset'); check('reset shortcut: one press does nothing during a run', s.state()['game']['run']['state'] == 'run')
    go(3); s.key('reset'); check('a press 3 s later is a first press again', s.state()['game']['run']['state'] == 'run')
    go(1); s.key('reset'); check('two presses in a row reset', s.state()['game']['run']['state'] == 'idle')
    s.set_key('undo', 'num1'); k = s.state()['keys']; check('one key does one thing', k['undo'] == 'num1' and k['split'] == '')
    b = tmp / 'bad.json'; b.write_text('{oops', encoding='utf-8'); st = SpeedrunStore(lambda: b).state()
    check('an unreadable file starts fresh and is kept aside', st['game']['splits'] == [] and (tmp / 'bad.broken.json').is_file())
    # holding the keys
    want, made = [False], []
    class H:
        def __init__(self, c): self.c = c; made.append(c)
        def close(self): made.remove(self.c)
    def mk(c, act):
        if c == 'num5': raise RuntimeError('taken')
        return H(c)
    ks = SpeedrunStore(lambda: tmp / 'k.json'); K = SpeedrunKeys(ks, lambda: want[0], mk)
    K.sync(); check('no timer widget: no key is held', made == [])
    want[0] = True; K.sync(); check('with a widget: held; a taken key is reported', sorted(made) == ['num1', 'num2', 'num3', 'num8'] and K.public()['busy'] == ['pause'], str((made, K.public())))
    K.hold(True); check('let go while choosing a key', made == []); K.hold(False); check('held again after', len(made) == 4)
    ks.set_keys_on(False); K.sync(); check('switched off: none held', made == []); ks.set_keys_on(True); K.sync(); K.stop(); check('app closing: none held', made == [])

if 'keys' in parts:
    import ctypes
    from desktop_hotkeys import DesktopHotkey
    hit = []; h = DesktopHotkey('ctrl+alt+f23', lambda: hit.append(time.monotonic()), direct=True)
    u = ctypes.windll.user32; t0 = time.monotonic()
    for vk, up in ((0x11, 0), (0x12, 0), (0x86, 0), (0x86, 2), (0x12, 2), (0x11, 2)): u.keybd_event(vk, 0, up, 0)
    time.sleep(.5); h.close()
    check('a real key press reaches the timer from outside any window', len(hit) == 1 and hit[0] - t0 < .2, str(hit))
    DesktopHotkey('ctrl+alt+f23', print).close(); check('a closed shortcut is free again', True)

if parts & {'overlay', 'composer', 'dock'}:
    import launch_dev
    from http.server import ThreadingHTTPServer
    from playwright.sync_api import sync_playwright
    launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
    launch_dev.speedrun.path_fn = lambda: tmp / 'speedrun.json'; launch_dev.speedrun._d = None
    def lay(ws): launch_dev.save_layout({'activePageId': 'p1', 'pages': [{'id': 'p1', 'name': 'P1', 'widgets': ws}]})
    def wd(i, x, y, w, h, **k): return {'id': i, 'type': 'speedrun', 'x': x, 'y': y, 'width': w, 'height': h, **k}
    srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    B = f'http://127.0.0.1:{srv.server_port}'
    def post(body, origin=None):
        rq = urllib.request.Request(B + '/api/speedrun', data=json.dumps(body).encode(), method='POST', headers={'Content-Type': 'application/json', 'Origin': origin or B})
        try:
            with urllib.request.urlopen(rq) as r: return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read())
    get = lambda: json.loads(urllib.request.urlopen(B + '/api/speedrun').read())
    NAMES = ['หมู่บ้านต้นทาง', 'Lake', 'ปราสาทชื่อยาวมากจนล้นบรรทัดแน่นอน', 'Mines', 'Island', 'Tower', 'Lab', 'ประตูใหญ่', 'Bridge', 'Final Boss']
    gid = get()['cur']; post({'action': 'game_edit', 'name': 'Resident Evil 4', 'cat': 'New Game Any%'})
    post({'action': 'splits', 'game': gid, 'list': [{'name': n, 'goal': (i + 1) * 900000} for i, n in enumerate(NAMES)]})
    def put_run(i, el, state='pause', off=(-38000, 46000)):
        S = launch_dev.speedrun
        with S.lock:
            g = S._cur(); g['run'] = {'state': 'pause', 'acc': el, 'i': i, 'times': {s['id']: s['goal'] + off[k % 2] for k, s in enumerate(g['splits'][:i])}}; S._t0 = None; g['pbTotal'] = 8712000; S._d['rev'] += 1
            if state == 'run': S._go(g, S.clock())
            S._save()
    put_run(4, 4590000)
    check('another site cannot press the buttons', post({'action': 'split'}, 'https://evil.example')[0] == 403)
    check('a plain letter is refused as a shortcut, F9 is taken', post({'action': 'key_set', 'key': 'skip', 'chord': 'a'})[0] == 400 and post({'action': 'key_set', 'key': 'skip', 'chord': 'f9'})[1]['keys']['skip'] == 'f9')
    pw = sync_playwright().start(); br = pw.chromium.launch(channel='msedge')
    def page(url, w=1920, h=1080, **kw):
        c = br.new_context(viewport={'width': w, 'height': h}, **kw); c.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
        c.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}"); p = c.new_page(); p.goto(B + url); return p
    # the overlay hides itself while the app is not running (as in this test): shown for the picture only
    SHOW = "()=>{const h=document.documentElement;for(const s of document.styleSheets){let r;try{r=s.cssRules}catch(e){continue}for(let i=r.length-1;i>=0;i--)if((r[i].selectorText||'').includes('bp3-app-offline'))s.deleteRule(i)}h.style.setProperty('background','#4b5563','important')}"
    PROBE = """()=>[...document.querySelectorAll('.sr-host[data-sr]')].map(h=>{const b=h.querySelector('.sr-box');if(!b)return {id:h.dataset.sr,none:1};const H=h.getBoundingClientRect(),R=b.getBoundingClientRect(),rows=[...b.querySelectorAll('.sr-row')];
      const cut=[...b.querySelectorAll('.sr-t,.sr-d,.sr-clock i,.sr-sub span')].filter(x=>{const r=x.getBoundingClientRect();return r.width&&(r.left<R.left-.5||r.right>R.right+.5)}).length;
      const over=rows.filter(r=>{const n=r.querySelector('.sr-n').getBoundingClientRect(),d=r.querySelector('.sr-d').getBoundingClientRect(),t=r.querySelector('.sr-t').getBoundingClientRect();return d.width&&(t.left<d.right-1&&t.top<d.bottom-2&&d.top<t.bottom-2)}).length;
      return {id:h.dataset.sr,spill:R.right>H.right+1||R.bottom>H.bottom+1,cut,over,n:rows.length,cur:b.querySelectorAll('.sr-row.cur').length,last:rows.length?rows[rows.length-1].querySelector('.sr-n').textContent:'',clock:b.querySelector('.sr-clock').textContent,cls:b.querySelector('.sr-clock').className,fs:parseFloat(getComputedStyle(b.querySelector('.sr-n')||b).fontSize),anim:b.getAnimations({subtree:true}).length}})"""

if 'overlay' in parts:
    for size, W, cols in (('wide', 370, 5), ('narrow', 185, 10)):
        lay([wd(size[0] + s, 10 + (i % cols) * (W + 6), 10 + (i // cols) * 535, W, 520 if size == 'wide' else 1040, srStyle=s, srSize=size) for i, s in enumerate(STY)])
        o = page('/overlay.html'); o.wait_for_timeout(3500); r = o.evaluate(PROBE)
        check(f'{size}: all 10 styles draw inside their frame, nothing cut or on top of another', len(r) == 10 and not any(x.get('none') or x['spill'] or x['cut'] or x['over'] or x['anim'] for x in r), json.dumps(r, ensure_ascii=False))
        check(f'{size}: the point being played and the last point show', all(x['cur'] == 1 and x['last'] == 'Final Boss' for x in r), json.dumps(r, ensure_ascii=False))
        if SHOTS: o.evaluate(SHOW); o.screenshot(path=str(SHOTS / f'{size}.png'))
        o.context.close()
    # frames of many sizes: a MASK's narrowest strip, a low bar, a tall panel
    dims = [('s1', 110, 700, 'narrow'), ('s2', 150, 300, 'narrow'), ('s3', 360, 160, 'wide'), ('s4', 700, 90, 'wide'), ('s7', 1000, 170, 'wide'), ('s5', 300, 900, 'wide'), ('s6', 200, 60, 'narrow')]
    ws, x = [], 0
    for i, w, h, z in dims: ws.append(wd(i, x if i != 's7' else 280, 0 if i != 's7' else 600, w, h, srSize=z, srStyle='classic', srDec=2, srShowTries=True, srTextPct=130 if i == 's5' else 100)); x += (w + 10) * (i != 's7')
    lay(ws); o = page('/overlay.html'); o.wait_for_timeout(3000); r = o.evaluate(PROBE)
    check('odd frame sizes: nothing spills or is cut', len(r) == 7 and not any(x.get('none') or x['spill'] or x['cut'] or x['over'] for x in r), json.dumps(r, ensure_ascii=False))
    if SHOTS: o.evaluate(SHOW); o.screenshot(path=str(SHOTS / 'sizes.png'))
    o.context.close()
    # the running clock
    lay([wd('a', 0, 0, 420, 560, srDec=1)]); put_run(0, 599000, 'run'); o = page('/overlay.html'); o.wait_for_timeout(3000)
    CL = "()=>[document.querySelector('.sr-clock').textContent,document.querySelector('.sr-clock').offsetWidth,performance.now()]"
    def real(): return get()['game']['run']['el']
    v = o.evaluate(CL); srv_el = real(); m, s_ = v[0].split(':')[-2:]; shown = (int(m) * 60 + float(s_)) * 1000
    check('the clock runs and agrees with the server', v[0].startswith('10:0') and abs(shown - srv_el) < 250, f'{v} {srv_el}')
    t0 = time.time(); post({'action': 'split'}); o.wait_for_function("document.querySelectorAll('.sr-row.done').length===1", timeout=3000)
    d = o.evaluate("()=>[document.querySelector('.sr-row.done .sr-d').textContent,document.querySelector('.sr-row.done .sr-d').className,document.querySelector('.sr-clock').className]")
    check('a press shows on the overlay within a second, green when ahead', time.time() - t0 < 1 and d[0].startswith('−4:5') and 'ah' in d[1] and 'ah' in d[2], str(d))
    post({'action': 'pause'}); o.wait_for_timeout(700); c1 = o.evaluate(CL)[0]; o.wait_for_timeout(500); check('pause stops the clock', o.evaluate(CL)[0] == c1)
    put_run(1, 1799500); post({'action': 'pause'}); o.wait_for_timeout(2600); d = o.evaluate("()=>[document.querySelector('.sr-row.cur .sr-d').textContent,document.querySelector('.sr-clock').className]")
    check('past the set time: the difference counts up in red before the press', d[0].startswith('+') and 'bh' in d[1], str(d))
    put_run(3, 3598500); post({'action': 'pause'}); o.wait_for_timeout(3500); v = o.evaluate(PROBE)[0]; check('59:59 to 1:00:00 stays inside', v['clock'].startswith('1:00:0') and not v['cut'] and not v['spill'], str(v))
    # cost of a running clock
    cd = o.context.new_cdp_session(o); cd.send('Performance.enable'); mt = lambda: {x['name']: x['value'] for x in cd.send('Performance.getMetrics')['metrics']}
    a1 = mt(); o.wait_for_timeout(4000); a2 = mt(); busy = (a2['TaskDuration'] - a1['TaskDuration']) / 4 * 100
    check('the running clock uses little of one processor core', busy < 12, f'{busy:.1f}%'); print(f'     page busy {busy:.1f}%')
    post({'action': 'pause'}); post({'action': 'reset'}); post({'action': 'splits', 'game': gid, 'list': []}); o.wait_for_timeout(900); v = o.evaluate(PROBE)[0]
    check('no points: just the clock', v['n'] == 0 and v['clock'] == '0:00.0', str(v)); o.context.close()
    post({'action': 'splits', 'game': gid, 'list': [{'name': n, 'goal': (i + 1) * 900000} for i, n in enumerate(NAMES)]})

if 'composer' in parts:
    lay([]); put_run(0, 0); post({'action': 'reset'})
    app = page('/index.html'); app.wait_for_timeout(2500)
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    c = info.value; c.set_viewport_size({'width': 1920, 'height': 1000}); c.wait_for_timeout(3000)
    W = lambda: json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets']
    c.click('.btn-add-widget[data-widget-type="speedrun"]'); c.wait_for_timeout(1500)
    check('the button adds the timer', c.evaluate("!!document.querySelector('.sr-host[data-sr] .sr-clock')"))
    c.evaluate("()=>ComposerStudio.openWidgetCustomizer(document.querySelector('.sr-host[data-sr]').dataset.sr)"); c.wait_for_timeout(900)
    check('its settings open', c.evaluate("!!document.getElementById('srGame')"))
    def sec(k): c.evaluate("k=>{const s=document.querySelector(`[data-sr-sec=\"${k}\"]`);if(!s.classList.contains('open'))s.querySelector('[data-sr-acc]').click()}", k); c.wait_for_timeout(300)
    sec('data'); c.fill('#srName', 'เกมทดสอบ'); c.press('#srName', 'Tab'); c.wait_for_timeout(400); check('the game name is saved', get()['game']['name'] == 'เกมทดสอบ')
    sec('pts'); n0 = len(get()['game']['splits']); c.click('#srPtAdd'); c.wait_for_timeout(500); c.keyboard.type('จุดใหม่'); c.keyboard.press('Enter'); c.keyboard.type('2:45:30'); c.keyboard.press('Tab'); c.wait_for_timeout(500)
    sp = get()['game']['splits']; check('a new point is typed straight in (Enter goes to its time)', len(sp) == n0 + 1 and sp[-1]['name'] == 'จุดใหม่' and sp[-1]['goal'] == 9930000, str(sp[-1:]))
    c.locator('#srPts .sr-pt-time').first.fill('9:75'); c.keyboard.press('Tab'); c.wait_for_timeout(300)
    check('a time that is not a time turns red and is not saved', c.evaluate("document.querySelector('#srPts .sr-pt-time').classList.contains('bad')") and get()['game']['splits'][0]['goal'] == sp[0]['goal'])
    c.locator('#srPts .sr-pt-time').first.fill('15'); c.keyboard.press('Tab'); c.wait_for_timeout(300); check('a number alone is minutes', get()['game']['splits'][0]['goal'] == 900000 and c.evaluate("document.querySelector('#srPts .sr-pt-time').value") == '15:00')
    t = c.locator('#srPts .sr-pt-time').last; t.fill('2:50:00'); t.press('Enter'); c.wait_for_timeout(700); sp = get()['game']['splits']
    check('Enter on the last time saves it and opens a new point', len(sp) == n0 + 2 and sp[-2]['goal'] == 10200000 and c.evaluate("document.activeElement.classList.contains('sr-pt-name')"), str(sp[-2:]))
    c.locator('#srPts .sr-pt-time').nth(n0).fill('2:45:30'); c.keyboard.press('Tab'); c.wait_for_timeout(300); c.locator('#srPts .sr-pt-del').last.click(); c.wait_for_timeout(500)
    c.locator('#srPts .sr-pt-down').first.click(); c.wait_for_timeout(500); check('points can be moved', get()['game']['splits'][1]['id'] == sp[0]['id'])
    c.locator('#srPts .sr-pt-del').first.click(); c.wait_for_timeout(500); check('points can be removed', len(get()['game']['splits']) == n0)
    sec('style'); c.wait_for_timeout(1200); check('10 style tiles are drawn', c.evaluate("[...document.querySelectorAll('[data-sr-tile] .sr-clock')].filter(x=>x.offsetWidth>20).length") == 10)
    if SHOTS: c.screenshot(path=str(SHOTS / 'composer_style.png'))
    c.hover('[data-sr-style="lcd"]'); c.wait_for_timeout(500); check('pointing at a style shows it on the canvas', c.evaluate("!!document.querySelector('.sr-host[data-sr] .sr-s-lcd')"))
    c.mouse.move(700, 500); c.wait_for_timeout(500); check('moving away puts the style back', c.evaluate("!!document.querySelector('.sr-host[data-sr] .sr-s-classic')"))
    for s in STY: c.click(f'[data-sr-style="{s}"]'); c.wait_for_timeout(120)
    c.click('#srSize [data-v="narrow"]'); c.wait_for_timeout(1800); w = W()[0]
    check('the width box on the right follows', c.evaluate("[...document.querySelectorAll('input')].some(i => i.value === '210' && i.getClientRects().length)"))
    check('narrow size and style are saved, the frame is half as wide', w['srSize'] == 'narrow' and w['srStyle'] == 'minimal' and w['width'] == 210, str(w)[:300])
    check('the canvas shows the narrow layout', c.evaluate("!!document.querySelector('.sr-host[data-sr] .sr-z-narrow.sr-s-minimal')"))
    sec('text'); c.fill('#srLabSeg', 'ช่วงนี้'); c.evaluate("()=>{const s=document.getElementById('srTFont');s.value='Mali';s.dispatchEvent(new Event('change',{bubbles:true}))}"); c.wait_for_timeout(1500)
    check('words and font are saved', W()[0].get('srLabSeg') == 'ช่วงนี้' and W()[0].get('srFont') == 'Mali', str(W()[0])[:300])
    sec('keys'); c.click('.sr-k-key[data-k="split"]'); c.wait_for_timeout(200); c.keyboard.press('F7'); c.wait_for_timeout(500)
    check('a shortcut is picked by pressing it', get()['keys']['split'] == 'f7' and 'F7' in c.inner_text('#srKeys'), str(get()['keys']))
    c.click('.sr-k-key[data-k="undo"]'); c.keyboard.press('b'); c.wait_for_timeout(400); check('a plain letter is explained, the old key stays', get()['keys']['undo'] == 'num8' and 'Ctrl' in c.inner_text('#srKeys')); c.keyboard.press('Escape'); time.sleep(.5); check('Esc ends the choosing, the window stays open', not c.is_closed() and not c.evaluate("!!document.querySelector('.sr-k-key.on')"))
    if SHOTS: c.screenshot(path=str(SHOTS / 'composer_keys.png'))
    sec('data'); c.click('#srGo'); c.wait_for_timeout(1300); check('start from the settings runs the clock there too', c.inner_text('#srClock') in ('0:01', '0:02'), c.inner_text('#srClock'))
    if SHOTS: c.screenshot(path=str(SHOTS / 'composer_data.png'))
    c.evaluate("BP3I18N.setLang('en')"); c.wait_for_timeout(900)
    th = c.evaluate("()=>{const T=/[฀-๿]/;const out=[];document.querySelectorAll('[data-sr-sec]').forEach(s=>{const w=document.createTreeWalker(s,4);while(w.nextNode()){const n=w.currentNode;if(T.test(n.textContent)&&!n.parentElement.closest('[data-i18n-skip],[data-i18n-own]'))out.push(n.textContent.trim())}s.querySelectorAll('[title],[placeholder]').forEach(x=>{for(const a of ['title','placeholder'])if(T.test(x.getAttribute(a)||''))out.push(x.getAttribute(a))})});return out}")
    check('settings are fully English in English mode', not th, str(th)); app.context.close()

if 'dock' in parts:
    for a in ('reset',): post({'action': a})
    lay([]); d = page('/dock.html', 380, 1200); d.wait_for_timeout(2500)
    check('Dock: hidden without the widget', d.evaluate("document.getElementById('mod_speedrun').offsetHeight") == 0)
    lay([wd('a', 0, 0, 420, 560)]); d.wait_for_timeout(2000); check('Dock: shows with the widget', d.evaluate("document.getElementById('mod_speedrun').offsetHeight") > 100)
    n = len(get()['game']['splits']); d.click('#srDockGo'); d.wait_for_timeout(600); d.click('#srDockGo'); d.wait_for_timeout(900); r = get()['game']['run']
    check('Dock: the big button starts, then passes a point', r['state'] == 'run' and r['i'] == 1 and d.inner_text('#srDockBadge') == f'1/{n}', str(r))
    c0 = d.inner_text('#srDockClock'); d.wait_for_timeout(1600); check('Dock: its clock runs', d.inner_text('#srDockClock') != c0)
    if SHOTS: d.locator('#mod_speedrun').screenshot(path=str(SHOTS / 'dock.png'))
    d.click('[data-sr-act="undo"]'); d.wait_for_timeout(400); check('Dock: undo', get()['game']['run']['i'] == 0)
    d.click('[data-sr-act="skip"]'); d.wait_for_timeout(400); check('Dock: skip', get()['game']['run']['i'] == 1)
    d.click('[data-sr-act="pause"]'); d.wait_for_timeout(400); check('Dock: pause', get()['game']['run']['state'] == 'pause')
    d.click('[data-sr-act="reset"]'); d.wait_for_timeout(900); check('Dock: reset asks once more', get()['game']['run']['state'] == 'pause' and 'armed' in d.get_attribute('[data-sr-act="reset"]', 'class'))
    d.click('[data-sr-act="reset"]'); d.wait_for_timeout(500); check('Dock: second press resets', get()['game']['run']['state'] == 'idle')
    d.click('#srDockKeysBtn'); d.wait_for_timeout(300); d.click('#srDockKeys .sr-k-key[data-k="skip"]'); d.keyboard.press('Control+Shift+K'); d.wait_for_timeout(600)
    check('Dock: shortcuts are set there too', get()['keys']['skip'] == 'ctrl+shift+k', str(get()['keys']))
    if SHOTS: d.locator('#mod_speedrun').screenshot(path=str(SHOTS / 'dock_keys.png'))
    post({'action': 'game_add', 'name': 'เกมสอง'}); d.wait_for_timeout(1200); d.select_option('#srDockGame', gid); d.wait_for_timeout(600); check('Dock: switch game', get()['cur'] == gid)
    d.click('#srDockKeysBtn'); d.click('#srDockPtsBtn'); d.wait_for_timeout(300); n = len(get()['game']['splits']); check('Dock: the points can be typed there', d.locator('#srDockPts [data-pt]').count() == n)
    d.click('#srDockPts [data-p="add"]'); d.wait_for_timeout(500); d.keyboard.type('จุดจาก Dock'); d.keyboard.press('Enter'); d.keyboard.type('3:00:00'); d.wait_for_timeout(1700)
    check('Dock: status updates do not touch what is being typed', d.evaluate("document.activeElement.value") == '3:00:00'); d.keyboard.press('Enter'); d.wait_for_timeout(700)
    sp = get()['game']['splits']; check('Dock: a typed point is saved, Enter opens the next', len(sp) == n + 2 and sp[n]['name'] == 'จุดจาก Dock' and sp[n]['goal'] == 10800000, str(sp[-2:]))
    d.locator('#srDockPts [data-p="del"]').last.click(); d.wait_for_timeout(500); d.locator('#srDockPts [data-p="up"]').last.click(); d.wait_for_timeout(500); sp = get()['game']['splits']
    check('Dock: points can be removed and moved', len(sp) == n + 1 and sp[n - 1]['name'] == 'จุดจาก Dock')
    t = d.locator('#srDockPts .sr-pt-time').first; old = t.input_value(); t.fill('abc'); t.press('Tab'); d.wait_for_timeout(400); check('Dock: a wrong time turns red and is not saved', 'bad' in t.get_attribute('class') and get()['game']['splits'][0]['goal'] == sp[0]['goal']); t.fill(old); t.press('Tab'); d.wait_for_timeout(400)
    d.click('#srDockPts [data-p="name"]'); d.fill('#srDockPts .sr-p-new', 'รอบเร็ว'); d.click('#srDockPts [data-p="save"]'); d.wait_for_timeout(900); g2 = get()
    check('Dock: saved as a new preset with the same points, no old times', g2['cur'] != gid and g2['game']['name'] == 'รอบเร็ว' and [(s['name'], s['goal']) for s in g2['game']['splits']] == [(s['name'], s['goal']) for s in sp] and not g2['game']['pbTotal'])
    check('Dock: the new preset is chosen in the list', d.evaluate("document.getElementById('srDockGame').selectedOptions[0].textContent") == 'รอบเร็ว')
    d.locator('#srDockPts .sr-pt-name').first.fill('แก้ชื่อ'); d.keyboard.press('Tab'); d.wait_for_timeout(500); d.select_option('#srDockGame', gid); d.wait_for_timeout(700)
    check('Dock: changing one preset leaves the other as it was', get()['game']['splits'][0]['name'] == sp[0]['name'] and d.locator('#srDockPts .sr-pt-name').first.input_value() == sp[0]['name'])
    if SHOTS: d.locator('#mod_speedrun').screenshot(path=str(SHOTS / 'dock_points.png'))
    post({'action': 'split'}); k = len(get()['games']); d.wait_for_timeout(900); d.click('#srDockPts [data-p="name"]'); d.fill('#srDockPts .sr-p-new', 'ระหว่างเล่น'); d.click('#srDockPts [data-p="save"]'); d.wait_for_timeout(700); st = get()
    check('Dock: saving a preset during a run does not stop the clock', len(st['games']) == k + 1 and st['cur'] == gid and st['game']['run']['state'] == 'run')
    post({'action': 'reset'}); d.select_option('#srDockGame', g2['cur']); d.wait_for_timeout(700); d.click('#srDockPts [data-p="drop"]'); d.wait_for_timeout(300); still = len(get()['games']) == k + 1; d.click('#srDockPts [data-p="drop"]'); d.wait_for_timeout(700)
    check('Dock: deleting a preset asks once more', still and len(get()['games']) == k and all(x['id'] != g2['cur'] for x in get()['games']))
    h0 = d.evaluate("document.getElementById('mod_speedrun').offsetHeight"); d.click('#srDockPts [data-p="done"]'); d.wait_for_timeout(300); H = "document.getElementById('mod_speedrun').offsetHeight"; h1 = d.evaluate(H)
    check('Dock: done folds it to the clock and the playing buttons', h1 < 260 and h1 < h0 / 2 and d.is_visible('#srDockGo') and d.is_visible('[data-sr-act="undo"]') and not d.is_visible('#srDockGame'), f'{h0} -> {h1}')
    if SHOTS: d.locator('#mod_speedrun').screenshot(path=str(SHOTS / 'dock_fold.png'))
    d.reload(); d.wait_for_timeout(2500); check('Dock: still folded after opening it again', d.evaluate(H) == h1, str(d.evaluate(H)))
    d.click('#srDockFold'); d.wait_for_timeout(200); check('Dock: unfolds without the long lists', d.is_visible('#srDockGame') and not d.is_visible('#srDockPts') and not d.is_visible('#srDockKeys'), str(d.evaluate(H)))
    d.click('#srDockPtsBtn'); d.wait_for_timeout(200)
    d.set_viewport_size({'width': 260, 'height': 1200}); d.wait_for_timeout(400); check('Dock: the points fit a thin Dock', d.evaluate("(()=>{const b=document.getElementById('srDockPts');return b.scrollWidth<=b.clientWidth+1&&b.querySelector('.sr-pt-name').offsetWidth>120})()"))
    if SHOTS: d.locator('#mod_speedrun').screenshot(path=str(SHOTS / 'dock_thin.png'))
    d.click('#srDockFold'); put_run(5, 4590000); d.reload(); d.wait_for_timeout(2500)
    check('Dock: hours and the difference fit beside the fold button, thin too', d.evaluate("(()=>{const r=q=>document.querySelector(q).getBoundingClientRect(),c=r('#srDockClock'),x=r('#srDockDelta'),f=r('#srDockFold'),m=r('#mod_speedrun');return document.querySelector('#srDockDelta').textContent!==''&&c.right<=x.left&&x.right<=f.left+1&&f.right<=m.right})()"), d.inner_text('.sr-dock-clock'))
    if SHOTS: d.locator('#mod_speedrun').screenshot(path=str(SHOTS / 'dock_fold_thin.png'))
    d.context.close()

if errors: print('page errors:', errors)
check('no page errors', not errors)
print(f'\n{sum(res)}/{len(res)} passed'); print('ALL PASS' if all(res) else 'SOME FAILED'); sys.stdout.flush(); os._exit(0 if all(res) else 1)
