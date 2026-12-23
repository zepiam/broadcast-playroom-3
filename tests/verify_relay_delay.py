"""Relay delay per destination, on this PC only (fake OBS -> BP3 -> fake platforms).
Parts, meant to run side by side:  python tests/verify_relay_delay.py main | end | load | ui [shots folder]"""
import os, sys, threading, time, socket, tempfile, json, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT); os.environ['BP3_TEST_ISOLATE'] = '1'
import relay_service as rs, rtmp_relay as rr
part = sys.argv[1] if len(sys.argv) > 1 else 'main'
HELPER = str(ROOT / 'tests' / '_relay_av_helper.py'); results = []
def check(name, ok, detail=''): results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail != '' else ''), flush=True)
def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p
class Sink:
    def __init__(self, port): self.out = Path(tempfile.mkdtemp()) / 's.json'; self.proc = subprocess.Popen([sys.executable, HELPER, 'sink', str(port), str(self.out)])
    def wait(self, t=25):
        try: self.proc.wait(t)
        except Exception: self.proc.kill()
        try: return json.loads(self.out.read_text())
        except Exception: return {}
def publish(port, sec): return subprocess.Popen([sys.executable, HELPER, 'publish', str(port), str(sec)])
def until(fn, t=15):
    end = time.time() + t
    while time.time() < end:
        if fn(): return True
        time.sleep(0.1)
    return False
def service():
    return rs.RelayService(Path(tempfile.mkdtemp()) / 'relay.dat', lambda *a: None, lambda p: True, lambda: {'enabled': False}, protect=lambda b: b, unprotect=lambda b: b, test_mode=True)
def finish(): print('ALL PASS' if all(results) else f'{results.count(False)} FAILED', flush=True); os._exit(0 if all(results) else 1)
def row(svc, tid): return next(t for t in svc.public()['targets'] if t['id'] == tid)

if part == 'main':
    svc = service(); a, b = free_port(), free_port()
    svc.save_settings({'targets': {'twitch': {'enabled': True, 'key': 'k', 'server': f'rtmp://127.0.0.1:{a}/app'},
                                   'youtube': {'enabled': True, 'key': 'k', 'url': f'rtmp://127.0.0.1:{b}/app', 'delay_on': True, 'delay': 8}}})
    r = row(svc, 'youtube'); check('delay is saved', r['delay_on'] and r['delay'] == 8)
    svc.save_settings({'targets': {'kick': {'delay': 99999}, 'mylive': {'delay': 'x'}}}); check('at most 5 minutes, nonsense ignored', row(svc, 'kick')['delay'] == 300 and row(svc, 'mylive')['delay'] == 30)
    svc.save_settings({'customs': [{'id': 'c1', 'name': 'C', 'url': 'rtmp://127.0.0.1:1/a', 'delay_on': True, 'delay': 45}]}); svc.save_settings({'customs': [{'id': 'c1', 'name': 'D', 'url': 'rtmp://127.0.0.1:1/a'}]})
    c = row(svc, 'custom:c1'); check('a custom one keeps its delay when only its name changes', c['delay_on'] and c['delay'] == 45 and c['name'] == 'D')
    svc.set_enabled(True); sa, sb = Sink(a), Sink(b); time.sleep(1.5); pub = publish(svc.ingest.port, 16)
    until(lambda: svc.live_since); time.sleep(3); r = row(svc, 'youtube'); co = svc.compact()
    check('it waits while the other one is live at once', r['state'] == 'delaying' and 1 <= r['left'] <= 7 and row(svc, 'twitch')['state'] == 'live', str((r['state'], r['left'])))
    check('waiting is not shown as a fault', co['level'] == 'live' and co['targets'] == 1, str(co['level']))
    p0 = svc.pushers['youtube']; svc.save_settings({'targets': {'youtube': {'delay': 20}}}); time.sleep(1.5)
    check('a new delay does not touch the running one', svc.pushers['youtube'] is p0 and p0.delay == 8 and row(svc, 'youtube')['run_delay'] == 8 and row(svc, 'youtube')['delay'] == 20)
    check('then it goes live', until(lambda: row(svc, 'youtube')['state'] == 'live', 10))
    pub.wait(40); check('OBS stopped: the delayed end is still sent', until(lambda: row(svc, 'youtube')['state'] == 'ending', 3) and row(svc, 'youtube')['left'] >= 3 and svc.compact()['live'] == 1, str(row(svc, 'youtube')['left']))
    check('the one without delay ends at once', row(svc, 'twitch')['state'] == 'idle')
    check('then it ends by itself', until(lambda: row(svc, 'youtube')['state'] == 'idle', 15) and not svc.draining)
    ra, rb = sa.wait(), sb.wait(); d = rb.get('t_first', 0) - ra.get('t_first', 0)
    check('viewers there see it about 8 s later', 6.5 <= d <= 9.5, f'{d:.1f}s')
    check('nothing is lost: beginning to end arrives, picture and sound', rb.get('decoded', 0) >= ra.get('decoded', 1) * .97 and rb.get('first_key') and rb.get('audio', 0) > 300, f"{ra.get('decoded')} / {rb.get('decoded')}")
    svc.shutdown(); finish()

