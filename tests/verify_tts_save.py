"""Save the test-box voice as MP3 / WAV (after v3.139):
- Lite (Edge voice): MP3 saved as the Edge bytes, WAV decodes; the program's gender, speed, pitch and dictionary are used
- Full with an RVC model on: the file is the RVC voice, model name reported; MP3 made from the RVC WAV decodes
- RVC failure: nothing saved, an error is shown (never the plain voice under the model's name)
- bad input refused; file names cleaned and never overwrite; open-folder stays inside the save folder
- a real RVC model's output converts to MP3 and WAV
- the UI: both copies of the box have the buttons, saving shows the file and an open-folder button, English works
usage: python tests/verify_tts_save.py"""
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
tmp = Path(tempfile.mkdtemp(prefix='bp3-ttssave-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': []}]})
SAVE = tmp / 'tts'; launch_dev.TTS_SAVE_DIR = str(SAVE)
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)

def tone(fmt, sr=24000, secs=0.6):
    x = (np.sin(np.linspace(0, 900 * secs, int(sr * secs))) * 0.3).astype('float32'); b = io.BytesIO()
    if fmt == 'mp3': sf.write(b, x, sr, format='MP3', subtype='MPEG_LAYER_III')
    else: sf.write(b, x, sr, format='WAV', subtype='PCM_16')
    return b.getvalue()
EDGE_MP3 = tone('mp3'); RVC_WAV = tone('wav', 40000)
calls = []
def fake_edge(text, gender='female', rate='', pitch='', volume=''):
    calls.append((text, gender, rate, pitch)); return EDGE_MP3
launch_dev.tts_service.generate_audio_bytes = fake_edge
launch_dev.dict_manager.apply_replace = lambda t: t.replace('555', 'ฮ่าๆ')

# wait for any model loading the service started on import, then remember its real state
w = getattr(R, 'worker', None)
if w and w.is_alive(): w.join(timeout=180)
real = {'edition': R.edition, 'data': dict(R.data), 'convert': R.convert}
def as_lite():
    R.edition = 'lite'; R.data.update(enabled=False, loaded=False, state='idle'); R.convert = real['convert']
def as_full(fail=False):
    R.edition = 'full'; R.data.update(enabled=True, loaded=True, state='ready', selected='mdl1')
    def conv(b):
        if fail: raise RuntimeError('boom')
        return RVC_WAV, 'audio/wav'
    R.convert = conv
R.public_models = lambda: [{'id': 'mdl1', 'name': 'เสียงทดสอบ-jp'}]

srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
def post(path, body, origin=None):
    h = {'Content-Type': 'application/json'}
    if origin: h['Origin'] = origin
    rq = urllib.request.Request(B + path, data=json.dumps(body).encode(), headers=h, method='POST')
    try:
        with urllib.request.urlopen(rq, timeout=60) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')
def clear_cache():
    with launch_dev._TTS_CACHE_LOCK: launch_dev._TTS_AUDIO_CACHE.clear()

