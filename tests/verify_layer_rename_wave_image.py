"""Composer: double-click a layer's name to rename it (Enter / clicking away saves, Esc cancels, empty keeps the old name).
Waveform ring styles: pick the centre picture from the PC (cut into a circle), remove it, or untick it so only the outer wave is left.
usage: python tests/verify_layer_rename_wave_image.py"""
import json, os, struct, sys, tempfile, threading, urllib.request, zlib
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-rename-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.playroom_media.root = tmp / 'uploads'
widgets = [{'id': 'w1', 'type': 'audio_wave', 'title': 'Waveform', 'x': 200, 'y': 150, 'width': 600, 'height': 600, 'z': 2, 'awStyle': 'ring', 'awGlow': False},
           {'id': 't1', 'type': 'text', 'title': 'ข้อความ', 'x': 1000, 'y': 100, 'width': 400, 'height': 100, 'z': 1, 'textMode': 'static', 'text': 'x'}]
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': widgets}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def saved(wid):
    return [w for w in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if w['id'] == wid][0]
def png(path, w, h, rgb):
    raw = b''.join(b'\x00' + bytes(rgb) * w for _ in range(h))
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw)) + ch(b'IEND', b''))
pic = tmp / 'my face.png'; png(pic, 300, 160, (230, 20, 20))   # wide red picture

# pixel at a spot of the ring widget's canvas, given as a multiple of the ring radius R from the centre
PIX = """((k,deg)=>{const c=document.querySelector('#widget-w1 canvas');const d=c.getContext('2d');const R=Math.min(c.width,c.height)*0.27;
  const a=deg*Math.PI/180;const x=Math.round(c.width/2+Math.cos(a)*R*k),y=Math.round(c.height/2+Math.sin(a)*R*k);return Array.from(d.getImageData(x,y,1,1).data)})"""
red = lambda p: p[3] > 200 and p[0] > 180 and p[1] < 80 and p[2] < 80

