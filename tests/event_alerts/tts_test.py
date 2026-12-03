"""Event alerts v2: per platform:event settings + placement, the alert settings window, and the Composer blank layer."""
import sys, os, threading, tempfile, time, json, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True
ROOT, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, ROOT); os.chdir(ROOT)
import launch_dev, event_alert_store
from chat_bridge import chat_bridge
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
ThreadingHTTPServer.request_queue_size = 128
chat_bridge.translate_mode = 'off'
tmp = tempfile.mkdtemp()
launch_dev.LAYOUT_FILE = str(Path(tmp) / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev._get_user_roster_paths = lambda _p=Path(launch_dev.LAYOUT_FILE).parent / 'user_roster.json': [_p]   # never touch the real viewer list
def _test_save_roster(data, _p=Path(launch_dev.LAYOUT_FILE).parent / 'user_roster.json'):
    import json as _j
    if isinstance(data, list) and data: _p.write_text(_j.dumps(launch_dev._merge_user_rosters(launch_dev._load_user_roster(), data), ensure_ascii=False), encoding='utf-8')
launch_dev._save_user_roster = _test_save_roster
launch_dev.save_layout({'activePageId': 'page-1', 'pages': [{'id': 'page-1', 'name': 'หน้า 1', 'widgets': [
    {'id': 'ea1', 'type': 'event_alert', 'title': 'แจ้งเตือนอีเวนต์', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080}]}]})
class H(launch_dev.QuietHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith('/api/tts'):
            self.send_response(204); self.end_headers(); return
        super().do_GET()
srv = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_port}'
def api(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req).read())
REAL = [Path(ROOT).parent / 'data' / 'user_roster.json', Path(os.path.expandvars(r'%LOCALAPPDATA%\BroadcastPlayroom3\user_roster.json')),
        Path(os.path.expandvars(r'%LOCALAPPDATA%\BroadcastPlayroom3\settings_backup\user_roster.json')), Path(ROOT) / 'data' / 'user_roster.json']

def _real_names():
    out = set()
    for q in REAL:
        try:
            for e in json.loads(q.read_text(encoding='utf-8') or '[]'):
                if isinstance(e, dict): out.add(str(e.get('username', '')))
        except Exception: pass
    return out
_REAL_BEFORE = _real_names()
def _leaked():
    """names this test injects that newly appeared in the real viewer list (the owner's own app may be writing it too)"""
    src = open(__file__, encoding='utf-8').read()
    return sorted(n for n in _real_names() - _REAL_BEFORE if n and ("'" + n + "'") in src)
import time
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
cfg = api('/api/event-alerts/config')
for k, a in cfg['alerts'].items(): a.update(duration=2)
cfg['global']['gap'] = 0
cfg['alerts']['youtube:superchat'].update(ttsOn=True)                                   # default sentence
cfg['alerts']['easydonate:donation'].update(ttsOn=True, ttsText='มีผู้ใจดีโดเนทมา {amount}', ttsVolume=40)
cfg['alerts']['twitch:bits'].update(ttsOn=True, ttsMin=100)
cfg['alerts']['twitch:sub'].update(ttsOn=False)
api('/api/event-alerts/config', cfg)
chat_bridge.clear_messages(); n = [0]
def ev(plat, author, event, text='', **kw):
    n[0] += 1; extra = kw.pop('extra', {}); extra['source_id'] = 'tt%d' % n[0]
    chat_bridge._on_message(plat, ChatMessage(platform=plat, author=author, text=text, event=event, extra=extra, **kw))
CAPTURE = """() => { window.__said = []; window.__shown = {};
  window.processNextAudioTts = function () { while (_audioTtsQueue.length) { const it = _audioTtsQueue.shift(); window.__said.push({ s: it.sentence, v: it.alertVolume, t: performance.now() + performance.timeOrigin }); try { it.onDone && it.onDone(); } catch (_) {} } }; }"""
SHOWN = """() => { window.__shown = {}; new MutationObserver(() => document.querySelectorAll('.bp3ea-card').forEach(c => { if (c.__s) return; c.__s = 1;
  window.__shown[c.querySelector('.bp3ea-title').textContent] = performance.now() + performance.timeOrigin; })).observe(document.body, { childList: true, subtree: true }); }"""
