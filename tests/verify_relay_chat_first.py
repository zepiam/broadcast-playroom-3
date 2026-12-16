"""Relay (owner 2026-12-16):
- switching a platform on while its chat is not connected is refused with a modal: type the channel if none is saved,
  'show on main page' brings the hidden card back, 'connect chat' makes the MAIN window connect; once chat is
  connected the switch turns on by itself. Custom RTMP needs no chat.
- turning the whole relay off while destinations are streaming asks first; cancel keeps it on, confirm turns it off.
Main page + relay window in one browser; /api/connect is answered by the test (no real Twitch/MyLive)."""
import sys, os, json, threading, tempfile, time
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1]); sys.path.insert(0, ROOT); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'; os.environ['BP3_DEV_SERVE_SRC'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
results = []
def check(name, ok, info=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{info}]' if info != '' else ''), flush=True)
tmp = Path(tempfile.mkdtemp()); launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
connected = set(); calls = []
launch_dev.relay.chat_connected = lambda p: p in connected
launch_dev.relay.set_enabled(True)
launch_dev.relay.save_settings({'targets': {'mylive': {'key': 'mk', 'enabled': False}, 'kick': {'key': 'kk', 'enabled': False}}})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{srv.server_port}'
fake_live = {'on': False}
def on_connect(route):
    from urllib.parse import urlparse, parse_qs
    q = parse_qs(urlparse(route.request.url).query); plat = q.get('platform', [''])[0]; target = q.get('target', [''])[0]
    calls.append((plat, target)); connected.add(plat)
    route.fulfill(status=200, content_type='application/json', body=json.dumps({'success': True, 'connected': True, 'platform': plat}))
def on_status(route):
    r = route.fetch(); j = r.json()
    if fake_live['on']:
        for t in j.get('targets', []):
            if t['id'] == 'kick': t['state'] = 'live'
    route.fulfill(response=r, body=json.dumps(j))
