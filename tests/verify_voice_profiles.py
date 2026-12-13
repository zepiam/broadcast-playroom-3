"""Voice profiles on the voice save page (after v3.141):
- a profile keeps its own Edge voice, speed, pitch and RVC model; saved, renamed, deleted; names unique
- its RVC model runs in a recorder slot: the chat model and its saved choice are never touched
- the same model as the chat's loaded one is shared, not loaded twice; switching profiles frees the old model
- the recorder model is freed on unload, and after being idle
- test listen and save use the profile; Lite profiles have no RVC
- the page: create, test listen in the editor, switch, back to the program's voice, remembered, delete, English
usage: python tests/verify_voice_profiles.py"""
import hashlib, io, json, os, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import numpy as np, soundfile as sf
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
R = launch_dev.rvc_service
state_file = Path(R.state_file)
fp = lambda: hashlib.sha256(state_file.read_bytes()).hexdigest() if state_file.is_file() else None
rvc_state_before = fp()
w = getattr(R, 'worker', None)
if w and w.is_alive(): w.join(timeout=180)
tmp = Path(tempfile.mkdtemp(prefix='bp3-vprof-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': []}]})
launch_dev.TTS_SAVE_DIR = str(tmp / 'out')
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
check('profiles file is in the test data folder', str(launch_dev._tts_profiles_file()).startswith(str(launch_dev._BP3_TEST_DATA)), str(launch_dev._tts_profiles_file()))

def mp3(sr=24000, secs=0.5):
    b = io.BytesIO(); sf.write(b, (np.sin(np.linspace(0, 700, int(sr * secs))) * .3).astype('float32'), sr, format='MP3', subtype='MPEG_LAYER_III'); return b.getvalue()
EDGE = mp3(); calls = []
launch_dev.tts_service.generate_audio_bytes = lambda text, gender='female', rate='', pitch='', volume='': (calls.append((text, gender, rate, pitch)), EDGE)[1]
mdir = tmp / 'models'; mdir.mkdir()
for n in ('hero', 'heroine'): (mdir / f'{n}.pth').write_bytes(b'x')
MODELS = {'m1': {'id': 'm1', 'name': 'hero', 'path': mdir / 'hero.pth'}, 'm2': {'id': 'm2', 'name': 'heroine', 'path': mdir / 'heroine.pth'}}
engines = []
class FakeEngine:
    def __init__(self, path): self.path = path; self.is_loaded = False; self.unloaded = False; self.used = 0; engines.append(self)
    def load(self): time.sleep(0.4); self.is_loaded = True
    def unload(self): self.is_loaded = False; self.unloaded = True
    def convert_array(self, audio, sr): self.used += 1; return audio * 0.5, 40000
live = lambda: [e for e in engines if e.is_loaded]
real = {'edition': R.edition, 'data': dict(R.data), 'engine': R.engine, 'factory': R.engine_factory, 'models': R.models, 'pub': R.public_models}
def as_full():
    R.edition = 'full'; R.engine_factory = FakeEngine
    R.models = lambda: MODELS; R.public_models = lambda: [{'id': k, 'name': v['name']} for k, v in MODELS.items()]
