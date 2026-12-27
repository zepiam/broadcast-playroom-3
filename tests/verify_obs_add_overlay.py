"""Overlay Composer "Add to OBS" button and the connection state in Settings > OBS WebSocket, against a pretend OBS.
usage: python tests/verify_obs_add_overlay.py [picture folder] (after npm run build)"""
import json, os, sys, tempfile, threading, types, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
tmp = Path(tempfile.mkdtemp(prefix='bp3-obsadd-')); os.environ.update(BP3_TEST_ISOLATE='1', BP3_DATA_DIR=str(tmp))
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
NS = types.SimpleNamespace
class OBSSDKError(Exception): pass
class Obs:   # one pretend OBS, shared by every client
    online = True; password = 'secret'; current = 'เล่นเกม'; nid = 10
    inputs = {'กล้อง': ('dshow_input', {}), 'Web': ('browser_source', {'url': 'https://example.com/?p=1'})}
    scenes = {'เริ่มไลฟ์': [], 'เล่นเกม': [{'sceneItemId': 1, 'sourceName': 'กล้อง', 'inputKind': 'dshow_input', 'sceneItemEnabled': True}, {'sceneItemId': 2, 'sourceName': 'Web', 'inputKind': 'browser_source', 'sceneItemEnabled': True}],
              'รวม': [{'sceneItemId': 3, 'sourceName': 'เล่นเกม', 'sourceType': 'OBS_SOURCE_TYPE_SCENE', 'sceneItemEnabled': True}], 'จบไลฟ์': []}
    transforms = []
class Client:
    def __init__(self, host='', port=0, password='', timeout=None):
        if not Obs.online: raise ConnectionRefusedError('closed')
        if password != Obs.password: raise OBSSDKError('failed to identify client')
        self.base_client = NS(ws=NS(close=lambda: None))
    def get_version(self): return NS(obs_version='31')
    def get_scene_list(self): return NS(current_program_scene_name=Obs.current, scenes=[{'sceneName': n, 'sceneIndex': len(Obs.scenes) - i} for i, n in enumerate(Obs.scenes)])
    def get_current_program_scene(self): return NS(current_program_scene_name=Obs.current)
    def get_scene_item_list(self, name): return NS(scene_items=[dict(x) for x in Obs.scenes[name]])
    def get_input_list(self, kind=None): return NS(inputs=[{'inputName': n, 'inputKind': k} for n, (k, _) in Obs.inputs.items() if not kind or k == kind])
    def get_input_settings(self, name): return NS(input_settings=Obs.inputs[name][1])
    def _item(self, scene, name, kind):
        Obs.nid += 1; Obs.scenes[scene].append({'sceneItemId': Obs.nid, 'sourceName': name, 'inputKind': kind, 'sceneItemEnabled': True}); return NS(scene_item_id=Obs.nid)
    def create_input(self, scene, name, kind, settings, enabled):
        assert name not in Obs.inputs; Obs.inputs[name] = (kind, settings); return self._item(scene, name, kind)
    def create_scene_item(self, scene, name, enabled=None): return self._item(scene, name, Obs.inputs[name][0])
    def remove_scene_item(self, scene, item): Obs.scenes[scene] = [x for x in Obs.scenes[scene] if x['sceneItemId'] != item]
    def get_video_settings(self): return NS(base_width=2560, base_height=1440)
    def set_scene_item_transform(self, scene, item, t): Obs.transforms.append((scene, item, t))
    def press_input_properties_button(self, *a): pass
    def get_stream_status(self): return NS(output_active=False, output_timecode='', output_duration=0)
