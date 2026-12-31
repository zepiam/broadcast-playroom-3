"""Live panel above the chat, and "wait until I press": nothing leaves before the press, one by one or all, stop, a lost
destination, a lost OBS line, folding, English. Local only: PyAV plays OBS and the platforms. Optional argument: picture folder."""
import os, sys, threading, tempfile, time, subprocess, socket
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT); sys.dont_write_bytecode = True
os.environ['BP3_TEST_ISOLATE'] = '1'
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
import launch_dev as L
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
res = []
def check(name, ok, info=''):
    res.append(bool(ok)); print('PASS' if ok else 'FAIL', name, '' if ok else info, flush=True)
def port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p
tmp = Path(tempfile.mkdtemp()); L.LAYOUT_FILE = str(tmp / 'l.json'); L._LAYOUT_CACHE = None
srv = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_port}'
H = str(ROOT / 'tests' / '_relay_av_helper.py'); R = L.relay; procs = []
def run(*a): p = subprocess.Popen([sys.executable, H, *map(str, a)]); procs.append(p); return p
def until(fn, t=10):
    end = time.time() + t
    while time.time() < end:
        if fn(): return True
        time.sleep(.15)
    return bool(fn())
live = lambda tid: tid in R.pushers and R.pushers[tid].state == 'live'
R.set_enabled(True); check('off unless chosen: OBS starting sends at once', R.public()['hold'] is False)
pc, pt = port(), port(); C = 'custom:c1'
L.chat_bridge._statuses['twitch']['connected'] = True
R.save_settings({'customs': [{'id': 'c1', 'name': 'ช่องสำรอง', 'url': f'rtmp://127.0.0.1:{pc}/app', 'key': 'k', 'enabled': True}],
                 'targets': {'twitch': {'enabled': True, 'key': 'secretkey', 'server': f'rtmp://127.0.0.1:{pt}/app'}, 'youtube': {'enabled': True, 'key': 'yy'}}})
