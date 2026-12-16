"""Waveform widget (audio_wave): OBS audio levels -> waves. Uses fake levels fed straight into obs_audio (no OBS needed).
usage: python tests/verify_audio_wave.py"""
import http.client, json, math, os, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev, obs_audio
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)

# ---- backend on its own ----
check('level maths: 1.0 -> 0 dB, 0.5 -> -6 dB, silence -> floor', obs_audio.levels_of([[0.25, 1.0, 1.0], [0.1, 0.5, 0.5]]) == (0.0, -12.0) and round(obs_audio.mul_to_db(0.5), 1) == -6.0 and obs_audio.mul_to_db(0) == -100.0)
check('bad level data is ignored', obs_audio.levels_of([None, 'x', [1]]) == (-100.0, -100.0))

tmp = Path(tempfile.mkdtemp(prefix='bp3-aw-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
STY = ['bars', 'mirror', 'history', 'dense', 'line', 'mesh', 'blob', 'led', 'meter', 'bokeh', 'sparkle', 'stack', 'split', 'dots',
       'ring', 'ringin', 'ringwave', 'ripple', 'ringled', 'spike', 'arc', 'orb', 'avatar', 'ringdots']
ws = [{'id': f'a{i}', 'type': 'audio_wave', 'x': 10 + (i % 6) * 318, 'y': 10 + (i // 6) * 266, 'width': 300, 'height': 250, 'awStyle': st, 'awSrc': 'Mic/Aux'} for i, st in enumerate(STY)]
ws[0]['awThr'] = -20             # bars: over the line -> warning colour
ws[1].update(awThr=-20, awHotOn=False)   # mirror: over the line but the switch is off
ws[2]['awSrc'] = 'Desktop Audio' # history: a silent source
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': ws}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
PORT = srv.server_port; B = f'http://127.0.0.1:{PORT}'
A = obs_audio.audio
check('a test run never uses the saved OBS link', A._config()['enabled'] is False)
FEED = {'db': -16.0, 'on': True}
def feed():
    k = 0
    while FEED['on']:
        k += 1; db = FEED['db'] + (3 * math.sin(k * 0.5) if FEED['db'] > -90 else 0)
        mul = 10 ** (db / 20) if db > -90 else 0
        A.on_levels([{'inputName': 'Mic/Aux', 'inputLevelsMul': [[mul * 0.6, mul, mul]]}, {'inputName': 'Desktop Audio', 'inputLevelsMul': [[0, 0, 0]]}])
        time.sleep(0.05)
threading.Thread(target=feed, daemon=True).start()
time.sleep(0.3)

src = json.loads(urllib.request.urlopen(B + '/api/obs/audio/sources').read())
check('sources: OBS not linked is reported, the sources OBS sent are listed (%s)' % src, src['enabled'] is False and src['sources'] == ['Mic/Aux', 'Desktop Audio'])
c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=5); c.request('GET', '/api/obs/audio/stream?src=Mic%2FAux', headers={'Origin': 'https://evil.example'})
check('the stream refuses other websites', c.getresponse().status == 403); c.close()
c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=5); c.request('GET', '/api/obs/audio/stream?src=Desktop%20Audio'); r = c.getresponse()
line = b''
while not line.startswith(b'data: '): line = r.fp.readline()
f = json.loads(line[6:])
check('the stream sends only the source asked for (%s)' % f, list(f['lv']) == ['Desktop Audio'] and f['lv']['Desktop Audio'][0] == -100.0 and f['ok'] is False)
r.close(); c.close(); time.sleep(2.0)
check('the listener is let go when the page leaves', len(A.listeners) == 0)

with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    n0 = len(A.listeners)
    o = ctx.new_page(); o.goto(B + '/overlay.html')
    o.wait_for_function("document.querySelectorAll('.aw-host canvas').length===24", timeout=20000); o.wait_for_timeout(2500)
    PX = """(id=>{const c=document.querySelector('[data-aw-w="'+id+'"] canvas');const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0,red=0;
      for(let i=0;i<d.length;i+=4){if(d[i+3]>40){n++;if(d[i]>180&&d[i+1]<110&&d[i+2]<110)red++;}}return [n,red]})"""
    px = {st: o.evaluate(PX + f"('a{i}')") for i, st in enumerate(STY)}
    empty = [st for st in STY if px[st][0] < 200 and st != 'history']
    check('every style draws something with sound (%d styles)' % len(STY), not empty, ', '.join(empty))
    check('over the threshold: drawn in the warning colour (%s)' % px['bars'], px['bars'][1] > px['bars'][0] * 0.5)
    check('switch off: stays in its own colours (%s)' % px['mirror'], px['mirror'][1] == 0)
    check('under the threshold: own colours (%s)' % px['line'], px['line'][1] == 0)
    check('a silent source stays flat (%s vs %s)' % (px['history'][0], px['dense'][0]), px['history'][0] < px['dense'][0] * 0.3)
    check('one stream for the whole page, not one per widget (%d more)' % (len(A.listeners) - n0), len(A.listeners) - n0 == 1)
    FEED['db'] = -100.0; o.wait_for_timeout(2500)
    SIG = "(id=>document.querySelector('[data-aw-w=\"'+id+'\"] canvas').toDataURL().length)"
    a1 = [o.evaluate(SIG + f"('a{i}')") for i in (0, 5, 14)]; o.wait_for_timeout(1200); a2 = [o.evaluate(SIG + f"('a{i}')") for i in (0, 5, 14)]
    check('silence: the drawing settles and stops (nothing keeps moving)', a1 == a2)
    FEED['db'] = -16.0; o.wait_for_timeout(800)
    b1 = o.evaluate(SIG + "('a5')"); o.wait_for_timeout(300); b2 = o.evaluate(SIG + "('a5')")
    check('sound again: it moves again', b1 != b2)
    o.close(); time.sleep(2.0)
    check('overlay closed: its stream is let go', len(A.listeners) == n0)

    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_function("window.ComposerStudio && document.getElementById('widget-a14')", timeout=20000); cp.wait_for_timeout(800)
    def saved(wid): return [w for w in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if w['id'] == wid][0]
    cp.evaluate("ComposerStudio.openWidgetSettings('a14')"); cp.wait_for_timeout(1500)
    opts = cp.evaluate("[...document.querySelectorAll('#awSrc option')].map(o=>o.value)")
    check('settings: the source list holds all sounds plus each OBS source (%s)' % opts, opts == ['*', 'Mic/Aux', 'Desktop Audio'])
    check('settings: a note says OBS is not linked', 'ยังไม่ได้เชื่อม OBS' in cp.evaluate("document.querySelector('[data-aw-sec=\"source\"]').textContent"))
    cp.evaluate("(()=>{const e=document.getElementById('awSrc');e.value='Desktop Audio';e.dispatchEvent(new Event('change',{bubbles:true}))})()"); cp.wait_for_timeout(700)
    check('picking a source saves it', saved('a14').get('awSrc') == 'Desktop Audio')
    tiles = cp.evaluate("[document.querySelectorAll('[data-aw-style]').length, document.querySelectorAll('[data-aw-goto]').length]")
    check('24 styles on 4 pages of 6 (%s)' % tiles, tiles == [24, 4])
    cp.evaluate("document.querySelector('[data-aw-acc=\"style\"]').click()"); cp.wait_for_timeout(400)
    tp = cp.evaluate(PX.replace('[data-aw-w="\'+id+\'"] canvas', '[data-aw-demo="\'+id+\'"]') + "('ring')")
    check('the style tiles show a picture of each style (%s)' % tp, tp[0] > 100)
    cp.evaluate("document.querySelector('[data-aw-style=\"spike\"]').click()"); cp.wait_for_timeout(700)
    check('picking a style saves it', saved('a14').get('awStyle') == 'spike')
    check('a ring style has the centre picture settings', cp.evaluate("!!document.getElementById('awIcon') && !!document.getElementById('awImg')"))
    cp.evaluate("(()=>{const i=document.getElementById('awHot');i.value='#ff8800';i.dispatchEvent(new Event('change',{bubbles:true}))})()"); cp.wait_for_timeout(700)
    cp.evaluate("(()=>{const i=document.getElementById('awThr');i.value='-14';i.dispatchEvent(new Event('change',{bubbles:true}))})()"); cp.wait_for_timeout(700)
    sv = saved('a14')
    check('warning colour and threshold save (%s %s)' % (sv.get('awHot'), sv.get('awThr')), sv.get('awHot') == '#ff8800' and sv.get('awThr') == -14)
    cp.evaluate("ComposerStudio.openWidgetSettings('a4')"); cp.wait_for_timeout(800)
    check('a line style has no centre picture settings', not cp.evaluate("!!document.getElementById('awIcon')"))
    check('the editor shows the widget even before it hears sound', cp.evaluate(PX + "('a2')")[0] > 50)
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
FEED['on'] = False
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
