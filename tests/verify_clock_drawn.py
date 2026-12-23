"""Clock widget: the 25 drawn designs (clock_designs.js, ids nx-g* and nx-k*). Each shows the time on the OBS page, follows the
clock, stays inside its box at odd sizes, never animates by itself, and can be chosen and saved in the Composer, in Thai and English.
usage: python tests/verify_clock_drawn.py   (after npm run build)"""
import datetime, json, os, re, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
D = re.findall(r"\['(nx-[gk]\d+)', '([^']+)'", (ROOT / 'src/clock_designs.js').read_text(encoding='utf-8'))
tmp = Path(tempfile.mkdtemp(prefix='bp3-clockdrawn-')); launch_dev.LAYOUT_FILE = str(tmp / 'l.json'); launch_dev._LAYOUT_CACHE = None
SIZES = [(300, 300), (350, 80), (120, 200), (90, 60), (360, 200)]
ws = [{'id': k, 'type': 'clock', 'x': (i % 5) * 384, 'y': (i // 5) * 210, 'width': SIZES[(i + i // 5) % 5][0], 'height': min(200, SIZES[(i + i // 5) % 5][1]), 'clockMode': 'style', 'clockStyle': k} for i, (k, _) in enumerate(D)]
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': ws}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'; res, errors = [], []
def check(n, ok, d=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d and not ok else ''), flush=True)
STATE = """()=>Object.fromEntries([...document.querySelectorAll('.composer-widget.type-clock')].map(w=>{const s=w.querySelector('.nxc>svg');if(!s)return [w.dataset.id,null];
 const a=w.getBoundingClientRect(),b=s.getBoundingClientRect(),t=s.querySelector('[data-ck=hm]'),q=t.getBoundingClientRect();
 return [w.dataset.id,{t:t.textContent,ring:[...s.querySelectorAll('[data-ring]')].map(n=>n.getAttribute('stroke-dashoffset')).join(),
 bad:s.outerHTML.match(/NaN|undefined/)?1:0,inside:q.left>=a.left-1&&q.right<=a.right+1&&q.top>=a.top-1&&q.bottom<=a.bottom+1&&q.left>=b.left&&q.right<=b.right,
 fill:Math.round(100*Math.max(b.width/a.width,b.height/a.height)),ids:[...s.querySelectorAll('[id]')].map(n=>n.id)}]}))"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda g: g.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'")
    o = ctx.new_page(); o.clock.set_fixed_time(datetime.datetime(2026, 12, 5, 10, 8, 42)); o.goto(B + '/overlay.html'); o.wait_for_timeout(4000)
    a = o.evaluate(STATE)
    check('25 designs drawn on the OBS page', len(D) == 25 and len(a) == 25 and all(a.values()), str([k for k, v in a.items() if not v]))
    check('every design shows 10:08, no broken values', all(v['t'] == '10:08' and not v['bad'] for v in a.values()))
    check('time inside the design and its widget box, at odd sizes', all(v['inside'] for v in a.values()), str([k for k, v in a.items() if not v['inside']]))
    check('design fills its box on one side', all(v['fill'] >= 88 for v in a.values()), str({k: v['fill'] for k, v in a.items() if v['fill'] < 88}))
    ids = [i for v in a.values() for i in v['ids']]; check('no drawing id used twice', len(ids) == len(set(ids)))
    check('no animation', o.evaluate("document.getAnimations().filter(x=>x.effect?.target?.closest?.('.nxc')).length") == 0)
    o.clock.set_fixed_time(datetime.datetime(2026, 12, 5, 21, 37, 15)); o.wait_for_timeout(2300); b = o.evaluate(STATE)
    check('time and seconds follow the clock', all(v['t'] == '21:37' for v in b.values()) and all(a[k]['ring'] != b[k]['ring'] for k in a if a[k]['ring']))
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    c = info.value; c.wait_for_load_state('domcontentloaded'); c.wait_for_timeout(2500)
    c.evaluate("ComposerStudio.selectWidget('nx-g1'); ComposerStudio.openWidgetSettings('nx-g1')"); c.wait_for_timeout(800)
    G = "()=>[...document.querySelectorAll('#compClockStyle optgroup')].filter(g=>/^nx-[gk]\\d/.test(g.querySelector('option').value)).map(g=>[g.label,[...g.children].map(x=>x.textContent)])"
    g = c.evaluate(G); check('two groups in the Style menu, all 25 names', [x[0] for x in g] == ['🎮 แนวเกม', '🧸 แนวน่ารัก'] and g[0][1] + g[1][1] == [n for _, n in D], str(g))
    seen = []
    for k, _ in D:
        c.select_option('#compClockStyle', k); c.wait_for_timeout(260)
        seen.append(c.evaluate("()=>{const w=document.getElementById('widget-nx-g1'),n=w.querySelector('.nxc'),a=w.getBoundingClientRect(),t=n.querySelector('[data-ck=hm]').getBoundingClientRect();return [n.className.split(' ')[1],t.left>=a.left-1&&t.right<=a.right+1&&t.top>=a.top-1&&t.bottom<=a.bottom+1]}"))
    check('Composer preview follows every choice and fits', [s[0] for s in seen] == ['nxc-' + k[3:] for k, _ in D] and all(s[1] for s in seen), str(seen))
    c.wait_for_timeout(2500); w = next(x for x in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if x['id'] == 'nx-g1')
    check('choice saved', w['clockStyle'] == D[-1][0])
    en = {m[0]: m[1] for m in re.findall(r'^\s*"((?:[^"\\]|\\.)+)":\s*"((?:[^"\\]|\\.)*)"', (ROOT / 'src/i18n_en.js').read_text(encoding='utf-8'), re.M)}
    c.evaluate("()=>localStorage.setItem('bp3_lang','en')"); c.reload(); c.wait_for_timeout(3500)
    c.evaluate("ComposerStudio.selectWidget('nx-g1'); ComposerStudio.openWidgetSettings('nx-g1')"); c.wait_for_timeout(1200)
    e = c.evaluate(G); txt = json.dumps(e, ensure_ascii=False)
    check('menu in English', not re.search('[ก-๙]', txt) and all(n in en for _, n in D), txt)
    check('no page errors', not errors, '; '.join(errors[:3])); br.close()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
