"""Stream summary: counting from start to stop, restarts, OBS signals, the question box, the window and the picture.
Run from the project folder after npm run build. Optional argument: folder for pictures."""
import os, sys, tempfile, threading, json, time, random, io
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); os.chdir(ROOT); sys.dont_write_bytecode = True
os.environ['BP3_TEST_ISOLATE'] = '1'
from stream_summary import StreamSummary
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
bad = [0]; total = [0]
def check(name, ok, info=''):
    total[0] += 1; bad[0] += not ok; print('PASS' if ok else 'FAIL', name, '' if ok else info, flush=True)
class Clock:
    def __init__(self, t): self.t = t
    def __call__(self): return self.t
T0 = time.mktime((2026, 12, 31, 18, 0, 0, 0, 0, -1))
def make(folder=None, known=('twitch:old',), t=T0):
    ck = Clock(t); f = Path(folder or tempfile.mkdtemp(prefix='bp3-sum-')); told = []
    return StreamSummary(lambda: f, lambda: set(known), lambda: {'twitch': 'MyChannel', 'youtube': 'https://youtu.be/x'}, lambda: told.append(1), ck), ck, f, told
def say(s, name, platform='twitch', **k): s.on_event('CHAT_MESSAGE', dict({'username': name, 'platform_key': platform, 'event': 'message'}, **k))
def alert(s, **k): s.on_event('EVENT_ALERT', k)

# ── counting ──
s, ck, f, told = make()
say(s, 'before'); s.obs_poll(True, False); check('nothing is counted before the stream', s.live is None and not s.state()['pending'])
s.obs_poll(True, True, 5000); check('starts with OBS, at the time OBS gives', s.live and s.live['started'] == T0 - 5 and told == [1])
s.on_event('VIEWERS_UPDATE', {'total': 10, 'connected': ['twitch']}); ck.t += 600
s.on_event('VIEWERS_UPDATE', {'total': 40, 'connected': ['twitch']}); ck.t += 600
for n in ('Old', 'Old', 'New1', 'NEW1'): say(s, n)
say(s, 'New1', 'youtube')
for k in ({'demo': True}, {'own_message': True}, {'sent_from_program': True}, {'is_test': True}): say(s, 'x', **k)
say(s, 'Nightbot'); say(s, 'mychannel')
alert(s, event='donation', platform='easydonate', username='A', amount=100, amountText='฿100')
alert(s, event='donation', platform='easydonate', username='B', amount=500.5, amountText='฿500.50')
alert(s, event='donation', platform='easydonate', username='T', amount=999, test=True)
alert(s, event='superchat', platform='youtube', username='C', amount=5, currency='USD', amountText='$5.00')
alert(s, event='follow', platform='twitch', username='Z'); alert(s, event='follow', platform='twitch', username='z', source='streamlabs')
alert(s, event='giftsub', platform='twitch', username='Z', count=5); alert(s, event='sub', platform='kick', username='Z')
for c in (1, 2, 5): say(s, 'G', 'tiktok', event='gift', extra={'repeat_count': c, 'gift_id': 7})
ck.t += 60; say(s, 'G', 'tiktok', event='gift', extra={'repeat_count': 2, 'gift_id': 7})
s.obs_poll(True, False); p = s.pending
check('people, messages, own channel, bots and tests left out', (p['chatters'], p['messages']) == (3, 5), str(p))
check('peak and average viewers', p['peak'] == 40 and p['average'] == round((10 * 600 + 40 * 660) / 1260), str(p['average']))
check('first-time chatters', p['new_count'] == 2 and p['new_names'][0] == 'New1')
check('money per currency, top supporter', p['money'] == {'THB': 600.5, 'USD': 5} and p['donations'] == 3 and p['top_donor'] == {'name': 'B', 'sum': 500.5}, str(p['money']))
check('one follow counted once, subs, gift combos', (p['followers'], p['subs'], p['gifts']) == (1, 6, 7), str((p['followers'], p['subs'], p['gifts'])))
check('asks after the stop, nothing saved yet', s.state()['pending'] and s.list() == [])
i = s.answer(True); check('yes saves it', i and [x['id'] for x in s.list()] == [i] and not s.state()['pending'] and s.get(i)['messages'] == 5)
s.obs_poll(True, True); ck.t += 300; s.obs_poll(True, False); s.answer(False)
check('no throws it away', len(s.list()) == 1 and s.pending is None)
s.obs_poll(True, True); ck.t += 20; s.obs_poll(True, False); check('a 20 second test stream does not ask', s.pending is None)
# ── two nights in a row ──
s, ck, f, _ = make(); ids = []
for night in range(2):
    ck.t = T0 + night * 86400; s.obs_poll(True, True); say(s, 'n%d' % night); ck.t += 12 * 3600; s.obs_poll(True, False); ids.append(s.answer(True))