sc = run('sink', pc, tmp / 'c.json'); run('sink', pt, tmp / 't.json')
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1400, 'height': 860}); err = []
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.on('page', lambda g: g.on('pageerror', lambda e: err.append(str(e))))
    m = ctx.new_page(); m.goto(B + '/index.html'); m.wait_for_timeout(2500)
    w = ctx.new_page(); w.goto(B + '/index.html?popout=relay'); w.wait_for_selector('input[name=rlHold]', timeout=8000); w.wait_for_timeout(1000)
    check('relay page: at once is chosen', w.locator('input[name=rlHold][value="0"]').is_checked())
    w.locator('input[name=rlHold][value="1"]').click(); check('choosing "wait" is saved', until(lambda: R.public()['hold'], 4))
    if OUT: w.locator('.rl-sec:has(input[name=rlHold])').screenshot(path=str(OUT / 'hold.png'))
    m.bring_to_front(); check('no panel while OBS is not sending', m.locator('#relayDeck').count() == 0)
    deck = m.locator('#relayDeck'); text = lambda: deck.inner_text(); btn = lambda tid, act: m.locator(f'#relayDeck [data-id="{tid}"][data-act={act}]')
    ingest = R.ingest.port; pub = run('publish', ingest, 90)
    deck.wait_for(timeout=12000); m.wait_for_timeout(2500)
    check('OBS sending: panel up, nothing sent anywhere', 'ยังไม่ออกเว็บไหน' in text() and not R.pushers, text())
    check('no key in what the page gets', 'secretkey' not in m.evaluate("fetch('/api/relay/compact').then(r=>r.text())"))
    check('YouTube without chat says so, with a button', btn('youtube', 'chat').count() == 1 and 'ยังไม่ต่อแชท' in text())
    check('start button counts only the ready ones', deck.locator('[data-all=go]').inner_text() == 'เริ่มยิง 2 เว็บ', deck.locator('[data-all=go]').inner_text())
    if OUT: m.screenshot(path=str(OUT / 'd1.png'))
    btn(C, 'go').click(); check('one press sends to that one only', until(lambda: live(C)) and 'twitch' not in R.pushers)
    m.wait_for_timeout(2000); check('panel says live, 1 of 3', 'กำลังไลฟ์' in text() and 'ออก 1 จาก 3 เว็บ' in text(), text())
    btn('twitch', 'go').click(); check('the second one too', until(lambda: live('twitch')) and live(C))
    m.wait_for_timeout(2000)
    if OUT: m.screenshot(path=str(OUT / 'd2.png')); m.set_viewport_size({'width': 820, 'height': 700}); m.wait_for_timeout(400); m.screenshot(path=str(OUT / 'narrow.png')); m.set_viewport_size({'width': 1400, 'height': 860})
    fits = m.evaluate("(()=>{const e=document.getElementById('relayDeck');return e.scrollWidth<=e.clientWidth+1})()"); check('nothing sticks out', fits)
    # OBS loses the line and comes back: goes on by itself
    pub.kill(); check('OBS line lost: sending ends', until(lambda: not R.live_since, 12))
    L.relay.save_settings({'targets': {'youtube': {'enabled': False}}})
    # the fake platforms take one stream each, so new ones listen on the same doors
    for q in procs[:2]: q.kill()
    time.sleep(.5); sc = run('sink', pc, tmp / 'c2.json'); st = run('sink', pt, tmp / 't2.json'); time.sleep(1); pub = run('publish', ingest, 38)
    check('OBS back within a minute: both go on without a press', until(lambda: live(C) and live('twitch'), 15))
    m.wait_for_timeout(10500); check('all well: folds to one line', deck.evaluate("e=>e.classList.contains('rd-folded')") and 'ออก 2 เว็บ ปกติทุกเว็บ' in text() and deck.bounding_box()['height'] < 60, text())
    if OUT: m.screenshot(path=str(OUT / 'd3.png'))
    deck.locator('[data-all=fold]').click(); check('opens with a press', deck.locator('.rd-card').count() == 2)
    deck.locator('[data-all=fold]').click(); st.kill()
    check('a destination drops: opens by itself', until(lambda: m.wait_for_timeout(200) or deck.locator('.rd-card.warn').count() == 1, 9), text())
    if OUT: m.screenshot(path=str(OUT / 'd4.png'))
    btn('twitch', 'stop').click(); m.wait_for_timeout(200); check('stop asks first', m.locator('.rl-modal').count() == 1 and 'twitch' in R.pushers)
    m.locator('.rl-modal .rl-danger-solid').click(); check('then stops that one only', until(lambda: 'twitch' not in R.pushers, 4) and live(C))
    m.evaluate("BP3I18N.setLang('en')"); m.wait_for_timeout(2500); t = text().replace('ช่องสำรอง', ''); check('panel in English', 'Live' in t and not any('฀' <= c <= '๿' for c in t), t)
    if OUT: m.screenshot(path=str(OUT / 'en.png'))
    pub.wait(45); check('OBS stopped: panel goes away', until(lambda: m.wait_for_timeout(200) or deck.count() == 0, 8))
    pub = run('publish', ingest, 8); check('a new stream waits for the press again', until(lambda: R.live_since, 8) and not time.sleep(3) and not R.pushers)
    pub.wait(20); until(lambda: not R.live_since, 6); R.save_settings({'hold': False}); sc.kill(); time.sleep(.5); run('sink', pc, tmp / 'c3.json'); time.sleep(1); pub = run('publish', ingest, 8)
    check('switched back: sends at once', until(lambda: live(C), 9)); check('no page errors', not err, str(err[:3])); b.close()
for q in procs: q.kill()
print('ALL PASS' if all(res) else 'SOME FAILED', f'{sum(res)}/{len(res)}'); sys.stdout.flush(); os._exit(not all(res))