if part == 'end':
    svc = service(); a = free_port(); T = lambda **k: svc.save_settings({'targets': {'youtube': k}})
    T(enabled=True, key='k', url=f'rtmp://127.0.0.1:{a}/app', delay_on=True, delay=8); svc.set_enabled(True)
    pub = publish(svc.ingest.port, 3); until(lambda: svc.live_since); pub.wait(20); time.sleep(.5)
    check('OBS stopped before the delay was over: nothing goes live later', not svc.pushers and not svc.draining and any('ก่อนครบเวลา' in x['text'] for x in svc.public()['log']))
    T(delay=5); s = Sink(a); time.sleep(1); pub = publish(svc.ingest.port, 26); until(lambda: row(svc, 'youtube')['state'] == 'live', 15)
    check('live with 5 s', svc.pushers['youtube'].delay == 5); s.proc.kill(); s.proc.wait(); s = Sink(a)
    check('platform cut the line: comes back by itself', until(lambda: svc.pushers['youtube'].reconnects and row(svc, 'youtube')['state'] == 'live', 20))
    p = svc.pushers['youtube']; time.sleep(1); back = time.monotonic() - p.q[0][0]; check('and is still 5 s behind, not more', 4 <= back <= 6.5, f'{back:.1f}s')
    T(delay_on=False); time.sleep(1.3); check('delay switched off while live: still the old one', svc.pushers['youtube'] is p)
    svc.stop_target('youtube'); s.wait(6); s = Sink(a); time.sleep(1); svc.start_target('youtube')
    check('stopped and started again: the new setting is used, at once', until(lambda: row(svc, 'youtube')['state'] == 'live', 4) and svc.pushers['youtube'].delay == 0)
    svc.stop_target('youtube'); s.wait(6); s = Sink(a); T(delay_on=True, delay=4); time.sleep(1); svc.start_target('youtube'); until(lambda: row(svc, 'youtube')['state'] == 'live', 10)
    pub.wait(40); until(lambda: row(svc, 'youtube')['state'] == 'ending', 3); svc.stop_target('youtube'); r = row(svc, 'youtube')
    check('cut now: ends the delayed end at once', r['state'] == 'idle' and not svc.draining, r['state']); s.wait(6); svc.shutdown(); finish()

