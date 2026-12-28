"""Tutorial window against a pretend men9ch.com: fetching, checking, keeping, offline reading and the page itself.
usage: python tests/verify_tutorial_window.py [picture folder] [folder with sample pictures] (after npm run build)"""
import base64, hashlib, io, json, os, sys, tempfile, threading, time, types, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
tmp = Path(tempfile.mkdtemp(prefix='bp3-tut-')); os.environ.update(BP3_TEST_ISOLATE='1', BP3_DATA_DIR=str(tmp))
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None; SAMPLES = Path(sys.argv[2]) if len(sys.argv) > 2 else None
from PIL import Image, ImageDraw
class Site(BaseHTTPRequestHandler):
    files, doc, agents, asked, down = {}, {'schema': 1, 'revision': 0, 'sections': []}, set(), [], False
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def do_GET(self):
        Site.agents.add(self.headers.get('User-Agent')); Site.asked.append(self.path)
        name = self.path.rsplit('/', 1)[1]; code, data, head = 404, b'', {}
        if Site.down: code = 503
        elif self.path == '/api/bp3/tutorial':
            data = json.dumps(Site.doc, ensure_ascii=False).encode(); tag = 'W/"%s"' % hashlib.md5(data).hexdigest(); head = {'ETag': tag, 'Content-Type': 'application/json'}
            code = 304 if self.headers.get('If-None-Match') == tag else 200; data = b'' if code == 304 else data
        elif self.path.startswith('/api/bp3/tutorial-media/') and name in Site.files: code, data = 200, Site.files[name]
        self.send_response(code); [self.send_header(k, v) for k, v in head.items()]; self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)
site = ThreadingHTTPServer(('127.0.0.1', 0), Site); threading.Thread(target=site.serve_forever, daemon=True).start(); SITE = f'http://127.0.0.1:{site.server_port}'
os.environ['BP3_MEN9CH_URL'] = SITE
import launch_dev as L
from tutorial_service import Tutorial, clean
from playwright.sync_api import sync_playwright
srv = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_port}'
res, errs = [], []
def check(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d != '' and not ok else ''), flush=True)
def media(data, ext, w, h, **more):
    sha = hashlib.sha256(data).hexdigest(); Site.files[f'{sha}.{ext}'] = data
    return {'type': 'video' if ext == 'webm' else 'image', 'url': f'{SITE}/api/bp3/tutorial-media/{sha}.{ext}', 'width': w, 'height': h, 'bytes': len(data), 'sha256': sha, **more}
def picture(color, sample=''):
    if SAMPLES and sample: im = Image.open(SAMPLES / sample).convert('RGB')
    else: im = Image.new('RGB', (1280, 720), color); ImageDraw.Draw(im).rounded_rectangle((340, 200, 940, 520), 40, fill='white')
    out = io.BytesIO(); im.save(out, 'PNG'); return media(out.getvalue(), 'png', *im.size)
RECORD = """async()=>{const c=document.createElement('canvas');c.width=640;c.height=360;const x=c.getContext('2d'),r=new MediaRecorder(c.captureStream(25),{mimeType:'video/webm'}),d=[];r.ondataavailable=e=>d.push(e.data);
 const end=new Promise(k=>r.onstop=k);r.start();for(let i=0;i<30;i++){x.fillStyle='#20406b';x.fillRect(0,0,640,360);x.fillStyle='#fff';x.beginPath();x.arc(60+i*17,180,42,0,7);x.fill();await new Promise(k=>setTimeout(k,40))}
 r.stop();await end;const b=new Uint8Array(await new Blob(d).arrayBuffer());let s='';b.forEach(v=>s+=String.fromCharCode(v));return btoa(s)}"""
