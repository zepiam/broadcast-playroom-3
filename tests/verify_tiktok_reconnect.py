"""TikTok refuses or drops the chat now and then: BP3 keeps trying by itself until the user stops it. No network used.
usage: python tests/verify_tiktok_reconnect.py (after npm run build)   add a folder to also save the settings pictures there"""
import asyncio, os, sys, tempfile, threading, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
tmp = Path(tempfile.mkdtemp(prefix='bp3-tt-')); os.environ.update(BP3_TEST_ISOLATE='1', BP3_DATA_DIR=str(tmp))
import chat_tiktok as T, chat_bridge as B
from TikTokLive.client.errors import UserOfflineError, UserNotFoundError
res = []
def check(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if not ok else ''), flush=True)
class Blocked(RuntimeError): pass
class Fake:                                    # stands in for the TikTokLive library
    plan, made, closed = [], 0, 0
    def __init__(self, unique_id): self.on_ = {}; self.step = Fake.plan[min(Fake.made, len(Fake.plan) - 1)]; Fake.made += 1; self._event_loop_task = None
    def on(self, ev): return lambda f: self.on_.setdefault(ev, f) and f
    async def start(self, **k):
        if isinstance(self.step, Exception): raise self.step
        self._event_loop_task = asyncio.ensure_future(self.run()); return self._event_loop_task
    async def run(self):
        if self.step == 'refused': raise Blocked('WebSocket rejected by TikTok due to "DEVICE_BLOCKED".')
        if self.step == 'hang': await asyncio.sleep(60)
        await self.on_[T.ConnectEvent](None)
        await asyncio.sleep(60 if self.step == 'ok' else .15); await self.on_[T.DisconnectEvent](None)
        if self.step == 'dropped': raise ConnectionError('no close frame received or sent')
    async def disconnect(self, close_client=False):
        if self._event_loop_task:              # as the library does: errors are swallowed, a cancel is not
            self._event_loop_task.cancel()
            try: await self._event_loop_task
            except Exception: pass
        await self.close()
    async def close(self): Fake.closed += 1
T.TikTokLiveClient = Fake; T._CONNECT_TIMEOUT = .5
def run(plan, wait=2.0):
    Fake.plan, Fake.made, Fake.closed = plan, 0, 0; b = B.ChatBridge(); b._reconnect_interval = .1; seen = []
    b.connect('tiktok', '@somebody'); end = time.time() + wait
    while time.time() < end:
        s = b.get_status()['tiktok']['status']
        if not seen or seen[-1] != s: seen.append(s)
        time.sleep(.01)
    return b, b.get_status()['tiktok'], seen
for name, plan in {'refused': ['refused', 'refused', 'ok'], 'empty answer': [ValueError('Expecting value: line 1 column 1 (char 0)'), 'ok'], 'dropped with an error': ['dropped', 'ok'],
                   'dropped quietly': ['quiet', 'ok'], 'no answer at all': ['hang', 'ok']}.items():
    b, s, seen = run(plan); check(f'{name}: connected again by itself', s['connected'] and Fake.made == len(plan), (s, Fake.made, seen))
    check(f'{name}: the wait is shown, in plain words', any(x.startswith('🔄') and 'ลองใหม่ใน' in x for x in seen) and not any('Error' in x or 'BLOCKED' in x or 'Expecting' in x for x in seen), seen)
    b.disconnect('tiktok')
