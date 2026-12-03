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
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
def post(path, body, origin=None):
    h = {'Content-Type': 'application/json'}
    if origin: h['Origin'] = origin
    try:
        r = urllib.request.urlopen(urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers=h)); return r.status
    except urllib.error.HTTPError as e:
        return e.code
import urllib.error
cfg = api('/api/event-alerts/config')
for path, body in [('/api/event-alerts/config', cfg), ('/api/easydonate/disconnect', {}), ('/api/streamlabs/disconnect', {}), ('/api/streamlabs/login', {})]:
    rec('web page from another site is refused on %s' % path, post(path, body, 'https://evil.example') == 403)
rec('the app itself (127.0.0.1 origin) may save settings', post('/api/event-alerts/config', cfg, BASE) == 200)
import updater, inspect
src = inspect.getsource(updater)
rec('updater backs up event_alerts.json + connection files (both lists)', src.count("'event_alerts.json', 'easydonate_alerts.dat', 'streamlabs_alerts.dat', 'hiwdo_alerts.dat', 'hiwdo_seen.json'") == 2)
import streamlabs_oauth, socket as _s
blocker = _s.socket();
try:
    blocker.bind(('127.0.0.1', streamlabs_oauth.REDIRECT_PORT)); blocker.listen(1)
    os.environ['BP3_STREAMLABS_CLIENT_ID'] = os.environ.get('BP3_STREAMLABS_CLIENT_ID') or 'x'
    streamlabs_oauth.AUTH_URL = 'http://127.0.0.1:9/authorize'; streamlabs_oauth.TOKEN_URL = 'http://127.0.0.1:9/t'; streamlabs_oauth.SOCKET_TOKEN_URL = 'http://127.0.0.1:9/s'
    try:
        streamlabs_oauth.login(timeout=1, open_browser=lambda u: None); msg = 'no error'
    except Exception as e:
        msg = str(e)
    rec('busy login port -> clear Thai message (%s)' % msg[:60], 'พอร์ต' in msg and str(streamlabs_oauth.REDIRECT_PORT) in msg)