def T(th, en=''): return {'type': 'text', 'text': {'th': th, 'en': en}}
def M(th, en=None): return {'type': 'media', 'media': {'th': th, 'en': en}}
def LINK(to): return {'type': 'link', 'to': to, 'text': {'th': 'กดดูวิธี', 'en': 'See how'}}
def page(i, text, th=None, en=None, text_en=''): return {'id': i, 'blocks': ([M(th, en)] if th else []) + [T(text, text_en)], 'spots': []}
def topic(i, th, en, *pages): return {'id': i, 'title': {'th': th, 'en': en}, 'pages': list(pages)}
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1120, 'height': 800}, locale='th-TH')
    pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto('about:blank'); clip = base64.b64decode(pg.evaluate(RECORD))
    asked = len(Site.asked); home = ctx.new_page(); home.goto(B + '/index.html'); home.wait_for_timeout(1500)
    check('nothing is asked while the window is closed', len(Site.asked) == asked and home.locator('#win-tutorial').is_hidden()); home.close()
    pg.goto(B + '/index.html?popout=tutorial'); pg.wait_for_selector('.tu-empty b')
    def until(js, ms=8000):
        try: pg.wait_for_function(js, timeout=ms); return True
        except Exception: return False
    check('nothing published yet: says so', until("document.querySelector('.tu-empty b')?.textContent==='ยังไม่มีเนื้อหา'"))

    a, c, en = picture('#7a4b9e', 's3.png'), picture('#2f7d6b', 'comp_list_th.png'), picture('#b5563c'); v = media(clip, 'webm', 640, 360, poster=picture('#20406b'))
    bad = dict(a, sha256='0' * 64, url=f"{SITE}/api/bp3/tutorial-media/{'0' * 64}.png"); Site.files['0' * 64 + '.png'] = b'x' * a['bytes']
    long = {'id': 'p9', 'spots': [], 'blocks': [T('หน้านี้เริ่มด้วยข้อความ เล่าว่า Overlay คืออะไรและใช้ทำอะไรได้บ้าง แล้วค่อยมีภาพประกอบทีหลัง\nข้อความยาวได้หลายบรรทัด'), M(a), T('จากนั้นกดปุ่ม **ใส่ลง OBS** แล้วเลือก Scene'), {'type': 'quiz', 'x': 1}, M(c), T('  '), T('ดูตัวอย่างการเคลื่อนไหวได้ด้านล่าง'), M(v), T('จบแล้ว'), LINK('t2/p4'), LINK('t2/gone'), LINK('https://example.com')]}
    ico = picture('#23a55a'); mark = '[[icon:%s]]' % ico['sha256']; shapes = {i['token']: i['nodes'] for g in json.loads((ROOT / 'docs/tutorial_icons.json').read_text(encoding='utf-8'))['groups'] for i in g['icons']}
    signs = {'type': 'text', 'text': {'th': f'หลังจากเปิดหน้า [[lucide:cog]] ให้กดที่ปุ่ม **[[lucide:plug-zap]] OBS WebSocket** จากนั้นกด {mark} แล้วดูที่ [[bp3:relay]][[lucide:nothing]][[later:x]] ได้เลย', 'en': ''},
             'icons': {ico['sha256']: ico, 'f' * 64: ico}, 'glyphs': dict({k: shapes[k] for k in ('lucide:cog', 'lucide:plug-zap', 'bp3:relay')}, **{'lucide:bad': [['script', {}]], 'lucide:odd': [['path', {'d': 'M0 0', 'onload': 'x', 'fill': 'url(http://x)'}]]})}
    fancy = {'type': 'text', 'text': {'th': 'ธรรมดา หนา **เอียง** [[lucide:cog]]ใหญ่\nเล็ก a*b จบ', 'en': 'Only **plain** here'}, 'icons': {}, 'glyphs': {'lucide:cog': shapes['lucide:cog']},
             'runs': {'th': [{'t': 'ธรรมดา '}, {'t': 'หนา', 'b': 1}, {'t': ' '}, {'t': 'เอียง', 'i': 1, 'e': 1}, {'t': ' '}, {'t': '[[lucide:cog]]ใหญ่\n', 'b': 1, 'size': 'x'}, {'t': 'เล็ก', 'size': 's'}, {'t': ' **a*b** <i>', 'size': 'huge', 'onclick': 'x'}, {'t': 7}, 'x', {'t': ' จบ', 'size': 'l', 'b': 'yes'}], 'en': []}}
    every = {'type': 'text', 'text': {'th': ' '.join(f'[[{k}]]' for k in shapes), 'en': ''}, 'icons': {}, 'glyphs': shapes}
    long['title'] = {'th': 'ขั้นแรก <b>', 'en': ''}
    Site.doc = {'schema': 1, 'revision': 3, 'later': {'x': 1}, 'sections': [
        {'id': 's1', 'title': {'th': 'เกี่ยวกับสตรีม', 'en': 'Streaming'}, 'topics': [
            topic('t1', 'เชื่อมต่อ OBS', 'Connect OBS', page('p1', 'เปิด WebSocket ใน OBS แล้วนำรหัสผ่านมาใส่ที่หน้า **OBS WebSocket**\nทำครั้งแรกครั้งเดียว', a, en, 'Turn on WebSocket in OBS, then paste the password in **OBS WebSocket**'),
                  page('p2', 'เลือก Scene แล้วโปรแกรมจะใส่ Overlay ให้เอง', c), page('p3', 'ภาพขยับช่วยอธิบายขั้นตอนที่**ต้องทำต่อเนื่อง**', v)),
            topic('t2', 'รวมแชทหลายช่อง', '', page('p4', '<img src=x onerror=window.__bad=1><b>ข้อความ</b>'))]},
        {'id': 's2', 'title': {'th': 'Overlay', 'en': 'Overlay'}, 'topics': [topic('t3', 'แจ้งเตือน', 'Alerts', page('p5', 'ภาพเสีย', bad)), topic('t4', 'วิดเจ็ตแชท', 'Chat widget', page('p6', 'ไม่มีภาพ')), topic('t9', 'ว่าง', ''), topic('t8', 'ไอคอนในประโยค', '', {'id': 'pa', 'blocks': [signs, every, fancy], 'spots': []}), topic('t7', 'จัดหน้า Overlay', '', long)]},
        {'id': 's3', 'title': {'th': 'Text to Speech', 'en': 'Text to Speech'}, 'topics': [topic('t5', 'เลือกเสียงอ่าน', 'Choose a voice', page('p7', 'เลือกเสียงและความเร็ว')), topic('t6', 'คำแทนที่', 'Word replacement', page('p8', 'ตั้งคำที่อยากให้อ่านแบบอื่น'))]}]}
    L.tutorial.asked = None; pg.reload(); pg.wait_for_selector('.tu-topic')
    side = pg.evaluate("[...document.querySelectorAll('.tu-side button')].map(x=>x.textContent)")
    check('left side: main headings with their topics, in the site order, empty topic left out', side == ['เกี่ยวกับสตรีม', 'เชื่อมต่อ OBS', 'รวมแชทหลายช่อง', 'Overlay', 'แจ้งเตือน', 'วิดเจ็ตแชท', 'ไอคอนในประโยค', 'จัดหน้า Overlay', 'Text to Speech', 'เลือกเสียงอ่าน', 'คำแทนที่'], side)
    check('picture shown', until("document.querySelector('.tu-media img')?.naturalWidth>0"))
    check('text: line break and highlighted word', pg.evaluate("document.querySelector('.tu-text').textContent.includes('\\n') && document.querySelector('.tu-text b').textContent==='OBS WebSocket'"))
    check('no page heading written: nothing shown, no space kept', pg.evaluate("!document.querySelector('.tu-name') && document.querySelector('.tu-page').firstChild.className==='tu-media'"))
    check('three dots, back arrow off on page 1', pg.locator('.tu-dot').count() == 3 and pg.is_disabled('.tu-arrow.prev'))
    if SHOTS: pg.wait_for_timeout(400); pg.screenshot(path=str(SHOTS / 'tu1.png'))
    check('no next-topic button before the last page', pg.locator('.tu-after').count() == 0)
    top = pg.evaluate("document.querySelector('.tu-dots').getBoundingClientRect().top")
    pg.click('.tu-arrow.next'); check('next arrow', pg.evaluate("document.querySelectorAll('.tu-dot')[1].getAttribute('aria-current')==='true'"))
    if SHOTS: pg.wait_for_timeout(500); pg.screenshot(path=str(SHOTS / 'tu2.png'))
    pg.keyboard.press('ArrowRight')
    check('arrow key; WebM plays, silent, over and over', until("(()=>{const v=document.querySelector('.tu-media video');return v&&v.muted&&v.loop&&!v.paused&&v.currentTime>0.2})()") and pg.is_disabled('.tu-arrow.next'))
    check('dots stay in place whatever the picture shape', abs(pg.evaluate("document.querySelector('.tu-dots').getBoundingClientRect().top") - top) < 1)
    pg.evaluate("window.__t=0;window.__loops=0;const v=document.querySelector('.tu-media video');v.addEventListener('timeupdate',()=>{if(v.currentTime<window.__t)window.__loops++;window.__t=v.currentTime});0")
    check('the clip starts again by itself', until("window.__loops>0", 9000))
    if SHOTS: pg.screenshot(path=str(SHOTS / 'tu3.png'))
    if SHOTS:
        pg.click('.tu-dot >> nth=0'); pg.evaluate("applyAppTheme(%s);0" % ', '.join(json.dumps(x) for x in (sys.argv[3], sys.argv[4]) if len(sys.argv) > 4)) if len(sys.argv) > 4 else None
        pg.wait_for_timeout(500); pg.screenshot(path=str(SHOTS / 'tu4.png')); pg.set_viewport_size({'width': 620, 'height': 640}); pg.wait_for_timeout(300); pg.screenshot(path=str(SHOTS / 'tu5.png')); pg.set_viewport_size({'width': 1120, 'height': 800})
    pg.evaluate("window.__a=getComputedStyle(document.documentElement).getPropertyValue('--dc-blurple');document.documentElement.style.setProperty('--dc-blurple','#f0b232');0"); pg.wait_for_timeout(100)
    check('follows the app colour, with dark letters on a light one', pg.evaluate("(()=>{const c=getComputedStyle(document.querySelector('.tu-title'));return [c.backgroundColor,c.color]})()") == ['rgb(240, 178, 50)', 'rgb(20, 22, 26)']); pg.evaluate("document.documentElement.style.setProperty('--dc-blurple',window.__a);0")
    pg.evaluate("""window.__L=(a,b)=>{const l=c=>{const[r,g,b]=c.match(/[\\d.]+/g).map(Number).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4});return .2126*r+.7152*g+.0722*b},x=l(a),y=l(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)};0""")
    pg.click('.tu-dot >> nth=0')
    low = pg.evaluate("""async()=>{const v=id=>[...document.querySelectorAll('#'+id+' option')].map(o=>o.value),low=[99,''],c=(q,p)=>getComputedStyle(document.querySelector(q))[p],B='backgroundColor',n=[v('selAppTheme').length,v('selAppAccent').length];
      for(const t of v('selAppTheme'))for(const a of v('selAppAccent')){applyAppTheme(t,a);await 0;await new Promise(r=>setTimeout(r));
        for(const [q,bg] of [['.tu-title','.tu-title'],['.tu-text b','.tu-text b'],['.tu-topic[aria-current]','.tu-topic[aria-current]'],['.tu-topic:not([aria-current])','.tu-topic:not([aria-current])'],['.tu-sec','.tu-body'],['.tu-text','.tu-text']]){const x=__L(c(q,'color'),c(bg,B));if(x<low[0]){low[0]=x;low[1]=t+' '+a+' '+q}}}
      applyAppTheme('discord','blurple');return [...n,...low]}""")
    check('every theme with every accent colour: all text is easy to read', low[0] >= 15 and low[1] >= 15 and low[2] >= 4, low)
    p2 = ctx.new_page(); p2.goto(B + '/index.html'); p2.wait_for_timeout(800)
    p2.evaluate("document.getElementById('selAppTheme').value='forest';document.getElementById('selAppAccent').value='green';onAppThemeChange()")
    check('theme changed in another window: this one follows at once', until("getComputedStyle(document.querySelector('.tu-main')).backgroundColor==='rgb(20, 40, 30)' && getComputedStyle(document.querySelector('.tu-title')).backgroundColor==='rgb(35, 165, 90)'"))
    p2.evaluate("document.getElementById('selAppTheme').value='discord';document.getElementById('selAppAccent').value='blurple';onAppThemeChange()"); pg.wait_for_timeout(200); p2.close()
    check('nothing sticks out sideways in a narrow window', pg.evaluate("(()=>{const m=document.querySelector('.tu-page');return m.scrollWidth<=m.clientWidth})()"))
    pg.click('[data-topic="t2"]'); check('another topic: right side changes, first page', pg.inner_text('.tu-title') == 'รวมแชทหลายช่อง' and pg.is_hidden('.tu-arrow.next') and pg.locator('.tu-dot').count() == 0)
    check('one page: the next-topic button is there at once, with the topic name, over to the next main heading', pg.inner_text('.tu-after').replace('\n', ' ') == 'หัวข้อถัดไป: แจ้งเตือน', pg.inner_text('.tu-after'))
    look = pg.evaluate("(()=>{const c=getComputedStyle(document.querySelector('.tu-after'));return [c.backgroundColor,__L(c.color,c.backgroundColor)]})()"); check('it stands out in its own colour and reads easily', look[0] == 'rgb(11, 122, 85)' and look[1] >= 4.5, look)
    if SHOTS: pg.screenshot(path=str(SHOTS / 'tu8.png'))
    pg.click('.tu-sec >> nth=1'); pg.click('.tu-after'); check('it opens the first page of that topic and its closed heading', pg.inner_text('.tu-title') == 'แจ้งเตือน' and pg.locator('.tu-topic[aria-current]').inner_text() == 'แจ้งเตือน')
    pg.click('[data-topic="t6"]'); check('the very last topic has no such button', pg.locator('.tu-after').count() == 0)
    pg.click('[data-topic="t1"]'); pg.click('.tu-dot >> nth=2'); check('last of several pages: the button comes, dots stay', pg.locator('.tu-after').count() == 1 and abs(pg.evaluate("document.querySelector('.tu-dots').getBoundingClientRect().top") - top) < 1)
    pg.set_viewport_size({'width': 620, 'height': 640}); pg.evaluate("document.querySelector('.tu-after-name').textContent='ชื่อหัวข้อยาวมาก '.repeat(12);0")
    check('a long name is cut inside the button, nothing sticks out', pg.evaluate("(()=>{const m=document.querySelector('.tu-main').getBoundingClientRect(),b=document.querySelector('.tu-after').getBoundingClientRect(),n=document.querySelector('.tu-after-name');return b.left>=m.left&&b.right<=m.right&&b.bottom<=m.bottom&&n.scrollWidth>n.clientWidth})()"))
    if SHOTS: pg.screenshot(path=str(SHOTS / 'tu9.png'))
    pg.set_viewport_size({'width': 1120, 'height': 800}); pg.click('[data-topic="t2"]')
    check('HTML in the text stays text', pg.evaluate("!window.__bad && !document.querySelector('.tu-text img') && document.querySelector('.tu-text').textContent.startsWith('<img')"))
    pg.click('[data-topic="t7"]'); kinds = pg.evaluate("[...document.querySelector('.tu-page').children].map(x=>x.className)")
    check('text and media in any order, starting with text; unknown and empty blocks left out', kinds == ['tu-name', 'tu-text', 'tu-media', 'tu-text', 'tu-media', 'tu-text', 'tu-media', 'tu-text', 'tu-link'], kinds)
    check('the page heading: plain text, smaller than the topic name', pg.evaluate("(()=>{const n=document.querySelector('.tu-name'),f=e=>parseFloat(getComputedStyle(e).fontSize);return n.textContent==='ขั้นแรก <b>'&&f(n)<f(document.querySelector('.tu-title'))})()"))
    check('a long page scrolls, title and dots stay', pg.evaluate("(()=>{const p=document.querySelector('.tu-page'),m=document.querySelector('.tu-main');return p.scrollHeight>p.clientHeight+50&&m.scrollHeight<=m.clientHeight+1})()"))
    check('a clip below the screen does not play yet', pg.evaluate("document.querySelector('.tu-page video').paused")); pg.wait_for_timeout(300)
    if SHOTS: pg.screenshot(path=str(SHOTS / 'tu6.png'))
    pg.evaluate("document.querySelector('.tu-page').scrollTop=99999;0"); check('it plays once scrolled to', until("!document.querySelector('.tu-page video').paused"))
    if SHOTS: pg.wait_for_timeout(500); pg.screenshot(path=str(SHOTS / 'tu7.png'))
    pg.click('.tu-link'); check('a link button opens its topic at that page; a link to nowhere is left out', until("document.querySelector('.tu-topic[aria-current]')?.dataset.topic==='t2'"))
    pg.click('[data-topic="t8"]'); until("document.querySelector('img.tu-icon')?.naturalWidth>0")
    got = pg.evaluate("(()=>{const t=document.querySelector('.tu-text');return [t.textContent,t.querySelectorAll('svg.tu-icon').length,t.querySelectorAll('img.tu-icon').length,!!t.querySelector('b svg'),Math.round(t.querySelector('svg').getBoundingClientRect().height),document.querySelectorAll('.tu-text')[1].querySelectorAll('svg').length]})()")
    check('icons inside a sentence: line icons, own picture, in a highlight; unknown marks leave no text', got == ['หลังจากเปิดหน้า  ให้กดที่ปุ่ม  OBS WebSocket จากนั้นกด  แล้วดูที่  ได้เลย', 3, 1, True, 24, len(shapes)], got)
    k = L.tutorial.doc['sections'][1]['topics'][2]['pages'][0]['blocks'][0]
    check('icon shapes are checked: no other tags or attributes, picture key must match', 'lucide:bad' not in k['glyphs'] and k['glyphs']['lucide:odd'] == [['path', {'d': 'M0 0'}]] and list(k['icons']) == [ico['sha256']] and k['glyphs']['lucide:plug-zap'] == shapes['lucide:plug-zap'], k['glyphs'].get('lucide:odd'))
    check('line icons take the colour of the text around them', pg.evaluate("[...document.querySelectorAll('svg.tu-icon')].every(s=>getComputedStyle(s).stroke===getComputedStyle(s.parentElement).color)"))
    f = pg.evaluate("""(()=>{const t=[...document.querySelectorAll('.tu-text')].pop(),n=[...t.children].filter(x=>x.tagName!=='svg'),s=e=>getComputedStyle(e),z=e=>+(parseFloat(s(e).fontSize)/parseFloat(s(t).fontSize)).toFixed(2);
      return {text:t.textContent,kids:n.map(e=>[e.tagName,s(e).fontWeight,s(e).fontStyle,z(e),e.textContent]),icon:Math.round(t.querySelector('svg').getBoundingClientRect().height/parseFloat(s(t).fontSize)*100)/100,plainBold:s(n[0]).color===s(t).color&&s(n[0]).backgroundColor==='rgba(0, 0, 0, 0)',pill:s(n[1]).backgroundColor!=='rgba(0, 0, 0, 0)'}})()""")
    check('bold, italic, highlight and sizes, piece by piece', f['kids'] == [['SPAN', '700', 'normal', 1, 'หนา'], ['B', '700', 'italic', 1, 'เอียง'], ['SPAN', '700', 'normal', 1.75, 'ใหญ่\n'], ['SPAN', '400', 'normal', .85, 'เล็ก'], ['SPAN', '400', 'normal', 1.35, ' จบ']] and f['plainBold'] and f['pill'], f)
    check('in styled text ** and HTML are only letters; odd values are dropped; icons grow with the text', f['text'] == 'ธรรมดา หนา เอียง ใหญ่\nเล็ก **a*b** <i> จบ' and 2.5 <= f['icon'] <= 2.7, f)
    check('a language without pieces keeps its plain text', 'en' not in L.tutorial.doc['sections'][1]['topics'][2]['pages'][0]['blocks'][2]['runs'])
    if SHOTS: pg.evaluate("document.querySelector('.tu-page').scrollTop=99999;0"); pg.wait_for_timeout(300); pg.screenshot(path=str(SHOTS / 'fancy.png'))
    # list lines: drawn by the page itself, from a saved copy with this one topic
    LIST = {'th': 'ก่อนเริ่ม\n\n- เปิดโปรแกรม\n-กด **ปุ่ม** แล้วรอ' + 'ข้อความยาวมาก ' * 30 + '\n• จบ\n\n1. หนึ่ง\n3.สาม\n-5 องศา\n--\n1.5 เท่า\n-\n**- เน้น**'}
    RUNS = [{'t': '-', 'b': 1}, {'t': ' หนา', 'b': 1}, {'t': ' ต่อ\n2'}, {'t': '. ใหญ่', 'size': 'l'}, {'t': '\n<b>- ไม่ใช่'}]
    kept = L.tutorial.doc; L.tutorial.doc = clean({'schema': 1, 'sections': [{'id': 's', 'title': {'th': 'ส'}, 'topics': [{'id': 'li', 'title': {'th': 'รายการ'}, 'pages': [{'id': 'p', 'blocks': [{'id': 'a', 'type': 'text', 'text': LIST}, {'id': 'b', 'type': 'text', 'text': {'th': ''.join(x['t'] for x in RUNS)}, 'runs': {'th': RUNS}}]}]}]}]}, SITE)
    lp = pg.context.new_page(); lp.route('**/api/tutorial*', lambda r: r.fulfill(json={'doc': L.tutorial.doc, 'online': True})); lp.goto(B + '/index.html?popout=tutorial'); lp.wait_for_selector('.tu-item', timeout=8000)
    got = lp.evaluate("""[...document.querySelectorAll('.tu-text')].map(t=>[...t.children].map(x=>x.className==='tu-item'?[x.children[0].textContent,x.children[1].textContent.slice(0,14)]:x.textContent))""")
    check('list lines: bullets and numbers as typed; -5, --, 1.5 and a lone - stay as they are', got[0] == ['ก่อนเริ่ม', '', ['•', 'เปิดโปรแกรม'], ['•', 'กด ปุ่ม แล้วรอ'], ['•', 'จบ'], '', ['1.', 'หนึ่ง'], ['3.', 'สาม'], '-5 องศา', '--', '1.5 เท่า', '-', ['•', 'เน้น']], got[0])
    check('styled pieces: the marker may be split between two', got[1] == [['•', 'หนา ต่อ'], ['2.', 'ใหญ่'], '<b>- ไม่ใช่'], got[1])
    g = lp.evaluate("""(()=>{const t=document.querySelector('.tu-text'),i=t.querySelectorAll('.tu-item')[1],m=i.children[0].getBoundingClientRect(),s=i.children[1],r=document.createRange();r.selectNodeContents(s);const q=[...r.getClientRects()],b=t.getBoundingClientRect(),p=t.parentElement.getBoundingClientRect();
      return {rows:new Set(q.map(x=>Math.round(x.top/8))).size,hang:q.every(x=>x.left>=m.right),left:getComputedStyle(t).textAlign,blank:t.children[1].getBoundingClientRect().height>20,mid:Math.abs((b.left+b.right)/2-(p.left+p.right)/2)<9,hl:!!t.querySelectorAll('.tu-item')[5].querySelector('.tu-said b')}})()""")
    check('long items wrap beside the marker; left in a centred box; blank lines kept; highlight kept', g['rows'] > 1 and g['hang'] and g['left'] == 'left' and g['blank'] and g['mid'] and g['hl'], g)
    check('bullets and numbers are pink', lp.evaluate("[...document.querySelectorAll('.tu-mark')].every(x=>getComputedStyle(x).color==='rgb(255, 57, 157)')"))
    if SHOTS: lp.screenshot(path=str(SHOTS / 'list.png'))
    lp.close(); L.tutorial.doc = kept
    many = clean({'schema': 1, 'sections': [{'id': 's', 'topics': [{'id': 't', 'pages': [{'id': 'p', 'blocks': [dict(T('x'), glyphs={f'lucide:i{n}': shapes['lucide:cog'] for n in range(130)})]}]}]}]}, SITE)
    check('up to 120 icons in one text, both languages together', len(many['sections'][0]['topics'][0]['pages'][0]['blocks'][0]['glyphs']) == 120)
    if SHOTS: pg.wait_for_timeout(300); pg.screenshot(path=str(SHOTS / 'tu8.png'))
    pg.click('[data-topic="t3"]'); check('a file that fails its checksum is not shown or kept', until("document.querySelector('.tu-miss')?.textContent==='โหลดภาพไม่ได้'") and not (L.tutorial.media_dir / bad['url'].rsplit('/', 1)[1]).exists())
    pg.click('.tu-sec >> nth=2'); check('a heading folds its topics', pg.locator('.tu-topic').count() == 6); pg.click('.tu-sec >> nth=2')
    pg.click('[data-topic="t4"]'); pg.reload(); pg.wait_for_selector('.tu-topic'); check('opens where the reader left off', pg.inner_text('.tu-title') == 'วิดเจ็ตแชท')
    check('site sees the app name and nothing else', all(x and x.startswith('BroadcastPlayroom3/') for x in Site.agents), Site.agents)
    n = Site.asked.count('/api/bp3/tutorial'); pg.reload(); pg.wait_for_selector('.tu-topic'); pg.wait_for_timeout(500); check('opening again within 20 s asks the site nothing', Site.asked.count('/api/bp3/tutorial') == n)
    name = v['url'].rsplit('/', 1)[1]
    def part(r): x = urllib.request.urlopen(urllib.request.Request(f'{B}/api/tutorial/media/{name}', headers={'Range': r} if r else {})); return x.status, x.headers.get('Content-Range'), x.read()
    check('parts of a clip', part('bytes=10-19') == (206, f'bytes 10-19/{len(clip)}', clip[10:20]) and part('bytes=-5')[2] == clip[-5:] and part('')[2] == clip)
    def code(path):
        try: return urllib.request.urlopen(B + path).status
        except urllib.error.HTTPError as e: return e.code
    check('only files of the tutorial are served', code('/api/tutorial/media/..%2ftutorial.json') == 404 and code('/api/tutorial/media/' + 'a' * 64 + '.png') == 404)

    pg.evaluate("localStorage.setItem('bp3_tutorial_last','t1');window.BP3I18N.setLang?.('en');0"); pg.wait_for_timeout(300)
    if pg.evaluate("window.BP3I18N.lang") != 'en': pg.evaluate("localStorage.setItem('bp3_lang','en');0"); pg.reload(); pg.wait_for_selector('.tu-topic')
    pg.click('[data-topic="t1"]'); pg.wait_for_timeout(500)
    check('English title, text and picture', pg.inner_text('.tu-title') == 'Connect OBS' and pg.inner_text('.tu-text').startswith('Turn on') and en['sha256'] in pg.get_attribute('.tu-media img', 'src'), pg.inner_text('.tu-title'))
    pg.click('[data-topic="t8"]'); check('English without pieces: its own plain text with the highlight', pg.evaluate("(()=>{const t=[...document.querySelectorAll('.tu-text')].pop();return t.textContent==='Only plain here'&&t.querySelector('b').textContent==='plain'})()")); pg.click('[data-topic="t1"]')
    check('no English written: Thai is shown', pg.inner_text('[data-topic="t2"]') == 'รวมแชทหลายช่อง')

    Site.down = True; L.tutorial = Tutorial(L.tutorial.folder, 'x'); pg.reload(); pg.wait_for_selector('.tu-topic'); pg.click('[data-topic="t1"]')
    check('offline: saved text and picture still open, and it says so', until("document.querySelector('.tu-offline') && document.querySelector('.tu-media img')?.naturalWidth>0"))
    Site.down = False; Site.doc = dict(Site.doc, revision=4, sections=Site.doc['sections'][2:]); L.tutorial.asked = None; L.tutorial.refresh()
    check('published again without a topic: its files leave the disk', L.tutorial.doc['revision'] == 4 and not list(L.tutorial.media_dir.glob('*')))
    r = L.tutorial; r.asked = None; keep = r.doc; Site.doc = {'schema': 2, 'sections': []}; r.refresh(); check('an unknown format never replaces the saved copy', r.doc is keep and r.online is False)
    outside = clean({'schema': 1, 'sections': [{'id': 's', 'topics': [{'id': 't', 'pages': [page('p', 'x', dict(a, url='https://example.com/api/bp3/tutorial-media/' + name)), page('p', 'same id'), page('q', 'x', dict(a, bytes=99999999))]}]}]}, SITE)
    check('pictures from another site or too large are dropped, a repeated id too', [[k['type'] for k in x['blocks']] for x in outside['sections'][0]['topics'][0]['pages']] == [['text'], ['text']])
    Site.down = True; L.tutorial = Tutorial(tmp / 'fresh', 'x'); pg.reload(); check('first time without internet: message and a retry button', until("document.querySelector('.tu-empty .tu-retry')"))
    check('no page errors', not errs, errs[:3]); b.close()
srv.shutdown(); site.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED', len(res)); os._exit(0 if all(res) else 1)
