"""Long idle soak: is the main window still ready to show AND read aloud new chat after long quiet stretches?

Usage: python tests/soak_chat_tts_long.py <out_dir> <total_minutes> [gap_scale]
  gap_scale shrinks the quiet gaps for a dry run (e.g. 0.05 = 20x shorter).

What it does (same browser + flags as the real app window, window minimized the whole time, sound muted):
  - real backend path: POST /api/messages/inject -> chat_bridge -> main-window poll -> injectIncomingChat -> read-aloud queue -> /api/tts (real Edge voice)
  - quiet gaps grow 1, 5, 15, 30, 60 min, then 60 min each, until total_minutes
  - after each gap: 3 single messages a few seconds apart, then (every other probe) a burst of 15
  - each message must show in the chat list within 5 s and start playing its real voice within 20 s,
    and the queue must empty afterwards
  - records JS heap (after GC), DOM nodes, chat rows, Python and Edge memory, poll rate
Never touches the owner's viewer list (patched) or layout (temp file)."""
import json, os, sys, tempfile, threading, time, urllib.request
from pathlib import Path
from collections import deque
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import psutil
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
TOTAL_MIN = float(sys.argv[2]); SCALE = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
LOG = OUT / 'soak_log.jsonl'; LOG.write_text('', encoding='utf-8')