def as_lite():
    R.edition = 'lite'
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
def post(path, body, raw=False):
    rq = urllib.request.Request(B + path, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(rq, timeout=60) as r: d = r.read(); return r.status, (d if raw else json.loads(d))
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')

# ── Lite ──
as_lite()
st, j = post('/api/tts/profiles', {'action': 'list'})
check('Lite: no RVC models offered', st == 200 and j['full'] is False and j['models'] == [] and j['profiles'] == [], str(j))
st, j = post('/api/tts/profiles', {'action': 'save', 'profile': {'name': 'x', 'gender': 'male', 'rvc': 'm1'}})
check('Lite: a profile with RVC is refused', st == 400, str(j))
st, j = post('/api/tts/profiles', {'action': 'save', 'profile': {'name': 'ผู้ชายลึก', 'gender': 'male', 'rate': '+10%', 'pitch': '-8Hz'}})
lite_id = j.get('saved')
check('Lite: an Edge-only profile saves', st == 200 and lite_id and j['profiles'][0]['gender'] == 'male', str(j))
calls.clear(); launch_dev._TTS_SPEC_CACHE.clear()
st, a = post('/api/tts/speak', {'text': 'ทดสอบ 555', 'spec': {'gender': 'male', 'rate': '+10%', 'pitch': '-8Hz', 'rvc': ''}}, raw=True)
check('Lite: test listen reads with the profile voice, the dictionary still applies', st == 200 and a == EDGE and calls == [(launch_dev.dict_manager.apply_replace('ทดสอบ 555'), 'male', '+10%', '-8Hz')], str(calls))
# ── Full ──
as_full(); launch_dev._TTS_SPEC_CACHE.clear()
st, j = post('/api/tts/profiles', {'action': 'list'})
check('Full: models listed for profiles', st == 200 and j['full'] and [m['name'] for m in j['models']] == ['hero', 'heroine'], str(j.get('models')))
st, j = post('/api/tts/profiles', {'action': 'save', 'profile': {'name': 'เสียงผู้ชาย v1', 'gender': 'male', 'rate': '+0%', 'pitch': '+0Hz', 'rvc': 'm1'}}); A = j.get('saved')
st, j = post('/api/tts/profiles', {'action': 'save', 'profile': {'name': 'เสียงผู้หญิง v1', 'gender': 'female', 'rate': '+5%', 'pitch': '+0Hz', 'rvc': 'm2'}}); Bp = j.get('saved')
check('two profiles saved', A and Bp and [p['name'] for p in j['profiles']] == ['ผู้ชายลึก', 'เสียงผู้ชาย v1', 'เสียงผู้หญิง v1'], str([p['name'] for p in j['profiles']]))
check('a second profile with the same name is refused', post('/api/tts/profiles', {'action': 'save', 'profile': {'name': 'เสียงผู้ชาย v1', 'gender': 'male'}})[0] == 400)
check('an empty name is refused', post('/api/tts/profiles', {'action': 'save', 'profile': {'name': '  ', 'gender': 'male'}})[0] == 400)
check('an unknown model is refused', post('/api/tts/profiles', {'action': 'save', 'profile': {'name': 'zz', 'rvc': 'nope'}})[0] == 400)
check('a wild speed is refused', post('/api/tts/profiles', {'action': 'save', 'profile': {'name': 'zz', 'rate': '+900%'}})[0] == 400)
st, j = post('/api/tts/profiles', {'action': 'save', 'profile': {'id': lite_id, 'name': 'ผู้ชายลึก 2', 'gender': 'male', 'rate': '+10%', 'pitch': '-8Hz'}})
check('editing keeps the profile id', st == 200 and any(p['id'] == lite_id and p['name'] == 'ผู้ชายลึก 2' for p in j['profiles']) and len(j['profiles']) == 3)
# the chat side: its own model, loaded
chat = FakeEngine(str(MODELS['m2']['path'])); chat.is_loaded = True
R.engine = chat; R.data.update(selected='m2', enabled=True, loaded=True, state='ready')
chat_data = dict(R.data); n0 = len(engines)
st, j = post('/api/tts/recorder', {'action': 'load', 'model': 'm1'})
check('loading a profile model starts in the background', st == 200 and j['state'] in ('loading', 'ready') and j['model'] == 'm1', str(j))
for _ in range(40):
    if post('/api/tts/recorder', {'action': 'status'})[1]['state'] == 'ready': break
    time.sleep(0.1)
st, j = post('/api/tts/recorder', {'action': 'status'})
check('the profile model gets its own engine, the chat engine stays', j['state'] == 'ready' and not j['shared'] and len(engines) == n0 + 1 and R.engine is chat and chat.is_loaded and R.data == chat_data, str(j))
st, a = post('/api/tts/speak', {'text': 'ฮีโร่พูด', 'spec': {'gender': 'male', 'rvc': 'm1'}}, raw=True)
d, sr = sf.read(io.BytesIO(a)) if st == 200 else ([], 0)
check('test listen with profile A: converted by the hero model only', st == 200 and a[:4] == b'RIFF' and sr == 40000 and engines[n0].used == 1 and chat.used == 0, f'{st} sr={sr}')
st, j = post('/api/tts/save', {'text': 'ฮีโร่พูด', 'format': 'mp3', 'spec': {'gender': 'male', 'rvc': 'm1'}})
check('save with profile A: same audio from the cache, the model named, chat voice ignored', st == 200 and j['voice'] == {'engine': 'rvc', 'gender': 'male', 'model': 'hero'} and engines[n0].used == 1, str(j))
st, a = post('/api/tts/speak', {'text': 'ฮีโร่อีนพูด', 'spec': {'gender': 'female', 'rvc': 'm2'}}, raw=True)
st2, j2 = post('/api/tts/recorder', {'action': 'status'})
check('profile B uses the model the chat has loaded: shared, nothing loaded twice, hero freed', st == 200 and j2['shared'] and j2['model'] == 'm2' and engines[n0].unloaded and len(engines) == n0 + 1 and chat.used == 1, str(j2))
check('the chat model, its settings and saved choice are untouched', R.engine is chat and chat.is_loaded and R.data == chat_data and fp() == rvc_state_before)
st, j = post('/api/tts/recorder', {'action': 'unload'})
check('unload: the slot is empty, the shared chat engine stays loaded', j['state'] == 'idle' and chat.is_loaded, str(j))
# idle
R.REC_IDLE_SECS = 0.5; R.REC_WATCH_SECS = 0.2
post('/api/tts/recorder', {'action': 'load', 'model': 'm1'})
for _ in range(40):
    if post('/api/tts/recorder', {'action': 'status'})[1]['state'] == 'ready': break
    time.sleep(0.1)
hero2 = engines[-1]
time.sleep(1.5)
check('an unused profile model is freed after the idle time', hero2.unloaded and post('/api/tts/recorder', {'action': 'status'})[1]['state'] == 'idle')
R.REC_IDLE_SECS = 600; R.REC_WATCH_SECS = 15
# a model that fails to load
class BadEngine(FakeEngine):
    def load(self): raise RuntimeError('cuda out of memory')
R.engine_factory = BadEngine; launch_dev._TTS_SPEC_CACHE.clear()
st, j = post('/api/tts/speak', {'text': 'พัง', 'spec': {'gender': 'male', 'rvc': 'm1'}})
check('a model that fails to load: a clear message, no plain-voice file', st == 400 and 'RVC' in j.get('error', '') and post('/api/tts/recorder', {'action': 'status'})[1]['state'] == 'error', str(j))
R.engine_factory = FakeEngine
st, j = post('/api/tts/profiles', {'action': 'delete', 'id': lite_id})
check('delete a profile', st == 200 and all(p['id'] != lite_id for p in j['profiles']) and len(j['profiles']) == 2)

# ── the page ──
post('/api/tts/recorder', {'action': 'unload'})
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge', args=['--autoplay-policy=no-user-gesture-required'])
    ctx = br.new_context(viewport={'width': 900, 'height': 900})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    pg = ctx.new_page(); pg.goto(B + '/voice_save.html'); pg.wait_for_timeout(1200)
    opts = pg.evaluate("[...document.getElementById('prof').options].map(o=>o.textContent)")
    check('the page lists the program voice first, then the profiles', opts == ['ตามที่ตั้งไว้ในโปรแกรม', 'เสียงผู้ชาย v1', 'เสียงผู้หญิง v1'], str(opts))
    check('starts on the program voice', pg.evaluate("document.getElementById('prof').value") == '' and pg.is_visible('#hintProgram'))
    pg.click('#btnNew'); pg.fill('#pName', 'ตัวละคร C'); pg.select_option('#pGender', 'male'); pg.select_option('#pRvc', 'm1')
    pg.evaluate("document.getElementById('pRate').value=12;document.getElementById('pRate').dispatchEvent(new Event('input'))")
    pg.fill('#txt', 'ทดลองเสียงตัวละคร'); calls.clear(); launch_dev._TTS_SPEC_CACHE.clear(); used0 = sum(e.used for e in engines)
    pg.click('#pTest'); pg.wait_for_function("!document.getElementById('pTest').disabled", timeout=20000)
    check('test listen in the editor, before saving: the draft voice and model are used', calls and calls[-1][1:] == ('male', '+12%', '+0Hz') and sum(e.used for e in engines) == used0 + 1 and not pg.evaluate("document.getElementById('pMsg').textContent").startswith('⚠️'), str((calls[-1:], pg.evaluate("document.getElementById('pMsg').textContent"))))
    pg.click('#pSave'); pg.wait_for_timeout(800)
    sel = pg.evaluate("({v:document.getElementById('prof').selectedOptions[0].textContent, e:getComputedStyle(document.getElementById('editor')).display})")
    check('saving the profile selects it and closes the editor', sel == {'v': 'ตัวละคร C', 'e': 'none'}, str(sel))
    pg.wait_for_function("document.getElementById('voiceExtra').textContent.includes('พร้อมใช้')", timeout=10000)
    pv = pg.evaluate("({p:document.getElementById('voicePill').textContent, x:document.getElementById('voiceExtra').textContent, h:getComputedStyle(document.getElementById('hintProfile')).display})")
    check('the profile model loads and shows ready; the separate-from-chat note shows', pv['p'] == 'RVC hero' and 'พร้อมใช้' in pv['x'] and pv['h'] != 'none', str(pv))
    pg.click('#btnMp3'); pg.wait_for_function("document.getElementById('msg').textContent.includes('บันทึกแล้ว')", timeout=20000)
    check('save on the page uses the profile', 'RVC hero' in pg.evaluate("document.getElementById('msg').textContent"))
    bid = pg.evaluate("[...document.getElementById('prof').options].find(o=>o.textContent==='เสียงผู้หญิง v1').value")
    pg.select_option('#prof', bid); pg.wait_for_function("document.getElementById('voiceExtra').textContent.includes('พร้อมใช้')", timeout=10000)
    st_ = post('/api/tts/recorder', {'action': 'status'})[1]
    check('switching profiles switches the recorder model', st_['model'] == 'm2' and st_['state'] == 'ready', str(st_))
    pg.reload(); pg.wait_for_timeout(1200)
    check('the chosen profile is remembered when the page opens again', pg.evaluate("document.getElementById('prof').selectedOptions[0].textContent") == 'เสียงผู้หญิง v1')
    pg.select_option('#prof', ''); pg.wait_for_timeout(700)
    check('back to the program voice: the recorder model is freed', post('/api/tts/recorder', {'action': 'status'})[1]['state'] == 'idle' and pg.is_visible('#hintProgram'))
    cid = pg.evaluate("[...document.getElementById('prof').options].find(o=>o.textContent==='ตัวละคร C').value")
    pg.select_option('#prof', cid); pg.wait_for_timeout(500)
    pg.click('#btnDel'); pg.wait_for_timeout(200)
    armed = pg.evaluate("document.getElementById('btnDel').textContent")
    pg.click('#btnDel'); pg.wait_for_timeout(700)
    left = pg.evaluate("[...document.getElementById('prof').options].map(o=>o.textContent)")
    check('delete asks once on the button, then deletes', armed == 'ยืนยันลบ' and 'ตัวละคร C' not in left and pg.evaluate("document.getElementById('prof').value") == '', f'{armed} {left}')
    pg.evaluate("BP3I18N.setLang('en')"); pg.wait_for_timeout(1000)
    pg.click('#btnNew'); pg.wait_for_timeout(300)
    en = pg.evaluate("({o:document.getElementById('prof').options[0].textContent, n:document.getElementById('btnNew').textContent.trim(), l:[...document.querySelectorAll('.erow label')].map(l=>l.textContent), s:document.getElementById('pSave').textContent.trim()})")
    check('the profile section in English', en == {'o': 'As set in the program', 'n': '＋ New profile', 'l': ['Profile name', 'Base voice', 'Speed', 'Pitch', 'RVC model'], 's': '💾 Save profile'}, str(en))
    pg.evaluate("BP3I18N.setLang('th')")
    pg.close(); time.sleep(0.8)
    check('closing the page frees the recorder model', post('/api/tts/recorder', {'action': 'status'})[1]['state'] == 'idle')
    br.close()
check('no page errors', not errors, str(errors[:3]))
check('the owner\'s chat RVC choice is untouched', fp() == rvc_state_before)
R.edition = real['edition']; R.engine = real['engine']; R.engine_factory = real['factory']; R.models = real['models']; R.public_models = real['pub']; R.data.clear(); R.data.update(real['data'])
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED', f'({sum(res)}/{len(res)})')
sys.exit(0 if all(res) else 1)
