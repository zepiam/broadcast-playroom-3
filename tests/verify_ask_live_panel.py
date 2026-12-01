"""Live ASK poll panel above the live chat: a poll started in the (popped-out) ASK window shows in the main window
with live bars, votes and time left; when voting ends the panel closes and one compact result card is posted
in the main window's live chat. Votes come from real chat through chat_bridge.
usage: python tests/verify_ask_live_panel.py [screenshot_dir]"""
import os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import launch_dev
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
EN = len(sys.argv) > 2 and sys.argv[2] == 'en'   # run the same checks with the app in English
SFX = '_en' if EN else ''
tmp = Path(tempfile.mkdtemp(prefix='bp3-asklive-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'widgets': []}]})
cb = launch_dev.chat_bridge
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
n = [0]
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def vote(user, text):
    n[0] += 1; cb._on_message('twitch', ChatMessage(platform='twitch', author=user, text=text, extra={'source_id': f'av-{n[0]}'}))
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1300, 'height': 820}); ctx.route('https://**/*', lambda r: r.abort())
    if EN: ctx.add_init_script("try{localStorage.setItem('bp3_lang','en')}catch(_){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    page = ctx.new_page(); page.goto(B + '/index.html'); page.wait_for_function("typeof injectIncomingChat==='function'"); page.wait_for_timeout(1500)
    check('no panel while no poll is open', not page.evaluate("document.querySelector('#askLivePanel.on')"))
    vote('chatter0', 'สวัสดีครับ')
    with page.expect_popup() as info: page.evaluate("openToolWindow('ask')")
    ask = info.value; ask.wait_for_load_state('domcontentloaded'); ask.wait_for_timeout(1500)
    ask.select_option('#askDurationSelect', '60')
    ask.evaluate("startAskPoll()")
    page.wait_for_function("document.querySelector('#askLivePanel.on')", timeout=6000)
    check('starting a poll in the ASK window slides the panel in above the live chat', page.evaluate("(()=>{const p=document.getElementById('askLivePanel');return p.nextElementSibling&&p.nextElementSibling.id==='chatList'})()"))
    for i, v in enumerate(['A', 'A', 'B', 'A', 'C', 'B', 'A']):
        vote(f'voter{i}', v)
    page.wait_for_function("document.querySelector('#askLivePanel .alp-meta').textContent.includes('7')", timeout=8000)
    page.wait_for_timeout(600)
    info_ = page.evaluate("(()=>{const p=document.getElementById('askLivePanel');return {q:p.querySelector('.alp-q').textContent,meta:p.querySelector('.alp-meta').textContent,rows:[...p.querySelectorAll('.alp-row')].map(r=>r.querySelector('.alp-key').textContent+' '+r.querySelector('.alp-num').textContent),lead:p.querySelector('.alp-row.lead .alp-key')?.textContent}})()")
    check('live votes and percentages per choice', info_['rows'][:3] == ['A 4 · 57%', 'B 2 · 29%', 'C 1 · 14%'] and info_['lead'] == 'A', str(info_))
    page.wait_for_timeout(2500)
    meta2 = page.evaluate("document.querySelector('#askLivePanel .alp-meta').textContent")
    sec = lambda m: (lambda t: int(t.split(':')[0]) * 60 + int(t.split(':')[1]))(m.split('⏱')[1].split('·')[0].strip())
    check('time left counts down', sec(meta2) < sec(info_['meta']), f"{info_['meta']} -> {meta2}")
    if OUT:
        page.evaluate("(()=>{const l=document.getElementById('chatList');l.scrollTop=l.scrollHeight})()"); page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / f'ask_live_voting{SFX}.png'), clip={'x': 330, 'y': 40, 'width': 860, 'height': 520})
    ask.evaluate("togglePauseAskPoll && togglePauseAskPoll()") if ask.evaluate("typeof togglePauseAskPoll==='function'") else None
    page.wait_for_timeout(1500)
    if ask.evaluate("typeof togglePauseAskPoll==='function'"):
        check('paused poll shows as paused', page.evaluate("document.querySelector('#askLivePanel .alp-live').textContent") == ('Paused' if EN else 'พักโหวตอยู่'))
        ask.evaluate("togglePauseAskPoll()"); page.wait_for_timeout(1200)
    ask.evaluate("endAskPoll()")
    page.wait_for_function("!document.querySelector('#askLivePanel.on')", timeout=6000)
    page.wait_for_function("document.querySelectorAll('#chatList .ask-poll-result-row').length>0", timeout=6000)
    page.wait_for_timeout(2500)
    cards = page.evaluate("[...document.querySelectorAll('#chatList .ask-poll-result-row')].map(r=>r.innerText.replace(/\\s+/g,' ').slice(0,160))")
    check('voting ended: panel closes and ONE result card is in the main live chat', len(cards) == 1 and 'A' in cards[0] and '4' in cards[0], f'{len(cards)} cards: ' + str([c[:40] for c in cards]))
    if OUT:
        page.evaluate("(()=>{const l=document.getElementById('chatList');l.scrollTop=l.scrollHeight})()"); page.wait_for_timeout(400)
        bb = page.locator('#chatList .ask-poll-result-row').last.bounding_box()
        y = max(0, bb['y'] + bb['height'] - 500)
        page.screenshot(path=str(OUT / f'ask_live_result{SFX}.png'), clip={'x': 330, 'y': y, 'width': 860, 'height': min(520, 820 - y)})
    page.wait_for_timeout(1500)
    check('still one card a moment later (no repeat)', page.evaluate("document.querySelectorAll('#chatList .ask-poll-result-row').length") == 1)
    # ASK not popped out (main window runs the poll itself): same panel and one card
    ask.close(); page.wait_for_timeout(800)
    page.evaluate("document.querySelectorAll('#chatList .ask-poll-result-row').forEach(r=>r.remove())")
    page.evaluate("(()=>{const s=document.getElementById('askDurationSelect'); if(s) s.value='60'; startAskPoll();})()")
    ok_in = True
    try: page.wait_for_function("document.querySelector('#askLivePanel.on')", timeout=6000)
    except Exception: ok_in = False
    for i, v in enumerate(['B', 'B', 'A']): vote(f'inl{i}', v)
    page.wait_for_timeout(1500)
    page.evaluate("endAskPoll()"); page.wait_for_timeout(2000)
    n_in = page.evaluate("document.querySelectorAll('#chatList .ask-poll-result-row').length")
    check('ASK in the main window: panel shows while voting, one card at the end', ok_in and n_in == 1 and not page.evaluate("document.querySelector('#askLivePanel.on')"), f'panel={ok_in} cards={n_in}')
    if EN:
        TH = __import__('re').compile(r'[฀-๿]')
        ui = page.evaluate("(()=>{const p=document.getElementById('askLivePanel');return [p.querySelector('.alp-live').textContent,p.querySelector('.alp-meta').textContent,p.querySelector('.alp-toggle').title,p.getAttribute('aria-label')].join(' | ')})()")
        check('English: panel labels have no Thai', not TH.search(ui), ui)
    check('no endless animation in the panel', page.evaluate("document.getAnimations().filter(a=>a.effect.getTiming().iterations===Infinity && a.effect.target && a.effect.target.closest && a.effect.target.closest('#askLivePanel')).length") == 0)
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