with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1500, 'height': 1000}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    page = ctx.new_page(); page.goto(B + '/index.html'); page.wait_for_function("typeof openToolWindow==='function'"); page.wait_for_timeout(1200)
    with page.expect_popup() as info: page.evaluate("openToolWindow('composer')")
    c = info.value; c.wait_for_load_state('domcontentloaded'); c.set_viewport_size({'width': 1500, 'height': 1000}); c.wait_for_timeout(2500)
    item = lambda: c.locator('.composer-layer-item[data-id="w1"]')
    name = lambda: item().locator('.composer-layer-name').inner_text().strip()

    # ---- 1. rename ----
    item().locator('.composer-layer-name').dblclick(); c.wait_for_timeout(300)
    inp = c.locator('.composer-layer-rename')
    check('double-click on the name opens a name box with the old name selected',
          inp.count() == 1 and inp.input_value() == 'Waveform' and c.evaluate("(()=>{const i=document.querySelector('.composer-layer-rename');return document.activeElement===i&&i.selectionStart===0&&i.selectionEnd===i.value.length})()"))
    c.keyboard.type('คลื่นเสียงไมค์'); c.keyboard.press('Delete'); c.keyboard.press('Backspace'); c.keyboard.type('์')
    check('Delete / Backspace while typing do not delete the widget', c.evaluate("ComposerStudio.getActivePage().widgets.some(w=>w.id==='w1')"))
    c.keyboard.press('Enter'); c.wait_for_timeout(800)
    check('Enter saves the new name (list and saved layout)', name() == 'คลื่นเสียงไมค์' and saved('w1').get('title') == 'คลื่นเสียงไมค์' and c.locator('.composer-layer-rename').count() == 0, f'{name()} / {saved("w1").get("title")}')
    item().locator('.composer-layer-name').dblclick(); c.wait_for_timeout(300); c.keyboard.type('ไม่เอา'); c.keyboard.press('Escape'); c.wait_for_timeout(600)
    check('Esc cancels and keeps the Composer window open', not c.is_closed() and name() == 'คลื่นเสียงไมค์' and saved('w1').get('title') == 'คลื่นเสียงไมค์')
    item().locator('.composer-layer-name').dblclick(); c.wait_for_timeout(300); c.keyboard.press('Control+A'); c.keyboard.press('Backspace'); c.keyboard.press('Enter'); c.wait_for_timeout(600)
    check('an empty name keeps the old name', name() == 'คลื่นเสียงไมค์' and saved('w1').get('title') == 'คลื่นเสียงไมค์')
    c.locator('.composer-layer-item[data-id="t1"] .composer-layer-name').dblclick(); c.wait_for_timeout(300)
    c.keyboard.type('หัวข้อ   ไลฟ์'); c.mouse.click(5, 990); c.wait_for_timeout(800)
    check('clicking away saves too (extra spaces tidied)', saved('t1').get('title') == 'หัวข้อ ไลฟ์', saved('t1').get('title'))
    check('renaming changes nothing else (position, type, order)', saved('t1')['x'] == 1000 and saved('w1')['type'] == 'audio_wave' and saved('w1')['z'] == 2)
    item().locator('.composer-layer-name').click(); c.wait_for_timeout(400)
    check('a single click still just selects the layer', c.evaluate("ComposerStudio.getState().selectedWidgetId") == 'w1' and c.locator('.composer-layer-rename').count() == 0)
    item().locator('[data-action="toggle-lock"]').dblclick(); c.wait_for_timeout(400)
    check('double-click on the layer buttons does not open the name box', c.locator('.composer-layer-rename').count() == 0)
    if saved('w1').get('locked'): item().locator('[data-action="toggle-lock"]').click(); c.wait_for_timeout(400)

    # ---- 2. waveform centre picture ----
    c.evaluate("ComposerStudio.openWidgetSettings('w1')"); c.wait_for_timeout(1000)
    c.evaluate("document.querySelector('[data-aw-acc=\"icon\"]')?.click()"); c.wait_for_timeout(300)
    check('ring style: a "choose image from PC" button and a link box', c.locator('#awImgPick').count() == 1 and c.locator('#awImg').count() == 1)
    check('no picture yet: the middle shows the person icon, not red', not red(c.evaluate(PIX + "(0,0)")))
    with c.expect_file_chooser() as fc: c.locator('#awImgPick').click()
    fc.value.set_files(str(pic)); c.wait_for_timeout(1500)
    url = saved('w1').get('awImg', '')
    check('the picked picture is stored in the app and saved on the widget (%s)' % url[:40], url.startswith('/playroom-media/') and len(list((tmp / 'uploads').glob('*.png'))) == 1)
    check('the settings show a round preview and a remove button',
          c.evaluate("(()=>{const i=document.querySelector('#awImgPrev img');return !!i&&getComputedStyle(i.parentElement).borderRadius==='50%'})()") and c.locator('#awImgClear').count() == 1)
    c.wait_for_timeout(600)
    mid, edge, corner = c.evaluate(PIX + "(0,0)"), c.evaluate(PIX + "(0.9,0)"), c.evaluate(PIX + "(0.97,45)")
    out = c.evaluate(PIX + "(0.85,-90)")
    check('the picture fills the middle circle (%s %s %s %s)' % (mid, edge, corner, out), red(mid) and red(edge) and red(corner) and red(out))
    sq = c.evaluate(PIX + "(1.03,45)")
    check('it is cut into a circle: just outside the circle is not the picture (%s)' % sq, not red(sq))
    c.evaluate("(()=>{const e=document.getElementById('awIcon');e.checked=false;e.dispatchEvent(new Event('change',{bubbles:true}))})()"); c.wait_for_timeout(900)
    check('untick: saved as no picture', saved('w1').get('awIcon') is False)
    mids = [c.evaluate(PIX + f"({k},{d})") for k in (0, 0.5, 0.9) for d in (0, 120, 240)]
    ring = sum(1 for d in range(0, 360, 10) if c.evaluate(PIX + f"(1.15,{d})")[3] > 40)
    check('untick: the middle is empty, only the outer wave is drawn (%d of 36 points on the wave)' % ring, all(m[3] == 0 for m in mids) and ring >= 8, str(mids[:2]))
    check('untick: the picture fields hide and a note says only the wave is shown',
          c.locator('#awImgPick').count() == 0 and 'ไม่แสดงรูป เหลือเฉพาะวงคลื่น' in c.evaluate("document.querySelector('[data-aw-sec=\"icon\"]').textContent"))
    c.evaluate("(()=>{const e=document.getElementById('awIcon');e.checked=true;e.dispatchEvent(new Event('change',{bubbles:true}))})()"); c.wait_for_timeout(900)
    check('tick again: the picture comes back', saved('w1').get('awIcon') is True and red(c.evaluate(PIX + "(0,0)")))
    c.locator('#awImgClear').click(); c.wait_for_timeout(900)
    check('remove picture: back to the person icon', 'awImg' not in saved('w1') and not red(c.evaluate(PIX + "(0,0)")) and c.evaluate(PIX + "(0,0)")[3] > 200)
    bad = tmp / 'notes.txt'; bad.write_text('x')
    with c.expect_file_chooser() as fc: c.locator('#awImgPick').click()
    fc.value.set_files(str(bad)); c.wait_for_timeout(900)
    check('a file that is not a picture is refused', 'awImg' not in saved('w1'))
    c.evaluate("document.querySelector('[data-aw-acc=\"style\"]')?.click()"); c.wait_for_timeout(300)
    c.evaluate("document.querySelector('[data-aw-style=\"orb\"]').click()"); c.wait_for_timeout(800)
    check('the glowing orb style (no centre picture) has no picture settings', c.locator('#awIcon').count() == 0)

    # ---- overlay shows the picked picture too ----
    c.evaluate("document.querySelector('[data-aw-style=\"ring\"]')?.click()"); c.wait_for_timeout(600)
    c.evaluate("document.querySelector('[data-aw-acc=\"icon\"]')?.click()"); c.wait_for_timeout(300)
    with c.expect_file_chooser() as fc: c.locator('#awImgPick').click()
    fc.value.set_files(str(pic)); c.wait_for_timeout(1500)
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function("document.querySelector('[data-aw-w] canvas')", timeout=15000); o.wait_for_timeout(1500)
    ok = o.evaluate("fetch(" + json.dumps(saved('w1')['awImg']) + ").then(r=>r.ok&&r.headers.get('content-type').startsWith('image/'))")
    check('the overlay page can load the picked picture', ok)
    o.close()
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
