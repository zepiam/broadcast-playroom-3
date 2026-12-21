"""Input Display button pictures (v3.177): on every controller (Xbox, PlayStation, arcade, Leverless) a button can show the owner's
fighting-game picture (light / medium / heavy / special punch and kick) or a symbol in its own colour, and the Leverless controller
(four direction buttons instead of the lever). OBS page and Composer settings.
usage: python tests/verify_input_display_arcade_icons.py"""
import json, os, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
import input_monitor as IM
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-arcicons-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
M = IM.monitor
def ensure():
    if not (M._send_thread and M._send_thread.is_alive()):
        M._stop.clear(); M._send_thread = threading.Thread(target=M._sender, daemon=True); M._send_thread.start()
M._ensure_running = ensure
PAD = {'kind': 'xbox', 'b': ['A', 'RB', 'UP'], 'lt': 0.0, 'rt': 0.7, 'lx': 0.6, 'ly': -0.4, 'rx': 0.0, 'ry': 0.0}
def fake(keys=(), mouse=(), pad=None):
    with M.lock:
        M.down = set(keys); M.mdown = set(mouse); M.wheel = 0
        M.pads = {'x0': pad} if pad else {}; M.pad_last = 'x0' if pad else None; M.pad = pad
        M.pad_list = [{'id': 'x0', 'name': 'Xbox', 'kind': 'xbox'}] if pad else []
    M._push()
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
def save(widgets):
    launch_dev._LAYOUT_CACHE = None
    launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': widgets}]})
def layout_widgets():
    return json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets']
