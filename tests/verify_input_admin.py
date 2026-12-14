"""Input Display: reading keys inside games that run as administrator (v3.144).

A small key reader runs as administrator in its own process and sends keys back to BP3 over a local socket.
Test runs (BP3_TEST_ISOLATE=1) start the same key reader without asking Windows, so nothing pops up on screen.
The only key this test presses is SHIFT (harmless wherever the focus is), and it only listens for SHIFT.
"""
import ctypes, json, os, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
from pathlib import Path
os.environ['BP3_TEST_ISOLATE'] = '1'
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev
import input_monitor as IM
from http.server import ThreadingHTTPServer

results = []
def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)

def wait(fn, t=8.0):
    end = time.time() + t
    while time.time() < end:
        v = fn()
        if v: return v
        time.sleep(0.05)
    return fn()

def shift(down):
    ctypes.windll.user32.keybd_event(0x10, 0x2A, 0 if down else 2, 0)

def drain(lst):
    out = []
    while True:
        try: out.append(lst.q.get_nowait())
        except Exception: return out

def saw(lst, want, t=4.0):
    end = time.time() + t
    while time.time() < end:
        try:
            d = lst.q.get(timeout=0.2)
        except Exception:
            continue
        if d.get('k') == want: return True
    return False

def helpers():
    ps = "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*--bp3-input-helper*' } | ForEach-Object { $_.ProcessId }"
    out = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True, errors='replace').stdout
    return [l.strip() for l in out.splitlines() if l.strip().isdigit()]

srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
def api(body=None, origin=None):
    h = {'Content-Type': 'application/json'}
    if origin: h['Origin'] = origin
    req = urllib.request.Request(B + '/api/input/admin', data=None if body is None else json.dumps(body).encode(), headers=h, method='GET' if body is None else 'POST')
    try:
        with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, {}

