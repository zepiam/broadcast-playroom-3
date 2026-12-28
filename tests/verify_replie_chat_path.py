"""Chat commands from real chat: a command made in the settings window, with that window CLOSED afterwards, is triggered by
chat arriving through chat_bridge (the real path) and shows on the OBS page; cooldown, turning it off, blocked
users and command-with-words are honoured; the overlay clears itself after the set time."""
import os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-replie-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'widgets': []}]})
cb = launch_dev.chat_bridge
try: cb.set_translate_mode('off')
except Exception: pass
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
n = [0]
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
before = lambda: None
def say(user, text, plat='twitch'):
    n[0] += 1; before(); cb._on_message(plat, ChatMessage(platform=plat, author=user, text=text, extra={'source_id': f'rp-{n[0]}'}))
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width': 1280, 'height': 850}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof injectIncomingChat==='function'"); app.wait_for_timeout(1500)
    obs = ctx.new_page(); obs.goto(B + '/composer.html?p=1'); obs.wait_for_timeout(2000)
    app.evaluate("()=>{window.__rp=[];BP3_BUS.on('REPLIE_ACTION',d=>window.__rp.push(d.cmd))}")   # every trigger the main window sends
    seen = [0]   # triggers counted so far; each check asks for a new one
    fired = lambda who: app.evaluate("n=>window.__rp.length>n", seen[0])
    def wait_fired(who, ms=4000):
        try: app.wait_for_function("n=>window.__rp.length>n", arg=seen[0], timeout=ms); return True
        except Exception: return False
    shown = lambda txt: obs.evaluate("t=>document.body.innerText.includes(t)", txt)
    def wait_shown(txt, ms=5000):
        try: obs.wait_for_function("t=>document.body.innerText.includes(t)", arg=txt, timeout=ms); return True
        except Exception: return False
    # make the command in the settings window: 10 s cooldown, shown 3 s
    with app.expect_popup() as info: app.locator('#btnRailPopupInfo').click()
    rp = info.value; rp.wait_for_load_state('domcontentloaded'); rp.wait_for_timeout(800)
    def note(): seen[0] = app.evaluate("window.__rp.length")
    before = note
    rp.evaluate("document.querySelector('[data-pi-tab=chat]')?.click()"); rp.locator('#pcAdd').click(); c = rp.locator('.pc-card').last
    c.locator('[data-pc-f="name"]').fill('!hug'); c.locator('[data-pc-f="name"]').press('Tab')
    c.locator('[data-pc-f="text"]').fill('ส่งกอดให้ทุกคน'); c.locator('[data-pc-f="dur"]').fill('3'); c.locator('[data-pc-f="cooldown"]').fill('10'); c.locator('[data-pc-f="cooldown"]').press('Tab')
    app.wait_for_function("!!(window._replieCommands||{})['!hug']", timeout=3000)
    rp.close(run_before_unload=True); app.wait_for_timeout(800)
    check('command saved and known to the main window after the settings window closed', app.evaluate("!!window._replieCommands['!hug']"))
    say('Viewer1', '!hug')
    check('chat "!hug" shows the reply on the OBS page', wait_shown('ส่งกอดให้ทุกคน'))
    check('  the trigger came from Viewer1', fired('Viewer1'))
    try: obs.wait_for_function("t=>!document.body.innerText.includes(t)", arg='ส่งกอดให้ทุกคน', timeout=6000); gone = True
    except Exception: gone = False
    check('reply clears itself after its time (3 s)', gone)
    say('Viewer2', '!hug'); app.wait_for_timeout(2500)
    check('second "!hug" within the 10 s cooldown is ignored', not shown('ส่งกอดให้ทุกคน') and not fired('Viewer2'))
    # command followed by words, other case
    app.evaluate("window._replieCommands['!hug'].cooldown=0")
    say('Viewer3', '!HUG ทุกคนเลย')
    check('"!HUG ทุกคนเลย" (other case, extra words) triggers', wait_fired('Viewer3') and wait_shown('ส่งกอดให้ทุกคน'))
    app.wait_for_timeout(3800)
    say('Viewer4', 'ใครอยากได้ !hug บ้าง'); app.wait_for_timeout(2500)
    check('command in the middle of a sentence does not trigger', not fired('Viewer4'))
    # blocked for Replie only
    app.evaluate("window._blockedUsers=Object.assign(window._blockedUsers||{},{troll1:{replie:true}})")
    say('troll1', '!hug'); app.wait_for_timeout(2500)
    check('viewer blocked from Replie cannot trigger it', not fired('troll1'))
    # turned off
    app.evaluate("window._replieCommands['!hug'].enabled=false")
    say('Viewer5', '!hug'); app.wait_for_timeout(2500)
    check('a turned-off command does not trigger', not fired('Viewer5'))
    app.evaluate("window._replieCommands['!hug'].enabled=true")
    say('Viewer6', '!hug', plat='kick')
    check('works from another platform (KICK) too', wait_fired('Viewer6') and wait_shown('ส่งกอดให้ทุกคน'))
    app.wait_for_timeout(3800)
    leftover = obs.evaluate("document.querySelectorAll('.pi-live,.pi-pic,#piCmdFallback').length")
    check('nothing left on the OBS page afterwards', leftover == 0, leftover)
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