finally:
    blocker.close()
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1500, 'height': 900}); errs = []
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    st = ctx.new_page(); st.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150])); st.set_viewport_size({'width': 1360, 'height': 860})
    st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(3500)
    rec('no warning while a page has the alert widget', st.locator('#astNoWidget').is_hidden())
    launch_dev.save_layout({'activePageId': 'page-1', 'pages': [{'id': 'page-1', 'name': 'หน้า 1', 'widgets': []}]})
    st.reload(); st.wait_for_timeout(3500)
    rec('warning shown when no page has the alert widget', st.locator('#astNoWidget').is_visible())
    st.locator('#astTest').click(); st.wait_for_timeout(900); tt = st.locator('#astToast'); shown = lambda: 'show' in (tt.get_attribute('class') or '').split()
    rec('test press with no alert widget: toast says add the alert widget first (%s)' % tt.text_content()[:50],
        shown() and 'Overlay Composer ก่อน' in tt.text_content() and 'warn' in (tt.get_attribute('class') or ''))
    launch_dev.save_layout({'activePageId': 'page-1', 'pages': [{'id': 'page-1', 'name': 'หน้า 1', 'widgets': [{'id': 'ea1', 'type': 'event_alert', 'title': 'x', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080}]}]})
    st.evaluate("window.dispatchEvent(new Event('focus'))"); st.wait_for_timeout(1200)
    rec('warning goes away by itself after the widget is saved (no reopen)', st.locator('#astNoWidget').is_hidden())
    st.wait_for_timeout(4000); st.locator('#astTestAll').click(); st.wait_for_timeout(900)
    rec('test press with the widget: toast says check OBS (%s)' % tt.text_content(),
        shown() and tt.text_content() == 'ส่งแจ้งเตือนทดสอบแล้ว ตรวจผลที่ OBS Overlay' and 'warn' not in (tt.get_attribute('class') or ''))
    st.wait_for_timeout(3000)
    rec('toast still up after 3 s, countdown line shrinking', shown() and 0 < st.evaluate("document.querySelector('.ast-toast-bar').getBoundingClientRect().width") < st.evaluate("document.getElementById('astToast').getBoundingClientRect().width"))
    tt.click(); st.wait_for_timeout(400)
    rec('click closes the toast at once', not shown())
    rec('toast sits above the bottom buttons, covers none of them', st.evaluate("""(() => { const t = document.getElementById('astToast').getBoundingClientRect();
        return [...document.querySelectorAll('button')].filter(b => b.offsetParent).every(b => { const r = b.getBoundingClientRect(); return r.bottom <= t.top || r.top >= t.bottom || r.right <= t.left || r.left >= t.right; }); })()"""))
    st.wait_for_function("!document.querySelector('#astTest').disabled", timeout=30000); st.locator('#astTest').click(); st.wait_for_timeout(10800)
    rec('toast closes by itself after 10 s', not shown())
    # card styles: picking one saves it and the preview card wears it; the server rejects unknown names
    pager_btns = lambda: st.evaluate("[...document.querySelectorAll('.ast-theme-pager > *')].map(b => b.dataset.themePage || b.textContent).join(' ')")
    rec('theme grid shows 6 tiles on page 1 of 11, pager shows 1 2 … 11 (%s), no-frame selected by default' % pager_btns(), st.locator('.ast-theme').count() == 6 and pager_btns() == 'prev 0 1 … 10 next'
        and st.evaluate("(() => { const p = document.querySelector('.ast-theme-pager'); return p.scrollWidth <= p.clientWidth + 1 && p.getBoundingClientRect().height < 32; })()")
        and st.locator('.ast-theme.on').get_attribute('data-theme') == 'none' and st.locator('[data-theme-page="prev"]').is_disabled())
    # paging keeps the settings column where it is
    box_top = lambda: st.evaluate("document.querySelector('#astSettings').scrollTop")
    st.evaluate("(() => { const b = document.querySelector('#astSettings'), g = document.querySelector('.ast-themes'); b.scrollTop = g.offsetTop - 60; })()"); st.wait_for_timeout(200)
    t0 = box_top(); h0 = st.evaluate("document.querySelector('.ast-themes').getBoundingClientRect().top")
    st.locator('[data-theme-page="next"]').click(); st.wait_for_timeout(300)
    st.locator('[data-theme-page="2"]').click(); st.wait_for_timeout(300)
    names = st.evaluate("[...document.querySelectorAll('.ast-theme')].map(t => t.dataset.theme).join(',')")
    rec('page 3 shows themes 13-18 (%s)' % names, names == 'minimal,pastel,sakura,candy,bubble,comic' and not st.locator('[data-theme-page="next"]').is_disabled())
    rec('page 3: pager shows 1 2 3 4 … 11 (%s)' % pager_btns(), pager_btns() == 'prev 0 1 2 3 … 10 next')
    st.locator('[data-theme-page="10"]').click(); st.wait_for_timeout(300)
    names = st.evaluate("[...document.querySelectorAll('.ast-theme')].map(t => t.dataset.theme).join(',')")
    rec('page 11 shows the last 6 themes, next is disabled, pager 1 … 10 11 (%s; %s)' % (names, pager_btns()), names == 'newspaper,photo,sticker,denim,graffiti,ticket' and st.locator('[data-theme-page="next"]').is_disabled() and pager_btns() == 'prev 0 … 9 10 next')
    rec('changing pages does not scroll the settings (%s -> %s)' % (t0, box_top()), t0 > 0 and box_top() == t0
        and abs(st.evaluate("document.querySelector('.ast-themes').getBoundingClientRect().top") - h0) < 1)
    st.locator('[data-theme-page="0"]').click(); st.wait_for_timeout(300)
    seen = []
    for _ in range(11):
        seen += st.evaluate("[...document.querySelectorAll('.ast-theme')].map(t => t.dataset.theme)")
        if st.locator('[data-theme-page="next"]').is_disabled(): break
        st.locator('[data-theme-page="next"]').click(); st.wait_for_timeout(150)
    rec('next walks all 11 pages: 66 themes, none twice (%d)' % len(seen), len(seen) == 66 and len(set(seen)) == 66 and seen == st.evaluate("BP3EventAlert.CARD_STYLES"))
    rec('the settings column still has not moved after walking every page', box_top() == t0)
    st.locator('[data-theme-page="0"]').click(); st.wait_for_timeout(300)
    rec('theme tiles are still previews without GIFs', st.locator('.ast-theme img').count() == 0)
    st.locator('.ast-theme[data-theme="trophy"]').click(); st.wait_for_timeout(2500)
    saved = [k for k, v in api('/api/event-alerts/config')['alerts'].items() if v.get('cardStyle') == 'trophy']
    rec('card style saved (%s) and the preview card uses it' % saved, len(saved) == 1 and st.locator('.bp3ea-s-trophy').count() >= 1)
    ck = saved[0] if saved else 'twitch:sub'
    bad = api('/api/event-alerts/config'); bad['alerts'][ck]['cardStyle'] = 'evil<script>'; api('/api/event-alerts/config', bad)
    rec('unknown card style is stored as none', api('/api/event-alerts/config')['alerts'][ck].get('cardStyle') == 'none')
    # font and per-line colours: light theme gives dark text; own colour wins and survives a theme change; theme tick returns to the theme
    st.reload(); st.wait_for_timeout(3500)
    st.locator('[data-theme-page="1"]').click(); st.wait_for_timeout(300)   # page 3 is shown once a neighbour page is open
    st.locator('[data-theme-page="2"]').click(); st.wait_for_timeout(300)
    st.locator('.ast-theme[data-theme="pastel"]').click(); st.wait_for_timeout(1500)
    rec('after picking, the grid stays on the page of the picked theme', st.locator('.ast-theme.on').get_attribute('data-theme') == 'pastel')
    stage = lambda sel: st.evaluate("(s) => { const e = document.querySelector('.ast-stage .ast-box ' + s); return e ? getComputedStyle(e).color : ''; }", sel)
    rec('pastel: dark main text and pink name by theme (%s, %s)' % (stage('.bp3ea-title'), stage('.bp3ea-title .bp3ea-hl')), stage('.bp3ea-title') == 'rgb(74, 43, 92)' and stage('.bp3ea-title .bp3ea-hl') == 'rgb(194, 37, 92)')
    st.locator('input[data-theme-tick="subtitleColor"]').uncheck(); st.wait_for_timeout(300)
    st.locator('input[data-color-key="subtitleColor"]').evaluate("(e) => { e.value = '#00aa11'; e.dispatchEvent(new Event('input', { bubbles: true })); }"); st.wait_for_timeout(1500)
    st.locator('[data-theme-page="1"]').click(); st.wait_for_timeout(300)
    st.locator('.ast-theme[data-theme="galaxy"]').click(); st.wait_for_timeout(1500)
    rec('own sub-line colour kept after changing theme, main line follows the theme (%s, %s)' % (stage('.bp3ea-subtitle'), stage('.bp3ea-title')), stage('.bp3ea-subtitle') == 'rgb(0, 170, 17)' and stage('.bp3ea-title') == 'rgb(255, 255, 255)')
    st.locator('.ast-row', has_text='ฟอนต์').locator('select').first.select_option('tahoma'); st.wait_for_timeout(2500)
    fam = st.evaluate("getComputedStyle(document.querySelector('.ast-stage .ast-box .bp3ea-card')).fontFamily")
    got2 = [v for v in api('/api/event-alerts/config')['alerts'].values() if v.get('cardStyle') == 'galaxy']
    rec('font Tahoma used and everything saved (%s)' % fam, 'Tahoma' in fam and len(got2) == 1 and got2[0].get('fontFamily') == 'tahoma' and got2[0].get('subtitleColor') == '#00aa11')
    st.locator('input[data-theme-tick="subtitleColor"]').check(); st.wait_for_timeout(1500)
    rec('theme tick returns the sub line to the theme colour', stage('.bp3ea-subtitle') == 'rgb(255, 255, 255)')
    # a box made smaller than its text: the text shrinks to stay inside the card (settings preview and OBS); a big box gets full size back
    INSIDE = """(sel) => { const c = document.querySelector(sel); if (!c) return null; const t = c.querySelector('.bp3ea-text');
        const k = c.offsetHeight / (c.getBoundingClientRect().height || 1), cr = c.getBoundingClientRect(), tr = t.getBoundingClientRect();
        return { inside: (tr.top - cr.top) * k >= -1 && (tr.bottom - cr.top) * k <= c.offsetHeight + 1 && (tr.right - cr.left) * k <= c.offsetWidth + 1 && (tr.left - cr.left) * k >= -1,
                 fs: parseFloat(c.style.fontSize) }; }"""
    small = api('/api/event-alerts/config'); sa = small['alerts']['twitch:sub']
    sa.update(cardStyle='bubble', layout='left', w=420, h=110, x=100, y=100, showMessage=True, fontSize=40); api('/api/event-alerts/config', small)
    st.reload(); st.wait_for_timeout(3500); st.locator('.ast-item[data-key="twitch:sub"]').click(); st.wait_for_timeout(1500)
    fit1 = st.evaluate(INSIDE, '.ast-stage .ast-box.sel .bp3ea-card')
    rec('small box: text shrinks and stays inside the card in the settings preview (%s)' % fit1, fit1 and fit1['inside'] and fit1['fs'] < 40)
    ov = ctx.new_page(); ov.on('pageerror', lambda e: errs.append('overlay: ' + str(e)[:150]))
    ov.goto(BASE + '/?p=1'); ov.wait_for_timeout(4000)
    st.wait_for_function("!document.querySelector('#astTest').disabled", timeout=30000); st.locator('#astTest').click()
    ov.wait_for_selector('#widget-event-alert-ea1 .bp3ea-card', timeout=15000); ov.wait_for_timeout(1500)
    fit2 = ov.evaluate(INSIDE, '#widget-event-alert-ea1 .bp3ea-card')
    rec('small box: text stays inside the card on the OBS overlay (%s)' % fit2, fit2 and fit2['inside'] and fit2['fs'] < 40)
    # a long viewer message in a small box: name stays readable, the message slides once on one line (no loop) and stays inside
    ov.wait_for_timeout(9000)   # the test alert above has gone
    ov.evaluate("""window.BP3EventAlert.show({ id: 'long-1', platform: 'twitch', event: 'sub', username: 'คนใจดี', months: 3, demo: true,
        text: 'ขอบคุณที่ไลฟ์ทุกวันเลยนะครับ ดูมาตั้งแต่ช่องยังเล็กๆ ตอนนี้โตขึ้นเยอะมาก ขอให้สุขภาพแข็งแรง มีความสุขกับการไลฟ์ไปนานๆ เป็นกำลังใจให้เสมอครับ สู้ๆ' })""")
    ov.wait_for_selector('#widget-event-alert-ea1 .bp3ea-msg', timeout=15000); ov.wait_for_timeout(1500)
    roll = ov.evaluate("""(() => { const c = document.querySelector('#widget-event-alert-ea1 .bp3ea-card'), m = c.querySelector('.bp3ea-msg'), r = m.querySelector('.bp3ea-roll');
        const an = r && r.getAnimations ? r.getAnimations() : [];
        return { roll: m.classList.contains('bp3ea-msg-roll'), anims: an.length, iters: an.map(x => x.effect.getTiming().iterations), lines: Math.round(m.offsetHeight / parseFloat(getComputedStyle(m).lineHeight)),
                 title: parseFloat(getComputedStyle(c.querySelector('.bp3ea-title')).fontSize) }; })()""")
    fit4 = ov.evaluate(INSIDE, '#widget-event-alert-ea1 .bp3ea-card')
    rec('long message in a small box: one line sliding once, name readable, inside (%s, %s)' % (roll, fit4),
        roll['roll'] and roll['anims'] == 1 and roll['iters'] == [1] and roll['lines'] == 1 and roll['title'] >= 40 * 0.55 - 0.5 and fit4['inside'])
    # with a bouncing name the size stays steady, the framed card fills its box, and settings preview = OBS
    ov.wait_for_timeout(9000)
    same = api('/api/event-alerts/config'); same['alerts']['twitch:sub'].update(cardStyle='bubble', layout='left', w=620, h=160, x=1300, y=0, textAnim='bounce', animTarget='highlight', showMessage=True)
    api('/api/event-alerts/config', same)
    st.reload(); st.wait_for_timeout(3500); st.locator('.ast-item[data-key="twitch:sub"]').click(); st.wait_for_timeout(1000)
    CARD = "(sel) => { const c = document.querySelector(sel), b = c.parentElement; return [parseFloat(c.style.fontSize), c.offsetWidth, b.clientWidth, c.offsetLeft + c.offsetWidth - b.clientWidth]; }"
    seen = []
    for _ in range(6):
        st.evaluate("window.BP3EventAlert.fitCard(document.querySelector('.ast-stage .ast-box.sel .bp3ea-card'))"); seen.append(st.evaluate(CARD, '.ast-stage .ast-box.sel .bp3ea-card')); st.wait_for_timeout(170)
    rec('bouncing name: settings size stays steady and the card fills its box (%s)' % seen[:2], len(set(round(x[0], 2) for x in seen)) == 1 and all(abs(x[1] - x[2]) <= 1 for x in seen))
    ov.reload(); ov.wait_for_timeout(4000)   # settings were changed straight through the API, so the overlay loads them fresh
    st.wait_for_function("!document.querySelector('#astTest').disabled", timeout=30000); st.locator('#astTest').click()
    ov.wait_for_selector('#widget-event-alert-ea1 .bp3ea-card', timeout=15000); ov.wait_for_timeout(2500)
    obs = ov.evaluate(CARD, '#widget-event-alert-ea1 .bp3ea-card')
    rec('OBS matches the settings preview: same text size, card flush with the box edge (%s vs %s)' % (obs, seen[0]), abs(obs[0] - seen[0][0]) < 0.6 and abs(obs[1] - obs[2]) <= 1 and abs(obs[3]) <= 1 and abs(obs[1] - seen[0][1]) <= 1)
    ov.wait_for_timeout(9000)
    # the preview fits itself again when it was drawn before the page was laid out (the owner saw tiny or spilling text after switching events)
    lay = api('/api/event-alerts/config'); lay['alerts']['twitch:sub'].update(cardStyle='unlock', layout='left', w=417, h=121, x=767, y=30, textAnim='pulse')
    lay['alerts']['kick:sub'].update(x=100, y=700, w=640, h=150); api('/api/event-alerts/config', lay)
    st.reload(); st.wait_for_timeout(3500); st.locator('.ast-item[data-key="twitch:sub"]').click(); st.wait_for_timeout(1500)
    good = st.evaluate(INSIDE, '.ast-stage .ast-box.sel .bp3ea-card')
    st.evaluate("document.querySelector('.ast-stage').style.display = 'none'")
    st.locator('.ast-item[data-key="kick:sub"]').click(); st.wait_for_timeout(200); st.locator('.ast-item[data-key="twitch:sub"]').click(); st.wait_for_timeout(120)
    st.evaluate("document.querySelector('.ast-stage').style.display = ''"); st.wait_for_timeout(1600)
    again = st.evaluate(INSIDE, '.ast-stage .ast-box.sel .bp3ea-card')
    rec('preview drawn before layout fits itself once shown (%s, normal %s)' % (again, good), again['inside'] and abs(again['fs'] - good['fs']) < 0.3 and good['fs'] < 40)
    # big-text mode of the app (โหมดอ่านง่าย) must not enlarge the alert preview: the owner's preview spilled at 120 %
    st.evaluate("localStorage.setItem('bp3_ui_text_size', 'large')"); st.reload(); st.wait_for_timeout(3500)
    st.locator('.ast-item[data-key="twitch:sub"]').click(); st.wait_for_timeout(1500)
    big_ui = st.evaluate(INSIDE, '.ast-stage .ast-box.sel .bp3ea-card')
    shown = st.evaluate("(() => { const c = document.querySelector('.ast-stage .ast-box.sel .bp3ea-card'); return [getComputedStyle(c).fontSize, document.documentElement.dataset.uiTextSize, getComputedStyle(document.querySelector('.ast-item')).fontSize]; })()")
    rec('big-text mode: alert preview keeps OBS sizes and fits (%s, %s, normal %s)' % (big_ui, shown, good),
        shown[1] == 'large' and big_ui['inside'] and abs(big_ui['fs'] - good['fs']) < 0.3 and abs(float(shown[0][:-2]) - good['fs']) < 0.3)
    st.evaluate("localStorage.setItem('bp3_ui_text_size', 'normal')"); st.reload(); st.wait_for_timeout(3500)
    st.locator('.ast-item[data-key="twitch:sub"]').click(); st.wait_for_timeout(1200)
    # same-place dropdown: copies place and size of another alert at once, and saves
    sel = st.locator('select[data-same-pos]')
    rec('same-place dropdown lists the other alerts, not this one', sel.locator('option[value="kick:sub"]').count() == 1 and sel.locator('option[value="twitch:sub"]').count() == 0)
    sel.select_option('kick:sub'); st.wait_for_timeout(1800)
    got5 = api('/api/event-alerts/config')['alerts']['twitch:sub']
    bx = st.evaluate("(() => { const b = document.querySelector('.ast-stage .ast-box.sel'); return [b.style.left, b.style.top, b.style.width, b.style.height]; })()")
    rec('picking an alert copies its place and size, saved and shown (%s, %s)' % ([got5['x'], got5['y'], got5['w'], got5['h']], bx),
        [got5['x'], got5['y'], got5['w'], got5['h']] == [100, 700, 640, 150] and bx == ['100px', '700px', '640px', '150px'] and st.locator('select[data-same-pos]').input_value() == '')
    # "ใช้แบบเดียวกับ" in the animation and text cards: copies that group only, typed text stays
    src_ = api('/api/event-alerts/config'); ks = src_['alerts']['kick:sub']
    ks.update(enterAnim='fade', textAnim='wave', animTarget='title', duration=9, fontSize=55, subtitleSize=30, messageSize=21, fontFamily='tahoma', nameColor='#ff0000', titleColor='#00ff00', title='{name} คิกซับ')
    api('/api/event-alerts/config', src_)
    st.reload(); st.wait_for_timeout(3500); st.locator('.ast-item[data-key="twitch:sub"]').click(); st.wait_for_timeout(1200)
    before_title = api('/api/event-alerts/config')['alerts']['twitch:sub'].get('title')
    st.locator('select[data-copy-from="anim"]').select_option('kick:sub'); st.wait_for_timeout(1800)
    st.locator('select[data-copy-from="text"]').select_option('kick:sub'); st.wait_for_timeout(1800)
    t6 = api('/api/event-alerts/config')['alerts']['twitch:sub']
    want = {'enterAnim': 'fade', 'textAnim': 'wave', 'animTarget': 'title', 'duration': 9, 'fontSize': 55, 'subtitleSize': 30, 'messageSize': 21, 'fontFamily': 'tahoma', 'nameColor': '#ff0000', 'titleColor': '#00ff00'}
    rec('copy animation and text style from another alert: saved, typed text unchanged (%s)' % {k: t6.get(k) for k in want},
        all(t6.get(k) == v for k, v in want.items()) and t6.get('title') == before_title and t6.get('w') == 640
        and st.locator('select[data-copy-from="anim"]').input_value() == '' and st.locator('select[data-copy-from="text"]').count() == 1)
    big = api('/api/event-alerts/config'); big['alerts']['twitch:sub'].update(w=1400, h=400); api('/api/event-alerts/config', big)
    st.reload(); st.wait_for_timeout(3500); st.locator('.ast-item[data-key="twitch:sub"]').click(); st.wait_for_timeout(1500)
    fit3 = st.evaluate(INSIDE, '.ast-stage .ast-box.sel .bp3ea-card')
    rec('big box again: text back to its full set size (%s)' % fit3, fit3 and fit3['inside'] and fit3['fs'] == api('/api/event-alerts/config')['alerts']['twitch:sub']['fontSize'])
    ov.close()
    comp = ctx.new_page(); comp.on('pageerror', lambda e: errs.append('composer: ' + str(e)[:150]))
    comp.goto(BASE + '/index.html?popout=composer'); comp.wait_for_timeout(5000)
    exported = comp.evaluate("""(async () => { let text = null; const o = URL.createObjectURL; URL.createObjectURL = (blob) => { blob.text().then(t => text = t); return 'blob:x'; };
        await window.ComposerStudio.exportProfile(); await new Promise(r => setTimeout(r, 300)); URL.createObjectURL = o; return text; })()""")
    data = json.loads(exported or '{}')
    rec('profile export contains the alert settings', bool(data.get('eventAlerts', {}).get('alerts', {}).get('twitch:sub')))
    data['eventAlerts']['alerts']['twitch:sub']['x'] = 321; data['eventAlerts']['alerts']['twitch:sub']['title'] = '{name} มาแล้ว'
    imp = comp.evaluate("(src) => window.ComposerStudio.importProfile ? window.ComposerStudio.importProfile(src) : 'missing'", data)
    comp.wait_for_timeout(800)
    got = api('/api/event-alerts/config')['alerts']['twitch:sub']
    rec('profile import restores the alert settings (%s, x=%s)' % (imp, got['x']), imp is True and got['x'] == 321 and got['title'] == '{name} มาแล้ว')
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