def enabled(tid): return next(t for t in launch_dev.relay.public()['targets'] if t['id'] == tid)['enabled']
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1300, 'height': 900})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.route('**/api/connect?*', on_connect)
    ctx.route('**/api/relay/status*', on_status)
    ctx.add_init_script("try{if(!sessionStorage.getItem('t0')){sessionStorage.setItem('t0','1');localStorage.removeItem('bp3_channel_mylive');localStorage.setItem('bp3_channel_kick','kickchan');localStorage.setItem('bp3_hidden_platforms',JSON.stringify(['mylive']));}}catch(e){}")
    main = ctx.new_page(); main.goto(base + '/index.html'); main.wait_for_timeout(4000)
    check('main page: MyLive card hidden at start', main.evaluate("(()=>{const c=document.getElementById('card-mylive');return !!c && getComputedStyle(c).display==='none'})()"))
    rl = ctx.new_page(); rl.goto(base + '/index.html?popout=relay'); rl.wait_for_timeout(3000)
    sw = rl.locator('#rlTargets [data-id=mylive] input[data-f=enabled]')
    sw.evaluate('e=>e.click()'); rl.wait_for_timeout(500)
    m = rl.locator('.rl-modal')
    check('MyLive switch with chat off: modal shown', m.count() == 1 and 'เชื่อมต่อแชท MyLive ก่อน' in m.inner_text())
    check('switch stays off and nothing saved', not sw.is_checked() and not enabled('mylive'))
    check('no saved channel: asks for the channel name', m.locator('[data-chan]').count() == 1)
    m.locator('button', has_text='แสดงในหน้าหลัก').click(); main.wait_for_timeout(1200)
    check('"แสดงในหน้าหลัก" shows the MyLive card on the main page', main.evaluate("getComputedStyle(document.getElementById('card-mylive')).display!=='none'"))
    m.locator('button', has_text='เชื่อมต่อแชท').click(); rl.wait_for_timeout(400)
    check('connect with empty name: asks for it, connects nothing', 'กรุณาใส่ชื่อช่องก่อน' in m.inner_text() and not calls)
    m.locator('[data-chan]').fill('mychannel'); m.locator('button', has_text='เชื่อมต่อแชท').click()
    ok = False
    for _ in range(40):
        rl.wait_for_timeout(250)
        if enabled('mylive') and rl.locator('.rl-modal').count() == 0: ok = True; break
    check('main window connected MyLive chat with the typed name', ('mylive', 'mychannel') in calls, calls)
    check('channel saved for the main page', main.evaluate("localStorage.getItem('bp3_channel_mylive')") == 'mychannel')
    check('chat connected: modal closes, switch on, saved', ok and enabled('mylive'))
    rl.wait_for_timeout(1800)
    check('relay page shows the MyLive switch on', sw.is_checked())
    # saved channel: no name box, connects at once
    sk = rl.locator('#rlTargets [data-id=kick] input[data-f=enabled]'); sk.evaluate('e=>e.click()'); rl.wait_for_timeout(500)
    m = rl.locator('.rl-modal')
    check('KICK with a saved channel: shows it, no name box', m.count() == 1 and 'kickchan' in m.inner_text() and m.locator('[data-chan]').count() == 0)
    m.locator('button', has_text='ยกเลิก').click(); rl.wait_for_timeout(300)
    check('cancel: KICK stays off, no connect', not enabled('kick') and not any(c[0] == 'kick' for c in calls) and not sk.is_checked())
    # custom RTMP needs no chat
    launch_dev.relay.save_settings({'customs': [{'id': 'c1', 'name': 'C1', 'url': 'rtmp://127.0.0.1:1/app', 'key': 'ck', 'enabled': False}]}); rl.wait_for_timeout(2500)
    rl.locator('#rlTargets [data-id="custom:c1"] input[data-f=enabled]').evaluate('e=>e.click()'); rl.wait_for_timeout(800)
    check('custom RTMP switches on without asking', rl.locator('.rl-modal').count() == 0 and next(t for t in launch_dev.relay.public()['targets'] if t['id'] == 'custom:c1')['enabled'])
    # master switch while streaming
    fake_live['on'] = True; rl.wait_for_timeout(2500)
    rl.locator('#rlEnable').evaluate('e=>e.click()'); rl.wait_for_timeout(400)
    m = rl.locator('.rl-modal')
    check('relay off while streaming: asks first', m.count() == 1 and 'ปิดระบบยิงสตรีมพร้อมกันหลายเว็บไซต์?' in m.inner_text() and 'หยุดทันที' in m.inner_text())
    check('cancel is first and focused', rl.evaluate("document.activeElement && document.activeElement.textContent") == 'ยกเลิก')
    rl.keyboard.press('Escape'); rl.wait_for_timeout(400)
    check('Esc cancels: relay still on', rl.locator('.rl-modal').count() == 0 and launch_dev.relay.cfg.get('enabled') is not False and rl.locator('#rlEnable').is_checked() and rl.evaluate("!!document.getElementById('win-relay')"))
    rl.locator('#rlEnable').evaluate('e=>e.click()'); rl.wait_for_timeout(400)
    rl.locator('.rl-modal button', has_text='ปิดและหยุดยิงสตรีม').click(); rl.wait_for_timeout(1200)
    check('confirm: relay turned off', not launch_dev.relay.public()['enabled'] and not rl.locator('#rlEnable').is_checked())
    fake_live['on'] = False
    rl.locator('#rlEnable').evaluate('e=>e.click()'); rl.wait_for_timeout(1200)
    check('turning on asks nothing', rl.locator('.rl-modal').count() == 0 and launch_dev.relay.public()['enabled'])
    rl.wait_for_timeout(1700)
    rl.locator('#rlEnable').evaluate('e=>e.click()'); rl.wait_for_timeout(1200)
    check('off with nothing streaming asks nothing', rl.locator('.rl-modal').count() == 0 and not launch_dev.relay.public()['enabled'])
    b.close()
srv.shutdown(); launch_dev.relay.shutdown()
print('ALL PASS' if all(results) else f'{results.count(False)} FAILED', flush=True); os._exit(0 if all(results) else 1)