# ── Lite ──
as_lite(); clear_cache(); calls.clear()
st, j = post('/api/tts/save', {'text': 'สวัสดี 555', 'format': 'mp3', 'gender': 'male', 'rate': '+10%', 'pitch': '-5Hz'})
f = SAVE / j.get('name', '?')
check('Lite MP3: saved, Edge voice reported', st == 200 and j.get('voice', {}).get('engine') == 'edge' and j['voice'].get('gender') == 'male', str((st, j)))
check('Lite MP3: the file is the Edge MP3 as it is', f.is_file() and f.read_bytes() == EDGE_MP3, f.name)
check('the program\'s gender, speed, pitch and dictionary are used', calls and calls[-1] == ('สวัสดี ฮ่าๆ', 'male', '+10%', '-5Hz'), str(calls[-1:]))
st, j = post('/api/tts/save', {'text': 'สวัสดี 555', 'format': 'wav', 'gender': 'male', 'rate': '+10%', 'pitch': '-5Hz'})
f = SAVE / j.get('name', '?'); d, sr = sf.read(f) if f.is_file() else ([], 0)
check('Lite WAV: a real WAV of the same voice, from the cache', st == 200 and f.read_bytes()[:4] == b'RIFF' and sr == 24000 and len(d) > 10000 and len(calls) == 1, str((sr, len(d), len(calls))))
# ── Full + RVC on ──
as_full(); clear_cache()
st, j = post('/api/tts/save', {'text': 'ทดสอบ RVC', 'format': 'mp3', 'gender': 'female', 'rate': '+0%', 'pitch': '+0Hz'})
f = SAVE / j.get('name', '?'); d, sr = sf.read(f) if f.is_file() else ([], 0)
check('Full RVC MP3: RVC voice and model name reported', st == 200 and j['voice'] == {'engine': 'rvc', 'gender': 'female', 'model': 'เสียงทดสอบ-jp'}, str(j.get('voice')))
check('Full RVC MP3: a 40000 Hz RVC voice becomes a 44100 Hz MP3 of the same length', f.is_file() and f.read_bytes()[:4] != b'RIFF' and sr == 44100 and abs(len(d) / 44100 - 0.6) < 0.08, str((sr, len(d))))
st, j = post('/api/tts/save', {'text': 'ทดสอบ RVC', 'format': 'wav'})
f = SAVE / j.get('name', '?')
check('Full RVC WAV: the RVC bytes as they are', st == 200 and f.read_bytes() == RVC_WAV)
as_full(fail=True); clear_cache(); n0 = len(list(SAVE.iterdir()))
st, j = post('/api/tts/save', {'text': 'ทดสอบพัง', 'format': 'mp3'})
check('RVC failure: refused with a message, nothing saved', st == 400 and 'RVC' in j.get('error', '') and len(list(SAVE.iterdir())) == n0, str((st, j)))
as_lite()
# ── input checks ──
check('empty text refused', post('/api/tts/save', {'text': '  ', 'format': 'mp3'})[0] == 400)
check('unknown format refused', post('/api/tts/save', {'text': 'ก', 'format': 'exe'})[0] == 400)
check('bad speed refused', post('/api/tts/save', {'text': 'ก', 'format': 'mp3', 'rate': '1; rm'})[0] == 400)
check('other websites refused', post('/api/tts/save', {'text': 'ก', 'format': 'mp3'}, origin='https://evil.example')[0] == 403)
import re as _re
st1, j1 = post('/api/tts/save', {'text': 'ข้อความไทย a/b:c*?"<>|d', 'format': 'mp3'}); st2, j2 = post('/api/tts/save', {'text': 'ข้อความไทย a/b:c*?"<>|d', 'format': 'mp3'})
NAME = _re.compile(r'^\d{8}_\d{6}(_\d+)?\.(mp3|wav)$')
check('file names are date and time only, no text; a second save never overwrites', st1 == st2 == 200 and NAME.match(j1['name']) and NAME.match(j2['name']) and j1['name'] != j2['name'] and (SAVE / j1['name']).is_file() and (SAVE / j2['name']).is_file(), f"{j1.get('name')} | {j2.get('name')}")
check('every saved file has a date-time name', all(NAME.match(f.name) for f in SAVE.iterdir()), str([f.name for f in SAVE.iterdir()][:4]))
check('no half-written files left', not list(SAVE.glob('*.part')))
st, j = post('/api/tts/open-saved', {'name': j2['name']})
check('open folder points at the saved file', st == 200 and j.get('opened') == str(SAVE / j2['name']), str(j))
st, j = post('/api/tts/open-saved', {'name': '..\\..\\Windows\\notepad.exe'})
check('open folder never leaves the save folder', st == 200 and j.get('opened') == str(SAVE), str(j))

