"""The ways into the Tutorial: the two general buttons, a ? at every linked place, and landing on the right page.
usage: python tests/verify_tutorial_hints.py [picture folder] (after npm run build)"""
import json, os, re, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
tmp = Path(tempfile.mkdtemp(prefix='bp3-hint-')); os.environ.update(BP3_TEST_ISOLATE='1', BP3_DATA_DIR=str(tmp), BP3_MEN9CH_URL='http://127.0.0.1:9')
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
import launch_dev as L
from tutorial_service import clean
src = (ROOT / 'src/tutorial_hints.js').read_text(encoding='utf-8')
W = dict(re.findall(r"'?([\w.]+)'?: '(t_\w+/p_\w+)'", src.split('const W =')[1].split('};')[0])); LINKS = dict(re.findall(r"'([\w.-]+)': '(t_\w+/p_\w+)'", src.split('const LINKS =')[1]))
LINKS.update({'widget.' + k: v for k, v in W.items()})
def tutorial(skip=(), spots=None):
    topics = {}
    for v in LINKS.values():
        t, p = v.split('/')
        if t not in skip: topics.setdefault(t, []).append(p) if p not in topics.get(t, []) else None
    return clean({'schema': 1, 'revision': 1, 'sections': [{'id': 's', 'title': {'th': 'หมวด', 'en': 'Part'}, 'topics': [{'id': t, 'title': {'th': t, 'en': t}, 'pages': [
        {'id': p, 'title': {'th': p}, 'blocks': [{'type': 'text', 'text': {'th': 'x', 'en': 'x'}}], 'spots': (spots or {}).get(p, [])} for p in ps]} for t, ps in topics.items()]}]})
