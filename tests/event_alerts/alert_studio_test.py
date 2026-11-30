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
# fast alerts for testing
cfg = api('/api/event-alerts/config')
for k, a in cfg['alerts'].items(): a['duration'] = 2
cfg['global']['gap'] = 0
cfg['alerts']['twitch:sub'].update(x=100, y=700, w=900, h=240, fontSize=44, subtitleSize=30, messageSize=20, textAnim='shake', animTarget='title', exitAnim='slide-up', duration=4)
cfg['alerts']['youtube:superchat'].update(mediaUrl=BASE + '/assets/bp-full-icon.png', layout='right', highlightColor='#ffcc00')
cfg['alerts']['kick:bits'].update(minAmount=50)
cfg['alerts']['twitch:raid']['enabled'] = False
api('/api/event-alerts/config', cfg)
chat_bridge.clear_messages(); n = [0]
def ev(plat, author, event, text='', **kw):
    n[0] += 1; extra = kw.pop('extra', {}); extra['source_id'] = 'as%d' % n[0]
    chat_bridge._on_message(plat, ChatMessage(platform=plat, author=author, text=text, event=event, extra=extra, **kw))
COLLECT = """() => { window.__alerts = []; const seen = new WeakSet(); if (window.__eaObs) window.__eaObs.disconnect();
  (window.__eaObs = new MutationObserver(() => { document.querySelectorAll('.bp3ea-box').forEach(b => { if (seen.has(b)) return; seen.add(b); const c = b.querySelector('.bp3ea-card');
    window.__alerts.push({ title: c.querySelector('.bp3ea-title').textContent, sub: (c.querySelector('.bp3ea-subtitle') || {}).textContent || '',
      msg: (c.querySelector('.bp3ea-msg') || {}).textContent || '', left: b.style.left, top: b.style.top, layout: c.className,
      img: !!c.querySelector('.bp3ea-media img'), tfs: getComputedStyle(c.querySelector('.bp3ea-title')).fontSize, sfs: c.querySelector('.bp3ea-subtitle') ? getComputedStyle(c.querySelector('.bp3ea-subtitle')).fontSize : '', mfs: c.querySelector('.bp3ea-msg') ? getComputedStyle(c.querySelector('.bp3ea-msg')).fontSize : '', tcls: c.querySelector('.bp3ea-title').className, tanim: getComputedStyle(c.querySelector('.bp3ea-title')).animationName, titer: getComputedStyle(c.querySelector('.bp3ea-title')).animationIterationCount, hl: (c.querySelector('.bp3ea-hl') || {style:{}}).style.color, chars: c.querySelectorAll('.bp3ea-ch').length }); }); })
  ).observe(document.body, { childList: true, subtree: true }); window.__outs = window.__outs || new Set(); if (!window.__outObs) { window.__outObs = new MutationObserver(ms => ms.forEach(m => { const c = m.target.className || ''; if (typeof c === 'string') (c.match(/bp3ea-out-[a-z-]+/g) || []).forEach(x => window.__outs.add(x)); })); window.__outObs.observe(document.body, { attributes: true, subtree: true, attributeFilter: ['class'] }); } }"""
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge')
    ctx = b.new_context(viewport={'width': 1600, 'height': 900}); errs = []
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false');localStorage.setItem('bp3_auto_popout_windows','false')}catch(e){}")
    main = ctx.new_page(); main.on('pageerror', lambda e: errs.append('main: ' + str(e)[:150]))
    main.goto(BASE + '/index.html'); main.wait_for_timeout(5000)
    ov = ctx.new_page(); ov.on('pageerror', lambda e: errs.append('overlay: ' + str(e)[:150]))
    ov.goto(BASE + '/?p=1'); ov.wait_for_timeout(4000); ov.evaluate(COLLECT)
    rec('overlay: blank layer present & empty', ov.evaluate("(() => { const e = document.getElementById('widget-event-alert-ea1'); return !!e && e.children.length === 0; })()"))
    ev('twitch', 'SubFan', 'resub', 'ขอบคุณครับ', extra={'detail': {'months': 6}})
    ev('twitch', 'NewSub', 'sub', '', extra={'detail': {'months': 1}})
    ev('twitch', 'BitsGuy', 'bits', 'Cheer500 เชียร์!', amount=500)
    ev('twitch', 'Raider', 'raid', amount=42, extra={'detail': {'viewers': 42}})
    ev('youtube', 'YTFan', 'superchat', 'สวัสดี :_wah: ครับ', amount=100, system_text='100 THB', extra={'detail': {'amount_display': '฿100.00'}})
    ev('youtube', 'Member', 'membership', '', extra={'detail': {'months': 24}})
    ev('kick', 'SmallKick', 'bits', '', amount=10)
    ev('kick', 'BigKick', 'bits', 'สู้ๆ', amount=100)
    for i in range(4): ev('kick', 'KickGifter', 'subgift', '🎁 มอบ KICK Sub', extra={'detail': {'is_gifter': True, 'count': 1}})
    ov.wait_for_timeout(30000)   # 7 alerts x (0.6 s start signal + 2 s + exit)
    al = ov.evaluate('window.__alerts')
    for a in al: print('   ', a['title'], '|', a['sub'], '|', a['msg'], '|', a['left'], a['top'], '| img', a['img'], a['hl'], 'chars', a['chars'])
    T = [a['title'] for a in al]
    rec('7 alerts (raid disabled, small KICKs under minimum)', len(al) == 7)
    rec('twitch sub at its own position (100,700) with 6-month subtitle', any(a['title'] == 'SubFan สมัครสมาชิก' and a['left'] == '100px' and a['top'] == '700px' and a['sub'] == 'ครบ 6 เดือน' for a in al))
    sf = next(a for a in al if a['title'] == 'SubFan สมัครสมาชิก')
    rec('separate sizes per line (title 44 / subtitle 30 / message 20) got %s %s %s' % (sf['tfs'], sf['sfs'], sf['mfs']), (sf['tfs'], sf['sfs'], sf['mfs']) == ('44px', '30px', '20px'))
    rec('hold animation shake on the whole title, finite (%s x%s)' % (sf['tanim'], sf['titer']), 'bp3ea-ta-shake' in sf['tcls'] and sf['tanim'] == 'bp3ea-shake' and sf['titer'] not in ('infinite', '') and float(sf['titer']) >= 1)
    rec('exit animation slide-up used, default fade for others %s' % ov.evaluate('Array.from(window.__outs)'), set(ov.evaluate('Array.from(window.__outs)')) >= {'bp3ea-out-slide-up', 'bp3ea-out-fade'})
    rec('first-month sub hides the month line', any(a['title'] == 'NewSub สมัครสมาชิก' and a['sub'] == '' for a in al))
    rec('bits text + cheermote stripped', any(a['title'] == 'BitsGuy เชียร์ 500 Bits' and a['msg'] == 'เชียร์!' for a in al))
    rec('superchat: amount, image, right layout, custom highlight, emoji code stripped', any(a['title'] == 'YTFan ส่ง Super Chat ฿100.00' and a['img'] and 'bp3ea-l-right' in a['layout'] and a['hl'] in ('rgb(255, 204, 0)', '#ffcc00') and a['msg'] == 'สวัสดี ครับ' for a in al))
    rec('youtube member with months', any(a['title'] == 'Member เป็นสมาชิก' and a['sub'] == 'ครบ 24 เดือน' for a in al))
    rec('kick KICKs over minimum shows, under minimum skipped', 'BigKick ส่ง 100 KICKs' in T and not any('SmallKick' in t for t in T))
    rec('4 kick gift notices -> one alert of 4, no system text', T.count('KickGifter ส่งซับเป็นของขวัญ 4 ซับ') == 1 and all(a['msg'] == '' for a in al if 'ของขวัญ' in a['title']))
    rec('raid disabled -> no alert', not any('Raider' in t for t in T))
    rec('wave animation splits Thai text into grapheme spans', any(a['chars'] > 0 for a in al))
    rec('overlay idle again', ov.evaluate("document.getElementById('widget-event-alert-ea1').children.length === 0"))
    # ---- alert settings window (popout) ----
    st = ctx.new_page(); st.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150]))
    st.set_viewport_size({'width': 1360, 'height': 860})
    st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(4000)
    rec('settings window: 16 events in 6 groups', st.locator('.ast-item').count() == 16 and st.locator('.ast-plat').count() == 6)
    st.screenshot(path=os.path.join(OUT, 'alert_studio.png'))
    st.locator('.ast-item[data-key="kick:sub"]').click(); st.wait_for_timeout(300)
    labels = st.locator('#astSettings .ast-row > label').all_text_contents()
    rec('settings: 3 text sizes + enter/hold/exit animation + 2 separate volumes %s' % labels, all(x in labels for x in ('ขนาดข้อความหลัก', 'ขนาดบรรทัดรอง', 'ขนาดข้อความผู้ชม', 'ตอนเข้ามา', 'ระหว่างแสดง', 'ใช้กับ', 'ตอนออก')) and st.get_by_text('เสียงตอนแจ้งเตือนเข้ามา').count() == 1 and st.get_by_text('เสียงของวิดีโอ').count() == 1)
    rec('only the selected alert has a box on the canvas', st.locator('.ast-stage .ast-box').count() == 1)
    rec('select kick:sub -> header + selected box', st.locator('#astSelTitle').text_content() == 'Kick · ซับ' and st.locator('.ast-box.sel').get_attribute('data-key') == 'kick:sub')
    box = st.locator('.ast-box.sel').bounding_box()
    sc = st.evaluate("parseFloat(document.querySelector('.ast-stage').style.transform.replace('scale(',''))")
    st.mouse.move(box['x'] + 60, box['y'] + 40); st.mouse.down(); st.mouse.move(box['x'] + 60 + 200 * sc, box['y'] + 40 + 300 * sc, steps=8); st.mouse.up(); st.wait_for_timeout(1500)
    saved = api('/api/event-alerts/config')['alerts']['kick:sub']
    rec('drag moves the box and autosaves (x=680,y=360) got %s,%s' % (saved['x'], saved['y']), saved['x'] == 680 and saved['y'] == 360)
    h = st.locator('.ast-box.sel .ast-handle').bounding_box()
    st.mouse.move(h['x'] + 5, h['y'] + 5); st.mouse.down(); st.mouse.move(h['x'] + 5 + 100 * sc, h['y'] + 5 + 50 * sc, steps=6); st.mouse.up(); st.wait_for_timeout(1500)
    saved = api('/api/event-alerts/config')['alerts']['kick:sub']
    rec('resize handle grows the box (1060x270) got %sx%s' % (saved['w'], saved['h']), saved['w'] == 1060 and saved['h'] == 270)
    title_in = st.locator('#astSettings input.ast-in[type=text]').first
    title_in.fill('{name} มาซับแล้ว!'); st.wait_for_timeout(1500)
    rec('title edit updates preview + saves', st.locator('.ast-box.sel .bp3ea-title').text_content().endswith('มาซับแล้ว!') and api('/api/event-alerts/config')['alerts']['kick:sub']['title'] == '{name} มาซับแล้ว!')
    st.locator('#astSettings .ast-row', has_text='การจัดวาง').locator('select').select_option('top'); st.wait_for_timeout(1200)
    rec('layout change -> preview uses top layout', st.locator('.ast-box.sel .bp3ea-card.bp3ea-l-top').count() == 1)
    ov.evaluate(COLLECT)
    st.locator('#astTest').click(); st.wait_for_timeout(1500)
    got = ov.evaluate('window.__alerts')
    rec('test button -> OBS overlay shows the edited alert at the new place %s' % got, len(got) == 1 and got[0]['title'].endswith('มาซับแล้ว!') and got[0]['left'] == '680px' and got[0]['top'] == '360px' and 'bp3ea-l-top' in got[0]['layout'])
    ov.wait_for_timeout(3500)
    st.get_by_text('ใช้รูปแบบนี้กับทุกอีเวนต์').click(); st.wait_for_timeout(1500)
    c2 = api('/api/event-alerts/config')['alerts']
    rec('apply-to-all copies layout but keeps other positions/text', c2['twitch:bits']['layout'] == 'top' and c2['twitch:bits']['title'] == '' and c2['twitch:sub']['x'] == 100)
    st.locator('.ast-item[data-key="twitch:bits"] input[type=checkbox]').uncheck(); st.wait_for_timeout(1500)
    rec('list checkbox disables the event', api('/api/event-alerts/config')['alerts']['twitch:bits']['enabled'] is False and st.locator('.ast-item.off[data-key="twitch:bits"]').count() == 1)
    ov.evaluate(COLLECT); ev('twitch', 'BitsAfterOff', 'bits', '', amount=100); ov.wait_for_timeout(4000)
    rec('overlay picks up the change without reload (bits now off)', ov.evaluate('window.__alerts.length') == 0)
    st.screenshot(path=os.path.join(OUT, 'alert_studio_after.png'))
    # ---- composer blank layer ----
    comp = ctx.new_page(); comp.on('pageerror', lambda e: errs.append('composer: ' + str(e)[:150]))
    comp.goto(BASE + '/index.html?popout=composer'); comp.wait_for_timeout(5000)
    comp.evaluate("window.BP3EventAlert.test('youtube:superchat')"); comp.wait_for_timeout(1200)
    rec('composer canvas shows a test alert inside the blank layer', comp.locator('#composerCanvasStage .bp3ea-box').count() == 1)
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED')
os._exit(0)