if part == 'load':          # memory and CPU of a delay at 6 Mbps, the usual 1080p stream
    import psutil
    me = psutil.Process(); FPS, BODY = 60, 6_000_000 // 8 // 60
    class Src:
        def bitrate_bps(self): return 6_000_000
        def headers(self): return None, None, None
    def frame(n): return rr.Message(9, n * 1000 // FPS, 1, (b'\x17\x01' if n % 120 == 0 else b'\x27\x01') + os.urandom(BODY - 2))
    m0 = me.memory_info().rss; ps = [rr.Pusher(str(i), str(i), ['rtmp://127.0.0.1:1/a'], 'k', Src(), lambda *a: None, delay=300) for i in range(3)]
    for n in range(300 * FPS):
        f = frame(n)
        for p in ps: p.feed(f)
    mb = (me.memory_info().rss - m0) / 1e6; check('5 minutes waiting for 3 destinations at 6 Mbps stays under 300 MB together', mb < 300, f'{mb:.0f} MB')
    def cpu(delay, sec=15):
        got = [0]; ing = rr.Ingest(0, lambda: None, lambda m: got.__setitem__(0, got[0] + 1), lambda w: None); ing.start()
        p = rr.Pusher('x', 'x', [f'rtmp://127.0.0.1:{ing.port}/a'], 'k', Src(), lambda *a: None, delay=delay); p.start(); fs = [frame(n) for n in range(120)]
        t0 = time.monotonic(); n = 0; c0 = None
        while time.monotonic() - t0 < delay + 1 + sec:
            if c0 is None and time.monotonic() - t0 > delay + 1: c0 = me.cpu_times(); g0 = got[0]
            f = fs[n % 120]; p.feed(rr.Message(9, n * 1000 // FPS, 1, f.body)); n += 1; time.sleep(max(0, t0 + n / FPS - time.monotonic()))
        c = me.cpu_times(); out = ((c.user + c.system - c0.user - c0.system) / sec * 100, got[0] - g0); p.stop(); ing.stop(); return out
    off, n0 = cpu(0); on, n1 = cpu(5)
    print(f'one core: without delay {off:.1f}%, with delay {on:.1f}% (frames received {n0} / {n1}); this PC has {os.cpu_count()} threads', flush=True)
    check('the delay costs almost no CPU', on - off < 3 and n1 > 850, f'{on - off:+.1f}% of one core'); finish()

if part == 'ui':
    SH = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(tempfile.mkdtemp())
    import launch_dev
    from http.server import ThreadingHTTPServer
    from playwright.sync_api import sync_playwright
    t = Path(tempfile.mkdtemp()); launch_dev.LAYOUT_FILE = str(t / 'l.json'); launch_dev._LAYOUT_CACHE = None; R = launch_dev.relay; R.test_mode = True; R.chat_connected = lambda p: True
    srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    a = free_port(); R.save_settings({'targets': {'youtube': {'enabled': True, 'key': 'k', 'url': f'rtmp://127.0.0.1:{a}/app'}}}); R.set_enabled(True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel='msedge'); w = b.new_page(viewport={'width': 1100, 'height': 1500}); errs = []; w.on('pageerror', lambda e: errs.append(str(e)))
        w.goto(f'http://127.0.0.1:{srv.server_port}/index.html?popout=relay'); w.wait_for_selector('.rl-target[data-id=youtube] [data-delay=on]', timeout=15000); w.wait_for_timeout(1500)
        Y = '.rl-target[data-id=youtube] '; Q = lambda s: w.locator(Y + s)
        check('every destination has the tick, no boxes while off', w.locator('[data-delay=on]').count() == w.locator('.rl-target').count() >= 6 and w.locator('.rl-delay-n').count() == 0)
        Q('[data-delay=on]').click(); w.wait_for_timeout(700); check('ticked: the boxes appear', Q('[data-delay=min]').input_value() == '0' and Q('[data-delay=sec]').input_value() == '30' and R._target_cfg('youtube')['delay_on'])
        Q('[data-delay=min]').fill('9'); Q('[data-delay=min]').press('Enter'); w.wait_for_timeout(700); check('more than 5 minutes becomes 5', Q('[data-delay=min]').input_value() == '5' and Q('[data-delay=sec]').input_value() == '0' and R._target_cfg('youtube')['delay'] == 300)
        Q('[data-delay=min]').fill('0'); Q('[data-delay=sec]').fill('6'); Q('[data-delay=sec]').press('Enter'); w.wait_for_timeout(700); check('seconds are saved', R._target_cfg('youtube')['delay'] == 6)
        s = Sink(a); pub = publish(R.ingest.port, 18); check('the waiting row counts down', bool(w.wait_for_selector('.rl-live-row.st-delaying', timeout=9000))); w.screenshot(path=str(SH / 'relay_delaying.png'))
        w.wait_for_selector('.rl-live-row.st-live', timeout=12000); Q('[data-delay=on]').click(); w.wait_for_timeout(900)
        check('changed while live: says how the new value is used', Q('.rl-delay-note').count() == 1 and 'youtube' in R.pushers and R.pushers['youtube'].delay == 6); w.screenshot(path=str(SH / 'relay_delay_note.png'))
        pub.wait(40); check('after OBS stops: the rest is shown, with a cut button', bool(w.wait_for_selector('.rl-live-row:has-text("ตัดทันที")', timeout=5000))); w.screenshot(path=str(SH / 'relay_ending.png'))
        w.wait_for_timeout(9000); check('then the row is gone', w.locator('.rl-live-row').count() == 0); check('no page errors', not errs, str(errs))
        s.wait(5); R.shutdown(); finish()
