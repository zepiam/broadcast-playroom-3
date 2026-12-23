"""Broken voice models: found, said in the list, deletable; a catalog model that arrives whole but cannot work is marked for good.
Real model file, real torch, real downloader against a small local file server. usage: python tests/verify_rvc_bad_models.py [picture folder]"""
import io, json, os, pickle, shutil, sys, tempfile, threading, time, zipfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT); os.environ['BP3_TEST_ISOLATE'] = '1'
REAL = next((p for p in (ROOT / 'rvc_models').glob('*.pth')), None) or next((ROOT.parent / 'broadcast playroom dev/rvc_models').glob('*.pth'), None)
if not REAL: print('SKIP no real model on this computer'); sys.exit(0)
import torch, launch_dev, voice_downloader as V
from rvc_service import RVCService, file_problem
from playwright.sync_api import sync_playwright
shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
tmp = Path(tempfile.mkdtemp(prefix='bp3-badrvc-')); M = tmp / 'models'; M.mkdir(); src = tmp / 'src'; src.mkdir(); bad = 0
def check(name, ok, detail=''):
    global bad; bad += not ok; print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail != '' and not ok else ''), flush=True)
good = REAL.read_bytes(); hit = tmp / 'pwned'
class Code:
    def __reduce__(self): return (os.mkdir, (str(hit),))
