"""A follow from Streamlabs shows in the app's live chat and in the home page's activity list.
usage: python tests/verify_follow_chat_row.py (after npm run build)"""
import json, os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
tmp = Path(tempfile.mkdtemp(prefix='bp3-follow-')); os.environ.update(BP3_TEST_ISOLATE='1', BP3_DATA_DIR=str(tmp))
import launch_dev as L
from overlay_events import overlay_events as EV
from streamlabs_alerts import StreamlabsAlerts
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
L.LAYOUT_FILE = str(tmp / 'l.json'); L._LAYOUT_CACHE = None
L.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': [{'id': 'c', 'type': 'chat', 'chatMode': 'default', 'width': 600, 'height': 400}]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_port}'
SL = StreamlabsAlerts(tmp / 'sl.dat', EV.publish, protect=lambda b: b, unprotect=lambda b: b)
def follow(ident, name, account, **more): return SL.handle_packet('42' + json.dumps(['event', {'type': 'follow', 'for': account, 'message': [{'_id': ident, 'name': name, **more}]}]))
res, errs = [], []
def check(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d != '' and not ok else ''), flush=True)
ROWS = "[...document.querySelectorAll('#chatList .chat-follow-item')].map(r=>[r.dataset.username,r.dataset.platform,r.querySelector('.chat-event-action').textContent.trim(),r.querySelector('img').naturalWidth>0,r.offsetHeight])"
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); page = b.new_page(viewport={'width': 1280, 'height': 850}); page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(B + '/index.html'); page.wait_for_function("!!(window.appendActivityEvent && window.appendLiveChatRow)"); page.wait_for_timeout(3000)
    page.evaluate("window.__spoken=[]; window.playChatMessageSpeech=(...a)=>window.__spoken.push(a); 0")
    for a in [('f1', 'fan_twitch', 'twitch_account'), ('f2', 'fan_kick', 'kick_account'), ('f3', '<b>fan</b> yt', 'youtube_account'), ('f1', 'fan_twitch', 'twitch_account')]: follow(*a)
    follow('t1', 'tester', 'twitch_account', isTest=True)
    page.wait_for_timeout(4000); rows = page.evaluate(ROWS)
    check('three rows, one per follow, each with its platform', [r[:2] for r in rows] == [['fan_twitch', 'Twitch'], ['fan_kick', 'Kick'], ['<b>fan</b> yt', 'Youtube']], rows)
    check('says "followed" in Thai', all(r[2] == 'กดติดตาม' for r in rows), rows)
    check('platform logos load, rows have height', all(r[3] and r[4] >= 20 for r in rows), rows)
    check('a name is text, never HTML', page.evaluate("!document.querySelector('#chatList .chat-follow-item b')"))
    acts = page.evaluate("window.getActivityEventsList().filter(e=>e.event==='follow').map(e=>[e.username,e.platform_key])")
    check('activity list has the same three', sorted(a[1] for a in acts) == ['kick', 'twitch', 'youtube'], acts)
    check('the row is not read as chat', len(set(json.dumps(x) for x in page.evaluate("window.__spoken"))) == page.evaluate("window.__spoken.length") <= 3, page.evaluate("window.__spoken"))
    check('nothing went to the chat box on stream', not [e for e in EV.read()['events'] if e['event'] == 'CHAT_MESSAGE'])
    page.locator('#chatList').screenshot(path=str(tmp / 'th.png')); print('picture', tmp / 'th.png')
    page.evaluate("window.__opened=[]; window.openAuthorModal=(...a)=>window.__opened.push(a); 0"); page.locator('#chatList .chat-follow-item .chat-event-username').first.click()
    check('clicking the name opens the viewer', page.evaluate("window.__opened") == [['fan_twitch', 'Twitch']])
    page.evaluate("BP3I18N.setLang('en')"); page.wait_for_timeout(800)
    follow('f9', 'fan_en', 'twitch_account'); page.wait_for_timeout(2500); last = page.evaluate(ROWS)[-1]
    check('English', last[0] == 'fan_en' and last[2] == 'Followed', last)
    check('no page errors', not errs, errs[:3]); b.close()
print(f'{sum(res)}/{len(res)}'); sys.stdout.flush(); os._exit(0 if all(res) else 1)
