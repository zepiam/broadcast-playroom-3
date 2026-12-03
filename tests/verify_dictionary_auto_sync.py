"""Replace page: the "ซิงค์อัตโนมัติ" switch (default ON) makes the program look for new Men9ch Wiki words each time it
opens and load them by itself. The automatic sync only ADDS new words: a word the user already has keeps the user's
reading (the sync button still updates them, as before). Off = no fetch at start-up. A fake local wiki is used, never
the real men9ch.com, and the project's own replace_words.json is never touched.
usage: python tests/verify_dictionary_auto_sync.py"""
import hashlib, json, os, sys, tempfile, threading, time, urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
PROJECT_DICT = ROOT / 'replace_words.json'
fp = lambda p: hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
project_before = fp(PROJECT_DICT)
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)

# fake Men9ch Wiki
WIKI = {'replace_words': {'gg': {'read': 'กู๊ดเกม'}, 'lol': 'แอลโอแอล', 'newword': 'คำใหม่จากวิกิ'}}
hits = []
class Wiki(BaseHTTPRequestHandler):
    def do_GET(self):
        hits.append(self.path); body = json.dumps(WIKI, ensure_ascii=False).encode('utf-8')
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
wiki = ThreadingHTTPServer(('127.0.0.1', 0), Wiki); threading.Thread(target=wiki.serve_forever, daemon=True).start()
WIKI_URL = f'http://127.0.0.1:{wiki.server_port}/wiki.json'

tmp = Path(tempfile.mkdtemp(prefix='bp3-dictsync-')); DFILE = tmp / 'replace_words.json'
def write_local(extra=None):
    d = {'type': 'replace_words', 'last_sync': 'old', 'total': 2, 'replace_words': {'gg': 'จีจี ของฉันเอง', '{URL}': 'แนบลิงก์'}}
    d.update(extra or {}); DFILE.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
write_local()
import dictionary_manager as dm
dm.DICT_FILE = str(DFILE); dm.OFFICIAL_DICT_URL = WIKI_URL
def fresh():
    m = dm.DictionaryManager.__new__(dm.DictionaryManager); m._words = {}; m._last_sync_time = ''; m._auto_sync = True; m.load_local(); return m

m = fresh()
check('switch is ON by default (old files have no setting)', m.get_all()['auto_sync'] is True)
t = m.start_auto_sync(); t.join(15)
w = m.get_all()['replace_words']
check('start-up sync fetched the wiki once, in the background', len(hits) == 1 and t is not None and t.daemon, str(hits))
check('new wiki words were loaded by themselves', w.get('newword') == 'คำใหม่จากวิกิ' and w.get('lol') == 'แอลโอแอล', str(w))
check("the user's own reading of a word is kept by the automatic sync", w.get('gg') == 'จีจี ของฉันเอง', w.get('gg'))
saved = json.loads(DFILE.read_text(encoding='utf-8'))
check('new words saved to the local list', saved['replace_words'].get('newword') == 'คำใหม่จากวิกิ' and saved.get('auto_sync') is True)
n0 = len(hits); t = m.start_auto_sync(); t.join(15); s2 = json.loads(DFILE.read_text(encoding='utf-8'))
check('no new words: nothing rewritten, last sync time unchanged', len(hits) == n0 + 1 and s2.get('last_sync') == saved.get('last_sync'))
r = m.sync_remote()
check('the sync button still updates words from the wiki (as before)', r.get('success') and m.get_all()['replace_words'].get('gg') == 'กู๊ดเกม')
write_local(); m = fresh()
r = m.set_auto_sync(False)
check('switch OFF is saved', r == {'success': True, 'auto_sync': False} and json.loads(DFILE.read_text(encoding='utf-8')).get('auto_sync') is False)
m2 = fresh(); n0 = len(hits); t = m2.start_auto_sync(); time.sleep(1)
check('OFF after a restart: no fetch at start-up', m2.get_all()['auto_sync'] is False and t is None and len(hits) == n0)
m2.set_auto_sync(True); m3 = fresh(); dm.OFFICIAL_DICT_URL = 'http://127.0.0.1:9/none'
t = m3.start_auto_sync(); t.join(20)
check('no internet: start-up goes on, local words kept', m3.get_all()['replace_words'].get('gg') == 'จีจี ของฉันเอง' and len(m3.get_all()['replace_words']) == 2)
dm.OFFICIAL_DICT_URL = WIKI_URL

