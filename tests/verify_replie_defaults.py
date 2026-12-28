"""Sample chat commands (!hi !gg !bye !cheer): off for a brand-new user; people already using the app keep them
as they were (on when never changed, or whatever they saved)."""
import json, os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-rpdef-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'widgets': []}]})
cb = launch_dev.chat_bridge
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
n = [0]
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
SAMPLES = ['!hi', '!gg', '!bye', '!cheer']
def run(br, label, seed):
    ctx = br.new_context(); ctx.route('https://**/*', lambda r: r.abort())
    if seed is not None:   # data left by earlier use of the app
        ctx.add_init_script("if(!sessionStorage.getItem('s')){sessionStorage.setItem('s','1');const d=%s;for(const k in d)localStorage.setItem(k,d[k]);}" % json.dumps(seed))
    page = ctx.new_page(); page.on('pageerror', lambda e: errors.append(str(e)[:200]))
    page.goto(B + '/index.html'); page.wait_for_function("typeof injectIncomingChat==='function'"); page.wait_for_timeout(1500)
    page.evaluate("()=>{window.__rp=[];BP3_BUS.on('REPLIE_ACTION',d=>window.__rp.push(d.cmd))}")
    state = page.evaluate("Object.fromEntries(%s.map(c=>[c, window._replieCommands[c] ? window._replieCommands[c].enabled!==false : null]))" % json.dumps(SAMPLES))
    n[0] += 1; cb._on_message('twitch', ChatMessage(platform='twitch', author=f'viewer{n[0]}', text='!hi', extra={'source_id': f'rpd-{n[0]}'}))
    page.wait_for_timeout(2500)
    fired = page.evaluate("window.__rp.includes('!hi')")
    page.reload(); page.wait_for_function("typeof injectIncomingChat==='function'"); page.wait_for_timeout(1200)
    state2 = page.evaluate("Object.fromEntries(%s.map(c=>[c, window._replieCommands[c] ? window._replieCommands[c].enabled!==false : null]))" % json.dumps(SAMPLES))
    with page.expect_popup() as info: page.locator('#btnRailPopupInfo').click()
    rp = info.value; rp.wait_for_load_state('domcontentloaded'); rp.wait_for_timeout(1200)
    sw = rp.evaluate("Object.fromEntries([...document.querySelectorAll('.pc-card')].map(b=>[b.dataset.cmd, [b.querySelector('[data-pc=on]').checked, b.dataset.kind || 'old']]))")
    ctx.close()
    return state, fired, state2, sw
with sync_playwright() as p:
    br = p.chromium.launch()
    st, fired, st2, sw = run(br, 'new user', None)
    check('new user: all 4 sample commands are off', st == {c: False for c in SAMPLES}, st)
    check('new user: chat "!hi" does nothing', not fired)
    check('new user: still off after reopening the app', st2 == {c: False for c in SAMPLES}, st2)
    check('new user: the Popup Info settings show them switched off, as Popup Info commands', sw == {c: [False, 'text'] for c in SAMPLES}, sw)
    st, fired, st2, sw = run(br, 'existing user', {'bp3_custom_nicknames': '{}', 'bp3_platform_audio': '{}'})
    check('existing user who never changed Replie: samples stay on', st == {c: True for c in SAMPLES}, st)
    check('existing user: chat "!hi" still works', fired)
    check('existing user: changed over to Popup Info commands by themselves, still on', sw == {c: [True, 'text'] for c in SAMPLES}, sw)
    check('existing user: still on after reopening', st2 == {c: True for c in SAMPLES}, st2)
    saved = {'!hi': {'text': 'hello', 'enabled': True}, '!gg': {'text': 'gg', 'enabled': False}}
    st, fired, _, _ = run(br, 'saved', {'bp3_replie_commands': json.dumps(saved)})
    check('existing user with saved commands: their own on/off kept', st == {'!hi': True, '!gg': False, '!bye': None, '!cheer': None}, st)
    check('  and "!hi" (theirs, on) works', fired)
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