tmp = tempfile.mkdtemp(prefix='bp3-longsoak-')
launch_dev.LAYOUT_FILE = str(Path(tmp) / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev._get_user_roster_paths = lambda _p=Path(tmp) / 'user_roster.json': [_p]
launch_dev._save_user_roster = lambda data: None

hits = {'tts': deque(maxlen=5000), 'poll': deque(maxlen=20000)}
class H(launch_dev.QuietHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path
        if p.startswith('/api/tts'): hits['tts'].append(time.time())
        elif p.startswith('/api/messages?'): hits['poll'].append(time.time())
        return super().do_GET()
srv = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_port}'

FLAGS = ['--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding',
         '--disable-features=CalculateNativeWinOcclusion,IntensiveWakeUpThrottling,QuickIntensiveWakeUpThrottlingAfterLoading,HighEfficiencyModeAvailable,BatterySaverModeAvailable,AutomaticTabDiscarding,ProactiveTabFreezeAndDiscard,FreezingOnBatterySaver,msSleepingTabs,msPerformanceMode,msEdgeEfficiencyMode,FreezeHungWorkers',
         '--autoplay-policy=no-user-gesture-required', '--mute-audio', '--disable-http-cache']

def log(rec):
    rec['t'] = time.strftime('%H:%M:%S')
    with LOG.open('a', encoding='utf-8') as f: f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    print(json.dumps(rec, ensure_ascii=False), flush=True)

def inject(author, text):
    body = json.dumps({'platform': 'twitch', 'author': author, 'text': text}).encode()
    req = urllib.request.Request(BASE + '/api/messages/inject', data=body, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=10) as r: return json.loads(r.read())

def edge_mem(browser_pid_hint):
    tot = 0
    for p in psutil.process_iter(['name', 'cmdline', 'memory_info']):
        try:
            if p.info['name'] and 'msedge' in p.info['name'].lower() and tmp_profile in ' '.join(p.info['cmdline'] or []):
                tot += p.info['memory_info'].private if hasattr(p.info['memory_info'], 'private') else p.info['memory_info'].rss
        except Exception: pass
    return tot

fails = []; probes = []; errors = []
tmp_profile = str(Path(tmp) / 'edge_profile')
gaps = [1, 5, 15, 30, 60]
with sync_playwright() as play:
    ctx = play.chromium.launch_persistent_context(tmp_profile, channel='msedge', headless=False, args=FLAGS,
                                                  viewport={'width': 1280, 'height': 800})
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.on('pageerror', lambda e: errors.append(f'{time.strftime("%H:%M:%S")} PAGEERROR {e}'))
    page.on('console', lambda m: errors.append(f'{time.strftime("%H:%M:%S")} console.{m.type}: {m.text[:200]}') if m.type == 'error' else None)
    page.add_init_script("""(() => {
      window.__ttsLog = [];
      const P = HTMLMediaElement.prototype, play = P.play;
      P.play = function () {
        const src = String(this.src || ''); if (src.includes('/api/tts')) {
          const rec = { text: decodeURIComponent((src.split('text=')[1] || '').split('&')[0]), asked: Date.now() };
          window.__ttsLog.push(rec);
          this.addEventListener('playing', () => rec.playing = Date.now(), { once: true });
          this.addEventListener('ended', () => rec.ended = Date.now(), { once: true });
          this.addEventListener('error', () => rec.error = Date.now(), { once: true });
        }
        return play.apply(this, arguments);
      };
      const sp = window.speechSynthesis && window.speechSynthesis.speak && window.speechSynthesis.speak.bind(window.speechSynthesis);
      if (sp) window.speechSynthesis.speak = u => { window.__ttsLog.push({ text: u.text, fallback: Date.now() }); return sp(u); };
    })()""")
    page.goto(BASE + '/index.html'); page.wait_for_timeout(8000)
    cdp = ctx.new_cdp_session(page); cdp.send('Performance.enable')
    win = cdp.send('Browser.getWindowForTarget')['windowId']
    cdp.send('Browser.setWindowBounds', {'windowId': win, 'bounds': {'windowState': 'minimized'}})
    log({'phase': 'start', 'base': BASE, 'master_tts': page.evaluate('window._masterTtsEnabled'), 'total_min': TOTAL_MIN, 'scale': SCALE})

    def metrics():
        try: cdp.send('HeapProfiler.collectGarbage')
        except Exception: pass
        m = {x['name']: x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
        now = time.time()
        return {'heap_mb': round(m.get('JSHeapUsedSize', 0) / 1e6, 1), 'dom_nodes': int(m.get('Nodes', 0)),
                'listeners': int(m.get('JSEventListeners', 0)),
                'chat_rows': page.evaluate("document.querySelectorAll('#chatList .chat-row').length"),
                'py_mb': round(psutil.Process().memory_info().rss / 1e6, 1), 'py_threads': psutil.Process().num_threads(),
                'edge_mb': round(edge_mem(None) / 1e6, 1),
                'polls_last_min': sum(1 for t in hits['poll'] if now - t < 60),
                'window': cdp.send('Browser.getWindowBounds', {'windowId': win})['bounds'].get('windowState')}

    def probe(n, burst):
        texts = [f'ทดสอบรอบ {n} ข้อความ {i}' for i in range(3)]
        res = {'probe': n, 'idle_min_before': None}
        for i, tx in enumerate(texts):
            t0 = time.time(); inject(f'ผู้ชม{n}x{i}', tx)
            try:
                page.wait_for_function("t => [...document.querySelectorAll('#chatList .chat-row')].some(r => r.innerText.includes(t))", arg=tx, timeout=5000)
                res[f'show_s_{i}'] = round(time.time() - t0, 2)
            except Exception:
                res[f'show_s_{i}'] = None; fails.append(f'probe {n}: message {i} not shown in 5 s')
            try:
                page.wait_for_function("t => window.__ttsLog.some(r => r.text.includes(t) && (r.playing || r.fallback))", arg=tx, timeout=20000)
                rec = page.evaluate("t => window.__ttsLog.find(r => r.text.includes(t) && (r.playing || r.fallback))", tx)
                res[f'voice_s_{i}'] = round(((rec.get('playing') or rec.get('fallback')) / 1000) - t0, 2)
                if rec.get('fallback'): fails.append(f'probe {n}: message {i} used the backup voice')
            except Exception:
                res[f'voice_s_{i}'] = None; fails.append(f'probe {n}: message {i} not read aloud in 20 s')
            page.wait_for_timeout(3000)
        if burst:
            t0 = time.time()
            for i in range(15): inject(f'แฟน{n}x{i}', f'ข้อความถล่ม {n}-{i} สวัสดีครับ')
            last = f'ข้อความถล่ม {n}-14'
            try:
                page.wait_for_function("t => window.__ttsLog.some(r => r.text.includes(t) && (r.ended || r.error || r.fallback))", arg=last, timeout=180000)
                res['burst15_all_read_s'] = round(time.time() - t0, 1)
            except Exception:
                res['burst15_all_read_s'] = None; fails.append(f'probe {n}: burst of 15 not fully read in 180 s')
        try:
            page.wait_for_function("() => _audioTtsQueue.length === 0 && !window._currentTtsAudio", timeout=60000); res['queue_empty'] = True
        except Exception:
            res['queue_empty'] = False; fails.append(f'probe {n}: read-aloud queue did not empty')
        res.update(metrics()); res['js_errors_total'] = len(errors); res['js_errors_new'] = errors[probe.seen:][:8]; probe.seen = len(errors)
        res['chat_superseded'] = page.evaluate("typeof _chatSuperseded !== 'undefined' ? _chatSuperseded : 'n/a'")
        return res

    probe.seen = 0
    t_start = time.time(); n = 0
    probes.append(probe(n, True)); log(probes[-1])
    while True:
        gap = (gaps[n] if n < len(gaps) else 60) * 60 * SCALE
        if (time.time() - t_start + gap) / 60 > TOTAL_MIN: break
        end = time.time() + gap
        while time.time() < end:                      # idle; a heartbeat every 10 min so a hang is visible in the log
            page.wait_for_timeout(min(600, max(1, end - time.time())) * 1000)
            if time.time() < end - 1: log({'phase': 'idle', 'probe_next': n + 1, **metrics()})
        n += 1
        r = probe(n, n % 2 == 0); r['idle_min_before'] = round(gap / 60, 1); probes.append(r); log(r)
    ctx.close()
srv.shutdown()

heaps = [p['heap_mb'] for p in probes]
summary = {'probes': len(probes), 'minutes': round((time.time() - t_start) / 60, 1), 'fails': fails,
           'js_errors': errors[:50], 'heap_first_last_mb': [heaps[0], heaps[-1]] if heaps else None,
           'dom_first_last': [probes[0]['dom_nodes'], probes[-1]['dom_nodes']] if probes else None,
           'tts_requests': len(hits['tts'])}
(OUT / 'soak_summary.json').write_text(json.dumps({'summary': summary, 'probes': probes}, ensure_ascii=False, indent=2), encoding='utf-8')
print('SUMMARY', json.dumps(summary, ensure_ascii=False))
print('ALL PASS' if not fails and not [e for e in errors if 'PAGEERROR' in e] else 'SOME FAILED')
os._exit(0)
