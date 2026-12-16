"""Viewer widget: the 30 shape styles (v3.158) with their picture picker, and the comment count.
usage: python tests/verify_viewer_styles_comments.py"""
import json, os, re, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-vw-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
bridge = launch_dev.chat_bridge
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
js = open('src/composer_legacy_controls.js', encoding='utf-8').read()
themes = re.findall(r'\["([a-z0-9-]+)", "[^"]*"\]', js.split('const VIEWER_THEMES=')[1].split('];')[0])
new = themes[-30:]
css = re.sub(r'/\*.*?\*/', '', open('src/viewer_styles.css', encoding='utf-8').read(), flags=re.S)
check('58 styles in the list, 30 new ones, no name twice (%d)' % len(themes), len(themes) == 58 and len(set(themes)) == 58)
check('every new style has its own look in viewer_styles.css', all(f'.viewer-theme-{n} .viewer-total' in css for n in new), [n for n in new if f'.viewer-theme-{n} .viewer-total' not in css])
check('no url() and no looping animation in the new styles', 'url(' not in css and 'animation' not in css and 'infinite' not in css)
names = js.split('const VIEWER_THEMES=')[1].split('];')[0]
check('new style names have no parentheses', all('(' not in n for n in re.findall(r'"([^"]*)"\]', names)[-30:]))
for page in ('index.html', 'overlay.html', 'composer.html'):
    check(f'dist/{page} loads viewer_styles.css', 'viewer_styles.css' in open(f'dist/{page}', encoding='utf-8').read())
check('dist/viewer_styles.css was built', Path('dist/viewer_styles.css').exists())

ws = [{'id': 'v1', 'type': 'viewer', 'x': 40, 'y': 40, 'width': 520, 'height': 90, 'viewerTheme': 'live-badge', 'viewerMode': 'total'},
      {'id': 'v2', 'type': 'viewer', 'x': 40, 'y': 200, 'width': 520, 'height': 90, 'viewerTheme': 'ticket', 'viewerMode': 'total', 'viewerComments': True, 'viewerCommentIcon': 'heart', 'viewerCommentColor': '#ff0000', 'viewerCommentSide': 'left'}]
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': ws}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
def saved(wid): return [w for w in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if w['id'] == wid][0]
def api_count(): return json.loads(urllib.request.urlopen(B + '/api/chat/comment-count').read())['count']
c0 = api_count()
bridge._on_message('twitch', ChatMessage(platform='twitch', author='tester_a', text='hello one'))
bridge._on_message('youtube', ChatMessage(platform='youtube', author='tester_b', text='hello two'))
bridge._on_message('kick', ChatMessage(platform='kick', author='tester_c', text='own line', extra={'_own_message': True}))
bridge._on_message('twitch', ChatMessage(platform='twitch', author='tester_d', text='', event='sub'))
c1 = api_count()
check('two comments from two platforms count; the streamer\'s own line and a sub do not (%s -> %s)' % (c0, c1), c1 - c0 == 2)
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(2500)
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function("document.querySelectorAll('.widget-type-viewer').length===2", timeout=20000); o.wait_for_timeout(2500)
    check('off by default: no comment count on the first widget', o.evaluate("document.querySelectorAll('[data-widget-id=\"v1\"] .viewer-comments, #widget-v1 .viewer-comments').length") == 0 and o.evaluate("document.querySelectorAll('.viewer-comments').length") == 1)
    order = o.evaluate("[...document.querySelector('.viewer-comments').parentElement.children].map(e=>e.className.split(' ')[0])")
    check('left: the comment count comes before the viewer count (%s)' % order, order[:2] == ['viewer-chip', 'viewer-total'])
    look = o.evaluate("(()=>{const c=document.querySelector('.viewer-comments'),t=document.querySelector('.viewer-comments').parentElement.querySelector('.viewer-total .viewer-ticker'),i=c.querySelector('.viewer-comment-icon');return [getComputedStyle(i).color,c.querySelector('path').getAttribute('d').slice(0,12),getComputedStyle(c.querySelector('.viewer-comment-ticker')).fontFamily===getComputedStyle(t).fontFamily]})()")
    check('icon heart in red, number in the viewer number\'s font (%s)' % look, look[0] == 'rgb(255, 0, 0)' and look[1] == 'M12 3C6.5 3 ' and look[2])
    o.wait_for_function(f"document.querySelector('.viewer-comment-ticker').textContent==='{c1}'", timeout=6000)
    check('OBS shows the count (%s)' % c1, True)
    for i in range(3): bridge._on_message('tiktok', ChatMessage(platform='tiktok', author=f'burst{i}', text='hi'))
    try:
        o.wait_for_function(f"document.querySelector('.viewer-comment-ticker').textContent==='{c1 + 3}'", timeout=6000); ok = True
    except Exception: ok = False
    check('new comments reach OBS within a few seconds (%s)' % o.evaluate("document.querySelector('.viewer-comment-ticker').textContent"), ok)
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_function("window.ComposerStudio && document.getElementById('widget-v1')", timeout=20000); cp.wait_for_timeout(800)
    cp.evaluate("ComposerStudio.openWidgetSettings('v1')"); cp.wait_for_timeout(800)
    tiles = cp.evaluate("[...document.querySelectorAll('#compViewerThemeGallery .vw-tile')].map(t=>t.dataset.vwTheme)")
    check('picker: a picture tile for all 58 styles, the new ones first (%d)' % len(tiles), len(tiles) == 58 and tiles[:30] == new)
    cp.evaluate("document.querySelector('#compViewerThemeGallery [data-vw-theme=\"comic\"]').click()"); cp.wait_for_timeout(800)
    check('clicking a tile saves the style and the canvas follows', saved('v1').get('viewerTheme') == 'comic' and cp.evaluate("!!document.querySelector('#widget-v1 .viewer-theme-comic')"))
    hidden = cp.evaluate("document.getElementById('compViewerCommentIcons').closest('.comp-field-row').style.display")
    check('comment options stay hidden while the switch is off', hidden == 'none')
    cp.evaluate("(()=>{const i=document.getElementById('compViewerComments');i.checked=true;i.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(800)
    check('switching it on saves it and shows the count on the canvas', saved('v1').get('viewerComments') is True and cp.evaluate("!!document.querySelector('#widget-v1 .viewer-comments')"))
    cp.evaluate("ComposerStudio.openWidgetSettings('v1')"); cp.wait_for_timeout(600)
    cp.evaluate("document.querySelector('#compViewerCommentIcons [data-vw-icon=\"forum\"]').click()"); cp.wait_for_timeout(700)
    check('picking an icon saves it', saved('v1').get('viewerCommentIcon') == 'forum' and cp.evaluate("document.querySelector('#widget-v1 .viewer-comments path').getAttribute('d').startsWith('M21 6h-2')"))
    cp.evaluate("(()=>{const i=document.getElementById('compViewerCommentColor');i.value='#00ff00';i.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(700)
    check('icon colour saves', saved('v1').get('viewerCommentColor') == '#00ff00')
    pos = cp.evaluate("[...document.querySelector('#widget-v1 .viewer-comments').parentElement.children].map(e=>e.className.split(' ')[0]).filter(Boolean)")
    check('right is the default: the count comes last (%s)' % pos, pos[-1] == 'viewer-chip' and pos.index('viewer-total') < pos.index('viewer-chip'))
    try:
        cp.wait_for_function(f"document.querySelector('#widget-v1 .viewer-comment-ticker').textContent==='{c1 + 3}'", timeout=5000); ok = True
    except Exception: ok = False
    check('Composer shows the same count', ok)
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