# real settings page: the switch next to the sync button
write_local()
import launch_dev
launch_dev.dict_manager._words = {}; launch_dev.dict_manager.load_local()   # same module: it now reads the temp file
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
from playwright.sync_api import sync_playwright
SW = "(()=>{const b=document.getElementById('chkDictAutoSync');return b?b.checked:null})()"
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1400, 'height': 900})
    ctx.route('https://**/*', lambda r: r.abort()); ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    page = ctx.new_page(); page.goto(B + '/index.html'); page.wait_for_function("typeof openToolWindow==='function'"); page.wait_for_timeout(1500)
    with page.expect_popup() as info: page.locator('#btnRailSettings').click()
    st = info.value; st.wait_for_load_state('domcontentloaded'); st.wait_for_timeout(1500)
    st.locator('#nav-sec-replace').click(); st.wait_for_timeout(1500)
    check('Replace page: the switch is there, ON', st.evaluate(SW) is True and st.locator('#dictAutoSyncWrap').is_visible())
    geo = st.evaluate("""(()=>{const w=document.getElementById('dictAutoSyncWrap').getBoundingClientRect();const s=[...document.querySelectorAll('button')].find(b=>b.textContent.includes('ซิงค์คลังศัพท์'));const r=s.getBoundingClientRect();
      return {sameRow:Math.abs(w.top-r.top)<2&&Math.abs(w.height-r.height)<2,rightOf:w.left>=r.right,gap:Math.round(w.left-r.right),text:document.getElementById('dictAutoSyncWrap').textContent.trim()}})()""")
    check('sits right after the sync button, same row and height', geo['sameRow'] and geo['rightOf'] and geo['gap'] < 16 and geo['text'] == 'ซิงค์อัตโนมัติ', str(geo))
    st.locator('#dictAutoSyncWrap').click(); st.wait_for_timeout(1200)
    check('click: OFF, saved by the program', st.evaluate(SW) is False and json.loads(DFILE.read_text(encoding='utf-8')).get('auto_sync') is False and launch_dev.dict_manager.get_all()['auto_sync'] is False)
    st.reload(); st.wait_for_timeout(1500); st.locator('#nav-sec-replace').click(); st.wait_for_timeout(1500)
    check('settings reopened: still OFF', st.evaluate(SW) is False)
    st.locator('#dictAutoSyncWrap').click(); st.wait_for_timeout(1200)
    check('click again: ON and saved', st.evaluate(SW) is True and json.loads(DFILE.read_text(encoding='utf-8')).get('auto_sync') is True)
    st.locator('#nav-sec-replace').screenshot(path=str(tmp / 'nav.png'))
    st.screenshot(path=str(Path(os.environ.get('BP3_SHOT_DIR', tmp)) / 'dict_autosync.png'))
    req = urllib.request.Request(B + '/api/dictionary/auto-sync', data=b'{"on": false}', headers={'Content-Type': 'application/json', 'Origin': 'https://evil.example'})
    try: urllib.request.urlopen(req); code = 200
    except urllib.error.HTTPError as e: code = e.code
    check('a web page from another site cannot change it (403)', code == 403 and launch_dev.dict_manager.get_all()['auto_sync'] is True, str(code))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown(); wiki.shutdown()
check("the project's replace_words.json was not touched", fp(PROJECT_DICT) == project_before)
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
