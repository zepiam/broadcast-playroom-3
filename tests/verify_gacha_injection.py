"""Viewers whose NAME or MESSAGE is script code play the Gacha: it must show as plain text and never run, in the main window,
on the OBS page (Gacha + chat widgets) and in the frames inside them."""
import os; os.environ['BP3_TEST_ISOLATE'] = '1'
import json, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
bad = []
def check(name, ok, info=''):
    print('PASS' if ok else 'FAIL', name, '' if ok else info, flush=True)
    if not ok: bad.append(name)
launch_dev.LAYOUT_FILE = str(Path(tempfile.mkdtemp(prefix='bp3-inj-')) / 'l.json'); launch_dev._LAYOUT_CACHE = None
RUN = 'top.__pwned=1;fetch(`/pwned`)'
NAMES = [f'<script>{"top.__pwned=1"}</script>', '<img src=x onerror=top.__pwned=1>', '<svg onload=top.__pwned=1>', '"><img src=x onerror=top.__pwned=1>',
         "'-(top.__pwned=1)-'", "');top.__pwned=1;//", '");top.__pwned=1;//', "\\');top.__pwned=1;//", '${top.__pwned=1}', '</script><script>top.__pwned=1//']
TEXT = f'!gacha <img src=x onerror="{RUN}"><script>{RUN}</script>'
OWN = '<img src=x onerror=top.__pwned=1>'   # the same in a text the owner pasted in from somewhere
layoutw = [{'id': 'g', 'type': 'gacha', 'x': 900, 'y': 100, 'width': 800, 'height': 736, 'gcHold': 1, 'gcSign': OWN, 'gcTitles': [OWN] * 5, 'gcTexts': [[OWN]] * 5}]
layoutw += [{'id': 'c' + m, 'type': 'chat', 'chatMode': m, 'x': 0, 'y': 260 * i, 'width': 700, 'height': 250} for i, m in enumerate(['default', 'balloon', 'danmaku'])]
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': layoutw}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_port}'
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); hits, dialogs = [], []
    def ctx():
        c = br.new_context(viewport={'width': 1920, 'height': 1080}); c.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
        c.on('request', lambda r: hits.append(r.url) if r.url.endswith(('/pwned', '/x')) else None); c.on('page', lambda g: g.on('dialog', lambda d: (dialogs.append(d.message), d.dismiss()))); return c
    app = ctx().new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof injectIncomingChat==='function'"); app.wait_for_timeout(2000)
    o = ctx().new_page(); o.goto(B + '/overlay.html'); o.wait_for_timeout(3000)
    d = ctx().new_page(); d.goto(B + '/dock.html'); d.wait_for_timeout(2500)
    J = "()=>{const d=document.querySelector('.gc-host iframe')?.contentDocument;return d&&d.getElementById('gacha-stage')?.hidden===false?['name-text','title','message-text','sign'].map(i=>d.getElementById('gacha-'+i).textContent):null}"
    for n in NAMES: app.evaluate("([u,t])=>injectIncomingChat({username:u,platform:'Twitch',platform_key:'twitch',text:t})", [n, TEXT])
    for n in NAMES:   # paid events, with code in every field a platform could pass on
        app.evaluate("([u,t])=>injectIncomingChat({username:u,platform:'Twitch',platform_key:'twitch',event:'superchat',amount:u,currency:u,time:u,text:t})", [n, TEXT])
    got = {}
    for _ in range(400):
        a = o.evaluate(J)
        if a: got.setdefault(a[0], a)
        if len([k for k in got if k.endswith('หมุนกาชา')]) >= len(NAMES): break
        o.wait_for_timeout(150)
    want = {n[:40].strip() + ' หมุนกาชา' for n in NAMES}
    check('every code name is shown letter for letter', want <= set(got), sorted(want - set(got)))
    check('own result, text and machine name too', all(a[1] == OWN[:40] and a[2] == OWN and a[3] == OWN for a in got.values()), list(got.values())[:1])
    check('chat widgets got the messages as well', any('pwned' in f.evaluate('document.body?document.body.innerText:""') for f in o.frames if 'gacha' not in f.url))
    rows = app.evaluate("()=>[...document.querySelectorAll('#chatList .chat-row:not(.chat-event-item) .chat-username')].map(e=>[e.textContent,e.getAttribute('data-original-user')])")
    check('live chat shows every name letter for letter', [r for r in rows if r[0] in NAMES] == [[n, n] for n in NAMES], rows)
    app.evaluate("()=>{window.__open=[];const f=window.openAuthorModal;window.openAuthorModal=function(...a){window.__open.push(a[0]);};openAuthorModal=window.openAuthorModal;document.querySelectorAll('#chatList .chat-row .chat-username,#chatList .chat-row .chat-avatar').forEach(e=>e.click());openAuthorModal=window.openAuthorModal=f}")
    check('clicking a name or picture opens that viewer', app.evaluate('window.__open') == [n for n in NAMES for _ in (0, 1)], app.evaluate('window.__open'))
    app.evaluate("(n)=>openAuthorModal(n,'Twitch','','',false)", NAMES[0]); app.wait_for_timeout(500)
    for n in NAMES: d.evaluate("([u,t])=>appendLiveChatMessage({id:u,author:u,raw_author:u,platform:'twitch',color:u,text:t})", [n, TEXT])
    d.evaluate("()=>{window.__open=[];onChatToolUser=onChatToolBlock=onChatToolDelete=(x)=>window.__open.push(x);document.querySelectorAll('.live-chat-row').forEach(r=>{const at=window.__open.length;r.querySelectorAll('.btn-chat-row-tool').forEach(b=>b.click());window.__open.push([r.dataset.msgId,...window.__open.splice(at)])})}")
    got_d = d.evaluate('window.__open'); check('Dock: the three buttons get the right name', all([n, n, n, n] in got_d for n in NAMES) and all(len(r) == 4 and r[1] in NAMES and r[1] == r[2] and r[3] == r[0] for r in got_d), got_d)
    app.wait_for_timeout(500)
    for name, pg in (('main window', app), ('Dock', d), ('OBS page', o)):
        where = pg.evaluate("()=>[...document.querySelectorAll('[onerror],[onload]')].filter(e=>/pwned/.test(e.outerHTML)).slice(0,6).map(e=>(e.parentElement?.id||e.parentElement?.className)+' < '+(e.closest('[id]')?.id))"); ran = [f.url for f in pg.frames if f.evaluate('window.__pwned===1')]
        made = [f.url for f in pg.frames if f.evaluate("!!document.querySelector('[onerror*=pwned],[onload*=pwned]')||[...document.scripts].some(s=>!s.src&&s.textContent.length<90&&s.textContent.includes('__pwned'))")]
        check(name + ': no code ran and no element was made from it', not ran and not made, (ran, made, where))
    check('no request or pop-up came from it', not hits and not dialogs, (hits[:3], dialogs[:3])); br.close()
print('ALL PASS' if not bad else 'SOME FAILED'); sys.exit(bool(bad))