res, errs = [], []
def check(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d != '' and not ok else ''), flush=True)
KINDS = [k for k in W if '.' not in k]
widgets = [dict(id=f'w{i}', type=k, title=k, x=40, y=40, width=300, height=200) for i, k in enumerate(KINDS)] + [dict(id='c' + m, type='chat', chatMode=m, title=m, x=40, y=40, width=300, height=200) for m in ('danmaku', 'balloon', 'character')]
L.LAYOUT_FILE = str(tmp / 'l.json'); L._LAYOUT_CACHE = None; L.save_layout({'activePageId': 'one', 'pages': [{'id': 'one', 'name': 'P', 'widgets': widgets}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_port}'
now = {'doc': None}
AT = "()=>[document.querySelector('.tu-topic[aria-current]')?.dataset.topic,document.querySelector('.tu-name')?.textContent].join('/')"
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); c = b.new_context(viewport={'width': 1300, 'height': 860}, locale='th-TH'); c.set_default_timeout(8000)
    c.route('https://**/*', lambda r: r.abort()); c.route('**/api/tutorial*', lambda r: r.fulfill(json={'doc': now['doc'], 'online': True}))
    c.on('page', lambda x: x.on('pageerror', lambda e: errs.append(str(e)[:200])))
    def at(tu, want):
        try: tu.wait_for_function(f"w=>({AT})()===w", arg=want, timeout=5000); return True
        except Exception: return False
    def go(url, wait=900): x = c.new_page(); x.goto(B + url); x.wait_for_timeout(wait); return x
    def shown(x): return x.evaluate("[...document.querySelectorAll('[data-tu-hint]')].filter(e=>e.offsetWidth).map(e=>e.dataset.tuHint)")
    main = go('/index.html', 1500)
    check('nothing published: no ? anywhere, both general buttons there', shown(main) == [] and main.is_visible('#btnRailTutorial') and main.is_visible('#btnFooterTutorial'))
    r = main.evaluate("['btnRailTutorial','btnRailSettings'].map(i=>document.getElementById(i).getBoundingClientRect().bottom)"); foot = main.evaluate("(()=>{const r=document.getElementById('btnFooterTutorial').getBoundingClientRect();return [innerWidth-r.right,innerHeight-r.bottom]})()")
    check('? is right above the gear, the text button is in the bottom right corner', 0 < r[1] - r[0] < 80 and foot[0] < 30 and foot[1] < 30, (r, foot))
    with c.expect_page() as i: main.click('#btnFooterTutorial')
    i.value.wait_for_selector('.tu-empty'); check('the general button opens the window even when nothing is published', True); i.value.close()

    now['doc'] = tutorial(); main.close(); main = go('/index.html', 1500); check('published: the places of the main window get their ?', shown(main) == ['home.platforms'], shown(main))
    with c.expect_page() as i: main.click('#btnRailTutorial')
    tu = i.value; tu.wait_for_selector('.tu-topic'); main.click('[data-tu-hint="home.platforms"]'); check('? with the Tutorial already open: it moves to that page', at(tu, LINKS['home.platforms']), tu.evaluate(AT))
    main.click('#railSortable', button='right', position={'x': 5, 'y': 300}); main.wait_for_timeout(300)
    check('menu of the left bar has the line about hiding buttons', main.is_visible('[data-tu-hint="home.rail"]')); main.click('[data-tu-hint="home.rail"]'); check('  and it goes to that page', at(tu, LINKS['home.rail']), tu.evaluate(AT))
    if SHOTS: main.screenshot(path=str(SHOTS / 'h_main.png'))
    seen, done = {'home.platforms', 'home.rail'}, set()
    def every(x, name):
        """press every ? now on screen, one by one"""
        bad = []
        for s in shown(x):
            if (name.split(' ')[0], s) in done: continue
            done.add((name.split(' ')[0], s))
            x.evaluate("s=>[...document.querySelectorAll(`[data-tu-hint=\"${s}\"]`)].find(e=>e.offsetWidth).scrollIntoView({block:'center'})", s)
            x.locator(f'[data-tu-hint="{s}"]:visible').first.click(); seen.add(s)
            if not at(tu, LINKS[s]): bad.append((s, tu.evaluate(AT)))
        if bad or name: check(f'{name}: every ? lands on its own page', not bad, bad)
    def tool(name, section=None):
        with c.expect_page() as i: main.evaluate('([n,s])=>{openToolWindow(n,s)}', [name, section])
        i.value.wait_for_load_state(); i.value.wait_for_timeout(1300); return i.value
    for name in ('voice-settings', 'relay', 'author-profile', 'user-manager', 'randomizer', 'popup-info', 'game-overlay', 'alerts', 'ask'):
        x = tool(name); every(x, name)
        if name == 'ask':
            for n in (2, 3): x.click(f'#btnAskTab{n}'); x.wait_for_timeout(200); every(x, f'ask tab {n}')
        if SHOTS: x.screenshot(path=str(SHOTS / f'h_{name}.png'))
        x.close()
    with c.expect_page() as i: main.evaluate('openVoiceSaveTool()')
    i.value.wait_for_load_state(); i.value.wait_for_timeout(900); every(i.value, 'tts-recorder'); i.value.close()
    with c.expect_page() as i: main.evaluate('openStreamSummary()')
    i.value.wait_for_load_state(); i.value.wait_for_timeout(900); every(i.value, 'stream-summary'); i.value.close()
    real = L.relay.compact   # OBS sending to BP3, made up: the live panel above the chat
    L.relay.compact = lambda: dict(real(), obs_in=True, panel={'dest': [], 'out_since': 0, 'height': 1080, 'fps': 60, 'in_bitrate': 6e6, 'holding': False})
    main.wait_for_selector('#relayDeck', timeout=6000); every(main, 'live panel')
    L.relay.compact = real; main.wait_for_selector('#relayDeck', state='detached', timeout=6000)
    check('closing a tool window leaves the Tutorial open', not tu.is_closed())
    x = tool('settings', 'platforms')
    for s in [k[9:] for k in LINKS if k.startswith('settings.')]:
        x.evaluate("s=>switchSettingsSection(s)", s); x.wait_for_timeout(150); every(x, 'settings ' + s)
    x.evaluate("switchSettingsSection('themes')"); x.wait_for_timeout(300); check('a page with nothing written about it has no ?', shown(x) == [], shown(x))
    if SHOTS: x.screenshot(path=str(SHOTS / 'h_themes.png')); x.evaluate("switchSettingsSection('obs')"); x.wait_for_timeout(200); x.screenshot(path=str(SHOTS / 'h_settings.png'))
    x.close(); x = tool('composer'); every(x, 'composer')
    voice = {x for n, x in done if n == 'settings' and x.startswith('voice.')}; check('the voice cards have their ? in Settings too', voice == {'voice.rvc', 'voice.pitch', 'voice.position'}, voice)
    for w in widgets:
        x.evaluate("id=>[...document.querySelectorAll('.composer-layer-item')].find(e=>Object.values(e.dataset).includes(id)).querySelector('.btn-layer-setting').click()", w['id']); x.wait_for_timeout(120); every(x, '')
    miss = sorted(set(LINKS) - seen); check('every linked place has its ? in the app, every widget too', not miss, miss)
    if SHOTS: x.screenshot(path=str(SHOTS / 'h_composer.png'))
    x.close()
    # the tutorial changes: the published page may claim a place, and a removed topic takes its ? away; open windows follow
    other = LINKS['win.relay'].split('/'); now['doc'] = tutorial(skip={LINKS['settings.obs'].split('/')[0]}, spots={other[1]: ['home.platforms', 'Bad Name']})
    check('the page keeps its places, odd names dropped', next(q for t in now['doc']['sections'][0]['topics'] for q in t['pages'] if q['id'] == other[1])['spots'] == ['home.platforms'])
    x = tool('settings', 'obs'); check('topic not in the tutorial: its ? is hidden', shown(x) == [], shown(x)); x.close()
    tu.evaluate("localStorage.setItem('bp3_tutorial_rev','n');0"); main.wait_for_timeout(500); tu.close()
    with c.expect_page() as i: main.click('[data-tu-hint="home.platforms"]')
    tu = i.value; tu.wait_for_selector('.tu-topic'); check('the place named on the site wins, and a closed Tutorial opens on it', at(tu, '/'.join(other)), tu.evaluate(AT))
    tu.wait_for_timeout(300); tu.evaluate("localStorage.removeItem('bp3_tutorial_want')"); tu.reload(); tu.wait_for_selector('.tu-topic'); check('opened again without a ?: where the reader left off', tu.evaluate(AT).startswith(other[0]))
    main.evaluate("BP3I18N.setLang('en')"); main.wait_for_timeout(1200)
    got = main.evaluate("[document.getElementById('btnFooterTutorial').textContent,document.getElementById('btnRailTutorial').title,document.querySelector('[data-tu-hint=\"home.platforms\"]').title]"); check('English', got == ['How to use', 'How to use', 'Explain this part'], got)
    if SHOTS: main.screenshot(path=str(SHOTS / 'h_main_en.png'))
    check('no page errors', not errs, errs[:3]); b.close()
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED', len(res)); os._exit(0 if all(res) else 1)