torch.save({'weight': {}, 'x': Code(), 'pad': torch.zeros(2000)}, str(src / 'code.pth'), pickle_module=pickle)
torch.save({'weight': {'enc_p.emb_phone.weight': torch.zeros(9, 256)}, 'config': [1]}, str(src / 'v1.pth'))
torch.save({'weight': {'enc_p.emb_phone.weight': torch.zeros(9, 256)}, 'config': [1]}, str(src / 'old.pth'), _use_new_zipfile_serialization=False)
flip = bytearray(good); flip[len(flip) // 2] ^= 255
for n, b in {'good.pth': good, 'cut.pth': good[:len(good) // 2], 'page.pth': b'<!DOCTYPE html>' * 200, 'empty.pth': b'', 'flip.pth': bytes(flip)}.items(): (src / n).write_bytes(b)
got = {n: file_problem(src / n) for n in ('good.pth', 'cut.pth', 'page.pth', 'empty.pth', 'flip.pth', 'code.pth', 'v1.pth', 'old.pth')}
check('quick look: cut-off, web page and empty files are broken, others not judged yet', [n for n in got if got[n]] == ['cut.pth', 'page.pth', 'empty.pth'], got)
check('full look finds one wrong byte, and a good file passes', file_problem(src / 'flip.pth', True) == 'damaged' and file_problem(src / 'good.pth', True) == '')

def zipped(name, data):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z: z.writestr(name, data)
    return b.getvalue()
FILES = {'ok/okmodel.pth': good, 'cut/cutmodel.pth': good[:len(good) // 2], 'v1/vone.pth': (src / 'v1.pth').read_bytes(), 'code/hidden.pth': (src / 'code.pth').read_bytes(),
         'drop/dropped.pth': good, 'z/ok.zip': zipped('zipok.pth', good), 'z/bad.zip': zipped('zipbad.pth', good)[:3_000_000], 'z/none.zip': zipped('readme.txt', b'x' * 5000)}
asked = []; dropping = [True]
class Host(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_HEAD(self): self.do_GET()
    def do_GET(self):
        p = self.path.lstrip('/'); d = FILES.get(p)
        if self.command == 'GET': asked.append(p)
        if d is None: self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
        self.send_response(200); self.send_header('Content-Length', str(len(d))); self.end_headers()
        if self.command == 'GET':
            self.wfile.write(d[:len(d) // 2] if p.startswith('drop') and dropping[0] else d)
            if p.startswith('drop') and dropping[0]: self.close_connection = True
files = ThreadingHTTPServer(('127.0.0.1', 0), Host); threading.Thread(target=files.serve_forever, daemon=True).start()
V._hf_resolve_url = lambda repo, path: f'http://127.0.0.1:{files.server_port}/{path}'
f = lambda name, path: V.RemoteVoice(name, 'anime', 60_000_000, 'files', files=[path])
z = lambda name, path: V.RemoteVoice(name, 'vtuber', 60_000_000, 'zip', zip_path=path)
CAT = [f('Okmodel', 'ok/okmodel.pth'), f('Cutmodel', 'cut/cutmodel.pth'), f('Vone', 'v1/vone.pth'), f('Hidden', 'code/hidden.pth'), f('Dropped', 'drop/dropped.pth'),
       f('Gone404', 'gone/gone.pth'), z('Zipok', 'z/ok.zip'), z('Zipbad', 'z/bad.zip'), z('Zipnone', 'z/none.zip'), f('Localcut', 'x/localcut.pth')]
V.get_catalog_voices = lambda: CAT
new = lambda: RVCService(edition='full', model_dir=M, state_file=tmp / 'state.json', roots=[M])
R = new(); R._recycle = lambda paths: [os.remove(p) for p in paths]; launch_dev.rvc_service = R
def wait():
    R.worker.join(120); return R.status()
row = lambda name, r=None: next(m for m in (r or R).public_catalog() if m['name'] == name)
def fetch(i): R.download(i); return wait()
for i, name in ((1, 'Cutmodel'), (2, 'Vone'), (3, 'Hidden'), (7, 'Zipbad'), (8, 'Zipnone')):
    s = fetch(i); check(name + ': whole file that cannot work: error, marked, nothing kept', s['state'] == 'error' and s['error'] == 'โมเดลนี้ใช้ไม่ได้แล้ว' and row(name)['unusable'] and not row(name)['installed'], s)
check('hidden code never ran, and is named as such', not hit.exists() and list(json.loads((M / '.catalog_unusable.json').read_text(encoding='utf-8')).values()) == ['damaged', 'v1', 'code', 'damaged', 'damaged'])
s = fetch(4); check('a dropped connection is not marked', s['state'] == 'error' and not row('Dropped')['unusable'] and not row('Dropped')['installed'], s)
s = fetch(5); check('a server error is not marked', s['state'] == 'error' and not row('Gone404')['unusable'], s)
dropping[0] = False; s = fetch(4); check('and downloads fine the next time', s['state'] != 'error' and row('Dropped')['installed'], s)
for i, name in ((0, 'Okmodel'), (6, 'Zipok')): s = fetch(i); check(name + ' downloads', s['state'] != 'error' and row(name)['installed'] and not row(name)['bad'] and not row(name)['unusable'], s)
n = len(asked)
try: R.download(1); r = ''
except ValueError as e: r = str(e)
check('a marked model is not downloaded again', r == 'โมเดลนี้ใช้ไม่ได้แล้ว' and len(asked) == n, r)
again = new(); check('the mark is kept after a restart', row('Cutmodel', again)['unusable'] and not row('Okmodel', again)['unusable'])
CAT[1].files = ['ok/okmodel.pth']; check('an update that points it at another file clears the mark', not row('Cutmodel')['unusable']); CAT[1].files = ['cut/cutmodel.pth']
check('no download leftovers', not list(M.glob('.download-*')))
for n in ('dropped.pth', 'zipok.pth'): (M / n).unlink()
shutil.copy(src / 'cut.pth', M / 'localcut.pth'); shutil.copy(src / 'v1.pth', M / 'mine-v1.pth'); shutil.copy(src / 'flip.pth', M / 'mine-flip.pth')
mid = lambda stem: next((m for m in R.public_models() if m['name'] == stem), None)
check('list knows the cut-off file at once', mid('localcut')['bad'] == 'damaged' and mid('mine-v1')['bad'] == '' and mid('okmodel')['bad'] == '')

server = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=server.serve_forever, daemon=True).start(); B = f'http://localhost:{server.server_port}'
errors = []
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda g: g.on('pageerror', lambda e: errors.append(str(e))))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("window.BP3Capabilities?.edition==='full'")
    with app.expect_popup() as info: app.locator('#btnRailVoiceSettings').click()
    v = info.value; v.wait_for_selector('#rvcVoiceCard', state='visible'); v.set_viewport_size({'width': 900, 'height': 900})
    pic = lambda n: shots and v.screenshot(path=str(shots / n))
    v.wait_for_selector('#rvcVoiceCard .rvc-bad-models'); box = v.locator('#rvcVoiceCard .rvc-bad-models')
    check('settings say which file is broken', 'localcut' in box.inner_text() and 'ไฟล์เสีย' in box.inner_text() and box.locator('button').count() == 1, box.inner_text())
    check('and it cannot be chosen', v.evaluate("()=>{const o=[...document.querySelector('#winRvcSelect').options];return o.find(x=>x.text.startsWith('localcut')).disabled&&!o.find(x=>x.text.startsWith('okmodel')).disabled}"))
    v.locator('#winRvcSelect').select_option(mid('mine-flip')['id']); v.wait_for_function("document.querySelectorAll('#rvcVoiceCard .rvc-bad-models button').length===2", timeout=30000)
    check('a file with a wrong byte is found when used', 'ไฟล์โมเดลเสีย' in v.locator('#rvcStatusLabel').inner_text(), v.locator('#rvcStatusLabel').inner_text())
    v.locator('#winRvcSelect').select_option(mid('mine-v1')['id']); v.wait_for_function("document.querySelectorAll('#rvcVoiceCard .rvc-bad-models button').length===3", timeout=30000)
    check('so is an RVC v1 model', 'RVC v1' in box.inner_text()); pic('settings.png')
    v.locator('#rvcVoiceCard [onclick="openRvcDownloader()"]').first.click(); v.wait_for_selector('#rvcDownloadDialog[open]')
    r = lambda name: v.locator('#rvcCatalogList .rvc-cat-row', has=v.get_by_text(name, exact=True))
    check('marked model says so and its button is off', 'โมเดลนี้ใช้ไม่ได้แล้ว' in r('Cutmodel').inner_text() and r('Cutmodel').locator('.rvc-cat-download').is_disabled())
    check('other models can still be downloaded', r('Gone404').locator('.rvc-cat-download').is_enabled())
    check('broken installed file: delete only', 'ไฟล์เสีย' in r('Localcut').inner_text() and r('Localcut').locator('button').all_inner_texts() == ['ลบโมเดล'], r('Localcut').locator('button').all_inner_texts())
    check('good model as before', r('Okmodel').locator('.rvc-cat-use').count() == 1 and r('Okmodel').locator('.rvc-cat-play').count() == 1); pic('catalog.png')
    CAT.append(f('Freshbad', 'cut/cutmodel.pth')); v.locator('#rvcDownloadDialog .rvc-cat-footer button').click(); v.locator('#rvcVoiceCard [onclick="openRvcDownloader()"]').first.click()
    r('Freshbad').locator('.rvc-cat-download').click(); v.wait_for_function("[...document.querySelectorAll('.rvc-cat-row.unusable')].some(x=>x.innerText.includes('Freshbad'))", timeout=60000)
    check('download in the window ends with the error and the mark', 'โมเดลนี้ใช้ไม่ได้แล้ว' in v.locator('#rvcCatalogStatus').inner_text() and r('Freshbad').locator('.rvc-cat-download').is_disabled(), v.locator('#rvcCatalogStatus').inner_text())
    r('Localcut').locator('.rvc-cat-delete-bad').click(); v.get_by_role('button', name='ลบ', exact=True).click(); v.wait_for_function("!document.querySelector('.rvc-cat-row.bad')", timeout=10000)
    check('delete works from the list, and it can be downloaded again', not (M / 'localcut.pth').exists() and r('Localcut').locator('.rvc-cat-download').is_enabled())
    v.locator('#rvcDownloadDialog .rvc-cat-footer button').click()
    for left in (1, 0):
        v.locator('#rvcVoiceCard .rvc-bad-delete').first.click(); v.get_by_role('button', name='ลบ', exact=True).click(); v.wait_for_function("n=>document.querySelectorAll('#rvcVoiceCard .rvc-bad-delete').length===n", arg=left, timeout=10000)
    check('and from the settings; the box is gone, the good model stays', [q.name for q in M.glob('*.pth')] == ['okmodel.pth'] and v.locator('.rvc-bad-models').count() == 0)
    def imp(name):
        with v.expect_file_chooser() as c: v.locator('#rvcVoiceCard [onclick="importRvcModelFile()"]').click()
        c.value.set_files(str(src / name)); v.wait_for_timeout(2500)
    imp('flip.pth'); check('a broken file is not imported', not (M / 'flip.pth').exists() and not list(M.glob('*.partial')))
    imp('good.pth'); check('a good file is', (M / 'good.pth').exists())
    v.locator('#winRvcSelect').select_option(mid('okmodel')['id'])
    for _ in range(240):
        if R.status()['state'] in ('ready', 'error'): break
        time.sleep(.25)
    check('a good model loads and is used', R.status()['state'] == 'ready' and R.status()['loaded'], R.status())
    br.close()
en = (ROOT / 'src/i18n_en.js').read_text(encoding='utf-8')
check('English for every new text', all(f'"{t}":' in en for t in ('ไฟล์เสีย', 'มีโค้ดแฝง', 'RVC v1 ใช้ไม่ได้', 'โมเดลนี้ใช้ไม่ได้แล้ว')))
check('no page errors', not errors, errors)
R.select(None, False); shutil.rmtree(tmp, ignore_errors=True)
print('BAD', bad); os._exit(1 if bad else 0)
