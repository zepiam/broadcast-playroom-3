"""Clock widget: the 12 minimal designs in the owner's own colours (clock_designs.js, ids nx-m*). Time and date right in Thai and
English, inside the box, colours reach the OBS page, the solid colour is offered only where the design has a solid area.
usage: python tests/verify_clock_minimal.py [folder for pictures]   (after npm run build)"""
import datetime, json, os, re, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
D = re.findall(r"\['(nx-m\d+)', '([ก-๙][^']*)'", (ROOT / 'src/clock_designs.js').read_text(encoding='utf-8'))
PLATE = {'nx-m4', 'nx-m7', 'nx-m8', 'nx-m10', 'nx-m12'}
tmp = Path(tempfile.mkdtemp(prefix='bp3-clockmin-')); launch_dev.LAYOUT_FILE = str(tmp / 'l.json'); launch_dev._LAYOUT_CACHE = None
ws = [{'id': k, 'type': 'clock', 'x': (i % 4) * 480 + 20, 'y': (i // 4) * 350 + 20, 'width': 440, 'height': 310, 'clockMode': 'style', 'clockStyle': k, 'dateLang': 'en'} for i, (k, _) in enumerate(D)]
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': ws}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'; res, errors = [], []
def check(n, ok, d=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d and not ok else ''), flush=True)
STATE = """()=>Object.fromEntries([...document.querySelectorAll('.type-clock[data-id^="nx-m"]')].map(w=>{const s=w.querySelector('.nxc>svg');if(!s)return [w.dataset.id,null];
 const a=w.getBoundingClientRect(),T=[...s.querySelectorAll('text')],h=s.querySelector('[data-ck=hm]'),B=T.map(t=>t.getBoundingClientRect());
 const hit=(p,q)=>Math.min(p.right,q.right)-Math.max(p.left,q.left)>1&&Math.min(p.bottom,q.bottom)-Math.max(p.top,q.top)>p.height*.3;
 return [w.dataset.id,{t:h.textContent,date:T.filter(t=>t!==h).map(t=>t.textContent).sort().join(' '),bad:/NaN|undefined/.test(s.outerHTML),
 inside:B.every(q=>q.left>=a.left-1&&q.right<=a.right+1&&q.top>=a.top-1&&q.bottom<=a.bottom+1),
 fills:[...new Set([...s.querySelectorAll('[fill],[stroke]')].flatMap(n=>[n.getAttribute('fill'),n.getAttribute('stroke')]).filter(c=>c&&c[0]==='#'))].sort().join()}]}))"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda g: g.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'")
    o = ctx.new_page(); o.clock.set_fixed_time(datetime.datetime(2026, 12, 23, 22, 34, 10)); o.goto(B + '/overlay.html'); o.wait_for_timeout(3500)
    def shot(name, bg):
        if OUT: o.evaluate("b=>document.documentElement.style.setProperty('background',b,'important')", bg); o.add_style_tag(content='body{background:transparent!important}'); o.screenshot(path=str(OUT / name))
    a = o.evaluate(STATE); shot('en.png', 'linear-gradient(135deg,#3a6ea5,#7a4bb8 60%,#d98a5b)')
    check('12 designs drawn on the OBS page', len(D) == 12 and len(a) == 12 and all(a.values()), str(a)[:400])
    check('time and English date, month first', all(v['t'] == '22:34' and v['date'] in ('12/23 Wed', 'Wed 12/23') and not v['bad'] for v in a.values()), str(a)[:900])
    check('all texts inside the widget box', all(v['inside'] for v in a.values()), str([k for k, v in a.items() if not v['inside']]))
    check('no animation of their own', o.evaluate("document.getAnimations().filter(x=>x.effect?.target?.closest?.('.nxc')).length") == 0)
    o.clock.set_fixed_time(datetime.datetime(2026, 1, 1, 11, 11, 5)); o.wait_for_timeout(1800); b = o.evaluate(STATE)
    check('time and date follow the clock', all(v['t'] == '11:11' and '01/01' in v['date'] and 'Thu' in v['date'] for v in b.values()), str(b)[:500])
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    c = info.value; c.wait_for_load_state('domcontentloaded'); c.wait_for_timeout(2500)
    c.evaluate("ComposerStudio.selectWidget('nx-m1'); ComposerStudio.openWidgetSettings('nx-m1')"); c.wait_for_timeout(700)
    vis = lambda s: c.evaluate("s=>!!document.querySelector(s)&&document.querySelector(s).offsetParent!==null", s)
    fit = c.evaluate("""()=>[...document.querySelectorAll('.composer-widget.type-clock')].filter(w=>{const a=w.getBoundingClientRect(),z=a.width/w.clientWidth;
      return [...w.querySelectorAll('.nxc>svg *')].some(n=>{if(n.closest('defs')||n.tagName==='g'||n.getAttribute('fill')==='none'&&!n.getAttribute('stroke'))return false;const q=n.getBoundingClientRect();return q.left<a.left-2*z-1||q.right>a.right+2*z+1||q.top<a.top-2*z-1||q.bottom>a.bottom+2*z+1})}).map(w=>w.dataset.id)""")
    check('Composer window: whole drawing inside its box, nothing cut', not fit, str(fit))
    wrong = []
    for k, _ in D:
        c.select_option('#compClockStyle', k); c.wait_for_timeout(60)
        if not vis('#compClockMinimalBox') or vis('#compMnPlateRow') != (k in PLATE): wrong.append(k)
    check('colour box shows, solid colour only for designs with a solid area', not wrong, str(wrong))
    c.select_option('#compClockStyle', 'nx-g1'); c.wait_for_timeout(100); check('box is away for other styles', not vis('#compClockMinimalBox'))
    c.select_option('#compClockStyle', 'nx-m8'); c.wait_for_timeout(400)
    if OUT: c.locator('#compClockMinimalBox').scroll_into_view_if_needed(); c.screenshot(path=str(OUT / 'panel.png'))
    for i, v in (('Time', '#ff0011'), ('Date', '#00ff22'), ('Line', '#3300ff'), ('Plate', '#ffee44')):
        c.evaluate("([i,v])=>{const e=document.getElementById('compMn'+i);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}", [i, v])
    c.select_option('#compMnDateLang', 'th'); c.wait_for_timeout(300)
    x = c.evaluate(STATE)['nx-m1']; check('colours in the Composer', x['fills'] == '#00ff22,#3300ff,#ff0011,#ffee44', str(x))
    c.wait_for_timeout(2500); o.wait_for_timeout(1500); y = o.evaluate(STATE)['nx-m1']
    check('colours and Thai date, day first, on the OBS page', y['fills'] == x['fills'] and '01/01' in y['date'] and 'พฤ.' in y['date'], str(y))
    w = next(q for q in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if q['id'] == 'nx-m1')
    check('saved', [w.get(k) for k in ('clockStyle', 'mnTime', 'mnDate', 'mnLine', 'mnPlate', 'dateLang')] == ['nx-m8', '#ff0011', '#00ff22', '#3300ff', '#ffee44', 'th'], str(w))
    o.clock.set_fixed_time(datetime.datetime(2026, 12, 24, 20, 48, 5)); lay = json.loads((tmp / 'l.json').read_text(encoding='utf-8'))
    for i, q in enumerate(lay['pages'][0]['widgets']): q.update(ws[i], dateLang='th', mnTime='#ffffff', mnDate='#ffe082', mnLine='#ff7eb6', mnPlate='#5b2a86')
    launch_dev.save_layout(lay); o.reload(); o.wait_for_timeout(3000); shot('th.png', 'linear-gradient(135deg,#2d5a4a,#1f2c5c)')
    z = o.evaluate(STATE); check('Thai dates fit in every design', all(v['inside'] and '24/12' in v['date'] and 'พฤ.' in v['date'] for v in z.values()), str(z)[:600])
    c.evaluate("localStorage.setItem('bp3_lang','en')"); c.reload(); c.wait_for_timeout(3000)
    c.evaluate("ComposerStudio.selectWidget('nx-m10'); ComposerStudio.openWidgetSettings('nx-m10')"); c.wait_for_timeout(900)
    txt = c.evaluate("()=>document.getElementById('compClockMinimalBox').innerText+[...document.querySelectorAll('#compClockStyle optgroup')].filter(g=>g.querySelector('option').value==='nx-m1').map(g=>g.label+g.textContent)")
    check('settings in English', txt and not re.search('[ก-๙]', txt), txt)
    check('no page errors', not errors, '; '.join(errors[:3])); br.close()
print('ALL PASS' if all(res) else 'SOME FAILED', f'{sum(res)}/{len(res)}'); os._exit(0 if all(res) else 1)
