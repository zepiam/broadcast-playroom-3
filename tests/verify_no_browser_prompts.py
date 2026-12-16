"""Owner rule 2026-12-16: no browser prompts inside the app (save password, translate, autofill, restore pages).
1) quiet_app_browser_prefs on a fresh profile and on one with other settings: real Edge loads it and
   edge://prefs-internals shows the prompts off; the other settings survive.
2) relay page: no password-type field anywhere; the stream key box is masked text and the eye shows/hides it.
usage: BP3_TEST_ISOLATE=1 python tests/verify_no_browser_prompts.py"""
import sys, os, json, threading, tempfile, re
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1]); sys.path.insert(0, ROOT); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'; os.environ['BP3_DEV_SERVE_SRC'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
results = []
def check(name, ok, info=''):
    results.append(ok); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{info}]' if info else ''), flush=True)

def edge_prefs(profile):
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(str(profile), channel='msedge', headless=True, args=['--no-first-run'])
        pg = ctx.new_page(); pg.goto('edge://prefs-internals'); pg.wait_for_timeout(800)
        txt = pg.inner_text('body'); ctx.close()
    return json.loads(txt[txt.index('{'):])

def get(d, path):
    for k in path.split('.'):
        if not isinstance(d, dict) or k not in d: return None
        d = d[k]
    return d.get('value') if isinstance(d, dict) and 'metadata' in d else d

# 1a: fresh profile
fresh = Path(tempfile.mkdtemp(prefix='bp3qp_'))
check('settings written to a new profile', launch_dev.quiet_app_browser_prefs(str(fresh)))
pr = edge_prefs(fresh)
want = {'credentials_enable_service': False, 'translate.enabled': False,
        'autofill.profile_enabled': False, 'autofill.credit_card_enabled': False}
got = {k: get(pr, k) for k in want}
check('real Edge uses them: save password, translate, autofill all off', got == want, got)

# 1b: profile that already has other settings (as after the user has used the app)
used = Path(tempfile.mkdtemp(prefix='bp3qp_'))
(used / 'Default').mkdir()
(used / 'Default' / 'Preferences').write_text(json.dumps({'intl': {'accept_languages': 'th,en'}, 'translate': {'enabled': True},
    'credentials_enable_service': True, 'profile': {'exit_type': 'Crashed', 'exited_cleanly': False, 'name': 'keepme'}}), encoding='utf-8')
check('settings merged into a used profile', launch_dev.quiet_app_browser_prefs(str(used)))
d = json.loads((used / 'Default' / 'Preferences').read_text(encoding='utf-8'))
check('old crash mark cleared, so no "restore pages" prompt', d['profile']['exit_type'] == 'Normal' and d['profile']['exited_cleanly'] is True)
check('other settings kept', d['intl']['accept_languages'] == 'th,en' and d['profile']['name'] == 'keepme')
check('second run changes nothing and still succeeds', launch_dev.quiet_app_browser_prefs(str(used)))
pr = edge_prefs(used)
check('real Edge on the used profile: prompts off', get(pr, 'translate.enabled') is False and get(pr, 'credentials_enable_service') is False)
bad = Path(tempfile.mkdtemp(prefix='bp3qp_')); (bad / 'Default').mkdir(); (bad / 'Default' / 'Preferences').write_text('{broken', encoding='utf-8')
check('broken settings file does not stop the launch', launch_dev.quiet_app_browser_prefs(str(bad)) is False)

# 2: relay page
tmp = Path(tempfile.mkdtemp()); launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.relay.set_enabled(True); launch_dev.relay.save_settings({'targets': {'mylive': {'key': 'live_secret_KciY'}}})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1100, 'height': 900})
    ctx.route('https://**/*', lambda r: r.abort())
    pg = ctx.new_page(); pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html?popout=relay'); pg.wait_for_timeout(3000)
    n_pw = pg.evaluate("document.querySelectorAll('#relayBody input[type=password]').length")
    n_key = pg.evaluate("document.querySelectorAll('#relayBody input.rl-key').length")
    check('relay page has no password-type field', n_pw == 0 and n_key >= 6, f'password={n_pw} key boxes={n_key}')
    mask = pg.evaluate("getComputedStyle(document.querySelector('#rlTargets [data-id=mylive] input.rl-key')).webkitTextSecurity")
    check('typed key is shown as dots', mask == 'disc', mask)
    card = pg.locator('#rlTargets [data-id=mylive]')
    card.locator('[data-act=reveal]').click(); pg.wait_for_timeout(700)
    inp = card.locator('input.rl-key')
    shown = pg.evaluate("(()=>{const i=document.querySelector('#rlTargets [data-id=mylive] input.rl-key');return [i.value,getComputedStyle(i).webkitTextSecurity]})()")
    check('eye shows the saved key in plain text', shown == ['live_secret_KciY', 'none'], shown)
    card.locator('[data-act=reveal]').click(); pg.wait_for_timeout(300)
    hid = pg.evaluate("(()=>{const i=document.querySelector('#rlTargets [data-id=mylive] input.rl-key');return [i.value,getComputedStyle(i).webkitTextSecurity]})()")
    check('eye again hides and clears it', hid == ['', 'disc'], hid)
    r = card.bounding_box(); worst = pg.evaluate("(()=>{const c=document.querySelector('#rlTargets [data-id=mylive]').getBoundingClientRect();let m=0;document.querySelectorAll('#rlTargets [data-id=mylive] *').forEach(e=>{const q=e.getBoundingClientRect();if(q.width)m=Math.max(m,q.right-c.right,c.left-q.left)});return m})()")
    check('MyLive box with eye and ✕: nothing sticks out', worst <= 0.5, worst)
    b.close()
srv.shutdown(); launch_dev.relay.shutdown()
print('ALL PASS' if all(results) else f'{results.count(False)} FAILED', flush=True); os._exit(0 if all(results) else 1)
