"""Clock widget: 10 new designs (style ids nx-*) in the Style tab under "✨ ดีไซน์ใหม่". Each one must show on the OBS page,
keep time (texts, hands, rings, binary dots, day bar, sun/moon move when the time moves), fit inside its widget box at
any size, have no never-ending animation, and be chosen and saved from the Composer settings.
usage: python tests/verify_clock_designs.py"""
import datetime, json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
DESIGNS = ['nx-analog', 'nx-flip', 'nx-calendar', 'nx-dayline', 'nx-binary', 'nx-rings', 'nx-sky', 'nx-terminal', 'nx-note', 'nx-stack']
NAMES = ['นาฬิกาเข็ม', 'ป้ายพลิก', 'ปฏิทินฉีก', 'แถบเวลาทั้งวัน', 'ไบนารี', 'วงแหวน 3 ชั้น', 'ฟ้ากลางวันกลางคืน', 'เทอร์มินัล', 'กระดาษโน้ต', 'ตัวเลขซ้อน']
tmp = Path(tempfile.mkdtemp(prefix='bp3-clocks-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
# odd box sizes on purpose: wide, tall and tiny boxes must all hold the design
SIZES = [(300, 300), (280, 80), (150, 400), (500, 120), (90, 60), (300, 300), (360, 214), (640, 140), (320, 246), (200, 500)]
ws = [{'id': 'c%d' % i, 'type': 'clock', 'x': (i % 5) * 384, 'y': (i // 5) * 540, 'width': SIZES[i][0], 'height': SIZES[i][1],
       'clockMode': 'style', 'clockStyle': k} for i, k in enumerate(DESIGNS)]
ws.append({'id': 'old', 'type': 'clock', 'x': 1500, 'y': 900, 'width': 280, 'height': 80, 'clockMode': 'theme', 'clockTheme': 'neon'})
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': ws}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
STATE = """(()=>{const out={};document.querySelectorAll('.composer-widget.type-clock').forEach(w=>{const r=w.querySelector('.nxc');if(!r)return;
  const q=s=>[...r.querySelectorAll(s)];out[w.dataset.id]={text:r.innerText.replace(/\\s+/g,' ').trim(),
  hands:q('[data-hand]').map(n=>n.getAttribute('transform')).join('|'),rings:q('[data-ring]').map(n=>n.getAttribute('stroke-dashoffset')).join('|'),
  bits:q('.nx-bit.on').length+':'+q('[data-bin]').map(n=>n.classList.contains('on')?1:0).join(''),day:(r.querySelector('[data-daydot]')||{}).style?.left||'',
  orb:(()=>{const o=r.querySelector('[data-orb]');return o?o.className+'@'+o.style.left+','+o.style.top:''})(),night:r.classList.contains('night')}});return out})()"""
FIT = """(()=>{const ink=(root)=>{let L=1e9,T=1e9,R=-1e9,B=-1e9;const add=q=>{if(!q||q.width<0.5||q.height<0.5)return;L=Math.min(L,q.left);T=Math.min(T,q.top);R=Math.max(R,q.right);B=Math.max(B,q.bottom)};const clr=x=>!x||x==='transparent'||/rgba\\([^)]*,\\s*0\\)$/.test(x);root.querySelectorAll('*').forEach(e=>{const c=getComputedStyle(e);if(c.display==='none'||c.visibility==='hidden'||(+c.opacity<0.02&&!e.getAnimations().length))return;if(e instanceof SVGElement){if(!(e instanceof SVGSVGElement)&&!['g','defs','stop','linearGradient','radialGradient','clipPath','mask','filter'].includes(e.tagName))add(e.getBoundingClientRect());return}if(!clr(c.backgroundColor)||c.backgroundImage!=='none'||['Top','Right','Bottom','Left'].some(k=>parseFloat(c['border'+k+'Width'])>0&&!clr(c['border'+k+'Color'])))add(e.getBoundingClientRect());for(const n of e.childNodes)if(n.nodeType===3&&n.textContent.trim()){const g=document.createRange();g.selectNodeContents(n);add(g.getBoundingClientRect())}});return {left:L,top:T,right:R,bottom:B,width:R-L,height:B-T}};const out={};document.querySelectorAll('.composer-widget.type-clock').forEach(w=>{const r=w.querySelector('.nxc');if(!r)return;
  const a=w.getBoundingClientRect();let b=ink(r.parentElement);   // the part really drawn, card background included (v3.167 scales it to fill the box)
  out[w.dataset.id]={inside:b.left>=a.left-1&&b.top>=a.top-1&&b.right<=a.right+1&&b.bottom<=a.bottom+1,
   fill:Math.round(100*Math.max(b.width/a.width,b.height/a.height)),font:r.style.fontSize}});return out})()"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    o = ctx.new_page(); o.clock.set_fixed_time(datetime.datetime(2026, 12, 5, 10, 8, 42)); o.goto(B + '/overlay.html'); o.wait_for_timeout(4000)
    kinds = o.evaluate("[...document.querySelectorAll('.nxc')].map(n=>n.className.split(' ')[1])")
    check('OBS page shows all 10 new designs', sorted(kinds) == sorted('nxc-' + d[3:] for d in DESIGNS), str(kinds))
    check('OBS page is visible (main window open)', o.evaluate("getComputedStyle(document.body).visibility") == 'visible')
    check('an old theme clock is unchanged (neon theme text)', o.evaluate("(()=>{const e=document.querySelector('.composer-widget[data-id=\"old\"] .clock-theme-neon .clock-time');return e?e.textContent:''})()") == '10:08')
    a = o.evaluate(STATE)
    check('day time 10:08:42 shown in every text design', all('10:08' in a['c%d' % i]['text'] or i in (0, 1, 4, 9) for i in range(10)) and '10 08' in a['c1']['text'] and '10 08' in a['c9']['text'] and '10 08 42' in a['c4']['text'], str({k: v['text'][:40] for k, v in a.items()}))
    check('calendar and note show the Thai date', 'ธันวาคม' in a['c2']['text'] and 'วันเสาร์' in a['c2']['text'] and 'ส. 5 ธ.ค. 69' in a['c8']['text'], a['c2']['text'] + ' / ' + a['c8']['text'])
    check('terminal prints the date line', 'Sat Dec  5 10:08:42 2026' in o.evaluate("document.querySelector('.nxc-terminal .nx-t-out').textContent"))
    check('analog hands point at 10:08:42', a['c0']['hands'] == 'rotate(304.00 50 50)|rotate(52.20 50 50)|rotate(252.00 50 50)', a['c0']['hands'])
    check('binary dots spell 10 08 42', a['c4']['bits'] == '4:01000000010001000010', a['c4']['bits'])
    check('sky: sun in the daytime', a['c6']['orb'].startswith('nx-orb sun') and not a['c6']['night'], a['c6']['orb'])
    fit = o.evaluate(FIT)
    check('every design fits inside its box (wide, tall and tiny boxes)', all(v['inside'] for v in fit.values()), str({k: v for k, v in fit.items() if not v['inside']}))
    check('every design fills its box on one side (90% or more)', all(v['fill'] >= 90 for v in fit.values()), str({k: v['fill'] for k, v in fit.items()}))
    anims = o.evaluate("document.getAnimations().filter(a=>a.effect&&a.effect.target&&a.effect.target.closest&&a.effect.target.closest('.nxc')).length")
    check('no never-ending animation in the new designs', anims == 0, str(anims))
    o.clock.set_fixed_time(datetime.datetime(2026, 12, 5, 21, 37, 15)); o.wait_for_timeout(2200)
    b = o.evaluate(STATE)
    check('time moves: every design changed after the clock moved', all(a[k] != b[k] for k in a), str([k for k in a if a[k] == b[k]]))
    check('night 21:37:15 in the texts', '21 37' in b['c1']['text'] and '21:37' in b['c8']['text'], b['c1']['text'])
    check('analog hands moved to 21:37:15', b['c0']['hands'] == 'rotate(288.50 50 50)|rotate(223.50 50 50)|rotate(90.00 50 50)', b['c0']['hands'])
    check('rings, day bar and binary moved', a['c5']['rings'] != b['c5']['rings'] and b['c3']['day'] == '90.09%' and a['c4']['bits'] != b['c4']['bits'], b['c3']['day'])
    check('sky: the moon and the night sky after 18:00', b['c6']['orb'].startswith('nx-orb moon') and b['c6']['night'], b['c6']['orb'])
    # the Composer: choose, preview, save
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    c = info.value; c.wait_for_load_state('domcontentloaded'); c.wait_for_timeout(2500)
    c.evaluate("ComposerStudio.selectWidget('old'); ComposerStudio.openWidgetSettings('old')"); c.wait_for_timeout(1000)
    c.click('#tabClockStyle'); c.wait_for_timeout(600)
    grp = c.evaluate("(()=>{const g=[...document.querySelectorAll('#compClockStyle optgroup')];return g.map(x=>x.label)})()")
    opts = c.evaluate("[...document.querySelectorAll('#compClockStyle optgroup')][0] ? [...[...document.querySelectorAll('#compClockStyle optgroup')][0].querySelectorAll('option')].map(o=>o.value+':'+o.textContent) : []")
    check('Style menu: new group first: digital, then the 10 designs, old groups kept', grp[0] == '✨ ดีไซน์ใหม่' and len(grp) >= 5 and opts == ['nx-digital:ตัวเลขดิจิทัล'] + [f'{d}:{n}' for d, n in zip(DESIGNS, NAMES)], str(grp) + str(opts))
    for d in ['nx-flip', 'nx-sky', 'nx-rings']:
        c.select_option('#compClockStyle', d); c.wait_for_timeout(700)
        shown = c.evaluate("(()=>{const r=document.querySelector('#widget-old .nxc');return r?r.className:''})()")
        check(f'Composer preview switches to {d}', ('nxc-' + d[3:]) in shown, shown)
    fitc = c.evaluate("(()=>{const w=document.getElementById('widget-old');const r=w.querySelector('.nxc');const a=w.getBoundingClientRect(),b=r.getBoundingClientRect();return {inside:b.left>=a.left-1&&b.top>=a.top-1&&b.right<=a.right+1&&b.bottom<=a.bottom+1}})()")
    check('Composer preview fits the 280x80 box', fitc['inside'], str(fitc))
    c.wait_for_timeout(2500)
    lay = json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())
    old = [w for w in lay['pages'][0]['widgets'] if w['id'] == 'old'][0]
    check('choice saved to the layout', old.get('clockStyle') == 'nx-rings' and old.get('clockMode') == 'style', str({k: old.get(k) for k in ('clockStyle', 'clockMode')}))
    o.wait_for_timeout(2500)
    check('OBS page follows the saved choice', 'nxc-rings' in o.evaluate("(()=>{const r=document.querySelector('.composer-widget[data-id=\"old\"] .nxc');return r?r.className:''})()"))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
