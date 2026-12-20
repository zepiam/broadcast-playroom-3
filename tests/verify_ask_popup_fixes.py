"""Owner fixes after v3.172:
- Popup Info sized with Alt + drag (contentScale): the OBS page bar must be the same size as in the Composer
  (no content-scale wrapper on OBS, the Test/Demo bar font follows the widget height, the editor draws it unscaled);
  the size slider label reads "ปรับขนาด".
- ASK settings: the tag in front of each choice follows the vote mode (A B C D <-> 1 2 3 4), also after add / remove.
- ASK overlay: the time bar runs down by itself (no votes needed), finite; a long choice in a one-line design slides
  (finite rounds) instead of being cut.
- ASK settings with 2+ Overlay pages: a Save button that names the page, a "saved for" line, and the settings open on
  the page the OBS scene shows.
usage: python tests/verify_ask_popup_fixes.py"""
import json, os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-askpop-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
PI = {'id': 'pi', 'type': 'popup_info', 'x': 100, 'y': 300, 'width': 1031, 'height': 54, 'contentScale': 0.6, 'piStyle': 'news', 'piAnimIn': 'fade', 'piAnimOut': 'fade',
      'piMessages': [{'id': 'm1', 'label': 'ประกาศ', 'text': 'โดเนทสนับสนุน ดูรายละเอียดได้ที่เว็บ', 'every': 60, 'on': True}], 'piStartAll': False}
