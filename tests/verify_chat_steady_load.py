"""Busy-channel chat for a full minute while an ASK vote is open: about 40 messages a second, half of them votes
from new viewers and half normal chat. Checks that nothing slowly piles up: the live panel stays within a couple of
seconds of the votes the whole time, the main window and the OBS page keep painting, every normal message is queued
for read-aloud and no vote code is, and every message lands in today's chat log file.
usage: python tests/verify_chat_steady_load.py [seconds] [messages_per_second]"""
import os, sys, tempfile, threading, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
_nums = [int(a) for a in sys.argv[1:] if a.isdigit()]   # the suite runner passes an output folder first
SECONDS = _nums[0] if len(_nums) > 0 else 60
RATE = _nums[1] if len(_nums) > 1 else 40
tmp = Path(tempfile.mkdtemp(prefix='bp3-steady-'))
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
    seq[0] += 1; cb._on_message('twitch', ChatMessage(platform='twitch', author=user, text=text, extra={'source_id': f'steady-{seq[0]}'}))
LAG = """(()=>{window.__lag={max:0};let t=performance.now();const f=(n)=>{const d=n-t;if(d>window.__lag.max)window.__lag.max=d;t=n;requestAnimationFrame(f)};requestAnimationFrame(f);})()"""
LINES = ['ยินดีด้วยครับ', 'เกมนี้สนุกมาก', 'สวัสดีครับพี่', 'GG ครับ', 'ชอบตอนเมื่อกี้มาก', 'วันนี้เล่นถึงกี่โมงครับ', 'ฮ่า ๆ ขำมาก', 'เสียงชัดดีครับ']
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1300, 'height': 820}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    page = ctx.new_page(); page.goto(B + '/index.html'); page.wait_for_function("typeof injectIncomingChat==='function'"); page.wait_for_timeout(1500)
    page.evaluate("(()=>{window.__spoken=[];window._masterTtsEnabled=true;window.playChatMessageSpeech=function(a,t){window.__spoken.push(String(t));};})()")
    octx = br.new_context(viewport={'width': 1920, 'height': 1080}); octx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    obs = octx.new_page(); obs.goto(B + '/overlay.html'); obs.wait_for_function('!!window.BP3LegacyAsk', timeout=10000); obs.wait_for_timeout(800)
    with page.expect_popup() as info: page.evaluate("openToolWindow('ask')")
    ask = info.value; ask.wait_for_load_state('domcontentloaded'); ask.wait_for_timeout(1500)
    ask.select_option('#askDurationSelect', '0'); ask.evaluate("startAskPoll()")
    page.wait_for_function("document.querySelector('#askLivePanel.on')", timeout=6000)
    page.evaluate(LAG); obs.evaluate(LAG)
    total = SECONDS * RATE
    sent = {'votes': 0, 'normal': 0}
    done = threading.Event()
    def sender():
        t0 = time.perf_counter()
        for i in range(total):
            if i % 2 == 0:
                say(f'steadyvoter{i:05d}', 'ABCD'[i % 4]); sent['votes'] += 1
            else:
                say(f'chatter{i % 300:03d}', LINES[i % len(LINES)] + f' {i}'); sent['normal'] += 1
            ahead = (i + 1) / RATE - (time.perf_counter() - t0)
            if ahead > 0: time.sleep(ahead)
        done.set()
    threading.Thread(target=sender, daemon=True).start()
    gaps = []
    t_start = time.perf_counter()
    while not done.is_set():
        page.wait_for_timeout(5000)
        shown = int((page.evaluate("document.querySelector('#askLivePanel .alp-meta b:last-of-type')?.textContent") or '0'))
        gaps.append((round(time.perf_counter() - t_start), sent['votes'], shown, sent['votes'] - shown))
    t1 = time.perf_counter()
    page.wait_for_function(f"document.querySelector('#askLivePanel .alp-meta').textContent.includes('{sent['votes']}')", timeout=30000)
    catch = time.perf_counter() - t1
    page.wait_for_timeout(1500)
    for g in gaps: print(f'  at {g[0]:>3} s: votes sent {g[1]}, panel shows {g[2]} (behind by {g[3]})', flush=True)
    lag_main = page.evaluate('window.__lag.max'); lag_obs = obs.evaluate('window.__lag.max')
    behind = max(g[3] for g in gaps) if gaps else 0
    print(f'  {total} messages in {SECONDS} s ({RATE}/s); panel caught up {catch:.2f} s after the last; longest frame main {lag_main:.0f} ms, OBS {lag_obs:.0f} ms', flush=True)
    check(f'live panel never more than {2 * RATE // 2} votes (about 2 s) behind during the minute', behind <= RATE, str(behind))
    check('live panel catches up within 2 s after the chat stops', catch < 2, f'{catch:.2f}')
    check('main window and OBS page keep painting (no frame over 500 ms)', lag_main < 500 and lag_obs < 500, f'{lag_main:.0f} / {lag_obs:.0f}')
    spoken = page.evaluate('window.__spoken')
    codes = [t for t in spoken if t.strip().upper() in ('A', 'B', 'C', 'D')]
    check('every normal message was queued for read-aloud and no vote code was', len(spoken) == sent['normal'] and not codes, f'{len(spoken)} queued of {sent["normal"]} normal, {len(codes)} codes')
    ask.evaluate("endAskPoll()"); page.wait_for_timeout(1500)
    day = tmp / 'log' / 'chat' / (time.strftime('%Y-%m-%d') + '.txt')
    lines = day.read_text(encoding='utf-8').splitlines() if day.is_file() else []
    mine = [l for l in lines if 'steadyvoter' in l or '] chatter' in l]
    check("every message is in today's chat log file (log/chat/YYYY-MM-DD.txt)", len(mine) == total, f'{len(mine)} of {total} in {day.name if day.is_file() else "no file"}')
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
