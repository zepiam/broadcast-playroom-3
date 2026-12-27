"""PNG Avatar default pictures: a layout saved with the old default shows the new set, so does one saved with the old female set; the male set
and the user's own pictures stay, and an updated old install (new pictures only in dist/) finds them too."""
import importlib.util, os, shutil, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
os.environ['BP3_TEST_ISOLATE'] = '1'
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
import launch_dev
res = []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
ROLES = ('idle', 'talk', 'blink_idle', 'blink_talk')
# 1) an updated old install: src/assets has only the first install's pictures, dist/ has the new ones
for inner in ('', '_internal'):
    t = Path(tempfile.mkdtemp(prefix='bp3-avt-')); d = t / inner; (d / 'src/assets/avatar').mkdir(parents=True)
    shutil.copy(ROOT / 'legacy_media.py', d); shutil.copytree(ROOT / 'dist/assets/avatar', t / 'dist/assets/avatar')
    for f in ROOT.glob('src/assets/avatar/*.png'): shutil.copy(f, d / 'src/assets/avatar')
    spec = importlib.util.spec_from_file_location('lm_copy', d / 'legacy_media.py'); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    got = {p: [getattr(m.find_media(f'/avatar-preset/{p}/{r}', {}), 'name', None) for r in ROLES] for p in ('man', 'boy', 'girl')}
    check(f'updated install finds every set ({inner or "root"})', got == {'man': [f'default{i}.webp' for i in range(1, 5)], 'boy': [f'man{i}.png' for i in range(1, 5)], 'girl': [f'default{i}.webp' for i in range(1, 5)]}, '' if len(got) == 3 else str(got))
    shutil.rmtree(t)
# 2) the OBS page and the Composer
tmp = Path(tempfile.mkdtemp(prefix='bp3-avt-')); launch_dev.LAYOUT_FILE = str(tmp / 'layout.json')
def layout(*widgets):
    launch_dev._LAYOUT_CACHE = None; launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'P', 'widgets': list(widgets)}]})
layout()
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_port}'
OWN = './assets/twitch.png'; errors = []
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width': 1500, 'height': 1000}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda g: g.on('pageerror', lambda e: errors.append(str(e)[:150])))
    for name, keys, size in (('saved with the old default: new pictures', {'avatar_preset': 'man'}, [572, 965]), ('saved with the old female set: new pictures', {'avatar_preset': 'girl'}, [572, 965]),
                             ('male set can still be chosen', {'avatar_preset': 'boy'}, [432, 500]), ("the user's own pictures stay", {'avatar_preset': '', 'avatar_idle_url': OWN, 'avatar_talk_url': OWN}, None)):
        layout(dict(id='a', type='avatar', x=100, y=100, width=320, height=400, avatar_mode='tts', **keys)); o = ctx.new_page(); o.goto(B + '/?p=1')
        o.wait_for_function("()=>{const l=[...document.querySelectorAll('.avatar-img')].filter(i=>i.getAttribute('src'));return l.length&&l.every(i=>i.naturalWidth)}", timeout=10000)
        im = o.evaluate("()=>[...document.querySelectorAll('.avatar-img')].filter(i=>i.getAttribute('src')).map(i=>[i.getAttribute('src'),i.naturalWidth,i.naturalHeight])")
        check(name, (len(im) == 4 and all(x[1:] == size for x in im)) if size else all(x[0] == OWN for x in im), '')
        saved = launch_dev.get_layout()['pages'][0]['widgets'][0]; check('  its settings are not changed', all(saved.get(k) == v for k, v in keys.items())); o.close()
    check('sent as a WebP picture', ctx.request.get(B + '/avatar-preset/man/idle').headers['content-type'] == 'image/webp')
    layout(); app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_timeout(1200)
    with ctx.expect_page() as i: app.evaluate("()=>{openToolWindow('composer')}")
    q = i.value; q.wait_for_timeout(1300); q.locator('.btn-add-widget[data-widget-type="avatar"]').click(); q.wait_for_timeout(500); q.locator('.composer-layer-item .btn-layer-setting').first.click(); q.wait_for_timeout(900)
    s = q.locator('#compLegacy_avatar_preset'); opts = s.locator('option').all_inner_texts()
    check('a new widget starts with the new pictures', q.evaluate("()=>document.querySelector('.av-idle').naturalWidth") == 572 and s.input_value() == 'girl', '')
    check('  all three choices are listed', opts == ['รูปภาพของฉัน', 'หญิง', 'ชาย'], str(opts))
    layout(dict(id='a', type='avatar', x=100, y=100, width=320, height=400, avatar_mode='tts', avatar_preset='man')); q.close(); app.close()
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_timeout(1200)   # a fresh app page: the old one still thinks its Composer is open
    with ctx.expect_page() as i: app.evaluate("()=>{openToolWindow('composer')}")
    q = i.value; q.wait_for_timeout(1300); q.locator('.composer-layer-item .btn-layer-setting').first.click(); q.wait_for_timeout(900)
    s = q.locator('#compLegacy_avatar_preset'); seen = [s.evaluate('e=>e.selectedOptions[0].textContent'), s.locator('option').count()]
    check('an old default layout shows as the female character in the list', seen == ['หญิง', 3], str(seen))
    check('no page errors', not errors, '; '.join(errors[:3])); br.close()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