sys.modules['obsws_python'] = NS(ReqClient=Client)
import launch_dev as L
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
L.LAYOUT_FILE = str(tmp / 'l.json'); L._LAYOUT_CACHE = None
L.save_layout({'activePageId': 'a', 'pages': [{'id': 'a', 'name': 'หน้าเกม', 'widgets': [{'id': 'c', 'type': 'clock', 'x': 100, 'y': 100, 'width': 500, 'height': 200}]}, {'id': 'b', 'name': 'หน้าคุย', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); PORT = srv.server_port
L.obs_connection.stop(); L.obs_connection = L.ObsConnection(tmp / 'obs.dat', L.clip_markers, lambda b: b, lambda b: b, .3, source_ports=lambda: {PORT})
threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{PORT}'
res, errs = [], []
def check(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d != '' and not ok else ''), flush=True)
def post(path, body, origin=B):
    try: return urllib.request.urlopen(urllib.request.Request(B + path, json.dumps(body).encode(), {'Origin': origin, 'Content-Type': 'application/json'}), timeout=10).status
    except urllib.error.HTTPError as e: return e.code
def shot(pg, name):
    if SHOTS: pg.screenshot(path=str(SHOTS / name))
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1500, 'height': 900}, locale='th-TH')
    st = ctx.new_page(); st.on('pageerror', lambda e: errs.append(str(e))); st.goto(B + '/index.html?popout=settings&section=obs'); st.wait_for_selector('#obsWsState', state='visible')
    box = lambda: (st.get_attribute('#obsWsState', 'data-state'), st.inner_text('#obsWsState b'), st.inner_text('#obsWsState span'))
    def until(js, pg=None, ms=9000):
        try: (pg or st).wait_for_function(js, timeout=ms); return True
        except Exception: return False
    check('settings: says it is not turned on', until("document.querySelector('#obsWsState').dataset.state==='disabled'"), box())
    check('settings: no browser password box, no "change" button yet', st.get_attribute('#obsWsPassword', 'type') == 'text' and not st.is_visible('#obsWsPassChange') and not st.is_visible('#obsWsClearRow'), (st.get_attribute('#obsWsPassword', 'type'), st.is_visible('#obsWsPassChange'), st.is_visible('#obsWsClearRow')))

    pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(B + '/index.html?popout=composer'); pg.wait_for_selector('#btnCompAddObs', state='visible'); pg.wait_for_timeout(1500)
    label = lambda: (pg.inner_text('#btnCompAddObs').strip(), pg.is_disabled('#btnCompAddObs'))
    pg.evaluate("window.__opened=[]; window.openToolWindow=(...a)=>{window.__opened.push(a)}; 0")
    pg.click('#btnCompAddObs'); pg.wait_for_timeout(800)
    check('not connected: the button opens Settings > OBS WebSocket', pg.evaluate("window.__opened") == [['settings', 'obs']], pg.evaluate("window.__opened"))
    check('settings: says why it opened and how to connect', until("(()=>{const h=document.querySelector('#obsWsHelp');return h.offsetHeight>0&&h.querySelector('.obs-ws-need').offsetHeight>0&&h.querySelectorAll('li').length===3})()"))
    check('not connected: no scene list', pg.locator('#compObsAdd').count() == 0)

    st.bring_to_front()
    st.fill('#obsWsPassword', 'wrong'); st.check('#obsWsEnabled'); st.click('button[onclick="saveObsConnection()"]')
    check('settings: a wrong password is named', until("document.querySelector('#obsWsState span').textContent.includes('รหัสผ่านไม่ตรง')"), box())
    check('settings: password shows as ******** and is locked', st.input_value('#obsWsPassword') == '********' and st.is_disabled('#obsWsPassword'))
    st.keyboard.press('Enter'); st.wait_for_timeout(400)
    st.click('#obsWsPassChange'); check('settings: change opens an empty box', st.input_value('#obsWsPassword') == '' and st.is_enabled('#obsWsPassword') and st.inner_text('#obsWsPassChange') == 'ใช้รหัสเดิม')
    st.wait_for_timeout(3500); st.fill('#obsWsPassword', 'secret'); st.click('button[onclick="saveObsConnection()"]')
    check('settings: connected, with the scene name', until("document.querySelector('#obsWsState').dataset.state==='connected' && document.querySelector('#obsWsState span').textContent.includes('เล่นเกม')"), box())
    check('settings: steps go away once connected', until("document.querySelector('#obsWsHelp').offsetHeight===0"))
    st.keyboard.press('Enter'); st.wait_for_timeout(500); shot(st, 'obs_settings_th.png')
    st.click('button[onclick="saveObsConnection()"]'); st.wait_for_timeout(500)
    check('settings: saving again keeps the saved password, not the stars', L.obs_connection.config['password'] == 'secret'); st.keyboard.press('Enter')
    check('the status never carries the password', b'secret' not in urllib.request.urlopen(B + '/api/obs/status').read())

    pg.bring_to_front(); pg.wait_for_timeout(3000)
    check('page not in the scene: button offers to add', label() == ('ใส่ลง OBS', False), label()); shot(pg, 'comp_before_th.png')
    pg.click('#btnCompAddObs'); pg.wait_for_selector('#compObsAdd .comp-obs-scene')
    names = pg.evaluate("[...document.querySelectorAll('.comp-obs-scene')].map(x=>[x.dataset.scene,x.disabled])")
    check('scene list: live scene first, then the OBS order', [n for n, _ in names] == ['เล่นเกม', 'เริ่มไลฟ์', 'รวม', 'จบไลฟ์'] and not any(d for _, d in names), names); shot(pg, 'comp_list_th.png')
    pg.click('[data-scene="เล่นเกม"]'); pg.wait_for_selector('#compObsAdd [data-undo]'); shot(pg, 'comp_done_th.png')
    src = Obs.inputs.get('BP3 Overlay หน้า 1')
    check('browser source made: 1920x1080, this page, on this app', src == ('browser_source', {'url': f'{B}/?p=1', 'width': 1920, 'height': 1080}), src)
    t = Obs.transforms[-1][2]; check('fills the OBS screen whatever its size', (t['boundsWidth'], t['boundsHeight'], t['boundsType']) == (2560, 1440, 'OBS_BOUNDS_SCALE_INNER'), t)
    pg.click('#compObsAdd [data-close]'); check('button now says it is in OBS and rests', label() == ('นำเข้า OBS แล้ว', True), label()); shot(pg, 'comp_after_th.png')

    kind, cfg = Obs.inputs.pop('BP3 Overlay หน้า 1'); Obs.inputs['ชื่อใหม่ของฉัน'] = (kind, cfg); Obs.scenes['เล่นเกม'][-1]['sourceName'] = 'ชื่อใหม่ของฉัน'; pg.wait_for_timeout(3500)
    check('renamed in OBS: still known', label() == ('นำเข้า OBS แล้ว', True), label())
    Obs.scenes['เล่นเกม'][-1]['sceneItemEnabled'] = False; pg.wait_for_timeout(3500)
    check('hidden with the eye icon: still known', label()[1], label()); Obs.scenes['เล่นเกม'][-1]['sceneItemEnabled'] = True
    Obs.current = 'จบไลฟ์'
    check('another OBS scene: can be pressed again', until("!document.getElementById('btnCompAddObs').disabled", pg), label())
    pg.click('#btnCompAddObs'); pg.wait_for_selector('.comp-obs-scene'); names = dict(pg.evaluate("[...document.querySelectorAll('.comp-obs-scene')].map(x=>[x.dataset.scene,x.disabled])"))
    check('scenes that hold it are marked, also through a nested scene', names == {'จบไลฟ์': False, 'เริ่มไลฟ์': False, 'เล่นเกม': True, 'รวม': True}, names)
    n = len(Obs.inputs); pg.click('[data-scene="จบไลฟ์"]'); pg.wait_for_selector('#compObsAdd [data-undo]')
    check('second scene uses the same source again', len(Obs.inputs) == n and Obs.scenes['จบไลฟ์'][0]['sourceName'] == 'ชื่อใหม่ของฉัน')
    pg.click('#compObsAdd [data-undo]'); pg.wait_for_timeout(1200)
    check('undo takes out only that one', Obs.scenes['จบไลฟ์'] == [] and len(Obs.scenes['เล่นเกม']) == 3 and not label()[1], label())
    Obs.current = 'เล่นเกม'; until("document.getElementById('btnCompAddObs').disabled", pg)
    pg.click('.composer-page-tab:nth-child(2)'); check('another Composer page: can be pressed at once', label() == ('ใส่ลง OBS', False), label())
    pg.click('.composer-page-tab:nth-child(1)'); check('back on the first page: in OBS', label()[1], label())
    Obs.scenes['เล่นเกม'].pop(); check('deleted in OBS: offered again', until("!document.getElementById('btnCompAddObs').disabled", pg), label())
    check('other web sites cannot call it', post('/api/obs/add-overlay', {'page_id': 'a', 'scene': 'จบไลฟ์'}, 'https://example.com') == 403 and Obs.scenes['จบไลฟ์'] == [])
    check('unknown scene or page is refused', (post('/api/obs/add-overlay', {'page_id': 'a', 'scene': 'x'}), post('/api/obs/add-overlay', {'page_id': 'zz', 'scene': 'จบไลฟ์'})) == (409, 400))

    pg.evaluate("localStorage.setItem('bp3_lang','en'); 0"); LANG = pg.evaluate("Object.keys(localStorage).filter(k=>/lang/i.test(k))")
    pg.evaluate("window.BP3I18N?.setLang?.('en'); 0"); pg.wait_for_timeout(800)
    if pg.evaluate("window.BP3I18N?.lang") != 'en': pg.reload(); pg.wait_for_timeout(3000)
    check('English button', label()[0] == 'Add to OBS', (label(), LANG))
    pg.click('#btnCompAddObs'); pg.wait_for_selector('.comp-obs-scene'); pg.wait_for_timeout(300); shot(pg, 'comp_list_en.png')
    txt = pg.inner_text('.comp-obs-title') + '|' + pg.inner_text('.comp-obs-page span') + '|' + pg.inner_text('.comp-obs-tag.live'); check('English scene list', not any('฀' <= c <= '๿' for c in txt), txt); pg.keyboard.press('Escape')
    check('Escape closes the list', pg.locator('#compObsAdd').count() == 0)
    Obs.online = False; st.bring_to_front(); check('OBS closed: settings say OBS was not found', until("document.querySelector('#obsWsState').dataset.state==='waiting'") and st.locator('#obsWsState span').inner_text() != '', box())
    check('no page errors', not errs, errs[:3]); b.close()
L.obs_connection.stop(); srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED', len(res)); os._exit(0 if all(res) else 1)