try:
    cfg = launch_dev._input_settings_file()
    check('setting lives in the test data folder, never the owner\'s', 'bp3-test-data-' in str(cfg), str(cfg))
    st, d = api()
    check('on by default, but nothing started yet', st == 200 and d.get('on') is True and d.get('state') == 'off', d)
    st, _ = api({'on': False}, origin='http://evil.example')
    check('another website cannot switch it', st == 403 and not cfg.exists(), st)

    # starts by itself the first time a widget with keys or the mouse shows (the app sets "wanted"; tests start without it)
    l0 = IM.monitor.subscribe(['SHIFT'], mouse=False, pad=False); time.sleep(0.5)
    check('without the app switch hooked up nothing starts by itself', IM.elevated.status()['state'] == 'off')
    IM.monitor.unsubscribe(l0)
    IM.elevated.wanted = launch_dev._input_admin_wanted
    l0 = IM.monitor.subscribe([], mouse=False, pad=True); time.sleep(0.5)
    check('a controller-only widget does not start the key reader', IM.elevated.status()['state'] == 'off')
    IM.monitor.unsubscribe(l0)
    l0 = IM.monitor.subscribe(['SHIFT'], mouse=False, pad=False)
    ok = wait(lambda: IM.elevated.connected() and IM.monitor._helper_on, 20)
    check('a widget with keys starts the key reader by itself and reads through it', ok, IM.elevated.status())
    IM.monitor.unsubscribe(l0); time.sleep(0.3)
    l0 = IM.monitor.subscribe(['SHIFT'], mouse=False, pad=False); time.sleep(0.5)
    check('the next widget reuses the same key reader (Windows asks only once)', len(helpers()) == 1 and IM.monitor._helper_on, helpers())
    IM.monitor.unsubscribe(l0)
    st, d = api({'on': False})
    gone = wait(lambda: not helpers(), 8)
    l0 = IM.monitor.subscribe(['SHIFT'], mouse=False, pad=False); time.sleep(0.8)
    check('unticked: saved, the key reader ends, and a widget does not start it again', gone and IM.elevated.status()['state'] == 'off' and not IM.monitor._helper_on and json.loads(cfg.read_text(encoding='utf-8')).get('admin') is False, IM.elevated.status())
    IM.monitor.unsubscribe(l0)

    # the helper starts quickly and never starts the app itself
    t0 = time.time()
    st, d = api({'on': True})
    check('switching on starts the key reader', st == 200 and d.get('on') is True and d.get('state') in ('starting', 'running'), d)
    ok = wait(lambda: IM.elevated.status()['state'] == 'running', 20)
    took = time.time() - t0
    check('the key reader answers with its token and is running', ok and IM.elevated.connected(), f'{IM.elevated.status()} {took:.1f}s')
    check('the key reader starts fast (does not load the whole app)', took < 10, f'{took:.1f}s')
    check('the switch is saved', json.loads(cfg.read_text(encoding='utf-8')).get('admin') is True)
    st, d = api()
    check('status says running', d.get('on') is True and d.get('state') == 'running', d)
    check('one key reader process', len(helpers()) == 1, helpers())

    # a page listens: keys come through the key reader, this process does not read them itself
    lst = IM.monitor.subscribe(['SHIFT'], mouse=False, pad=False)
    wait(lambda: IM.monitor._helper_on, 3)
    check('a listening page uses the key reader', IM.monitor._helper_on and not (IM.monitor._kb_thread and IM.monitor._kb_thread.is_alive()))
    time.sleep(0.6); drain(lst)
    shift(True); a = saw(lst, ['SHIFT']); shift(False); b = saw(lst, [])
    check('a key pressed and let go shows through the key reader', a and b, f'{a} {b}')

    # nobody listening: the key reader is told to stop reading
    IM.monitor.unsubscribe(lst)
    check('no page listening: reading through the key reader stops', not IM.monitor._helper_on)
    time.sleep(0.3)
    lst = IM.monitor.subscribe(['SHIFT'], mouse=False, pad=False)
    wait(lambda: IM.monitor._helper_on, 3); time.sleep(0.6); drain(lst)
    shift(True); a = saw(lst, ['SHIFT']); shift(False); b = saw(lst, [])
    check('a page listening again reads through the key reader again', IM.monitor._helper_on and a and b, f'{a} {b}')

    # an OBS scene switch: the page goes and comes back at once
    IM.monitor.unsubscribe(lst); lst = IM.monitor.subscribe(['SHIFT'], mouse=False, pad=False)
    time.sleep(1.0); drain(lst)
    shift(True); a = saw(lst, ['SHIFT']); shift(False); b = saw(lst, [])
    check('page gone and back at once: keys still show', IM.monitor._helper_on and a and b, f'{a} {b}')

    # the key reader goes away (killed): BP3 reads keys itself again, no gap for the page
    for l in helpers():
        subprocess.run(['taskkill', '/F', '/PID', l], capture_output=True)
    ok = wait(lambda: IM.elevated.status()['state'] == 'failed' and not IM.monitor._helper_on, 6)
    check('key reader gone: status says so, reading falls back here', ok and IM.monitor._kb_thread and IM.monitor._kb_thread.is_alive(), IM.elevated.status())
    time.sleep(0.8); drain(lst)
    shift(True); a = saw(lst, ['SHIFT']); shift(False); b = saw(lst, [])
    check('keys still show after the fallback', a and b, f'{a} {b}')

    # switching on again while a page listens moves reading back to the key reader
    st, d = api({'on': True})
    ok = wait(lambda: IM.elevated.connected() and IM.monitor._helper_on, 20)
    time.sleep(0.8)
    check('switching on again while a page listens moves to the key reader', ok and not IM.monitor._kb_thread.is_alive(), IM.elevated.status())
    drain(lst); shift(True); a = saw(lst, ['SHIFT']); shift(False); b = saw(lst, [])
    check('keys show after the move', a and b, f'{a} {b}')

    # switching off: the key reader quits, BP3 reads itself
    st, d = api({'on': False})
    gone = wait(lambda: not helpers(), 8)
    check('switching off ends the key reader process and saves', d.get('state') == 'off' and gone and json.loads(cfg.read_text(encoding='utf-8')).get('admin') is False, d)
    ok = wait(lambda: IM.monitor._kb_thread and IM.monitor._kb_thread.is_alive() and not IM.monitor._helper_on, 4)
    time.sleep(0.6); drain(lst)
    shift(True); a = saw(lst, ['SHIFT']); shift(False); b = saw(lst, [])
    check('after switching off, keys show the usual way', ok and a and b, f'{a} {b}')
    IM.monitor.unsubscribe(lst)

    # the key reader with a wrong token is turned away
    import socket as S
    ls = S.socket(); ls.bind(('127.0.0.1', 0)); ls.listen(1)
    p = subprocess.Popen([sys.executable, str(ROOT / 'launch_dev.py'), '--bp3-input-helper', str(ls.getsockname()[1]), 'abc'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    ls.settimeout(15); c, _ = ls.accept(); c.settimeout(5)
    tok = c.recv(64)
    c.close(); ls.close()
    rc = p.wait(10); out = p.stdout.read().decode('utf-8', 'replace')
    check('the key reader sends its token first and ends when BP3 hangs up', tok.strip() == b'abc' and rc == 0, f'{tok!r} rc={rc}')
    check('the key reader prints nothing of the app (no server, no window)', 'LAUNCH' not in out and 'http://' not in out, out[:200])
finally:
    try: IM.elevated.disable()
    except Exception: pass
    for l in helpers():
        subprocess.run(['taskkill', '/F', '/PID', l], capture_output=True)

print(('ALL PASS' if all(results) else 'SOME FAILED') + f' ({sum(results)}/{len(results)})')
sys.exit(0 if all(results) else 1)
