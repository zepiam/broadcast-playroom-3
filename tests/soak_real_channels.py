"""Real channels through the real path for a long run: platform -> chat_bridge -> main window (minimized, muted) -> read-aloud.
Usage: python tests/soak_real_channels.py <out_dir> <minutes> twitch=<ch> kick=<slug> youtube=<url> ...
Every 5 min: messages per platform, still connected, rows shown, read-aloud done/queued, memory, page errors."""
import json, os, sys, tempfile, threading, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import psutil, launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); MIN = float(sys.argv[2])
TARGETS = dict(a.split('=', 1) for a in sys.argv[3:])
tmp = tempfile.mkdtemp(prefix='bp3-realch-')
launch_dev.LAYOUT_FILE = str(Path(tmp) / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev._get_user_roster_paths = lambda _p=Path(tmp) / 'user_roster.json': [_p]
launch_dev._save_user_roster = lambda data: None
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
cb = launch_dev.chat_bridge
FLAGS = ['--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding',
         '--disable-features=CalculateNativeWinOcclusion,IntensiveWakeUpThrottling,QuickIntensiveWakeUpThrottlingAfterLoading',
         '--autoplay-policy=no-user-gesture-required', '--mute-audio']
LOG = OUT / 'real_channels.jsonl'; LOG.write_text('', encoding='utf-8')
errors = []
prof = str(Path(tmp) / 'edge')
def edge_mb():
    t = 0
    for p in psutil.process_iter(['name', 'cmdline']):
        try:
            if (p.info['name'] or '').lower() == 'msedge.exe' and prof in ' '.join(p.info['cmdline'] or []): t += p.memory_info().private
        except Exception: pass
    return round(t / 1e6, 1)
with sync_playwright() as play:
    ctx = play.chromium.launch_persistent_context(prof, channel='msedge', headless=False, args=FLAGS, viewport={'width': 1280, 'height': 800})
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.on('pageerror', lambda e: errors.append(f'{time.strftime("%H:%M:%S")} {str(e)[:200]}'))
    page.add_init_script("""(() => { window.__tts = {asked: 0, playing: 0, ended: 0, failed: 0};
      const P = HTMLMediaElement.prototype, play = P.play;
      P.play = function () { if (String(this.src || '').includes('/api/tts')) { const t = window.__tts; t.asked++;
        this.addEventListener('playing', () => t.playing++, {once: true}); this.addEventListener('ended', () => t.ended++, {once: true});
        this.addEventListener('error', () => t.failed++, {once: true}); } return play.apply(this, arguments); }; })()""")
    page.goto(B + '/index.html'); page.wait_for_timeout(8000)
    cdp = ctx.new_cdp_session(page); win = cdp.send('Browser.getWindowForTarget')['windowId']
    cdp.send('Browser.setWindowBounds', {'windowId': win, 'bounds': {'windowState': 'minimized'}})
    for plat, target in TARGETS.items():
        r = cb.connect(plat, target); print('connect', plat, target, r.get('success'), r.get('error', ''), flush=True)
    t0 = time.time(); last = {p: 0 for p in TARGETS}; base_id = 0
    while time.time() - t0 < MIN * 60:
        page.wait_for_timeout(300000 if time.time() - t0 > 60 else 60000)
        msgs = cb.get_messages(base_id);
        if msgs: base_id = msgs[-1]['id']
        per = {p: sum(1 for m in msgs if (m.get('platform_key') or '').lower() == p) for p in TARGETS}
        st = cb.get_status()
        ui = page.evaluate("() => ({rows: document.querySelectorAll('#chatList .chat-row').length, queue: _audioTtsQueue.length, tts: window.__tts, superseded: typeof _chatSuperseded !== 'undefined' && _chatSuperseded})")
        rec = {'t': time.strftime('%H:%M:%S'), 'min': round((time.time() - t0) / 60, 1), 'new_msgs': per,
               'connected': {p: bool((st.get(p) or {}).get('connected')) for p in TARGETS},
               'status': {p: (st.get(p) or {}).get('status', '')[:50] for p in TARGETS},
               'rows_shown': ui['rows'], 'tts_queue': ui['queue'], 'tts': ui['tts'], 'superseded': ui['superseded'],
               'edge_mb': edge_mb(), 'py_mb': round(psutil.Process().memory_info().rss / 1e6, 1), 'py_threads': psutil.Process().num_threads(),
               'page_errors': len(errors)}
        with LOG.open('a', encoding='utf-8') as f: f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        print(json.dumps(rec, ensure_ascii=False), flush=True)
    for p in TARGETS: cb.disconnect(p)
    ctx.close()
srv.shutdown()
(OUT / 'errors.txt').write_text('\n'.join(errors), encoding='utf-8')
print('DONE'); os._exit(0)