# ── where files go ──
real_default = launch_dev._tts_default_dir()
check('default folder is [BP3]TTS-Record on the Desktop', real_default.name == '[BP3]TTS-Record' and real_default.parent.name.lower() in ('desktop', 'เดสก์ท็อป') or real_default.parent == Path.home(), str(real_default))
launch_dev.TTS_SAVE_DIR = None
DESK = tmp / 'desk' / '[BP3]TTS-Record'; launch_dev._tts_default_dir = lambda: DESK
check('settings file is in the test data folder, never the owner\'s', str(launch_dev._tts_settings_file()).startswith(str(launch_dev._BP3_TEST_DATA)), str(launch_dev._tts_settings_file()))
st, j = post('/api/tts/folder', {'action': 'get'})
check('nothing picked: the default folder', st == 200 and j['folder'] == str(DESK) and j['custom'] is False, str(j))
st, j = post('/api/tts/save', {'text': 'ไปเดสก์ท็อป', 'format': 'mp3'})
check('saving creates the default folder and saves there', st == 200 and (DESK / j['name']).is_file(), str(j))
MINE = tmp / 'โฟลเดอร์ของฉัน'; MINE.mkdir()
picked = {}
def fake_pick(start, title): picked.update(start=start, title=title); return picked.get('answer', '')
launch_dev._tts_pick_folder = fake_pick
picked['answer'] = str(MINE)
st, j = post('/api/tts/folder', {'action': 'pick', 'lang': 'th'})
check('picking a folder: remembered, starts at the current folder, Thai title', st == 200 and j['folder'] == str(MINE) and j['custom'] is True and picked['start'] == str(DESK) and picked['title'] == 'เลือกโฟลเดอร์ที่จะเก็บไฟล์เสียง', str((j, picked)))
st, j = post('/api/tts/save', {'text': 'ไปโฟลเดอร์ที่เลือก', 'format': 'wav'})
check('saves go to the picked folder', st == 200 and (MINE / j['name']).is_file() and j['folder'] == str(MINE), str(j))
check('the choice is kept for the next start', json.loads(launch_dev._tts_settings_file().read_text(encoding='utf-8'))['folder'] == str(MINE))
picked['answer'] = ''
st, j = post('/api/tts/folder', {'action': 'pick', 'lang': 'en'})
check('cancelling the picker keeps the folder; English title', st == 200 and j.get('cancelled') and j['folder'] == str(MINE) and picked['title'] == 'Choose the folder for audio files', str(j))
picked['answer'] = str(tmp / 'not-there')
st, j = post('/api/tts/folder', {'action': 'pick'})
check('a folder that does not exist is refused', st == 400 and post('/api/tts/folder', {'action': 'get'})[1]['folder'] == str(MINE), str(j))
(tmp / 'afile').write_text('x'); launch_dev._tts_set_custom_dir(tmp / 'afile' / 'sub')
st, j = post('/api/tts/save', {'text': 'โฟลเดอร์เสีย', 'format': 'mp3'})
check('an unusable picked folder: a clear message, no silent fallback', st == 400 and 'ค่าเริ่มต้น' in j.get('error', ''), str(j))
st, j = post('/api/tts/folder', {'action': 'reset'})
check('use default: back to the Desktop folder', st == 200 and j['folder'] == str(DESK) and j['custom'] is False, str(j))
check('picker is refused from other websites', post('/api/tts/folder', {'action': 'pick'}, origin='https://evil.example')[0] == 403)
launch_dev._tts_set_custom_dir(MINE)

# ── a real RVC model ──
R.edition = real['edition']; R.data.clear(); R.data.update(real['data']); R.convert = real['convert']
del R.public_models
try:
    mid = next(iter(R.models()))
    base = tone('wav', 24000, 1.2)
    out = R.preview(mid, base)
    m3 = launch_dev._tts_to_format(out, 'mp3'); wv = launch_dev._tts_to_format(out, 'wav')
    d3, s3 = sf.read(io.BytesIO(m3)); dw, sw = sf.read(io.BytesIO(wv))
    check('a real RVC model\'s voice saves as MP3 and WAV', out[:4] == b'RIFF' and m3[:4] != b'RIFF' and wv == out and len(d3) > 0.8 * len(dw), f'model {mid}, rate {s3}/{sw}, {len(d3)}/{len(dw)} samples')
except Exception as e:
    check('a real RVC model\'s voice saves as MP3 and WAV', False, repr(e)[:200])
as_lite(); R.public_models = lambda: []