W = lambda i, x, y, w, h, **k: {'id': i, 'type': 'input_display', 'x': x, 'y': y, 'width': w, 'height': h, **k}
FIGHT = {'X': 'lp', 'Y': 'mp', 'RB': 'hp', 'LB': 'sp', 'A': 'lk', 'B': 'mk', 'RT': 'hk', 'LT': 'sk'}
save([W('arc', 0, 0, 760, 400, idLayout='pad', idPad='arcade', idBtnIco=dict(FIGHT, Y='nope', A='skull', B='heart'), idBtnIcoC={'A': '#ff0000', 'B': 'red'}),
      W('lev', 800, 0, 760, 400, idLayout='pad', idPad='leverless', idBtnIco=FIGHT),
      W('lbare', 0, 450, 600, 300, idLayout='pad', idPad='leverless', idPadBare=True),
      W('xb', 800, 450, 500, 300, idLayout='pad', idPad='xbox', idBtnIco=FIGHT)])
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1920, 'height': 1080}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function("document.querySelectorAll('.id-host').length===4", timeout=20000)
    fake(pad={'kind': 'xbox', 'b': ['DOWN', 'A'], 'lt': 0, 'rt': 0, 'lx': 0, 'ly': 0, 'rx': 0, 'ry': 0}); o.wait_for_timeout(900)
    a = o.evaluate("""() => { const h = document.querySelector('.id-host[data-id-w="arc"]');
      return { n: h.querySelectorAll('.id-ico, .id-img').length, img: h.querySelectorAll('.id-img').length,
        x: (h.querySelector('[data-pk="X"] .id-img') || {getAttribute: () => ''}).getAttribute('href'), y: !!h.querySelector('[data-pk="Y"] .id-ico'), ylab: (h.querySelector('[data-pk="Y"] text') || {}).textContent,
        a: h.querySelector('[data-pk="A"] .id-ico').style.fill, b: h.querySelector('[data-pk="B"] .id-ico').style.fill, lever: !!h.querySelector('.id-lever') } }""")
    check('arcade: a picture on each button that has one; an unknown picture keeps the letter', a['n'] == 7 and a['img'] == 5 and a['x'].endswith('fight_buttons/low_punch.webp') and not a['y'] and a['ylab'] == 'Y' and a['lever'], str(a))
    check('arcade: the picture takes its own colour; a bad colour falls back to the letter colour', a['a'] in ('rgb(255, 0, 0)', '#ff0000') and 'var(--id-txt)' in a['b'], str(a))
    l = o.evaluate("""() => { const h = document.querySelector('.id-host[data-id-w="lev"]');
      return { dirs: ['LEFT', 'DOWN', 'RIGHT', 'UP'].map(k => !!h.querySelector('[data-pk="' + k + '"]')), lever: !!h.querySelector('.id-lever'), n: h.querySelectorAll('.id-img').length,
        down: h.querySelector('[data-pk="DOWN"]').classList.contains('on'), up: h.querySelector('[data-pk="UP"]').classList.contains('on'), a: h.querySelector('[data-pk="A"]').classList.contains('on') } }""")
    check('leverless: four direction buttons instead of the lever, with the pictures', all(l['dirs']) and not l['lever'] and l['n'] == 8, str(l))
    check('leverless: a pressed direction and a pressed button light up', l['down'] and l['a'] and not l['up'], str(l))
    inside = o.evaluate("""() => ['lev', 'lbare'].map(i => { const s = document.querySelector('.id-host[data-id-w="' + i + '"] svg.id-svg'), vb = s.viewBox.baseVal, b = s.getBBox();
      return b.x >= vb.x - 0.6 && b.y >= vb.y - 0.6 && b.x + b.width <= vb.x + vb.width + 0.6 && b.y + b.height <= vb.y + vb.height + 0.6 })""")
    check('leverless, with and without the body, fits its picture', all(inside), str(inside))
    xb = o.evaluate("""() => { const h = document.querySelector('.id-host[data-id-w="xb"]');
      return ['X', 'A', 'LB', 'RB'].map(k => !!h.querySelector('[data-pk="' + k + '"] .id-img')).concat([!!h.querySelector('[data-pt="lt"] .id-img'), !!h.querySelector('[data-pt="rt"] .id-img'),
        !h.querySelector('[data-pk="X"] text')]) }""")
    check('Xbox pad: face buttons, bumpers and triggers show the pictures instead of the letters', all(xb), str(xb))
    loaded = o.evaluate("Promise.all([...new Set([...document.querySelectorAll('.id-img')].map(i => i.getAttribute('href')))].map(u => fetch(u).then(r => r.ok && r.headers.get('content-type'))))")
    check('all 8 button pictures load', len(loaded) == 8 and all(loaded), str(loaded))
    o.close()
    # ── Composer settings ──
    save([W('w1', 100, 100, 560, 400, idLayout='pad', idPad='ps')])
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    with app.expect_popup() as inf_: app.evaluate("openToolWindow('composer')")
    cp = inf_.value; cp.wait_for_load_state('domcontentloaded'); cp.set_viewport_size({'width': 1500, 'height': 1000}); cp.wait_for_timeout(2500)
    cp.evaluate("ComposerStudio.selectWidget('w1'); ComposerStudio.openWidgetSettings('w1')"); cp.wait_for_timeout(900)
    opts = cp.evaluate("[...document.querySelectorAll('#idBpIco [data-ico]')].map(b=>[b.dataset.ico, !!b.querySelector('img')])")
    check('settings: a picture grid per button on the PlayStation pad, the 8 fighting pictures first', opts and [x[0] for x in opts[:9]] == ['', 'lp', 'mp', 'hp', 'sp', 'lk', 'mk', 'hk', 'sk']
          and all(x[1] for x in opts[1:9]) and len(opts) == 15, str(opts))
    lay_opts = cp.evaluate("[...document.querySelectorAll('#idLayout [data-id-v]')].map(b=>b.dataset.idV)")
    check('settings: Leverless is a controller choice', 'pad:leverless' in lay_opts, str(lay_opts))
    cp.evaluate("document.getElementById('idIcoFight').click()"); cp.wait_for_timeout(2500)
    w1 = layout_widgets()[0]
    check('settings: the fighting-game button puts punches on top and kicks below (saved)', w1.get('idBtnIco', {}) == FIGHT, str(w1.get('idBtnIco')))
    cp.evaluate("document.querySelector('#idIcoKeys [data-ico-k=RB]').click()"); cp.wait_for_timeout(900)
    rb = cp.evaluate("[document.querySelector('#idIcoKeys .id-ico-key.active')?.dataset.icoK, document.querySelector('#idIcoKeys [data-ico-k=RB] img')?.getAttribute('src')]")
    check('settings: the buttons row shows each button with its picture, the picked one marked', rb[0] == 'RB' and rb[1].endswith('high_punch.webp'), str(rb))
    cp.evaluate("document.querySelector('#idBpIco [data-ico=skull]').click()"); cp.wait_for_timeout(1200)
    cp.evaluate("(()=>{const c=document.getElementById('idBpIcoC');c.value='#00ff00';c.dispatchEvent(new Event('input'));c.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(2500)
    w1 = layout_widgets()[0]
    if os.environ.get('BP3_SHOT'):
        cp.evaluate("(()=>{const s=document.querySelector('[data-id-sec=ico]');if(!s.classList.contains('open'))s.querySelector('[data-id-acc-sec]').click()})()"); cp.wait_for_timeout(600)
        cp.evaluate("document.getElementById('idIcoKeys').scrollIntoView({block:'start'})"); cp.wait_for_timeout(500); cp.screenshot(path=os.environ['BP3_SHOT'])
    check('settings: one button gets its own picture and picture colour', w1['idBtnIco'].get('RB') == 'skull' and w1.get('idBtnIcoC', {}).get('RB') == '#00ff00', f"{w1.get('idBtnIco')} {w1.get('idBtnIcoC')}")
    cp.evaluate("document.getElementById('idIcoClear').click()"); cp.wait_for_timeout(2500)
    w1 = layout_widgets()[0]
    check('settings: clear takes every picture away', 'idBtnIco' not in w1 and 'idBtnIcoC' not in w1, str(w1.get('idBtnIco')))
    br.close()
check('no page errors', not errors, '; '.join(errors[:3]))
srv.shutdown()
print('ALL PASS' if all(res) else f'SOME FAILED ({res.count(True)}/{len(res)})')
os._exit(0 if all(res) else 1)
