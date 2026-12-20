"""ASK overlay font (owner): ขั้นที่ 3 "ฟอนต์" lists Thai Google Fonts; the choice goes into the overlay config, is kept
after the window is opened again, the OBS page loads that font from Google Fonts and draws the question and choices with it
(designs with their own monospace too); "ตามดีไซน์" brings the design's own font back.
usage: python tests/verify_ask_font.py"""
import os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-askfont-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
POLL = "(w)=>{window.BP3LegacyAsk.render(null);window.BP3LegacyAsk.render({active:true,phase:'voting',question:'สตรีมวันนี้ เล่นเกมอะไรดีครับ?',choices:['Valorant','ROV','คุยเล่น'].map((x,i)=>({label:'ABC'[i],text:x,votes:i*5})),totalVotes:15,remainingSec:42,durationSec:60,realtime:true,widget:Object.assign({ask_anim_in:'none',ask_anim_out:'none'},w)})}"
FF = "()=>{const q=document.querySelector('.ask-question-text'),c=document.querySelector('.ask-choice-label');return [q&&getComputedStyle(q).fontFamily,c&&getComputedStyle(c).fontFamily,[...document.querySelectorAll('link[id^=bp3font-]')].map(l=>l.href).join(' ')]}"
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1300, 'height': 860}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    page = ctx.new_page(); page.goto(B + '/index.html'); page.wait_for_function("typeof openToolWindow==='function'"); page.wait_for_timeout(1200)
    with page.expect_popup() as info: page.evaluate("openToolWindow('ask')")
    ask = info.value; ask.wait_for_load_state('domcontentloaded'); ask.wait_for_timeout(1500)
    ask.evaluate("switchAskTab(2)"); ask.wait_for_timeout(300)
    f = ask.evaluate("(()=>{const s=document.getElementById('askFontSelect');const step=s.closest('.ak-step');const sz=document.getElementById('askQfsRange');return {opts:[...s.options].map(o=>o.value),first:s.options[0].textContent,val:s.value,step:step&&step.querySelector('h3').textContent,beforeSize:!!(s.compareDocumentPosition(sz)&Node.DOCUMENT_POSITION_FOLLOWING)}})()")
    check('step 3 has a font list of Thai Google Fonts, "ตามดีไซน์" first and chosen, above the text sizes',
          f['first'] == 'ตามดีไซน์' and f['val'] == '' and len(f['opts']) >= 25 and all(x in f['opts'] for x in ['Kanit', 'Sarabun', 'Prompt', 'Mitr', 'Sriracha', 'Chakra Petch', 'Noto Sans Thai', 'IBM Plex Sans Thai'])
          and 'ขั้นที่ 3' in f['step'] and f['beforeSize'], str({k: v for k, v in f.items() if k != 'opts'}) + f" n={len(f['opts'])}")
    ask.select_option('#askFontSelect', 'Sriracha'); ask.wait_for_timeout(300)
    cfg = ask.evaluate("getAskTab2Config().ask_font")
    ask.reload(); ask.wait_for_load_state('domcontentloaded'); ask.wait_for_timeout(2000)
    try: ask.evaluate("switchAskTab(2)")
    except Exception: pass
    ask.wait_for_timeout(300)
    kept = ask.evaluate("document.getElementById('askFontSelect').value")
    check('the choice goes into the overlay config and is kept when the window opens again', cfg == 'Sriracha' and kept == 'Sriracha', f'{cfg} {kept}')
    ask.close()
    ov = ctx.new_page(); ov.set_viewport_size({'width': 1920, 'height': 1080}); ov.goto(B + '/overlay.html'); ov.wait_for_function("!!window.BP3LegacyAsk", timeout=10000); ov.wait_for_timeout(600)
    ov.evaluate(POLL, {'ask_font': 'Sriracha'}); ov.wait_for_timeout(500)
    a = ov.evaluate(FF)
    check('OBS page: question and choices drawn in the chosen font, loaded from Google Fonts', a[0] and a[0].startswith('Sriracha') and a[1].startswith('Sriracha') and 'family=Sriracha' in a[2], str(a))
    ov.evaluate(POLL, {'ask_font': 'Chakra Petch', 'ask_design': 'board', 'ask_layout': 'strip'}); ov.wait_for_timeout(500)
    b = ov.evaluate("()=>[...document.querySelectorAll('.ask-panel, .ask-panel *')].map(e=>getComputedStyle(e).fontFamily).filter(x=>/Consolas/.test(x)).length")
    check('a design with its own monospace also takes the chosen font', b == 0, str(b))
    ov.evaluate(POLL, {'ask_font': ''}); ov.wait_for_timeout(400)
    c = ov.evaluate(FF)
    check('"ตามดีไซน์": back to the design font (Kanit)', c[0].startswith('Kanit') or c[0].startswith('"Kanit"'), str(c[:2]))
    ov.evaluate(POLL, {'ask_font': "x'); background:url(evil"}); ov.wait_for_timeout(300)
    d = ov.evaluate("getComputedStyle(document.querySelector('.ask-question-text')).fontFamily")
    check('a broken font name is ignored', 'evil' not in d, d)
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
print('ALL PASS' if all(res) else 'SOME FAILED')
srv.shutdown(); os._exit(0 if all(res) else 1)