a, b = (s.get(x) for x in ids); check('two nights over midnight are two summaries of 12 hours', ids[0] != ids[1] and all(d['ended'] - d['started'] == 43200 and d['messages'] == 1 for d in (a, b)))
# ── OBS trouble and restarts ──
s, ck, f, _ = make(); s.obs_poll(True, True, 1000); ck.t += 300; say(s, 'a')
s.obs_poll(False); ck.t += 30; s.obs_poll(False); s.obs_poll(True, True, 331000); check('a short WebSocket drop does not end the round', s.live and s.live['messages'] == 1 and not s.pending)
s.obs_poll(False); ck.t += 61; s.obs_poll(False); check('OBS closed: over after a minute, at the time it went', s.pending and s.pending['ended'] == ck.t - 60, str(s.pending))
s, ck, f, _ = make(); s.obs_poll(True, True); s.page_signal(True); s.obs_poll(False); ck.t += 61; s.page_signal(True); s.obs_poll(False); check('WebSocket switched off but the page still says streaming: goes on', s.live is not None)
s.page_signal(False); check('then the page ends it', s.live is None)
s, ck, f, _ = make(); s.page_signal(True); say(s, 'a'); ck.t += 4000; check('page signal alone works, no end without a word from OBS', s.live and s.state()['hears_obs']); s.page_signal(False); check('page signal stops it', s.pending['messages'] == 1)
s, ck, f, _ = make(); s.obs_poll(True, False); s.page_signal(True); check('while the WebSocket answers it decides alone', s.live is None)
s, ck, f, _ = make(); s.obs_poll(True, True); say(s, 'a'); ck.t += 100; s.stop()
s2, ck2, _, _ = make(f, t=ck.t + 900); s2.obs_poll(True, True, 1000 * 1000); check('app restarted in the middle: the same round goes on', s2.live and s2.live['messages'] == 1 and s2.live['started'] == T0)
s3, ck3, _, _ = make(f, t=ck.t + 900); s3.obs_poll(True, True, 5000); check('PC restarted: the earlier part can be asked for, a new round counts', s3.pending['messages'] == 1 and s3.live['messages'] == 0)
s, ck, f, _ = make(); s.obs_poll(True, True); say(s, 'a'); s.stop(); s4, ck4, _, _ = make(f, t=ck.t + 86400); s4.obs_poll(True, False); check('left over from yesterday: no question', s4.pending is None)
# ── switched off ──
s, ck, f, _ = make(); s.obs_poll(True, True); s.set_ask(False); ck.t += 500; s.obs_poll(True, False); check('switched off: nothing counted, no question', s.live is None and s.pending is None and not s.state()['ask'])
s2, *_ = make(f); check('stays off after a restart', not s2.state()['ask'])
s, ck, f, _ = make(known=()); s.obs_poll(True, True); say(s, 'a'); ck.t += 100; s.obs_poll(True, False); check('no older viewer list: nobody is called new', not s.pending['known'])
for x in ('../x', '2026', '', None):
    try: s.get(x); check('bad id refused', False, str(x))
    except ValueError: pass

