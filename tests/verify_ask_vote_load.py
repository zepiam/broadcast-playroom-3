"""Many viewers voting at once: 1500 votes from different people in about 5 seconds, through real chat (chat_bridge),
with the ASK window popped out, the live panel in the main window and the OBS overlay page open.
Checks that nothing lags badly, every vote is counted, the panel and the overlay catch up quickly, the live chat
stays capped, and read-aloud skips messages that are only a vote code while the vote is open (and reads them again after).
usage: python tests/verify_ask_vote_load.py [n_votes]"""
import os, sys, tempfile, threading, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'   # viewer list, settings and saved polls go to a temp folder
import launch_dev
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
N = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 1500
tmp = Path(tempfile.mkdtemp(prefix='bp3-askload-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'widgets': []}]})
cb = launch_dev.chat_bridge
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
seq = [0]
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def say(user, text):
    seq[0] += 1; cb._on_message('twitch', ChatMessage(platform='twitch', author=user, text=text, extra={'source_id': f'load-{seq[0]}'}))
LAG = """(()=>{window.__lag={max:0,long:0,longMax:0};let t=performance.now();const f=(n)=>{const d=n-t;if(d>window.__lag.max)window.__lag.max=d;t=n;requestAnimationFrame(f)};requestAnimationFrame(f);
 try{new PerformanceObserver(l=>{for(const e of l.getEntries()){window.__lag.long+=e.duration;if(e.duration>window.__lag.longMax)window.__lag.longMax=e.duration}}).observe({type:'longtask',buffered:false})}catch(_){}})()"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1300, 'height': 820}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    reqs = {}
    def _req(r):
        from urllib.parse import urlparse
        k = urlparse(r.url).path
        if k.startswith('/api/') or k.startswith('/avatar'): reqs[k] = reqs.get(k, 0) + 1
    page = ctx.new_page(); page.on('request', _req); page.goto(B + '/index.html'); page.wait_for_function("typeof injectIncomingChat==='function'"); page.wait_for_timeout(1500)
    # read-aloud: count what would be spoken (no real audio)
    page.evaluate("""(()=>{window.__spoken=[];window._masterTtsEnabled=true;const o=window.playChatMessageSpeech;window.playChatMessageSpeech=function(a,t){window.__spoken.push(String(t));};})()""")
    # OBS is its own program in real use: give the overlay page its own browser context (own connections)
    octx = br.new_context(viewport={'width': 1920, 'height': 1080}); octx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    obs = octx.new_page(); obs.set_viewport_size({'width': 1920, 'height': 1080}); obs.goto(B + '/overlay.html'); obs.wait_for_function('!!window.BP3LegacyAsk', timeout=10000); obs.wait_for_timeout(800)
    with page.expect_popup() as info: page.evaluate("openToolWindow('ask')")
    ask = info.value; ask.wait_for_load_state('domcontentloaded'); ask.wait_for_timeout(1500)
    ask.select_option('#askDurationSelect', '120'); ask.evaluate("startAskPoll()")
    page.wait_for_function("document.querySelector('#askLivePanel.on')", timeout=6000)
    obs.wait_for_function("!!document.querySelector('.ask-panel')", timeout=8000)
    say('normal_viewer', 'สวัสดีครับ ทุกคน'); page.wait_for_timeout(1200)
    check('a normal message is still read aloud while voting', any('สวัสดีครับ' in t for t in page.evaluate('window.__spoken')), str(page.evaluate('window.__spoken'))[:120])
    say('mixed_viewer', 'A เลยครับ ชอบเกมนี้'); say('short_viewer', 'สนุกมาก'); page.wait_for_timeout(1200)
    sp = page.evaluate('window.__spoken')
    check('a message that only starts with a vote letter, or other short text, is still read', any('เลยครับ' in t for t in sp) and any('สนุกมาก' in t for t in sp), str(sp)[:160])
    page.evaluate("(()=>{window.__got=0;const o=window.injectIncomingChat;window.__injMs=0;window.injectIncomingChat=function(m){const t=performance.now();try{return o.apply(this,arguments)}finally{if(m&&String(m.username||'').startsWith('loadvoter')){window.__got++;window.__injMs+=performance.now()-t;}}};})()")
    page.evaluate(LAG); obs.evaluate(LAG); reqs.clear()
    # burst: N different viewers, about 300 votes a second
    keys = ['A', 'B', 'C', 'D']
    want = {k: 0 for k in keys}
    plan = []
    for i in range(N):
        k = keys[(i * 7) % 4] if i % 5 else 'A'
        want[k] += 1
        plan.append((f'loadvoter{i:05d}', k if i % 3 else k.lower()))
    # chat arrives on its own thread in the app; the Playwright thread must stay free (it answers the request routing)
    done = threading.Event()
    def sender():
        for i, (u, t) in enumerate(plan):
            say(u, t)
            if i % 60 == 59: time.sleep(0.2)
        done.set()
    t0 = time.perf_counter(); threading.Thread(target=sender, daemon=True).start()
    while not done.is_set(): page.wait_for_timeout(100)
    sent_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    try:
        page.wait_for_function(f"document.querySelector('#askLivePanel .alp-meta').textContent.includes('{N}')", timeout=60000)
        panel_s = time.perf_counter() - t1
    except Exception:
        panel_s = None
    try:
        obs.wait_for_function(f"(document.querySelector('.ask-footer')||{{}}).textContent && document.querySelector('.ask-footer').textContent.includes('{N}')", timeout=60000)
        obs_s = time.perf_counter() - t1
    except Exception:
        obs_s = None
    page.wait_for_timeout(500)
    print('  requests from the main window during the burst:', sorted(reqs.items(), key=lambda x: -x[1])[:8], flush=True)
    lag_main = page.evaluate('window.__lag'); lag_obs = obs.evaluate('window.__lag')
    print(f"  main window received {page.evaluate('window.__got')} of {N} vote messages; ASK window counted {ask.evaluate('Object.keys(window._askPollState.voters||{}).length')}; handling took {page.evaluate('window.__injMs/Math.max(1,window.__got)'):.1f} ms per message", flush=True)
    rows = page.evaluate("[...document.querySelectorAll('#askLivePanel .alp-row')].map(r=>r.querySelector('.alp-key').textContent+'='+r.querySelector('.alp-num b').textContent)")
    print(f'  sent {N} votes in {sent_s:.1f} s | main panel caught up {panel_s if panel_s is None else round(panel_s, 2)} s after the last vote | OBS overlay {obs_s if obs_s is None else round(obs_s, 2)} s', flush=True)
    print(f'  main window: longest frame {lag_main["max"]:.0f} ms, long tasks total {lag_main["long"]:.0f} ms (max {lag_main["longMax"]:.0f}) | OBS page: longest frame {lag_obs["max"]:.0f} ms, long tasks {lag_obs["long"]:.0f} ms', flush=True)
    check(f'all {N} votes counted (one per viewer, lower case counts too)', rows == [f'{k}={want[k]}' for k in keys], f'{rows} want {want}')
    check('live panel shows the total within 3 s of the last vote', panel_s is not None and panel_s < 3, str(panel_s))
    check('OBS overlay shows the total within 3 s of the last vote', obs_s is not None and obs_s < 3, str(obs_s))
    check('main window stays responsive (no frame over 1 s)', lag_main['max'] < 1000, f'{lag_main["max"]:.0f} ms')
    check('OBS page stays responsive (no frame over 1 s)', lag_obs['max'] < 1000, f'{lag_obs["max"]:.0f} ms')
    check('live chat keeps at most 200 rows', page.evaluate("document.querySelectorAll('#chatList > *').length") <= 201)
    spoken_codes = [t for t in page.evaluate('window.__spoken') if t.strip().upper() in keys]
    check('vote codes are not read aloud while the vote is open', not spoken_codes, f'{len(spoken_codes)} read')
    say('late_viewer', 'B'); page.wait_for_timeout(800)
    check('a repeat vote from a new viewer during the vote is not read either', 'B' not in page.evaluate('window.__spoken'))
    tags = page.evaluate("""(()=>{const out={code:0,codeOther:0};for(const r of document.querySelectorAll('#chatList .chat-row')){const t=r.querySelector('.chat-tts-time');if(!t)continue;
      const txt=(r.querySelector('.chat-text,.chat-message-text,.msg-text')||r).innerText;const isCode=/^\\s*[ABCDabcd]\\s*$/m.test(txt.split('\\n').pop());
      if(t.textContent.includes('โค้ดโหวต'))out.code++;}return out})()""")
    label = page.evaluate("(()=>{const r=[...document.querySelectorAll('#chatList .chat-row')].pop();const t=r&&r.querySelector('.chat-tts-time');return t?t.className+' | '+t.textContent:''})()")
    check('vote-code rows in the live chat say "โค้ดโหวต · ไม่อ่านเสียง" instead of a read time', tags['code'] >= 150 and 'tts-skipped' in label and 'โค้ดโหวต · ไม่อ่านเสียง' in label, f"{tags} last row: {label}")
    say('chat_after_votes', 'โหวตสนุกดี'); page.wait_for_timeout(1000)
    label2 = page.evaluate("(()=>{const r=[...document.querySelectorAll('#chatList .chat-row')].pop();const t=r&&r.querySelector('.chat-tts-time');return t?t.textContent:''})()")
    check('a normal message during the vote keeps the normal read label', 'โค้ดโหวต' not in label2 and label2.strip() != '', label2)
    ask.evaluate("endAskPoll()")
    page.wait_for_function("document.querySelectorAll('#chatList .ask-poll-result-row').length===1", timeout=10000)
    page.wait_for_timeout(1500)
    items = launch_dev._ask_history_list()
    check(f'result saved once with {N + 1} voters', len(items) == 1 and items[0].get('voter_count') == N + 1, str([(i.get('id'), i.get('voter_count')) for i in items]))
    say('after_viewer', 'A'); page.wait_for_timeout(1200)
    check('after the vote ends, "A" is an ordinary message and is read aloud again', 'A' in page.evaluate('window.__spoken'))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