# ── UI ──
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1500, 'height': 950})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof saveVoiceTest==='function'"); app.wait_for_timeout(2000)
    rows = app.evaluate("[...document.querySelectorAll('.tts-save-row')].map(r=>[r.dataset.ttsSave,[...r.querySelectorAll('.tts-save-btn')].map(b=>b.textContent.trim())])")
    check('both copies of the test box have Save MP3 / Save WAV', sorted(r[0] for r in rows) == ['sec', 'win'] and all(r[1] == ['💾 บันทึก MP3', '💾 บันทึก WAV'] for r in rows), str(rows))
    calls.clear(); clear_cache()
    app.evaluate("selectVoiceGender(null,'male',false); document.getElementById('secTxtVoiceTestMessage').value='ทดสอบจากหน้าจอ !kick https://x.com/a'; saveVoiceTest('sec','wav')")
    app.wait_for_function("document.getElementById('secTtsSaveMsg').textContent.includes('บันทึกแล้ว')", timeout=20000)
    ui = app.evaluate("({m:document.getElementById('secTtsSaveMsg').textContent, w:document.getElementById('winTtsSaveMsg').textContent, o:getComputedStyle(document.getElementById('secTtsSaveOpen')).display})")
    check('saving from the box shows the file, voice and an open-folder button', 'เสียงผู้ชาย' in ui['m'] and '.wav' in ui['m'] and ui['m'] == ui['w'] and ui['o'] != 'none', str(ui))
    check('it reads what the test listen reads, with the male voice', calls and calls[-1][1] == 'male' and 'ทดสอบจากหน้าจอ' in calls[-1][0], str(calls[-1:]))
    app.evaluate("document.getElementById('secTxtVoiceTestMessage').value='   '; saveVoiceTest('sec','mp3')"); app.wait_for_timeout(300)
    check('an empty box asks for text', 'กรุณาพิมพ์ข้อความก่อน' in app.evaluate("document.getElementById('secTtsSaveMsg').textContent"))
    app.evaluate("document.getElementById('secTxtVoiceTestMessage').value='ภาษาอังกฤษ'; saveVoiceTest('sec','mp3')")
    app.wait_for_function("document.getElementById('secTtsSaveMsg').textContent.includes('บันทึกแล้ว')", timeout=20000)
    app.evaluate("BP3I18N.setLang('en')"); app.wait_for_timeout(1200)
    en = app.evaluate("({b:[...document.querySelectorAll('[data-tts-save=sec] button')].map(b=>b.textContent.trim()), m:document.getElementById('secTtsSaveMsg').textContent})")
    check('English: buttons and message translated, the date-time file name kept', en['b'] == ['💾 Save MP3', '💾 Save WAV', '📂 Open folder'] and en['m'].startswith('✅ Saved') and _re.search(r' \d{8}_\d{6}(_\d+)?\.mp3 · ', en['m']) and 'Male voice' in en['m'], str(en))
    app.evaluate("BP3I18N.setLang('th')"); app.wait_for_timeout(600)
    app.reload(); app.wait_for_function("typeof saveVoiceTest==='function'"); app.wait_for_timeout(1500)
    fp_ = app.evaluate("[...document.querySelectorAll('.tts-folder-path')].map(e=>e.textContent)")
    check('the settings box shows the picked folder in both copies', fp_ == [str(MINE), str(MINE)], str(fp_))
    check('use-default button shows while a folder is picked', app.evaluate("[...document.querySelectorAll('.tts-folder-reset')].every(b=>getComputedStyle(b).display!=='none')"))
    # ── the rail button and its own page ──
    rb = app.evaluate("(()=>{const b=document.getElementById('btnRailVoiceSave');return b&&{shown:getComputedStyle(b).display!=='none'&&b.getBoundingClientRect().width>0,title:b.title,red:!!b.querySelector('circle')}})()")
    check('rail button with the waveform icon, always shown', rb and rb['shown'] and rb['title'] == 'บันทึกเสียงอ่าน' and rb['red'], str(rb))
    with app.expect_popup() as info: app.evaluate("document.getElementById('btnRailVoiceSave').click()")
    pg = info.value; pg.wait_for_load_state('domcontentloaded'); pg.wait_for_timeout(1200)
    check('the button opens only the voice save page', pg.url.endswith('/voice_save.html') and len(ctx.pages) == 2 and pg.title() == 'บันทึกเสียงอ่าน', pg.url)
    pill = pg.evaluate("document.getElementById('voicePill').textContent")
    check('the page shows the program\'s voice: male, as set in the main window', pill == 'เสียงผู้ชาย', pill)
    app.evaluate("selectVoiceGender(null,'female',false)"); pg.wait_for_timeout(700)
    check('it follows a voice change made in the main window', pg.evaluate("document.getElementById('voicePill').textContent") == 'เสียงผู้หญิง')
    R.public_models = lambda: [{'id': 'mdl1', 'name': 'เสียงทดสอบ-jp'}]
    as_full(); pg.evaluate("window._voiceSave.showVoice()"); pg.wait_for_timeout(600)
    pr = pg.evaluate("({t:document.getElementById('voicePill').textContent,c:document.getElementById('voicePill').className})")
    check('Full with RVC on: the page names the model', pr['t'] == 'RVC เสียงทดสอบ-jp' and 'rvc' in pr['c'], str(pr))
    app.evaluate("localStorage.setItem('bp3_tts_speed','20');localStorage.setItem('bp3_tts_pitch','-3')")
    calls.clear(); clear_cache()
    pg.fill('#txt', 'ข้อความยาว ๆ จากหน้าบันทึกเสียง https://x.com'); pg.click('#btnMp3')
    pg.wait_for_function("document.getElementById('msg').textContent.includes('บันทึกแล้ว')", timeout=20000)
    pm = pg.evaluate("({m:document.getElementById('msg').textContent,o:getComputedStyle(document.getElementById('btnOpen')).display})")
    saved = sorted(MINE.glob('*.mp3'), key=lambda f: f.stat().st_mtime)
    check('saving from the page: RVC file, speed and pitch from the program, text read as typed', saved and 'RVC เสียงทดสอบ-jp' in pm['m'] and pm['o'] != 'none' and calls and calls[-1][1:] == ('female', '+20%', '-3Hz') and 'https://x.com' in calls[-1][0], str((pm, calls[-1:])))
    pg.reload(); pg.wait_for_timeout(800)
    check('the page shows the same folder', pg.evaluate("document.getElementById('fpath').textContent") == str(MINE))
    pg.click('#btnReset'); pg.wait_for_timeout(700)
    rs = {'page': pg.evaluate("document.getElementById('fpath').textContent"), 'box': app.evaluate("document.querySelector('.tts-folder-path').textContent"), 'btn': pg.evaluate("getComputedStyle(document.getElementById('btnReset')).display")}
    check('use default on the page: the settings box follows, the button hides', rs == {'page': str(DESK), 'box': str(DESK), 'btn': 'none'}, str(rs))
    picked['answer'] = str(MINE); pg.click('#btnPick'); pg.wait_for_timeout(800)
    check('change folder on the page: the main window follows', app.evaluate("document.querySelector('.tts-folder-path').textContent") == str(MINE) and pg.evaluate("document.getElementById('fpath').textContent") == str(MINE))
    check('the typed text is kept when the page is opened again', 'หน้าบันทึกเสียง' in pg.input_value('#txt'))
    pg.fill('#txt', ''); pg.click('#btnWav'); pg.wait_for_timeout(300)
    check('an empty page asks for text', 'กรุณาพิมพ์ข้อความก่อน' in pg.evaluate("document.getElementById('msg').textContent"))
    as_lite(); pg.evaluate("window._voiceSave.showVoice()"); pg.wait_for_timeout(500)
    check('Lite: the page shows the Edge voice', pg.evaluate("document.getElementById('voicePill').textContent") == 'เสียงผู้หญิง')
    pg.evaluate("BP3I18N.setLang('en')"); pg.wait_for_timeout(1000)
    pe = pg.evaluate("({h:document.querySelector('h1').textContent,b:[...document.querySelectorAll('.row button')].map(b=>b.textContent.trim()).slice(0,3),p:document.getElementById('voicePill').textContent,ph:document.getElementById('txt').placeholder})")
    check('the page in English', pe == {'h': 'Save read-aloud voice', 'b': ['🔊 Test listen', '💾 Save MP3', '💾 Save WAV'], 'p': 'Female voice', 'ph': 'Type the text to read'} and pg.evaluate("document.getElementById('btnPick').textContent") == 'Change folder', str(pe))
    pg.evaluate("BP3I18N.setLang('th')")
    br.close()
check('no page errors', not errors, str(errors[:3]))
check('the owner\'s RVC choice is untouched', fp() == rvc_state_before)
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED', f'({sum(res)}/{len(res)})')
sys.exit(0 if all(res) else 1)
