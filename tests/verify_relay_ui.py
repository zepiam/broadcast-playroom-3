"""Relay UI in a test copy of the backend (BP3_TEST_ISOLATE=1: own data folder, never the owner's OBS).
Checks the far-left menu button, the off/on page, key handling, a real local stream (fake OBS -> BP3 -> fake
platform) driving the green menu badge and the card/live rows, and that relay notices stay in the app."""
import os, sys, threading, tempfile, time, json, subprocess, socket
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright

results = []
def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)

def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p

tmp = Path(tempfile.mkdtemp()); launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
check('relay data file is in the test folder', str(launch_dev.relay.path).startswith(str(launch_dev._BP3_TEST_DATA)))
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{srv.server_port}'
HELPER = str(ROOT / 'tests' / '_relay_av_helper.py')

with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1500, 'height': 900})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    m = ctx.new_page(); errors = []
    m.on('pageerror', lambda e: errors.append(str(e)))
    m.goto(base + '/index.html'); m.wait_for_timeout(5000)
    order = m.evaluate("Array.from(document.querySelectorAll('#railSortable .sortable-item')).map(e=>e.dataset.itemId)")
    check('relay button sits right above Overlay Composer', order[:2] == ['relay', 'composer'], str(order[:3]))
    with ctx.expect_page() as pi: m.click('#btnRailRelay')
    w = pi.value; w.on('pageerror', lambda e: errors.append('popout: ' + str(e))); w.wait_for_load_state('domcontentloaded')
    t0 = time.time()
    try: w.wait_for_selector('#relayBody .rl-gate', timeout=3000); shown = time.time() - t0
    except Exception: shown = 99
    check('relay page shows right away, no empty wait', shown < 1.2, f'{shown:.2f}s after the page loaded')
    w.wait_for_timeout(3000)
    check('relay opens in its own window', 'popout=relay' in w.url and w.is_visible('#win-relay'))
    check('asks whether to use relay; tools faded and not clickable when off',
          w.evaluate("document.getElementById('rlTools').classList.contains('rl-off') && getComputedStyle(document.getElementById('rlTools')).pointerEvents==='none'"))
    w.screenshot(path=str(OUT / 'relay_off.png'))
    w.click('.rl-gate .rl-switch'); w.wait_for_timeout(1500)
    check('switch on: tools usable', w.evaluate("!document.getElementById('rlTools').classList.contains('rl-off')"))
    check('backend is listening', launch_dev.relay.ingest is not None)
    check('how-to open the first time', w.evaluate("document.getElementById('rlHowto').open"))
    rows = w.evaluate("Array.from(document.querySelectorAll('.rl-target')).map(e=>e.dataset.id)")
    check('six platform rows', rows[:6] == ['twitch', 'youtube', 'kick', 'tiktok', 'mylive', 'soop'], str(rows))
    check('YouTube/MyLive/KICK: key only (URL hidden under Change URL)',
          w.evaluate("['youtube','mylive','kick'].every(id=>{const b=document.querySelector(`.rl-target[data-id=\"${id}\"]`);const u=b.querySelector('[data-f=url]');return u && u.closest('details') && !u.closest('details').open})"))
    check('TikTok/SOOP: URL and key fields', w.evaluate("['tiktok','soop'].every(id=>{const b=document.querySelector(`.rl-target[data-id=\"${id}\"]`);const u=b.querySelector('[data-f=url]');return u && !u.closest('details') && b.querySelector('[data-f=key]')})"))
    opts = w.evaluate("Array.from(document.querySelectorAll('.rl-target[data-id=twitch] [data-f=server] option')).map(o=>o.textContent)")
    check('Twitch server dropdown has Asia servers', any('Singapore' in o for o in opts) and any('Tokyo' in o for o in opts), str(opts[:4]))
    w.fill('.rl-target[data-id=mylive] [data-f=key]', 'live_secret_1234'); w.press('.rl-target[data-id=mylive] [data-f=key]', 'Enter'); w.wait_for_timeout(1200)
    pub = launch_dev.relay.public(); my = next(t for t in pub['targets'] if t['id'] == 'mylive')
    check('key saved, only last 4 shown to the page', my['has_key'] and my['key_tail'] == '1234' and 'live_secret' not in json.dumps(pub))
    check('saved file is not plain text', b'live_secret' not in launch_dev.relay.path.read_bytes() or launch_dev.relay.protect(b'x') != b'x')
    check('MyLive uses the fixed MyLive server', launch_dev.relay._urls_for('mylive', launch_dev.relay._target_cfg('mylive')) == ['rtmp://stream.mylive.in.th/live'])
    # hide a platform you don't use: it leaves the grid and waits as an icon beside "add Custom RTMP"
    w.click('.rl-target[data-id=soop] [data-act=hide]'); w.wait_for_timeout(1200)
    check('hidden platform leaves the grid', w.locator('.rl-target[data-id=soop]').count() == 0 and launch_dev.relay._target_cfg('soop').get('hidden') is True)
    check('hidden platform shows as an icon left of the add button',
          w.evaluate("(()=>{const b=document.querySelector('#rlHiddenTray [data-unhide=soop]');const add=document.getElementById('rlAddCustom');return !!b && !!b.querySelector('img.rl-pic') && b.getBoundingClientRect().right<=add.getBoundingClientRect().left})()"))
    w.locator('.rl-add-row').screenshot(path=str(OUT / 'relay_hidden_tray.png'))
    w.click('#rlHiddenTray [data-unhide=soop]'); w.wait_for_timeout(1200)
    check('clicking the icon brings the platform back', w.locator('.rl-target[data-id=soop]').count() == 1 and w.locator('#rlHiddenTray [data-unhide]').count() == 0)
    check('cards on this page have square corners', w.evaluate("['.rl-sec','.rl-target','.rl-tile'].every(q=>{const e=document.querySelector(q);return e && getComputedStyle(e).borderTopLeftRadius==='0px'})"))
    # custom RTMP -> local fake platform
    sinkp = free_port()
    w.click('#rlAddCustom'); w.wait_for_timeout(1200)
    cid = w.evaluate("Array.from(document.querySelectorAll('.rl-target')).map(e=>e.dataset.id).find(i=>i.startsWith('custom:'))")
    check('custom RTMP added', bool(cid))
    sel = f'.rl-target[data-id="{cid}"]'
    w.fill(sel + ' [data-f=url]', 'not a url'); w.press(sel + ' [data-f=url]', 'Tab'); w.wait_for_timeout(1000)
    check('bad URL refused with a message', w.locator('.rl-modal').count() == 1)
    w.click('.rl-modal .rl-btn'); w.wait_for_timeout(300)
    w.fill(sel + ' [data-f=url]', f'rtmp://127.0.0.1:{sinkp}/app'); w.press(sel + ' [data-f=url]', 'Tab'); w.wait_for_timeout(900)
    w.fill(sel + ' [data-f=key]', 'customkey'); w.press(sel + ' [data-f=key]', 'Enter'); w.wait_for_timeout(900)
    w.click(sel + ' .rl-switch'); w.wait_for_timeout(1200)
    w.screenshot(path=str(OUT / 'relay_on_setup.png'), full_page=False)
    sink = subprocess.Popen([sys.executable, HELPER, 'sink', str(sinkp), str(OUT / 'sink.json')]); time.sleep(1)
    tw = free_port()
    launch_dev.chat_bridge._statuses['twitch']['connected'] = True          # pretend Twitch chat is connected
    launch_dev.relay.save_settings({'targets': {'twitch': {'enabled': True, 'key': 'twkey', 'server': f'rtmp://127.0.0.1:{tw}/app'}}})
    sink_tw = subprocess.Popen([sys.executable, HELPER, 'sink', str(tw), str(OUT / 'sink_tw.json')]); time.sleep(1)
    pubp = subprocess.Popen([sys.executable, HELPER, 'publish', str(launch_dev.relay.ingest.port), '55'])
    w.wait_for_timeout(7000)
    rail = m.evaluate("(()=>{const b=document.getElementById('btnRailRelay');return {on:b.classList.contains('relay-on'),txt:b.innerText.replace(/\\s+/g,' '),border:getComputedStyle(b).borderTopColor}})()")
    check('menu button turns green with Relay On and the speed', rail['on'] and 'Relay On' in rail['txt'] and 'Mbps' in rail['txt'] and rail['border'] == 'rgb(34, 197, 94)', str(rail))
    r1 = m.evaluate("document.querySelector('#btnRailRelay .relay-rail-rate').textContent"); m.wait_for_timeout(3100)
    r2 = m.evaluate("document.querySelector('#btnRailRelay .relay-rail-rate').textContent")
    check('speed number keeps updating', r1 and r2 and float(r2) > 0, f'{r1} -> {r2}')
    check('live status lists the custom target as live', w.evaluate("!!document.querySelector('#rlLive .rl-live-row.st-live')"))
    lay = w.evaluate("""(()=>{const tools=document.getElementById('rlTools');const tiles=Array.from(document.querySelectorAll('#rlLive .rl-strip .rl-tile')).map(t=>t.innerText.replace(/\\s+/g,' '));
      const grid=getComputedStyle(document.getElementById('rlTargets')).gridTemplateColumns.split(' ').length;
      return {first:tools.firstElementChild.id, tiles, gate:document.querySelector('.rl-gate').innerText.trim(), steps:document.querySelectorAll('.rl-step').length,
        h3:Array.from(document.querySelectorAll('#rlTools h3')).map(h=>h.innerText.trim()), grid,
        rowIcons:Array.from(document.querySelectorAll('#rlLive .rl-live-row')).every(r=>r.querySelector('.rl-pic')),
        cardIcons:Array.from(document.querySelectorAll('.rl-target')).every(c=>c.querySelector('.rl-target-head .rl-pic')),
        logosLoaded:Array.from(document.querySelectorAll('.rl-target img.rl-pic')).filter(i=>i.complete&&i.naturalWidth>0).length,
        url:(document.getElementById('rlIngestUrl')||{}).textContent||'', help:(document.querySelector('.rl-obs-help')||{}).textContent||''}})()""")
    check('status strip is at the very top', lay['first'] == 'rlLive' and len(lay['tiles']) == 7, str(lay['tiles']))
    check('strip says the OBS signal is received', any('ได้รับแล้ว' in t and 'สัญญาณจาก OBS' in t for t in lay['tiles']), str(lay['tiles']))
    check('strip shows the resolution OBS sends', any(t.startswith('360p30') for t in lay['tiles']), str(lay['tiles']))
    check('on/off header is the title, its ? button and the switch only', lay['gate'].split() == ['ยิงสตรีมพร้อมกันหลายเว็บไซต์', '?'], lay['gate'])
    check('plain section headings, no step numbers', lay['steps'] == 0 and lay['h3'] == ['การเชื่อมต่อ OBS', 'เมื่อกดเริ่มสตรีมใน OBS', 'ปลายทางการถ่ายทอดสด', 'ทดสอบความเร็วอินเทอร์เน็ต'], str(lay['h3']))
    check('platform boxes sit in a grid, not full width', lay['grid'] >= 2, str(lay['grid']))
    check('platform icon before every name', lay['rowIcons'] and lay['cardIcons'] and lay['logosLoaded'] == 6, str(lay))
    check('OBS server URL to copy, with where to paste it', lay['url'].startswith('rtmp://127.0.0.1:') and 'Settings › Stream › Service: Custom' in lay['help'] and 'Server' in lay['help'])
    w.set_viewport_size({'width': 880, 'height': 1500}); w.wait_for_timeout(1700)
    tw_box = w.evaluate("(()=>{const b=document.querySelector('.rl-target[data-id=twitch]');return {on:b.querySelector('[data-f=enabled]').checked,ph:b.querySelector('[data-f=key]').placeholder,h:b.getBoundingClientRect().height,sel:b.querySelector('select').getBoundingClientRect().height}})()")
    check('platform boxes follow changes after a switch was clicked', tw_box['on'] and tw_box['ph'].endswith('wkey'), str(tw_box))
    check('dropdowns are compact', tw_box['sel'] <= 32, str(tw_box))
    w.evaluate("document.getElementById('relayBody').scrollTop=0")
    w.screenshot(path=str(OUT / 'relay_live.png'))
    w.set_viewport_size({'width': 880, 'height': 860})
    m.locator('#btnRailRelay').screenshot(path=str(OUT / 'relay_rail_badge.png'))
    card = m.evaluate("(()=>{const btn=Array.from(document.querySelectorAll('[id=btn-plat-twitch]')).find(b=>b.offsetParent);const c=btn.closest('.plat-card');const r=c.querySelector('.plat-relay-row');if(!r)return null;const info=c.querySelector('.plat-stream-info');const ctl=btn.closest('.plat-controls-row');return {txt:r.innerText,afterTitle:!!(info.compareDocumentPosition(r)&Node.DOCUMENT_POSITION_FOLLOWING),beforeControls:r.nextElementSibling===ctl,cls:c.className}})()")
    check('Twitch card shows the live row', card and 'กำลังถ่ายทอด' in card['txt'] and 'Mbps' in card['txt'], str(card))
    check('live row sits under the title row, above the buttons', card and card['afterTitle'] and card['beforeControls'])
    check('Twitch card gets the green frame', card and 'plat-card-relay-live' in card['cls'])
    m.evaluate("document.getElementById('stream-info-twitch').style.display='flex'")
    m.locator('#btn-plat-twitch:visible').locator('xpath=ancestor::div[contains(@class,"plat-card")][1]').screenshot(path=str(OUT / 'relay_card.png'))
    m.evaluate("window.togglePlatformConnect('twitch','Twitch')"); m.wait_for_timeout(400)
    btns = m.evaluate("Array.from(document.querySelectorAll('.rl-modal .rl-btn')).map(b=>b.textContent)")
    check('disconnecting chat while live asks first (3 choices)', btns == ['ตัดแชทอย่างเดียว ถ่ายทอดสดต่อ', 'ตัดแชทและหยุดยิงสตรีมไปที่ Twitch', 'ยกเลิก'], str(btns))
    m.locator('.rl-modal').screenshot(path=str(OUT / 'relay_disconnect_modal.png'))
    m.click('.rl-modal .rl-btn >> text=ยกเลิก'); m.wait_for_timeout(1600)
    check('cancel keeps Twitch live', launch_dev.relay.pushers.get('twitch') and launch_dev.relay.pushers['twitch'].state == 'live')
    # notice: in-app chat only
    launch_dev.chat_bridge.add_local_notice('Twitch: หลุดการเชื่อมต่อ กำลังต่อใหม่', 'error', 'twitch')
    w.wait_for_timeout(2500)
    check('notice shown in the app chat', m.evaluate("!!document.querySelector('#chatList .relay-notice.lv-error')"))
    chat_payloads = json.dumps([i.get('payload') for i in launch_dev.overlay_events.chat], ensure_ascii=False)
    check('notice never reaches the overlay', 'หลุดการเชื่อมต่อ' not in chat_payloads)
    check('notice not counted as a comment', launch_dev.chat_bridge.comment_count() == 0)
    m.locator('#chatList').screenshot(path=str(OUT / 'relay_notice.png'))
    # quitting while live asks first
    m.evaluate("window.requestAppExit()"); m.wait_for_timeout(400)
    check('quit while live shows the relay warning', m.locator('.rl-modal h4').first.inner_text() == 'กำลังถ่ายทอดสดผ่าน BP3')
    m.click('.rl-modal .rl-btn.rl-primary'); m.wait_for_timeout(300)
    check('"Don\'t close" keeps the app', m.locator('.rl-modal').count() == 0 and not m.evaluate("window._isAppShuttingDown===true"))
    w.click('.rl-target[data-id=twitch] [data-act=hide]'); w.wait_for_timeout(400)
    check('a live platform cannot be hidden', w.locator('.rl-modal').count() == 1 and w.locator('.rl-target[data-id=twitch]').count() == 1)
    w.click('.rl-modal .rl-btn'); w.wait_for_timeout(300)
    check('no start or stop-all button: OBS does that', w.locator('#rlStartAll, #rlStopAll').count() == 0)
    # stop one destination from its row: asks first, Esc / outside click cancel
    w.click('#rlLive [data-stop="twitch"]'); w.wait_for_timeout(300)
    sb = w.evaluate("Array.from(document.querySelectorAll('.rl-modal .rl-btn')).map(b=>b.textContent)")
    check('row stop asks first, cancel first', sb == ['ยกเลิก', 'หยุดยิงสตรีม'] and w.evaluate("document.activeElement.textContent") == 'ยกเลิก', str(sb))
    check('stop modal names the platform', w.locator('.rl-modal h4').inner_text() == 'หยุดยิงสตรีมไปที่ Twitch?')
    w.locator('.rl-modal').screenshot(path=str(OUT / 'relay_stop_modal.png'))
    w.keyboard.press('Escape'); w.wait_for_timeout(300)
    check('Esc cancels, Twitch still live', w.locator('.rl-modal').count() == 0 and launch_dev.relay.pushers.get('twitch') is not None)
    w.click('#rlLive [data-stop="twitch"]'); w.wait_for_timeout(300); w.mouse.click(5, 5); w.wait_for_timeout(300)
    check('clicking outside cancels', w.locator('.rl-modal').count() == 0 and launch_dev.relay.pushers.get('twitch') is not None)
    w.click('#rlLive [data-stop="twitch"]'); w.wait_for_timeout(300); w.click('.rl-modal .rl-danger-solid'); w.wait_for_timeout(2500)
    check('confirm stops only Twitch', launch_dev.relay.pushers.get('twitch') is None and any(k.startswith('custom:') for k in launch_dev.relay.pushers))
    check('stopped row offers resume', w.locator('#rlLive [data-start="twitch"]').count() == 1)
    w.click('#rlLive [data-start="twitch"]'); w.wait_for_timeout(2500)
    check('resume starts Twitch again', launch_dev.relay.pushers.get('twitch') is not None)
    pubp.wait(90); sink.wait(30); sink_tw.wait(30); w.wait_for_timeout(3000)
    sres = json.loads((OUT / 'sink.json').read_text())
    check('fake platform decoded the picture', sres.get('decoded', 0) > 200 and sres.get('first_key') is True, str(sres))
    check('menu badge back to normal after OBS stops', m.evaluate("!document.getElementById('btnRailRelay').classList.contains('relay-on')"))
    # English
    m.evaluate("window.BP3I18n && window.BP3I18n.setLang ? window.BP3I18n.setLang('en') : null")
    check('no page errors', not errors, '; '.join(errors[:3]))
    b.close()
launch_dev.relay.shutdown(); srv.shutdown()
print(f'\n{sum(results)}/{len(results)} passed', flush=True)
os._exit(0 if all(results) else 1)