# ── the real pages ──
import launch_dev as L
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from PIL import Image
tmp = Path(tempfile.mkdtemp()); L.LAYOUT_FILE = str(tmp / 'l.json'); L._LAYOUT_CACHE = None; ss = L.stream_summary; ck = Clock(T0); ss.clock = ck
L._save_user_roster([{'platform': 'Twitch', 'username': 'มะลิซ้อน', 'count': 9}])
srv = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_port}'
pub = lambda e, p: L.overlay_events.publish({'event': e, 'payload': p})
def night(hours=12, money=True):
    random.seed(4); names = [('มะลิซ้อน', 'twitch'), ('ก้อนเมฆ', 'youtube'), ('NoonTea', 'twitch'), ('ปลาทูทอด', 'tiktok'), ('ชื่อยาวมากๆที่ยาวเกินกว่าจะใส่ลงในช่องนี้ได้', 'kick')] + [(f'viewer{i}', ('twitch', 'youtube', 'tiktok')[i % 3]) for i in range(20)]
    start = ck.t; ss.obs_poll(True, True)
    for q in range(int(hours * 12)):
        ck.t = start + q * 300; pub('VIEWERS_UPDATE', {'total': random.randint(15, 63), 'connected': ['twitch'], 'n': q})
        for _ in range(random.randint(0, 12) * (3 if 78 < q < 84 else 1)):
            n, p = names[min(24, int(random.expovariate(.25)))]; pub('CHAT_MESSAGE', {'username': n, 'platform': p, 'platform_key': p, 'event': 'message', 'text': 'x'})
    if money:
        for n, a in (('พี่ใจดี', 500), ('ลมหนาว', 300), ('ฝนตก', 450)): pub('EVENT_ALERT', {'event': 'donation', 'platform': 'easydonate', 'username': n, 'amount': a, 'amountText': f'฿{a}'})
        for i in range(9): pub('EVENT_ALERT', {'event': 'follow', 'platform': 'twitch', 'username': f'f{i}'})
        pub('EVENT_ALERT', {'event': 'sub', 'platform': 'twitch', 'username': 'f1'})
    ck.t = start + hours * 3600; ss.obs_poll(True, False)
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1300, 'height': 820}); err = []
    ctx.on('page', lambda g: g.on('pageerror', lambda e: err.append(str(e))))
    g = ctx.new_page(); g.goto(B + '/index.html'); g.wait_for_timeout(2500)
    check('rail button is there, no question yet', g.locator('#btnRailSummary').is_visible() and not g.locator('#ssAsk').count())
    night(); g.wait_for_selector('#ssAsk', timeout=6000); g.wait_for_timeout(200)
    check('question appears when the stream stops', 'หยุดสตรีมแล้ว' in g.locator('#ssAsk').inner_text())
    if OUT: g.screenshot(path=str(OUT / 'ask.png'))
    g.keyboard.press('Escape'); g.wait_for_timeout(200); check('Esc does not throw the numbers away', g.locator('#ssAsk').count() == 1 and ss.pending)
    with ctx.expect_page() as i: g.locator('.ss-yes').click()
    w = i.value; w.wait_for_function("document.body?.dataset.ready", timeout=15000)
    if OUT: w.set_viewport_size({'width': 1080, 'height': 900}); w.wait_for_timeout(300); w.screenshot(path=str(OUT / 'window.png'))
    ident = w.evaluate('document.body.dataset.ready'); f = tmp / 'live_summaries' / (ident + '.png')
    check('window shows it and the picture is saved', ident.startswith('2026-12-31_18-00') and f.is_file() and Image.open(f).width == 1080)
    print('   picture', Image.open(f).size, f.stat().st_size // 1024, 'KB'); check('small file', f.stat().st_size < 400000)
    if OUT: (OUT / 'card_th.png').write_bytes(f.read_bytes())
    before = f.read_bytes(); w.locator('#hide').click(); w.wait_for_timeout(1500); check('hiding the amounts redraws the saved picture', f.read_bytes() != before and ss.get(ident)['hide_money'])
    if OUT: (OUT / 'card_hidden.png').write_bytes(f.read_bytes())
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=B); w.bring_to_front(); w.locator('#copy').click(); w.wait_for_timeout(1000); check('copy picture', w.locator('#copy').inner_text() == 'คัดลอกแล้ว', w.locator('#copy').inner_text())
    ck.t = T0 + 90000; night(2, False); g.wait_for_selector('#ssAsk', timeout=6000); g.locator('.ss-no').click(); g.wait_for_timeout(600); check('Not now: nothing kept', len(ss.list()) == 1 and not g.locator('#ssAsk').count())
    ck.t = T0 + 180000; night(1.5, False); g.wait_for_selector('#ssAsk', timeout=6000); g.evaluate("BP3I18N.setLang('en')"); g.wait_for_timeout(1500)
    check('question in English', 'Stream stopped' in g.locator('#ssAsk').inner_text() and not any('฀' <= c <= '๿' for c in g.locator('#ssAsk').inner_text()), g.locator('#ssAsk').inner_text())
    g.locator('#ssAsk input').check()
    with ctx.expect_event('page', timeout=3000) if w.is_closed() else __import__('contextlib').nullcontext(): g.locator('.ss-yes').click()
    w.wait_for_timeout(500); w.wait_for_function(f"document.body?.dataset.ready && document.body.dataset.ready !== '{ident}'", timeout=15000); w.wait_for_timeout(500)
    txt = w.evaluate('document.body.innerText'); check('window in English', 'Stream summary' in txt and not any('฀' <= c <= '๿' for c in txt), txt[:300])
    check('never again: switched off everywhere', not ss.ask and not w.locator('#ask').is_checked() and g.evaluate("[...document.querySelectorAll('.stream-summary-ask')].every(e=>!e.checked)"))
    if OUT: w.screenshot(path=str(OUT / 'window_en.png')); w.locator('.it').nth(1).click(); w.wait_for_timeout(1500); w.evaluate("()=>{}"); (OUT / 'card_en.png').write_bytes(__import__('base64').b64decode(w.evaluate("document.getElementById('cv').toDataURL().split(',')[1]")))
    w.locator('#ask').click(); w.wait_for_timeout(500); check('switched on again in the window', ss.ask and g.evaluate("document.querySelector('.stream-summary-ask').checked"))
    n = len(ss.list()); w.locator('#del').click(); w.locator('.bp3dlg .ok').click(); w.wait_for_timeout(1000); check('delete one, after a question', len(ss.list()) == n - 1)
    # OBS page signal, with a stand-in for what OBS gives its browser pages
    o = ctx.new_page(); o.add_init_script("window.obsstudio={getStatus(cb){cb({streaming:false})}}"); ss.obs = None; o.goto(B + '/composer.html'); o.wait_for_timeout(1500)
    o.evaluate("window.dispatchEvent(new CustomEvent('obsStreamingStarted'))"); o.wait_for_timeout(700); on = ss.live is not None; ck.t += 200; o.evaluate("window.dispatchEvent(new CustomEvent('obsStreamingStopped'))"); o.wait_for_timeout(700)
    check('Overlay page inside OBS passes start and stop on', on and ss.live is None and ss.pending)
    check('no page errors', not err, str(err[:3])); b.close()
print('ALL PASS' if not bad[0] else 'SOME FAILED', f'{total[0] - bad[0]}/{total[0]}'); sys.stdout.flush(); os._exit(bool(bad[0]))
