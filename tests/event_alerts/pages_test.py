"""Alert pages (v3.148): several alert sets, each alert widget uses one, a hidden OBS scene stays silent."""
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
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); from dialog_helper import auto_answer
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
launch_dev.save_layout({'activePageId': 'page-1', 'pages': [
    {'id': 'page-1', 'name': 'หน้า 1', 'widgets': [{'id': 'ea1', 'type': 'event_alert', 'title': 'แจ้งเตือนอีเวนต์', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080}]},
    {'id': 'page-2', 'name': 'หน้า 2', 'widgets': [{'id': 'ea2', 'type': 'event_alert', 'title': 'แจ้งเตือนอีเวนต์', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'alertPage': 'p2'}]}]})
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
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)

# ---- store ----
old = api('/api/event-alerts/config')
rec('an older settings file has one page and no extra pages', old.get('extraPages') == [] and old.get('mainName') == '')
cfg = json.loads(json.dumps(old))
for a in cfg['alerts'].values(): a.update(duration=2, title='หนึ่ง {name}', soundUrl='/assets/alerts/alert.mp3?one', ttsOn=True, ttsText='หน้าหนึ่ง {name}')
cfg['global']['gap'] = 0
p2 = json.loads(json.dumps(cfg['alerts']))
for a in p2.values(): a.update(title='สอง {name}', soundUrl='/assets/alerts/alert.mp3?two', ttsText='หน้าสอง {name}')
p2['twitch:follow']['enabled'] = False                     # page 2 leaves follows off, page 1 keeps them
cfg['extraPages'] = [{'id': 'p2', 'name': 'ช่วงพัก', 'alerts': p2}]
api('/api/event-alerts/config', cfg)
got = api('/api/event-alerts/config')
rec('page 2 is saved with its own name and settings', len(got['extraPages']) == 1 and got['extraPages'][0]['name'] == 'ช่วงพัก'
    and got['extraPages'][0]['alerts']['twitch:sub']['title'] == 'สอง {name}' and got['alerts']['twitch:sub']['title'] == 'หนึ่ง {name}')

n = [0]
def push(event='sub', platform='twitch', name='Viewer'):
    n[0] += 1; pid = 'pg-%d-%f' % (n[0], time.time())
    launch_dev.overlay_events.publish({'event': 'EVENT_ALERT', 'id': pid, 'client': 'test', 'payload': {'id': pid, 'event': event, 'platform': platform, 'username': name, 'months': 3}})
WATCH = """() => { window.__cards = []; new MutationObserver(() => document.querySelectorAll('.bp3ea-card').forEach(c => { if (c.__s) return; c.__s = 1;
  window.__cards.push(c.querySelector('.bp3ea-title').textContent); })).observe(document.body, { childList: true, subtree: true }); }"""
SOUNDS = "window.__sounds=[]; window.__starts=[]; const _A=window.Audio; window.Audio=function(u){window.__sounds.push(String(u)); const a=new _A(); a.play=()=>Promise.resolve(); setTimeout(()=>a.dispatchEvent(new Event('ended')),300); return a;};"
OBS = "window.obsstudio = { pluginVersion: 'test' };"   # what OBS gives a browser source page
CAPTURE = """() => { window.__said = [];
  window.processNextAudioTts = function () { while (_audioTtsQueue.length) { const it = _audioTtsQueue.shift(); window.__said.push(it.sentence); try { it.onDone && it.onDone(); } catch (_) {} } }; }"""
def obs_page(ctx, p):
    pg = ctx.new_page(); pg.add_init_script(SOUNDS + OBS); pg.on('pageerror', lambda e: errs.append('ov%d: %s' % (p, str(e)[:150])))
    pg.goto(BASE + '/?p=%d' % p); pg.wait_for_timeout(3500); pg.evaluate(WATCH); return pg
def on_air(pg, active):
    pg.evaluate("(a) => window.dispatchEvent(new CustomEvent('obsSourceActiveChanged', { detail: { active: a } }))", active)