b, s, seen = run(['refused'], 3.5); n = Fake.made; check('keeps trying past five times', n > 7 and s['status'].startswith('🔄') or n > 7, (n, s)); check('every failed try is closed', Fake.closed >= n - 1, (n, Fake.closed))
b.disconnect('tiktok'); time.sleep(.2); n = Fake.made; time.sleep(.8); check('stops when the user stops it', Fake.made == n and b.get_status()['tiktok']['status'] == 'ยังไม่เชื่อมต่อ', (Fake.made, n))
b, s, seen = run([UserOfflineError()]); check('not live at the start: says so, no retry', Fake.made == 1 and 'ไม่ได้ไลฟ์อยู่' in s['status'], (Fake.made, s)); b.disconnect('tiktok')
b, s, seen = run([UserNotFoundError('somebody', 'x')]); check('wrong name: says so, no retry', Fake.made == 1 and 'ไม่พบ user' in s['status'], (Fake.made, s)); b.disconnect('tiktok')
b, s, seen = run(['quiet', UserOfflineError(), UserOfflineError(), 'ok']); check('dropped, then live again a little later', s['connected'] and Fake.made == 4, (s, Fake.made)); b.disconnect('tiktok')
b, s, seen = run(['quiet', UserOfflineError()], 5); check('live over: stops after 10 tries', Fake.made == 12 and 'ไม่ได้ไลฟ์อยู่' in s['status'], (Fake.made, s)); b.disconnect('tiktok')
b, s, seen = run([RuntimeError('[RATE_LIMIT] (rate_limit_account_minute) Too many connections started'), 'ok'], .4); check('told to wait: waits longer', Fake.made == 1, Fake.made); b.disconnect('tiktok')

import launch_dev as L
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
L.LAYOUT_FILE = str(tmp / 'l.json'); L._LAYOUT_CACHE = None; L.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
Fake.plan, Fake.made = ['refused'], 0; L.chat_bridge._reconnect_interval = 10
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    for lang, note, wait in (('th', 'อาจมีบางช่วงเวลาที่เชื่อมต่อไม่ได้ เนื่องจากเซิร์ฟเวอร์ TikTok ไม่ส่งข้อความให้', 'เซิร์ฟเวอร์ TikTok ยังไม่ส่งแชทให้'), ('en', 'Sometimes it may not connect', "TikTok's server is not sending")):
        pg = br.new_page(viewport={'width': 1280, 'height': 900}, device_scale_factor=1.5); pg.add_init_script(f"localStorage.setItem('bp3_lang','{lang}')")
        pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html'); pg.wait_for_timeout(2500)
        pg.evaluate("setPlatformChannel('tiktok','@streamer_th'); togglePlatformConnect('tiktok','TikTok'); 0"); pg.wait_for_timeout(5000)
        st = pg.locator('#status-tiktok').inner_text(); check(f'{lang}: the card shows the wait', wait in st and '🔄' in st and (lang == 'th' or not any('ก' <= c <= '๛' for c in st)), st)
        if len(sys.argv) > 1: pg.screenshot(path=str(Path(sys.argv[1]) / f'card_{lang}.png'), clip={'x': 0, 'y': 0, 'width': 420, 'height': 900})
        check(f'{lang}: the button can stop it', pg.locator('#btn-plat-tiktok').first.inner_text() not in ('เชื่อมต่อ', 'Connect'))
        pg.evaluate("togglePlatformConnect('tiktok','TikTok'); 0"); pg.wait_for_timeout(500)
        with pg.expect_popup(timeout=8000) as w: pg.evaluate("openToolWindow('settings','platforms'); 0")
        q = w.value; q.wait_for_load_state(); q.wait_for_timeout(1500); q.locator('#cfgTtNote').scroll_into_view_if_needed(); q.wait_for_timeout(500)
        check(f'{lang}: note under the TikTok field', note in q.locator('#cfgTtNote').inner_text(), q.locator('#cfgTtNote').inner_text())
        bx, nb = q.locator('#cfgTtChannel').bounding_box(), q.locator('#cfgTtNote').bounding_box(); check(f'{lang}: right below it', 0 <= nb['y'] - bx['y'] - bx['height'] <= 14, (bx, nb))
        if len(sys.argv) > 1: q.screenshot(path=str(Path(sys.argv[1]) / f'set_{lang}.png'))
        pg.close()
print(f'{sum(res)}/{len(res)}'); sys.stdout.flush(); os._exit(0 if all(res) else 1)
