"""Main window -> OBS page delivery: every overlay event type arrives (in order, once) and how fast; Composer moves reach OBS.
Run on old and new code to compare. Usage: python tests/verify_obs_delivery_timing.py <out.json>"""
import json, os, statistics, sys, tempfile, threading, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
tmp = tempfile.mkdtemp(prefix='bp3-obstiming-')
launch_dev.LAYOUT_FILE = str(Path(tmp) / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev._get_user_roster_paths = lambda _p=Path(tmp) / 'user_roster.json': [_p]
launch_dev._save_user_roster = lambda data: None
LAYOUT = {'activePageId': 'p', 'pages': [{'id': 'p', 'widgets': [
    {'id': 'chat', 'type': 'chat', 'x': 0, 'y': 0, 'width': 500, 'height': 400},
    {'id': 'alert', 'type': 'event_alert', 'x': 520, 'y': 0, 'width': 700, 'height': 400},
    {'id': 'ask', 'type': 'ask', 'x': 0, 'y': 420, 'width': 500, 'height': 300},
    {'id': 'gw', 'type': 'giveaway', 'x': 520, 'y': 420, 'width': 500, 'height': 300},
    {'id': 'rnd', 'type': 'randomizer', 'x': 1040, 'y': 420, 'width': 400, 'height': 300},
    {'id': 'img', 'type': 'image', 'x': 100, 'y': 100, 'width': 200, 'height': 120}]}]}
launch_dev.save_layout(LAYOUT)
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, report, errors = [], {}, []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
LISTEN = """() => { window.__got = []; addEventListener('bp3:remote-event', e => window.__got.push([e.detail.event, (e.detail.payload||{}).__probe, Date.now()])); }"""
EVENTS = {
    'EVENT_ALERT': {'kind': 'follow'}, 'ASK_UPDATE': {'active': False}, 'GIVEAWAY_UPDATE': {'active': False},
    'RANDOMIZER_SPIN': {'items': []}, 'REPLIE_DISMISS': {}, 'VIEWERS_UPDATE': {'total': 0, 'per_platform': {}, 'connected': []},
    'CHAT_MESSAGE': {'id': 'probe', 'username': 'probe', 'text': 'probe', 'platform': 'Twitch'}, 'CANVAS_LAYOUT_SAVED': {}}
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge')
    ctx = b.new_context(viewport={'width': 1280, 'height': 800}); ctx.route('https://**/*', lambda r: r.abort())
    # 1) OBS page opened BEFORE the main window (fresh server, no events yet) - the case that had the server error
    failed = []
    ctx.on('requestfailed', lambda r: failed.append(f"{r.url.split('?')[0].replace(B, '')} {r.failure}") if r.url.startswith(B) else None)
    obs = ctx.new_page(); obs.on('pageerror', lambda e: errors.append('obs: ' + str(e)[:200])); obs.goto(B + '/?p=1'); obs.wait_for_timeout(4000)
    obs.evaluate(LISTEN)
    main = ctx.new_page(); main.on('pageerror', lambda e: errors.append('main: ' + str(e)[:200])); main.goto(B + '/index.html'); main.wait_for_timeout(7000)
    t0 = int(time.time() * 1000)
    main.evaluate("() => window.BP3Transport.publish('VIEWERS_UPDATE', {total: 0, per_platform: {}, connected: [], __probe: 'first'})")
    try:
        obs.wait_for_function("() => window.__got.some(g => g[1] === 'first')", timeout=5000)
        got = obs.evaluate("() => window.__got.find(g => g[1] === 'first')[2]"); check('first event after OBS-before-main startup arrives', True, f'{got - t0} ms')
    except Exception: check('first event after OBS-before-main startup arrives', False)
    # 2) each event type 15x: arrives once, in order, latency
    lat = {}
    for ev, payload in EVENTS.items():
        obs.evaluate("() => { window.__got = []; }"); sent = []
        for i in range(15):
            tag = f'{ev}-{i}'; pl = dict(payload, __probe=tag)
            t = main.evaluate("([e, p]) => { const t = Date.now(); window.BP3Transport.publish(e, p); return t; }", [ev, pl]); sent.append((tag, t))
            main.wait_for_timeout(120)
        try: obs.wait_for_function(f"() => window.__got.filter(g => g[0] === '{ev}' && String(g[1]).startsWith('{ev}-')).length >= 15", timeout=8000)
        except Exception: pass
        got = obs.evaluate(f"() => window.__got.filter(g => g[0] === '{ev}' && String(g[1]).startsWith('{ev}-'))")
        tags = [g[1] for g in got]; when = {g[1]: g[2] for g in got}
        ms = [when[t] - s for t, s in sent if t in when]
        lat[ev] = {'n': len(tags), 'median_ms': statistics.median(ms) if ms else None, 'max_ms': max(ms) if ms else None}
        check(f'{ev:20s} 15/15 arrived once, in order', tags == [t for t, _ in sent], f"median {lat[ev]['median_ms']} ms, max {lat[ev]['max_ms']} ms")
    report['event_latency'] = lat
    # 3) alert really shows on the OBS page (card element appears)
    main.evaluate("() => window.BP3EventAlert && window.BP3EventAlert.test && window.BP3EventAlert.test('follow')")
    try:
        obs.wait_for_function("() => [...document.querySelectorAll('*')].some(e => (e.className||'').toString().match(/ea-card|event-alert-card|ea-stage|ea-wrap/) && e.getBoundingClientRect().width > 0)", timeout=6000)
        check('test alert card appears on the OBS page', True)
    except Exception: check('test alert card appears on the OBS page', False)
    # 4) Composer move reaches OBS: save layout with the image widget moved, time until OBS shows the new position
    moves = []
    for i in range(8):
        x = 100 + (i + 1) * 37
        lay = json.loads(json.dumps(LAYOUT)); lay['pages'][0]['widgets'][5]['x'] = x
        t = time.time(); launch_dev.save_layout(lay)
        main.evaluate("() => window.BP3Transport.publish('CANVAS_LAYOUT_SAVED', {})")
        try:
            obs.wait_for_function("x => { const el = document.getElementById('widget-img') || document.querySelector('[data-id=\"img\"]'); if (!el) return false; const s = el.style; return (s.left === x + 'px') || (s.transform || '').includes(x + 'px') || Math.round(el.getBoundingClientRect().left) === x || el.offsetLeft === x; }", arg=x, timeout=5000)
            moves.append(round((time.time() - t) * 1000))
        except Exception: moves.append(None)
    ok = [m for m in moves if m is not None]
    report['composer_move_ms'] = moves
    check('Composer move shows on OBS page 8/8', len(ok) == 8, f"median {statistics.median(ok) if ok else None} ms, max {max(ok) if ok else None} ms")
    check('no page errors', not errors, '; '.join(errors[:3]))
    lf = [x for x in failed if '/api/' not in x]
    check('every page file loaded (no failed script/style loads)', not lf, '; '.join(lf[:5]))
    report['failed_requests'] = failed[:50]
    b.close()
srv.shutdown()
report['errors'] = errors; report['pass'] = all(res)
if OUT: OUT.write_text(json.dumps(report, indent=2), encoding='utf-8')
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