def reset(*pgs):
    for pg in pgs: pg.evaluate("window.__cards = []; window.__sounds = []")
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge', args=['--autoplay-policy=no-user-gesture-required']); ctx = b.new_context(viewport={'width': 1500, 'height': 900})
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','true')}catch(e){}")
    m = ctx.new_page(); m.on('pageerror', lambda e: errs.append('main: ' + str(e)[:150])); m.goto(BASE + '/index.html'); m.wait_for_timeout(5000); m.evaluate(CAPTURE)
    ov1, ov2 = obs_page(ctx, 1), obs_page(ctx, 2)

    # both scenes on screen (two sources in one scene): each shows its own page, own sound
    push(name='Both'); ov1.wait_for_timeout(3500)
    c1, c2, s1, s2 = ov1.evaluate('window.__cards'), ov2.evaluate('window.__cards'), ov1.evaluate('window.__sounds'), ov2.evaluate('window.__sounds')
    print('   ', c1, c2, s1, s2)
    rec('overlay page 1 shows alert page 1 with its own sound only', c1 == ['หนึ่ง Both'] and len(s1) == 1 and s1[0].endswith('?one'))
    rec('overlay page 2 shows alert page 2 with its own sound only', c2 == ['สอง Both'] and len(s2) == 1 and s2[0].endswith('?two'))
    push(event='follow', name='Fol'); ov1.wait_for_timeout(3500)
    rec('an alert switched off on page 2 shows only on page 1 %s %s' % (ov1.evaluate('window.__cards'), ov2.evaluate('window.__cards')),
        ov1.evaluate('window.__cards')[-1] == 'หนึ่ง Fol' and ov2.evaluate('window.__cards') == ['สอง Both'])

    # the owner's case: scene 1 is not on screen, scene 2 is on air
    reset(ov1, ov2); m.evaluate('window.__said = []')
    on_air(ov1, False); on_air(ov2, True)
    push(name='SceneTwo'); ov2.wait_for_timeout(4500)
    print('   ', ov1.evaluate('window.__cards'), ov1.evaluate('window.__sounds'), ov2.evaluate('window.__cards'), ov2.evaluate('window.__sounds'), m.evaluate('window.__said'))
    rec('scene 1 off air: no card and no sound from it', ov1.evaluate('window.__cards') == [] and ov1.evaluate('window.__sounds') == [])
    rec('scene 2 on air: its alert and its own sound', ov2.evaluate('window.__cards') == ['สอง SceneTwo'] and ov2.evaluate('window.__sounds')[0].endswith('?two'))
    rec('read aloud once, in page 2 words %s' % m.evaluate('window.__said'), m.evaluate('window.__said') == ['หน้าสอง SceneTwo'])

    # switch scenes: now scene 1 on air
    reset(ov1, ov2); m.evaluate('window.__said = []')
    on_air(ov2, False); on_air(ov1, True)
    push(name='SceneOne'); ov1.wait_for_timeout(4500)
    rec('after switching scenes only scene 1 plays %s %s' % (ov1.evaluate('window.__cards'), ov2.evaluate('window.__sounds')),
        ov1.evaluate('window.__cards') == ['หนึ่ง SceneOne'] and ov2.evaluate('window.__cards') == [] and ov2.evaluate('window.__sounds') == [])
    rec('read aloud in page 1 words %s' % m.evaluate('window.__said'), m.evaluate('window.__said') == ['หน้าหนึ่ง SceneOne'])

    # a source OBS marks as not showing (hidden page) is silent even before any on-air message
    ov3 = obs_page(ctx, 2); reset(ov1)
    ov3.evaluate("Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' })")
    push(name='Hidden'); ov3.wait_for_timeout(3500)
    rec('a hidden OBS source plays nothing', ov3.evaluate('window.__cards') == [] and ov3.evaluate('window.__sounds') == [])
    ov3.close()
    # outside OBS (a normal browser tab) nothing changes
    ov4 = ctx.new_page(); ov4.add_init_script(SOUNDS); ov4.goto(BASE + '/?p=2'); ov4.wait_for_timeout(3500); ov4.evaluate(WATCH)
    push(name='Tab'); ov4.wait_for_timeout(3500)
    rec('a normal browser tab still plays', ov4.evaluate('window.__cards') == ['สอง Tab'])
    ov4.close()

    # ---- settings window: page tabs ----
    on_air(ov2, True); reset(ov1, ov2)
    st = m.context.new_page(); st.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150])); st.set_viewport_size({'width': 1360, 'height': 900})
    st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(3500)
    tabs = st.locator('#astPages [data-alert-page]').all_text_contents()
    rec('settings window shows the pages as tabs %s' % tabs, tabs == ['หน้า 1', 'ช่วงพัก'])
    st.locator('[data-alert-page=p2]').click(); st.wait_for_timeout(500)
    rec('page 2 tab shows page 2 settings', 'สอง' in st.locator('#astSettings').inner_html() and st.locator('#astPageDelete').count() == 1)
    st.locator('#astTest').click(); st.wait_for_timeout(3500)
    rec('test from page 2 plays only on widgets using page 2 %s %s' % (ov1.evaluate('window.__cards'), ov2.evaluate('window.__cards')),
        ov1.evaluate('window.__cards') == [] and len(ov2.evaluate('window.__cards')) == 1)
    st.locator('#astPageAdd').click(); st.wait_for_timeout(1500)
    got = api('/api/event-alerts/config')
    rec('add page copies the open page', len(got['extraPages']) == 2 and got['extraPages'][1]['alerts']['twitch:sub']['title'] == 'สอง {name}' and got['extraPages'][1]['name'] == 'หน้า 3')
    st.locator('#astPageRename').click(); st.wait_for_timeout(300)
    st.locator('.ast-page-name').fill('จบไลฟ์'); st.keyboard.press('Enter'); st.wait_for_timeout(1500)
    rec('rename the page', api('/api/event-alerts/config')['extraPages'][1]['name'] == 'จบไลฟ์')
    auto_answer(st, lambda m, k: True)
    st.locator('#astPageDelete').click(); st.wait_for_timeout(1500)
    got = api('/api/event-alerts/config')
    rec('delete the page, back to page 1', len(got['extraPages']) == 1 and st.locator('[data-alert-page=main].on').count() == 1)
    st.screenshot(path=os.path.join(OUT, 'alert_pages.png'))
    st.close()

    # ---- Composer: ask which page when adding ----
    m.evaluate("window.BP3EventAlert.reloadConfig()"); m.wait_for_timeout(500)
    # the owner's order: the Composer window is already open while there is only one alert page,
    # then a page is added in the alert settings window, then the alert widget is added in that same Composer window
    keep = api('/api/event-alerts/config'); one = json.loads(json.dumps(keep)); one['extraPages'] = []; api('/api/event-alerts/config', one)
    m.evaluate("window.BP3EventAlert.reloadConfig()"); m.wait_for_timeout(300)
    with m.expect_popup() as info: m.evaluate("openToolWindow('composer')")
    cp = info.value; cp.on('pageerror', lambda e: errs.append('composer: ' + str(e)[:150])); cp.wait_for_load_state('domcontentloaded'); cp.wait_for_timeout(3000)
    cp.evaluate("window.BP3EventAlert.reloadConfig()"); cp.wait_for_timeout(500)
    rec('Composer window opened with one alert page', len(cp.evaluate("window.BP3EventAlert.pages()")) == 1)
    oldw = [w for w in cp.evaluate("ComposerStudio.getActivePage().widgets") if w['type'] == 'event_alert'][0]
    cp.evaluate("(id) => ComposerStudio.openWidgetSettings(id)", oldw['id']); cp.wait_for_timeout(800)
    rec('one page: the alert widget panel has no page dropdown', cp.locator('#compAlertPage').count() == 0 and cp.locator('#btnCompOpenAlertStudio').count() == 1)
    st2 = ctx.new_page(); st2.on('pageerror', lambda e: errs.append('alerts2: ' + str(e)[:150])); st2.set_viewport_size({'width': 1360, 'height': 900})
    st2.goto(BASE + '/index.html?popout=alerts'); st2.wait_for_timeout(3000)
    st2.locator('#astPageAdd').click(); st2.wait_for_timeout(1500)
    st2.locator('#astPageRename').click(); st2.wait_for_timeout(300); st2.locator('.ast-page-name').fill('ช่วงพัก'); st2.keyboard.press('Enter'); st2.wait_for_timeout(1500)
    newid = api('/api/event-alerts/config')['extraPages'][0]['id']
    st2.close()
    cp.bring_to_front()
    cp.wait_for_timeout(1500)
    rec('the open alert widget panel shows the page dropdown by itself', cp.locator('#compAlertPage').count() == 1 and cp.locator('#compAlertPage option').all_text_contents() == ['หน้า 1', 'ช่วงพัก'])
    cp.evaluate("ComposerStudio.addWidget('event_alert')"); cp.wait_for_timeout(1500)
    rec('the open Composer asks right away, without reopening %s' % cp.locator('#composerAlertPagePick [data-pick-alert-page]').all_text_contents(),
        cp.locator('#composerAlertPagePick [data-pick-alert-page]').all_text_contents() == ['หน้า 1', 'ช่วงพัก'])
    vis = cp.locator('#composerAlertPagePick [data-pick-alert-page=%s]' % newid)
    rec('Composer window: the page question is visible on top', vis.count() == 1 and vis.is_visible() and cp.evaluate("(() => { const b = document.querySelector('#composerAlertPagePick [data-pick-alert-page]:nth-child(2)').getBoundingClientRect(); const top = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); return !!top && !!top.closest('#composerAlertPagePick'); })()"))
    vis.click(); cp.wait_for_timeout(800)
    nw = [w for w in cp.evaluate("ComposerStudio.getActivePage().widgets") if w['type'] == 'event_alert'][-1]
    rec('Composer window: a real click adds the widget on the new page', nw.get('alertPage') == newid)
    cp.evaluate("(id) => ComposerStudio.openWidgetSettings(id)", nw['id']); cp.wait_for_timeout(800)
    rec('its settings show the page dropdown on the new page', cp.locator('#compAlertPage').count() == 1 and cp.locator('#compAlertPage').input_value() == newid)
    cp.screenshot(path=os.path.join(OUT, 'alert_page_pick.png'))
    cp.close()
    api('/api/event-alerts/config', keep); m.evaluate("window.BP3EventAlert.reloadConfig()"); m.wait_for_timeout(500)
    m.evaluate("ComposerStudio.addWidget('event_alert')"); m.wait_for_timeout(1500)
    names = m.locator('#composerAlertPagePick [data-pick-alert-page]').all_text_contents()
    rec('adding an alert widget asks which page %s' % names, names == ['หน้า 1', 'ช่วงพัก'])
    m.evaluate("document.querySelector('#composerAlertPagePick [data-pick-alert-page=p2]').click()"); m.wait_for_timeout(800)
    ws = [w for w in m.evaluate("ComposerStudio.getActivePage().widgets") if w['type'] == 'event_alert']
    rec('the new widget uses the chosen page', ws[-1].get('alertPage') == 'p2')
    m.evaluate("(id) => ComposerStudio.openWidgetSettings(id)", ws[-1]['id']); m.wait_for_timeout(800)
    rec('widget settings show the page picker on the chosen page', m.locator('#compAlertPage').count() == 1 and m.locator('#compAlertPage').input_value() == 'p2')
    m.evaluate("(() => { const s = document.getElementById('compAlertPage'); s.value = ''; s.dispatchEvent(new Event('change')); })()"); m.wait_for_timeout(500)
    rec('changing the page in widget settings', [w for w in m.evaluate("ComposerStudio.getActivePage().widgets") if w['id'] == ws[-1]['id']][0].get('alertPage') == '')
    # one page only: no question
    c = api('/api/event-alerts/config'); c['extraPages'] = []; api('/api/event-alerts/config', c)
    m.evaluate("window.BP3EventAlert.reloadConfig()"); m.wait_for_timeout(300)
    before = len(m.evaluate("ComposerStudio.getActivePage().widgets"))
    m.evaluate("ComposerStudio.addWidget('event_alert')"); m.wait_for_timeout(1500)
    rec('with one page the widget is added without asking', m.locator('#composerAlertPagePick').count() == 0 and len(m.evaluate("ComposerStudio.getActivePage().widgets")) == before + 1)
    # a widget whose page was deleted falls back to page 1
    rec('a deleted page falls back to page 1', m.evaluate("window.BP3EventAlert.pageOf({ alertPage: 'p2' })") == '')
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
