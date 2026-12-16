"""Twitch server dropdowns on the relay page are never empty (owner 2026-12-16, v3.161: opening the page a second
time drew the cached layout with an empty list and never fetched it). Second open with a v3.159-3.161 cache, a cache that
has the list, and a list request that fails once."""
import sys, os, json, threading, tempfile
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
launch_dev.relay.set_enabled(True)
launch_dev.relay.save_settings({'targets': {'twitch': {'key': 'tk', 'enabled': False}}})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f'http://127.0.0.1:{srv.server_port}/index.html?popout=relay'
JS = """(()=>{const s=[...document.querySelectorAll('#rlTargets [data-id=twitch] select.rl-select')];
 return s.map(x=>({n:x.options.length,v:x.value,first:x.options[0]?x.options[0].text:''}))})()"""
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge')
    def run(label, fail_first=False, seed_cache=None):
        ctx = b.new_context(viewport={'width': 1200, 'height': 900}); ctx.route('https://**/*', lambda r: r.abort())
        calls = {'n': 0}
        def ts(route):
            calls['n'] += 1
            if fail_first and calls['n'] == 1: return route.fulfill(status=500, body='{}')
            route.continue_()
        ctx.route('**/api/relay/twitch-servers*', ts)
        if seed_cache is not None: ctx.add_init_script("localStorage.setItem('bp3_relay_cache', " + json.dumps(json.dumps(seed_cache)) + ")")
        pg = ctx.new_page(); return ctx, pg, calls
    # first open writes the cache the way 3.159-3.161 did (no list in it)
    ctx, pg, calls = run('first'); pg.goto(url); pg.wait_for_timeout(3500)
    r = pg.evaluate(JS)
    check('first open: both dropdowns filled, main starts at อัตโนมัติ', len(r) == 2 and all(x['n'] > 3 for x in r) and r[0]['first'] == 'อัตโนมัติ' and r[0]['v'], r)
    cache = json.loads(pg.evaluate("localStorage.getItem('bp3_relay_cache')"))
    check('cache now carries the list', bool(cache.get('twitch_servers')))
    old = dict(cache); old.pop('twitch_servers', None); ctx.close()
    ctx, pg, calls = run('second', seed_cache=old); pg.goto(url); pg.wait_for_timeout(3500)
    r = pg.evaluate(JS)
    check('second open with an old cache (the owner case): list fetched and filled', calls['n'] >= 1 and all(x['n'] > 3 for x in r) and r[0]['v'], (calls, r))
    ctx.close()
    ctx, pg, calls = run('cached', seed_cache=cache); pg.goto(url); pg.wait_for_timeout(250)
    r = pg.evaluate(JS)
    check('open with a new cache: filled from the first paint', r and all(x['n'] > 3 for x in r), r)
    ctx.close()
    ctx, pg, calls = run('fail', fail_first=True, seed_cache=old); pg.goto(url); pg.wait_for_timeout(3000)
    r1 = pg.evaluate(JS); pg.wait_for_timeout(11000); r2 = pg.evaluate(JS)
    check('list request fails once: tried again and filled', calls['n'] >= 2 and all(x['n'] > 3 for x in r2), (calls, r1, r2))
    sel = pg.locator('#rlTargets [data-id=twitch] select.rl-select').first
    vals = sel.evaluate("s=>[...s.options].map(o=>o.value)")
    sel.select_option(vals[2]); pg.wait_for_timeout(1500)
    saved = next(t for t in launch_dev.relay.public()['targets'] if t['id'] == 'twitch')['server']
    check('choosing a server saves it', saved == vals[2], saved)
    ctx.close(); b.close()
srv.shutdown(); launch_dev.relay.shutdown()
print('ALL PASS' if all(results) else f'{results.count(False)} FAILED', flush=True); os._exit(0 if all(results) else 1)
