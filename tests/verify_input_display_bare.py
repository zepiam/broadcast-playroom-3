"""Input Display controller: buttons only (no controller body) and an own colour for each button.
usage: python tests/verify_input_display_bare.py"""
import json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-idbare-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
XC = {'A': '#22c55e', 'B': '#ef4444', 'X': '#3b82f6', 'Y': '#eab308'}
def W(i, x, y, **k): return {'id': f'i{i}', 'type': 'input_display', 'x': x, 'y': y, 'width': 600, 'height': 420, 'idLayout': 'pad', **k}
ws = [W(1, 20, 20, idPad='xbox', idPadBare=True, idBtnCol=XC, idPress='sink', idBtnFx={'A': 'glow', 'B': 'pop', 'X': 'outline', 'Y': 'none', 'LB': 'fill', 'LT': 'pop'}, idBtnAcc={'A': '#ff00ff'}), W(2, 660, 20, idPad='ps', idPadBare=True, idBgOn=False),
      W(3, 1300, 20, idPad='arcade', idPadBare=True, idBtnCol={'LS': '#ef4444', 'RT': '#ec4899'}), W(4, 20, 520, idPad='xbox', idBtnCol={**XC, 'bad': '#fff', 'LB': 'red'})]
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': ws}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def saved(wid): return [w for w in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if w['id'] == wid][0]
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    o = ctx.new_page(); o.on('pageerror', lambda e: errors.append(str(e)[:200])); o.goto(B + '/overlay.html')
    o.wait_for_function("document.querySelectorAll('.id-host').length===4", timeout=20000); o.wait_for_timeout(1000)
    bodies = o.evaluate("['i1','i2','i3','i4'].map(i=>document.querySelectorAll('[data-id-w=\"'+i+'\"] .id-body').length)")
    check('buttons only: Xbox, PlayStation and arcade draw no controller body; a normal controller still does (%s)' % bodies, bodies == [0, 0, 0, 1])
    vb = o.evaluate("['i1','i3','i4'].map(i=>document.querySelector('[data-id-w=\"'+i+'\"] svg').getAttribute('viewBox'))")
    check('buttons only: the frame hugs the buttons (%s)' % vb, vb[0] != vb[2] and float(vb[0].split()[2]) < 450 and float(vb[1].split()[2]) < 520)
    fill = lambda wid, k: o.evaluate(f"getComputedStyle(document.querySelector('[data-id-w=\"{wid}\"] [data-pk=\"{k}\"] .id-cap')).fill")
    check('own colours: A green, B red, X blue, Y yellow; other buttons keep the theme colour',
          [fill('i1', k) for k in 'ABXY'] == ['rgb(34, 197, 94)', 'rgb(239, 68, 68)', 'rgb(59, 130, 246)', 'rgb(234, 179, 8)'] and fill('i1', 'LB') == fill('i2', 'LB'))
    ink = o.evaluate("[getComputedStyle(document.querySelector('[data-id-w=\"i1\"] [data-pk=\"Y\"] .id-lab')).fill,getComputedStyle(document.querySelector('[data-id-w=\"i1\"] [data-pk=\"X\"] .id-lab')).fill]")
    check('letters stay readable: dark on yellow, white on blue (%s)' % ink, ink == ['rgb(17, 24, 39)', 'rgb(255, 255, 255)'])
    arc = o.evaluate("[getComputedStyle(document.querySelector('[data-id-w=\"i3\"] [data-lv] .id-cap')).fill,getComputedStyle(document.querySelector('[data-id-w=\"i3\"] [data-pb=\"rt\"] .id-cap')).fill]")
    check('arcade: the lever and an analog button take their own colours (%s)' % arc, arc == ['rgb(239, 68, 68)', 'rgb(236, 72, 153)'])
    check('a bad key or colour is ignored', o.evaluate("document.querySelectorAll('[data-id-w=\"i4\"] .id-own').length") == 4)
    pr = o.evaluate("(()=>{const g=document.querySelector('[data-id-w=\"i1\"] [data-pk=\"A\"]');const c=g.querySelector('.id-cap');c.style.transition='none';g.classList.add('on');const f=getComputedStyle(c).fill;g.classList.remove('on');return f})()")
    check('pressed: the button lights in its press colour, not its own colour (%s)' % pr, pr == 'rgb(255, 0, 255)')
    PRESS = """(k=>{const g=document.querySelector('[data-id-w="i1"] [data-pk="'+k+'"],[data-id-w="i1"] [data-pt="'+k.toLowerCase()+'"]'),c=g.querySelector('.id-cap'),l=g.querySelector('.id-lab');
      [c,l].forEach(e=>e&&(e.style.transition='none'));g.classList.add('on');const cs=getComputedStyle(c),r=[cs.fill,cs.filter,cs.strokeWidth,cs.transform,l?getComputedStyle(l).transform:''];g.classList.remove('on');return r})"""
    fx = {k: o.evaluate(PRESS + f"('{k}')") for k in ['A', 'B', 'X', 'Y', 'LB', 'RB', 'LT']}
    check('A: glow in its own press colour, no sink (%s)' % fx['A'][:2], fx['A'][0] == 'rgb(255, 0, 255)' and 'drop-shadow' in fx['A'][1] and fx['A'][3] == 'none')
    check('B: pops bigger (%s)' % fx['B'][3], fx['B'][3].startswith('matrix(1.18'))
    check('X: outline only, keeps its own blue (%s)' % fx['X'][:3], fx['X'][0] == 'rgb(59, 130, 246)' and fx['X'][2] == '4px')
    check('Y: no change when pressed (%s)' % fx['Y'][0], fx['Y'][0] == 'rgb(234, 179, 8)' and fx['Y'][3] == 'none')
    check('LB: plain fill, not the widget-wide sink (%s)' % fx['LB'][3], fx['LB'][0] == 'rgb(34, 211, 238)' and fx['LB'][3] == 'none')
    check('RB without its own setting still sinks like the widget (%s)' % fx['RB'][3], 'matrix' in fx['RB'][3])
    check('LT trigger: pops, and its rising fill bar is not covered (%s)' % fx['LT'][0], fx['LT'][3].startswith('matrix(1.18') and fx['LT'][0] != 'rgb(34, 211, 238)')
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_function("window.ComposerStudio && document.getElementById('widget-i4')", timeout=20000); cp.wait_for_timeout(800)
    cp.evaluate("ComposerStudio.openWidgetSettings('i4')"); cp.wait_for_timeout(600)
    names = cp.evaluate("[...document.querySelectorAll('#idBtnCols .id-bc-n')].map(e=>e.textContent)")
    check('settings: a colour box for every Xbox button (%d)' % len(names), names[:4] == ['Y', 'B', 'A', 'X'] and 'View' in names and len(names) == 17)
    cp.evaluate("document.getElementById('idPadBare').click()"); cp.wait_for_timeout(700)
    check('ticking buttons only saves it and the body goes', saved('i4').get('idPadBare') is True and cp.evaluate("document.querySelectorAll('#widget-i4 .id-body').length") == 0)
    cp.evaluate("(()=>{const i=document.querySelector('[data-id-bc=\"LB\"]');i.value='#a855f7';i.dispatchEvent(new Event('change',{bubbles:true}))})()"); cp.wait_for_timeout(700)
    check('picking a colour for LB saves it', saved('i4').get('idBtnCol', {}).get('LB') == '#a855f7')
    cp.evaluate("document.querySelector('[data-id-bc-x=\"A\"]').click()"); cp.wait_for_timeout(700)
    check('× takes one button back to the normal colour', 'A' not in saved('i4').get('idBtnCol', {}) and saved('i4')['idBtnCol'].get('B') == '#ef4444')
    cp.evaluate("document.getElementById('idBtnClear').click()"); cp.wait_for_timeout(700)
    check('clear all removes every own colour', 'idBtnCol' not in saved('i4'))
    cp.evaluate("document.getElementById('idBtnClassic').click()"); cp.wait_for_timeout(700)
    check('classic colours: Xbox A B X Y', saved('i4').get('idBtnCol') == XC)
    cp.evaluate("ComposerStudio.openWidgetSettings('i2')"); cp.wait_for_timeout(600)
    cp.evaluate("document.getElementById('idBtnClassic').click()"); cp.wait_for_timeout(700)
    check('classic colours: PlayStation, and the touchpad has its own box', saved('i2').get('idBtnCol', {}).get('Y') == '#34d399' and cp.evaluate("[...document.querySelectorAll('#idBtnCols .id-bc-n')].some(e=>e.textContent==='ทัชแพด')"))
    cp.evaluate("ComposerStudio.openWidgetSettings('i4')"); cp.wait_for_timeout(600)
    cp.evaluate("document.getElementById('idPadBare').click()"); cp.wait_for_timeout(700)
    check('unticking brings the body back', 'idPadBare' not in saved('i4') and cp.evaluate("document.querySelectorAll('#widget-i4 .id-body').length") == 1)
    cp.evaluate("ComposerStudio.openWidgetSettings('i4')"); cp.wait_for_timeout(600)
    sel = lambda i, v: cp.evaluate(f"(()=>{{const e=document.getElementById('{i}');e.value='{v}';e.dispatchEvent(new Event('change',{{bubbles:true}}))}})()")
    sel('idBpKey', 'START'); cp.wait_for_timeout(600)
    sel('idBpFx', 'pop'); cp.wait_for_timeout(700)
    cp.evaluate("(()=>{const i=document.getElementById('idBpAcc');i.value='#00ff00';i.dispatchEvent(new Event('change',{bubbles:true}))})()"); cp.wait_for_timeout(700)
    sv = saved('i4')
    check('settings: pick a button, its press effect and its press colour are saved (%s %s)' % (sv.get('idBtnFx'), sv.get('idBtnAcc')), sv.get('idBtnFx') == {'START': 'pop'} and sv.get('idBtnAcc') == {'START': '#00ff00'} and cp.evaluate("document.getElementById('idBpKey').value") == 'START')
    check('the canvas follows', cp.evaluate("document.querySelector('#widget-i4 [data-pk=\"START\"]').classList.contains('id-bp-pop')"))
    cp.evaluate("document.getElementById('idBpClear').click()"); cp.wait_for_timeout(700)
    sv = saved('i4')
    check('clear removes every button press setting', 'idBtnFx' not in sv and 'idBtnAcc' not in sv)
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