def push_donation(name, amount, msg):
    pid = 'easydonate:t' + str(time.time())
    launch_dev.overlay_events.publish({'event': 'EVENT_ALERT', 'id': pid, 'client': 'easydonate', 'payload': {'id': pid, 'event': 'donation', 'platform': 'easydonate', 'username': name, 'amount': amount, 'amountText': '฿%d' % amount, 'text': msg}})
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge', args=['--autoplay-policy=no-user-gesture-required']); ctx = b.new_context(viewport={'width': 1500, 'height': 900}); errs = []
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','true')}catch(e){}")
    m = ctx.new_page(); m.on('pageerror', lambda e: errs.append('main: ' + str(e)[:150])); m.goto(BASE + '/index.html'); m.wait_for_timeout(5000)
    m.evaluate(CAPTURE)
    ov1 = ctx.new_page(); ov1.on('pageerror', lambda e: errs.append('ov: ' + str(e)[:150])); ov1.goto(BASE + '/?p=1'); ov1.wait_for_timeout(3500); ov1.evaluate(SHOWN)
    ov2 = ctx.new_page(); ov2.goto(BASE + '/?p=1'); ov2.wait_for_timeout(3500)          # a second OBS page
    ev('youtube', 'YtSpeaker', 'superchat', 'สวัสดีครับ', amount=100, system_text='100 THB', extra={'detail': {'amount_display': '฿100.00'}})
    m.wait_for_timeout(5500)
    push_donation('คนใจดี', 150, 'สู้ๆ')
    m.wait_for_timeout(5500)
    ev('twitch', 'SmallBits', 'bits', 'Cheer50 น้อย', amount=50)
    m.wait_for_timeout(4500)
    ev('twitch', 'BigBits', 'bits', 'Cheer500 เชียร์!', amount=500)
    m.wait_for_timeout(5500)
    ev('twitch', 'SubNoTts', 'resub', 'ไม่ต้องอ่าน', extra={'detail': {'months': 3}})
    m.wait_for_timeout(4500)
    said = m.evaluate('window.__said'); shown = ov1.evaluate('window.__shown')
    for x in said: print('    said:', x['s'], '| vol', x['v'])
    S = [x['s'] for x in said]
    rec('Super Chat read with default sentence and spoken amount', 'YtSpeaker ส่ง Super Chat 100 บาท สวัสดีครับ' in S)
    rec('EasyDonate read with the custom sentence, volume 40%', any(x['s'] == 'มีผู้ใจดีโดเนทมา 150 บาท' and abs((x['v'] or 0) - 0.4) < 1e-6 for x in said))
    rec('bits under the read minimum not read, over it read (cheermote removed)', 'BigBits ส่ง 500 บิตส์ เชียร์!' in S and not any('SmallBits' in x for x in S))
    rec('alert with read-aloud off is not read', not any('SubNoTts' in x for x in S))
    rec('two OBS pages -> each alert read once', S.count('YtSpeaker ส่ง Super Chat 100 บาท สวัสดีครับ') == 1 and S.count('มีผู้ใจดีโดเนทมา 150 บาท') == 1)
    t_card = shown.get('YtSpeaker ส่ง Super Chat ฿100.00'); t_say = next((x['t'] for x in said if x['s'].startswith('YtSpeaker')), None)
    rec('read after the alert sound finished (card %s ms -> speech %s ms later)' % (round(t_card or 0), round((t_say or 0) - (t_card or 0))), t_card and t_say and (t_say - t_card) > 1000)
    # master TTS off -> nothing
    m.evaluate("window.__said = []; _masterTtsEnabled = false;")
    push_donation('ปิดเสียงอยู่', 200, 'x'); m.wait_for_timeout(5000)
    rec('master read-aloud off -> not read', m.evaluate('window.__said.length') == 0)
    m.evaluate("_masterTtsEnabled = true; window.__said = []; _customUserMuteTts['MutedGuy'] = true;")
    push_donation('MutedGuy', 300, 'x'); m.wait_for_timeout(5000)
    rec('viewer muted in User Manager -> not read', m.evaluate('window.__said.length') == 0)
    # banned words (chat setting, default word list and "skip"): the viewer's message is not read, the alert still is
    m.evaluate("window.__said = []")
    ev('youtube', 'Polite', 'superchat', 'ควย สวัสดี', amount=100, system_text='100 THB', extra={'detail': {'amount_display': '฿100.00'}}); m.wait_for_timeout(5000)
    bw = m.evaluate('window.__said.map(x => x.s)')
    rec('banned word in the message: alert read without the message %s' % bw, bw == ['Polite ส่ง Super Chat 100 บาท'])
    m.evaluate("window.__said = []")
    ev('youtube', 'ควยหนึ่ง', 'superchat', 'สวัสดี', amount=100, system_text='100 THB', extra={'detail': {'amount_display': '฿100.00'}}); m.wait_for_timeout(5000)
    bn = m.evaluate('window.__said.map(x => x.s)')
    rec('banned word in the name: read as ผู้ชม %s' % bn, bn == ['ผู้ชม ส่ง Super Chat 100 บาท สวัสดี'])
    # settings window: read-aloud card + preview
    st = ctx.new_page(); st.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150])); st.set_viewport_size({'width': 1360, 'height': 900})
    st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(3500)
    st.locator('.ast-item[data-key="easydonate:donation"]').click(); st.wait_for_timeout(500)
    card = st.locator('#astSettings .ast-card', has_text='อ่านออกเสียง')
    txt = card.inner_text()
    rec('typed sentence without {name}: warning shown', 'ข้อความนี้ไม่มี {name}' in txt and card.locator('.ast-warn-text').is_visible())
    rec('settings: read-aloud card with sentence, minimum, volume, preview', all(x in txt for x in ('ข้อความที่อ่าน', 'อ่านเมื่อยอดตั้งแต่', 'ความดังเสียงอ่าน', 'ตัวอย่างที่จะอ่าน: มีผู้ใจดีโดเนทมา 100 บาท')))
    m.evaluate('window.__said = []')
    card.get_by_text('ฟังตัวอย่างเสียงอ่าน').click(); m.wait_for_timeout(2500)
    rec('"listen" button reads the sample in the main window (%s)' % m.evaluate('window.__said.map(x => x.s)'), m.evaluate('window.__said.map(x => x.s)') == ['มีผู้ใจดีโดเนทมา 100 บาท'])
    st.locator('.ast-item[data-key="twitch:sub"]').click(); st.wait_for_timeout(400)
    rec('read-aloud is off by default (sub)', not st.locator('#astSettings .ast-card', has_text='อ่านออกเสียง').locator('input[type=checkbox]').first.is_checked())
    # ---- real queue order: chat line playing + chat waiting, then a Super Chat with sound arrives ----
    m2 = ctx.new_page(); m2.on('pageerror', lambda e: errs.append('main2: ' + str(e)[:150]))
    m.close(); m2.goto(BASE + '/index.html'); m2.wait_for_timeout(5000)
    m2.evaluate("""() => { window.__order = []; const T0 = performance.now();
      // every TTS clip "plays" for 900 ms; record what is read and when
      class FakeAudio extends EventTarget { constructor(u) { super(); this.src = u || ''; this.volume = 1; this.paused = true; this.currentTime = 0; this.duration = 0.9; }
        play() { this.paused = false; let t = ''; try { t = new URL(this.src, location.href).searchParams.get('text') || this.src; } catch (_) { t = this.src; }
          window.__order.push({ s: t, at: Math.round(performance.now() - T0) });
          setTimeout(() => { this.paused = true; this.dispatchEvent(new Event('ended')); this.onended && this.onended(); }, 900); return Promise.resolve(); }
        pause() { this.paused = true; } load() {} setAttribute() {} removeAttribute() {} }
      window.Audio = FakeAudio; window.HTMLAudioElement = FakeAudio; }""")
    cfg2 = api('/api/event-alerts/config'); cfg2['alerts']['youtube:superchat'].update(ttsOn=True, ttsText='ขอบคุณ {name} สำหรับ {amount}'); api('/api/event-alerts/config', cfg2)
    m2.evaluate("window.BP3EventAlert.reloadConfig()"); m2.wait_for_timeout(800)
    ev('twitch', 'Chatter1', 'message', 'แชทแรก'); m2.wait_for_timeout(400)
    ev('twitch', 'Chatter2', 'message', 'แชทสอง'); ev('twitch', 'Chatter3', 'message', 'แชทสาม')
    m2.wait_for_timeout(150)
    ev('youtube', 'Donor', 'superchat', '', amount=50, system_text='50 THB', extra={'detail': {'amount_display': '฿50.00'}})
    ev('twitch', 'Chatter4', 'message', 'แชทสี่')
    m2.wait_for_timeout(14000)
    order = m2.evaluate('window.__order'); print('    order:', [(o['s'][:30], o['at']) for o in order])
    names = [o['s'] for o in order]
    i_alert = next((i for i, t in enumerate(names) if 'Donor' in t), -1)
    rec('alert speech is read right after the alert sound, before waiting chat lines (%s)' % names, i_alert == 1 and any('แชทแรก' in t for t in names[:1]) and all(any(w in t for t in names[i_alert + 1:]) for w in ('แชทสอง', 'แชทสาม', 'แชทสี่')))
    first_end = order[0]['at'] + 900 if order else 0
    gap = order[i_alert]['at'] - first_end if i_alert > 0 else -1
    rec('no chat line started while the alert sound played (gap before the alert speech %s ms)' % gap, i_alert == 1 and gap > 300)
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
rec('no test viewer leaked into the real viewer list %s' % _leaked(), not _leaked())
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
