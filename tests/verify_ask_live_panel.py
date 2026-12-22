"""Live ASK poll panel above the live chat: a poll started in the (popped-out) ASK window shows in the main window
with live bars, votes and time left; when voting ends the panel closes and one compact result card is posted
in the main window's live chat. Votes come from real chat through chat_bridge.
usage: python tests/verify_ask_live_panel.py [screenshot_dir]"""
import os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'   # saved poll results and viewer data go to a temp folder
import launch_dev
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from dialog_helper import auto_answer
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
    for i in range(30): vote(f'chatter{i}', f'สวัสดีครับ {i}')
    page.wait_for_function("document.querySelectorAll('#chatList .chat-row').length>=30", timeout=8000); page.wait_for_timeout(500)
    HIST = launch_dev._ask_history_dir()
    check('saved results go to the test folder, not the real one', launch_dev._BP3_TEST_DATA is not None and str(HIST).startswith(str(launch_dev._BP3_TEST_DATA)), str(HIST))
    with page.expect_popup() as info: page.evaluate("openToolWindow('ask')")
    ask = info.value; ask.wait_for_load_state('domcontentloaded'); ask.wait_for_timeout(1500)
    ask.select_option('#askDurationSelect', '60')
    ask.evaluate("startAskPoll()")
    page.wait_for_function("document.querySelector('#askLivePanel.on')", timeout=6000)
    page.wait_for_timeout(700)
    check('chat stays on the newest message when the panel opens (panel takes room, covers nothing)', page.evaluate("(()=>{const l=document.getElementById('chatList');const p=document.getElementById('askLivePanel').getBoundingClientRect();const r=l.getBoundingClientRect();return l.scrollHeight-l.clientHeight-l.scrollTop<36 && p.bottom<=r.top+1})()"))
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
    check('chat back on the newest message after the panel closes', page.evaluate("(()=>{const l=document.getElementById('chatList');return l.scrollHeight-l.clientHeight-l.scrollTop<36})()"))
    # the result is kept as a small jpeg + json in <data>/log/ask/<date_time>/
    page.wait_for_timeout(1000)
    items = launch_dev._ask_history_list()
    jpg = (HIST / items[0]['id'] / 'result.jpg') if items else None
    check('result saved once as a small jpeg', len(items) == 1 and jpg.is_file() and 5_000 < jpg.stat().st_size < 250_000 and jpg.read_bytes()[:2] == bytes([0xFF, 0xD8]),
          f"{len(items)} items, {jpg.stat().st_size if jpg and jpg.is_file() else 0} bytes")
    check('saved json has the question, votes and winner', bool(items) and items[0].get('total_votes') == 7 and (items[0].get('winner') or {}).get('label') == 'A' and ('game' if EN else 'เกม') in items[0].get('question', ''), str(items[:1])[:200])
    if OUT and jpg and jpg.is_file(): (OUT / f'ask_result_image{SFX}.jpg').write_bytes(jpg.read_bytes())
    want = [(f'voter{i}', v) for i, v in enumerate(['A', 'A', 'B', 'A', 'C', 'B', 'A'])]
    got = [(v.get('name'), v.get('choice')) for v in launch_dev._ask_history_voters(items[0]['id'], limit=500)['items']] if items else []
    check('voter names and their choice are kept, in vote order', got == want and all(v.get('platform') == 'twitch' for v in launch_dev._ask_history_voters(items[0]['id'])['items']) and items[0].get('voter_count') == 7, str(got))
    vt = (HIST / items[0]['id'] / 'voters.txt') if items else None
    txt = vt.read_text(encoding='utf-8-sig') if vt and vt.is_file() else ''
    check('voters.txt lists the names under each choice', 'A. Valorant (4)' in txt and '  voter0 (twitch)' in txt and '  voter4 (twitch)' in txt, txt[:200].replace(chr(10), ' / '))
    if OUT and txt: (OUT / f'voters{SFX}.txt').write_text(txt, encoding='utf-8')
    # ASK window, saved results tab: list, thumbnail, open, delete
    auto_answer(ask, lambda m, k: True)
    ask.evaluate("switchAskTab(3)")
    ask.wait_for_function("document.querySelectorAll('#askHistoryList .akh-row').length===1", timeout=6000)
    ask.wait_for_function("(()=>{const i=document.querySelector('#askHistoryList .akh-thumb');return i&&i.complete&&i.naturalWidth>0})()", timeout=6000)
    check('ASK saved-results tab lists the poll with its image', True)
    # voter page: names come from the backend 100 at a time
    ask.evaluate("document.querySelector('#askHistoryList .akh-who').click()")
    ask.wait_for_function("document.querySelectorAll('#askHistoryVoters .akhv-row').length===7", timeout=6000)
    vp = ask.evaluate("(()=>{const v=document.getElementById('askHistoryVoters');return {rows:[...v.querySelectorAll('.akhv-row')].map(r=>r.querySelector('.akhv-name').textContent+':'+r.querySelector('.akhv-c').textContent),chips:[...v.querySelectorAll('.akhv-chip')].map(c=>c.textContent),list:getComputedStyle(document.getElementById('askHistoryList')).display}})()")
    check('voter page opens in place of the list, names in vote order with their choice', vp['list'] == 'none' and vp['rows'][:3] == ['voter0:A', 'voter1:A', 'voter2:B'] and len(vp['chips']) == 4, str(vp)[:240])
    ask.evaluate("[...document.querySelectorAll('#askHistoryVoters .akhv-chip')].find(c=>c.dataset.c==='B').click()")
    ask.wait_for_function("document.querySelectorAll('#askHistoryVoters .akhv-row').length===2", timeout=6000)
    check('filter by choice', ask.evaluate("[...document.querySelectorAll('#askHistoryVoters .akhv-name')].map(e=>e.textContent).join(',')") == 'voter2,voter5')
    if OUT: ask.screenshot(path=str(OUT / f'ask_voters_page{SFX}.png'))
    r = ask.evaluate(f"askHistoryOpen('{items[0]['id']}','voters')")
    check('open the name list file works', bool(r and r.get('success') and r.get('path', '').endswith('voters.txt')), str(r))
    ask.evaluate("askHistoryBack()")
    check('back returns to the saved results list', ask.evaluate("getComputedStyle(document.getElementById('askHistoryList')).display!=='none' && getComputedStyle(document.getElementById('askHistoryVoters')).display==='none'"))
    # a big stream: 5000 voters, the page still shows 100 rows at a time and stays quick
    import base64, random, time as _t
    tiny = 'data:image/jpeg;base64,' + base64.b64encode(jpg.read_bytes()).decode()
    big = [{'name': f'viewer_{i:05d}', 'platform': random.choice(['twitch', 'youtube', 'tiktok']), 'choice': 'ABCD'[i % 4]} for i in range(5000)]
    t0 = _t.perf_counter()
    bigitem = launch_dev._ask_history_save({'image': tiny, 'poll': {'question': 'big poll', 'choices': [{'label': k, 'text': k * 3, 'votes': 1250} for k in 'ABCD'], 'winner': {'label': 'A', 'text': 'AAA', 'votes': 1250}, 'voters': big}})
    save_ms = (_t.perf_counter() - t0) * 1000
    rj = HIST / bigitem['id'] / 'result.json'
    check('5000 voters: saved fast, result.json stays small (names in voters.json)', save_ms < 1500 and rj.stat().st_size < 4000 and (HIST / bigitem['id'] / 'voters.json').is_file(), f'{save_ms:.0f} ms, result.json {rj.stat().st_size} B')
    ask.evaluate("askHistoryRender()"); ask.wait_for_function("document.querySelectorAll('#askHistoryList .akh-row').length===2", timeout=6000)
    t0 = _t.perf_counter()
    ask.evaluate(f"askHistoryVoters('{bigitem['id']}')")
    ask.wait_for_function("document.querySelectorAll('#askHistoryVoters .akhv-row').length===100", timeout=6000)
    open_ms = (_t.perf_counter() - t0) * 1000
    info1 = ask.evaluate("document.querySelector('#askHistoryVoters .akhv-info').textContent")
    check('5000 voters: page shows 100 rows only, opens quickly', open_ms < 1500 and ask.evaluate("document.querySelectorAll('#askHistoryVoters .akhv-row').length") == 100 and '5000' in info1, f'{open_ms:.0f} ms, {info1}')
    ask.evaluate("document.querySelector('#askHistoryVoters .akhv-next').click()")
    ask.wait_for_function("document.querySelector('#askHistoryVoters .akhv-n').textContent==='101'", timeout=6000)
    check('next page', ask.evaluate("document.querySelector('#askHistoryVoters .akhv-name').textContent") == 'viewer_00100')
    ask.fill('#askHistoryVoters .akhv-search', 'viewer_0499')
    ask.wait_for_function("document.querySelectorAll('#askHistoryVoters .akhv-row').length===10", timeout=6000)
    check('search by name (from page 1)', ask.evaluate("document.querySelector('#askHistoryVoters .akhv-n').textContent") == '1' and ask.evaluate("document.querySelector('#askHistoryVoters .akhv-name').textContent") == 'viewer_04990')
    if OUT: ask.screenshot(path=str(OUT / f'ask_voters_big{SFX}.png'))
    ask.evaluate("askHistoryBack()")
    launch_dev._ask_history_delete(bigitem['id'])
    ask.evaluate("askHistoryRender()")
    if OUT: ask.screenshot(path=str(OUT / f'ask_history_tab{SFX}.png'))
    r = ask.evaluate(f"askHistoryOpen('{items[0]['id']}')")
    check('open image works (no window in tests)', bool(r and r.get('success') and r.get('path', '').endswith('result.jpg')), str(r))
    r = ask.evaluate("askHistoryOpen()")
    check('open folder works', bool(r and r.get('success')), str(r))
    bad = ask.evaluate("fetch('/api/ask/history/delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:'../../x'})}).then(r=>r.json())")
    check('delete refuses paths outside the results folder', not bad.get('success'), str(bad))
    ask.evaluate(f"askHistoryDelete('{items[0]['id']}')")
    ask.wait_for_function("document.querySelector('#askHistoryList .akh-empty')", timeout=6000)
    check('delete removes the files and the row', not (HIST / items[0]['id']).exists() and launch_dev._ask_history_list() == [])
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
    page.wait_for_timeout(1000)
    check('ASK in the main window: result saved too', len(launch_dev._ask_history_list()) == 1)
    if EN:
        TH = __import__('re').compile(r'[฀-๿]')
        ask2 = page.evaluate("(()=>{switchAskTab(3);return askHistoryRender().then(()=>document.getElementById('paneAskTab3').innerText)})()")
        check('English: saved-results tab has no Thai except the poll itself', not TH.search(ask2.replace('สตรีมวันนี้ เล่นเกมอะไรต่อดีครับ?', '').replace('คุยกับคนดู','')), ask2.strip()[:200])
        ui = page.evaluate("(()=>{const p=document.getElementById('askLivePanel');return [p.querySelector('.alp-live').textContent,p.querySelector('.alp-meta').textContent,p.querySelector('.alp-toggle').title,p.getAttribute('aria-label')].join(' | ')})()")
        check('English: panel labels have no Thai', not TH.search(ui), ui)
    check('no endless animation in the panel', page.evaluate("document.getAnimations().filter(a=>a.effect.getTiming().iterations===Infinity && a.effect.target && a.effect.target.closest && a.effect.target.closest('#askLivePanel')).length") == 0)
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