launch_dev.save_layout({'activePageId': 'p1', 'pages': [{'id': 'p1', 'name': 'หน้า 1', 'widgets': [PI]}, {'id': 'p2', 'name': 'หน้า 2', 'widgets': []}, {'id': 'p3', 'name': 'หน้า 3', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)

POLL = """(o)=>{const t=o.texts||['Valorant','ROV / Garena','Just Chatting','Minecraft'];window.BP3LegacyAsk.render(null);
 window.BP3LegacyAsk.render({active:true,phase:'voting',question:'สตรีมวันนี้ เล่นเกมอะไรต่อดีครับ?',choices:t.map((x,i)=>({label:'ABCD'[i],text:x,votes:0})),totalVotes:0,
 remainingSec:o.left,durationSec:o.dur,realtime:true,widget:Object.assign({ask_anim_in:'none',ask_anim_out:'none',ask_countdown_style:'bar'},o.w||{})})}"""
FILL = "()=>{const f=document.querySelector('.ask-timebar-fill');if(!f)return null;const r=f.getBoundingClientRect(),t=f.parentElement.getBoundingClientRect();return {pct:Math.round(r.width/t.width*1000)/10,cls:f.className,anims:f.getAnimations().map(a=>a.effect.getTiming().iterations)}}"
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1920, 'height': 1080}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))

    # ── Popup Info on the OBS page: no content scale, Test/Demo bar sized from the widget height ──
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.pi-host[data-pi=\"pi\"]')", timeout=15000); o.wait_for_timeout(500)
    check('OBS page: Popup Info has no content-scale wrapper', o.evaluate("!document.querySelector('.composer-widget[data-id=\"pi\"] .bp-content-scale')"))
    o.evaluate("(w)=>window.dispatchEvent(new CustomEvent('bp3:remote-event',{detail:{event:'POPUP_INFO',payload:{kind:'demo',id:'pi',w,mid:'m1',until:Date.now()+9000}}}))", PI)
    o.wait_for_selector('.pi-host[data-pi="pi"] .pi-live', state='attached', timeout=5000); o.wait_for_timeout(900)
    obs = o.evaluate("""()=>{const l=document.querySelector('.pi-host[data-pi="pi"] .pi-live'),h=document.querySelector('.composer-widget[data-id="pi"]');const r=l.querySelector('.pi-bar').getBoundingClientRect(),hr=h.getBoundingClientRect();
      return {fs:getComputedStyle(l).fontSize,h:Math.round(r.height),w:Math.round(r.width),top:Math.round(r.top-hr.top),left:Math.round(r.left-hr.left),hh:Math.round(hr.height)}}""")
    exp_fs = max(8, round(54 * 0.84 * 0.42))
    check('OBS Demo bar font follows the widget height', obs['fs'] == f'{exp_fs}px', json.dumps(obs))
    check('OBS Demo bar fits the widget frame height', abs(obs['h'] - 54) <= 12 and obs['h'] >= 34, json.dumps(obs))

    # ── the Composer draws the same widget unscaled, same bar size ──
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    app.evaluate("openToolWindow('composer')"); app.wait_for_function("!!document.querySelector('#composerCanvasStage .pi-host[data-pi=\"pi\"]')", timeout=15000); app.wait_for_timeout(600)
    ed = app.evaluate("""()=>{const el=document.querySelector('#composerCanvasStage .composer-widget[data-id="pi"]'),inner=el.querySelector('.widget-inner');const st=document.getElementById('composerCanvasStage');
      const er=el.getBoundingClientRect(),sc=er.height/54;const b=el.querySelector('.pi-static .pi-bar').getBoundingClientRect();
      return {tf:inner.style.transform,fs:getComputedStyle(el.querySelector('.pi-static .pi-bar')).fontSize,h:Math.round(b.height/sc),w:Math.round(b.width/sc)}}""")
    check('Composer: Popup Info content not scaled', ed['tf'] == '', json.dumps(ed))
    check('Composer bar font equals the OBS bar font', ed['fs'] == obs['fs'], f"{ed['fs']} vs {obs['fs']}")
    app.evaluate("ComposerStudio.selectWidget ? ComposerStudio.selectWidget('pi') : null")
    lbl = app.evaluate("(()=>{const s=document.getElementById('piScale');return s?s.closest('.comp-field-row').querySelector('.comp-field-label').textContent:null})()")
    check('Popup Info size slider reads ปรับขนาด (when its settings are open)', lbl in (None, 'ปรับขนาด'), str(lbl))
    src = (ROOT / 'dist' / 'composer_studio.js').read_text(encoding='utf-8') if (ROOT / 'dist' / 'composer_studio.js').exists() else ''
    check('size slider label text is ปรับขนาด in the build', 'ขนาดทั้งอัน' not in src and 'ปรับขนาด</span>' in src)

    # ── ASK choice tags follow the vote mode ──
    with app.expect_popup() as info: app.evaluate("openToolWindow('ask')")
    ask = info.value; ask.wait_for_load_state('domcontentloaded'); ask.wait_for_timeout(1800)
    tags = "()=>[...document.querySelectorAll('#askChoicesList .choice-tag')].map(t=>t.textContent).join('')"
    check('choice tags start as letters', ask.evaluate(tags) == 'ABCD', ask.evaluate(tags))
    ask.evaluate("(()=>{const m=document.getElementById('askAnswerMode');m.value='numbers';m.dispatchEvent(new Event('change'))})()"); ask.wait_for_timeout(100)
    check('numbers mode: tags read 1234', ask.evaluate(tags) == '1234', ask.evaluate(tags))
    ask.evaluate("addAskChoice()"); ask.wait_for_timeout(100)
    check('added choice gets 5', ask.evaluate(tags) == '12345', ask.evaluate(tags))
    ask.evaluate("document.querySelectorAll('#askChoicesList .ask-choice-row')[1].remove()"); ask.wait_for_timeout(100)
    check('after a remove the numbers close up', ask.evaluate(tags) == '1234', ask.evaluate(tags))
    ask.evaluate("(()=>{const m=document.getElementById('askAnswerMode');m.value='letters';m.dispatchEvent(new Event('change'))})()"); ask.wait_for_timeout(100)
    check('letters mode again: ABCD', ask.evaluate(tags) == 'ABCD', ask.evaluate(tags))

    # ── ASK per page: Save button, saved line, opens on the OBS page ──
    ask.evaluate("switchAskTab(2)"); ask.wait_for_timeout(400)
    ask.wait_for_function("!document.getElementById('akPageRow').hidden", timeout=8000)
    launch_dev.obs_connection.scene = {'name': 'Game', 'sources': [{'source_name': 'BP3', 'is_pinned': True, 'pinned_page': 'p3'}]}
    ask.evaluate("askT2FollowObs()"); ask.wait_for_function("document.getElementById('askPageSelect').value==='p3'", timeout=5000)
    check('settings open on the page the OBS scene shows', True)
    check('note names the OBS page', 'OBS กำลังแสดงหน้า' in ask.evaluate("document.getElementById('akPageNote').textContent"), ask.evaluate("document.getElementById('akPageNote').textContent"))
    check('Save button names the page', ask.evaluate("document.getElementById('akPageSaveName').textContent") == 'หน้า 3')
    ask.evaluate("askT2PickPage('p2')"); ask.evaluate("askT2FollowObs()"); ask.wait_for_timeout(600)
    check('a page picked by hand is kept while OBS stays on the same page', ask.evaluate("document.getElementById('askPageSelect').value") == 'p2')
    ask.evaluate("askT2PickPage('p3')")
    ask.evaluate("(()=>{const s=document.getElementById('askScaleRange');s.value=130;s.dispatchEvent(new Event('input',{bubbles:true}));s.dispatchEvent(new Event('change',{bubbles:true}))})()")
    ask.evaluate("askT2SaveNow()"); ask.wait_for_timeout(200)
    saved = ask.evaluate("(()=>{const e=document.getElementById('akPageSaved');return e?e.textContent+'|'+e.outerHTML.slice(0,200):'none'})()")
    check('saved line says saved for หน้า 3', 'บันทึกแล้วสำหรับ' in saved and 'หน้า 3' in saved, saved)
    cfg = ask.evaluate("JSON.parse(localStorage.getItem('bp3_ask_page_cfgs')||'{}')")
    check('หน้า 3 keeps its own look', 'p3' in cfg and abs(cfg['p3'].get('ask_scale', 0) - 1.3) < 0.01, json.dumps(cfg)[:160])
    launch_dev.obs_connection.scene = {}

    # ── ASK time bar on the OBS page runs down with no votes ──
    o2 = ctx.new_page(); o2.goto(B + '/overlay.html'); o2.wait_for_function("!!window.BP3LegacyAsk", timeout=15000); o2.wait_for_timeout(400)
    o2.evaluate(POLL, {'left': 20, 'dur': 20}); o2.wait_for_timeout(300)
    a = o2.evaluate(FILL); o2.wait_for_timeout(2500); b = o2.evaluate(FILL)
    check('time bar shows', a is not None, str(a))
    check('time bar runs down by itself', a and b and b['pct'] < a['pct'] - 6, f'{a} -> {b}')
    check('time bar animation is finite', b and all(x != float('inf') and x is not None and x < 1e9 for x in b['anims']), str(b))
    o2.evaluate(POLL, {'left': 6, 'dur': 20}); o2.wait_for_timeout(300)
    o2.wait_for_timeout(6500); d = o2.evaluate(FILL)
    check('time bar reaches empty and red', d and d['pct'] <= 2 and 'tb-red' in d['cls'], str(d))

    # ── a long choice in a one-line design slides ──
    LONGT = 'ตัวเลือกยาวมากๆ สำหรับทดสอบการเลื่อนข้อความให้เห็นครบทุกตัวอักษร ' * 2
    o2.evaluate(POLL, {'left': 30, 'dur': 30, 'texts': ['Valorant', LONGT, 'C', 'D'], 'w': {'ask_design': 'board', 'ask_layout': 'vright'}}); o2.wait_for_timeout(900)
    sl = o2.evaluate("""()=>{const ls=[...document.querySelectorAll('.ask-choice-label')];const s=ls.filter(l=>l.classList.contains('ask-cl-scroll'));
      const t=s[0]&&s[0].querySelector('.ask-cl-track');return {n:s.length,short:ls[0].classList.contains('ask-cl-scroll'),it:t?t.getAnimations().map(a=>a.effect.getTiming().iterations):[]}}""")
    check('long choice slides, short ones stay still', sl['n'] == 1 and not sl['short'], json.dumps(sl))
    check('choice slide has a set number of rounds', sl['it'] and all(isinstance(x, (int, float)) and x < 1000 for x in sl['it']), json.dumps(sl))
    o2.wait_for_timeout(2600)
    moved = o2.evaluate("(()=>{const t=document.querySelector('.ask-cl-track');return t?new DOMMatrix(getComputedStyle(t).transform).m41:0})()")
    check('long choice has moved to show more text', moved < -5, str(moved))
    inf = o2.evaluate("document.getAnimations().filter(a=>a.effect&&a.effect.getTiming().iterations===Infinity).length")
    check('nothing on the ASK overlay animates forever', inf == 0, str(inf))
    br.close()
check('no page errors', not errors, '; '.join(errors[:3]))
srv.shutdown()
print('ALL PASS' if all(res) else f'FAILED {res.count(False)} of {len(res)}')
sys.exit(0 if all(res) else 1)
