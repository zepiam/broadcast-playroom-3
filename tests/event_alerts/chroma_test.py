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
import subprocess, io
from PIL import Image, ImageDraw
MEDIA = Path(tmp) / 'media'; MEDIA.mkdir()
def make(name, bg):
    im = Image.new('RGB', (400, 300), bg); d = ImageDraw.Draw(im); d.rectangle([150, 100, 250, 200], fill=(230, 20, 20)); im.save(MEDIA / name)
make('green.png', (0, 255, 0)); make('black.png', (0, 0, 0)); make('blue.png', (0, 71, 255)); make('pink.png', (255, 0, 200))
import imageio_ffmpeg
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-loop', '1', '-i', str(MEDIA / 'green.png'), '-t', '3', '-r', '15', '-pix_fmt', 'yuv420p', '-c:v', 'libx264', str(MEDIA / 'green.mp4')], capture_output=True)
class H2(H):
    def do_GET(self):
        if self.path.startswith('/testmedia/'):
            f = MEDIA / self.path.split('/')[-1]; b = f.read_bytes()
            self.send_response(200); self.send_header('Content-Type', 'video/mp4' if f.suffix == '.mp4' else 'image/png'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b); return
        super().do_GET()
srv.shutdown()
srv = ThreadingHTTPServer(('127.0.0.1', 0), H2); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_port}'
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
CASES = [('twitch:sub', 'green.png', 'image', 'green', None), ('twitch:bits', 'black.png', 'image', 'black', None), ('twitch:raid', 'blue.png', 'image', 'blue', None),
         ('youtube:sub', 'pink.png', 'image', 'custom', '#ff00c8'), ('kick:sub', 'green.mp4', 'video', 'green', None), ('kick:bits', 'green.png', 'image', 'none', None)]
cfg = api('/api/event-alerts/config')
for k, a in cfg['alerts'].items(): a.update(duration=4, soundUrl='', textAnim='none', enterAnim='fade')
cfg['global']['gap'] = 0
for key, f, typ, mode, col in CASES:
    cfg['alerts'][key].update(mediaUrl=BASE + '/testmedia/' + f, mediaType=typ, keyMode=mode, layout='over', x=0, y=0, w=800, h=600, title=' ', subtitle='', showMessage=False, keyColor=col or '#00ff00')
api('/api/event-alerts/config', cfg)
rec('settings saved with the key options', api('/api/event-alerts/config')['alerts']['youtube:sub']['keyMode'] == 'custom')
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge', args=['--autoplay-policy=no-user-gesture-required']); ctx = b.new_context(viewport={'width': 1920, 'height': 1080}); errs = []
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    m = ctx.new_page(); m.on('pageerror', lambda e: errs.append('main: ' + str(e)[:150])); m.goto(BASE + '/index.html'); m.wait_for_timeout(5000)   # the OBS page hides itself while the app is closed
    ov = ctx.new_page(); ov.on('pageerror', lambda e: errs.append('ov: ' + str(e)[:150])); ov.goto(BASE + '/?p=1'); ov.wait_for_timeout(3500)
    for key, f, typ, mode, col in CASES:
        ov.evaluate(f"window.BP3EventAlert.test('{key}')"); ov.wait_for_timeout(1500)
        png = ov.screenshot(omit_background=True, clip={'x': 0, 'y': 0, 'width': 800, 'height': 600})
        im = Image.open(io.BytesIO(png)).convert('RGBA')
        has_canvas = ov.evaluate("!!document.querySelector('.bp3ea-media canvas')")
        # rendered media area (object-fit: contain inside the element box)
        r = ov.evaluate("(() => { const e = document.querySelector('.bp3ea-media canvas') || document.querySelector('.bp3ea-media img:not(.bp3ea-keysrc), .bp3ea-media video:not(.bp3ea-keysrc)'); const b = e.getBoundingClientRect(); const nw = e.width && e.tagName === 'CANVAS' ? e.width : (e.naturalWidth || e.videoWidth), nh = e.tagName === 'CANVAS' ? e.height : (e.naturalHeight || e.videoHeight); const k = Math.min(b.width / nw, b.height / nh); const w = nw * k, h = nh * k; return [b.x + (b.width - w) / 2, b.y + (b.height - h) / 2, w, h]; })()")
        im.save(os.path.join(OUT, 'chroma_%s.png' % key.replace(':', '_')))
        corner = im.getpixel((int(r[0] + r[2] * 0.08), int(r[1] + r[3] * 0.08))); centre = im.getpixel((int(r[0] + r[2] * 0.42), int(r[1] + r[3] * 0.37)))   # inside the red square, clear of the title text
        if mode == 'none':
            rec('%s without removal: background stays (%s)' % (key, corner), not has_canvas and corner[3] == 255 and corner[1] > 200)
        else:
            rec('%s %s %s: background transparent %s, red square kept %s, fills the box (%dx%d)' % (key, typ, mode, corner, centre, r[2], r[3]), r[2] > 780 and has_canvas and corner[3] < 20 and centre[3] > 230 and centre[0] > 180 and centre[1] < 80)
        ov.wait_for_timeout(3200)
        if key == 'kick:sub':
            rec('GL context released after the alert ends', ov.evaluate("!document.querySelector('.bp3ea-media canvas')"))
    st = ctx.new_page(); st.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150])); st.set_viewport_size({'width': 1360, 'height': 900})
    st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(3500)
    st.locator('.ast-item[data-key="youtube:sub"]').click(); st.wait_for_timeout(500)
    labels = st.locator('#astSettings .ast-row > label').all_text_contents()
    rec('settings show background removal controls %s' % [l for l in labels if l in ('พื้นหลัง', 'สีพื้นหลัง', 'ความใกล้เคียงสี', 'ความนุ่มของขอบ', 'ลดสีเลอะที่ขอบ')],
        all(x in labels for x in ('พื้นหลัง', 'สีพื้นหลัง', 'ความใกล้เคียงสี', 'ความนุ่มของขอบ', 'ลดสีเลอะที่ขอบ')))
    rec('preview on the settings canvas uses the key', st.locator('.ast-box.sel .bp3ea-media canvas').count() == 1)
    st.locator('#astSettings select.ast-sel').first.select_option('black'); st.wait_for_timeout(1200)
    labels = st.locator('#astSettings .ast-row > label').all_text_contents()
    rec('black screen mode: darkness slider, no colour / spill', 'ความมืดที่ตัด' in labels and 'สีพื้นหลัง' not in labels and 'ลดสีเลอะที่ขอบ' not in labels and api('/api/event-alerts/config')['alerts']['youtube:sub']['keyMode'] == 'black')
    st.locator('.ast-box.sel').screenshot(path=os.path.join(OUT, 'chroma_preview.png'))
    for _ in range(25):
        st.locator('#astSettings .ast-range').nth(1).fill(str(_ * 4)); st.wait_for_timeout(30)
    st.wait_for_timeout(800)
    rec('many slider moves do not break the preview (WebGL contexts are released)', st.locator('.ast-box.sel .bp3ea-media canvas').count() == 1 and not [e for e in errs if 'WebGL' in e])
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
