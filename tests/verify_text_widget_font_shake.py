"""Text widget: pick a Thai Google font and a "shake" text animation (same motion as the alert widget), in the
Composer pop-out, and the OBS page shows the same. The Composer canvas plays the shake 3 times only (no endless
animation in the editor); OBS repeats it on the chosen rhythm. Old-format text widgets (text_mode/text_content,
drawn by legacy_text.js) get the same font and shake.
usage: python tests/verify_text_widget_font_shake.py"""
import json, os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-textfont-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': [
    {'id': 't1', 'type': 'text', 'x': 100, 'y': 100, 'width': 900, 'height': 120, 'textMode': 'static', 'text': 'สวัสดีครับ ทดสอบฟอนต์'},
    {'id': 't2', 'type': 'text', 'x': 100, 'y': 400, 'width': 900, 'height': 120, 'text_mode': 'static', 'text_content': 'ข้อความแบบเก่า', 'fontFamily': 'Itim', 'textAnim': 'shake', 'textAnimEvery': 5}]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
INFO = """(id)=>{const el=document.querySelector('#widget-'+id+' .widget-type-text, .widget[data-id="'+id+'"] .widget-type-text');if(!el)return null;
 const sh=el.querySelector('.bp3-tx-anim');const a=sh?sh.getAnimations()[0]:null;
 return {font:getComputedStyle(el).fontFamily,shake:!!sh,iter:a?a.effect.getTiming().iterations:null,dur:a?a.effect.getTiming().duration:null,text:el.innerText.trim()}}"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1500, 'height': 1000})
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    page = ctx.new_page(); page.goto(B + '/index.html'); page.wait_for_function("typeof openToolWindow==='function'"); page.wait_for_timeout(1200)
    with page.expect_popup() as info: page.evaluate("openToolWindow('composer')")
    c = info.value; c.wait_for_load_state('domcontentloaded'); c.wait_for_timeout(2500)
    c.evaluate("ComposerStudio.selectWidget('t1'); ComposerStudio.openWidgetSettings('t1')"); c.wait_for_timeout(1200)
    opts = c.evaluate("[...document.querySelectorAll('#compTextFontFamily option')].map(o=>o.value)")
    check('font menu offers the Thai Google fonts (same list as the chat widget)', 'Mitr' in opts and 'Sarabun' in opts and len(opts) >= 25, f'{len(opts)} fonts')
    c.select_option('#compTextFontFamily', 'Mitr'); c.wait_for_timeout(800)
    i = c.evaluate(INFO, 't1')
    check('choosing a font changes the text in the Composer', i and 'Mitr' in i['font'], str(i))
    check('the font is loaded from Google Fonts', c.evaluate("!!document.getElementById('bp3font-Mitr') && document.getElementById('bp3font-Mitr').href.includes('family=Mitr')"))
    check('rhythm is hidden while the text is still', c.evaluate("getComputedStyle(document.getElementById('compTextAnimEveryRow')).display") == 'none')
    c.click('[data-text-anim="shake"]'); c.wait_for_timeout(300); c.select_option('#compTextAnimEvery', '5'); c.wait_for_timeout(800)
    i = c.evaluate(INFO, 't1')
    check('shake plays in the Composer, 3 rounds only (no endless animation in the editor)', i and i['shake'] and i['iter'] == 3 and abs(i['dur'] - 5000) < 1, str(i))
    check('rhythm shows once an animation is chosen', c.evaluate("getComputedStyle(document.getElementById('compTextAnimEveryRow')).display") != 'none')
    anims = c.evaluate("[...document.querySelectorAll('[data-text-anim]')].map(o=>o.dataset.textAnim+':'+o.querySelector('small').textContent)")
    check('every motion of the alert widget is offered, and the new ones', set(anims) >= {'wave:คลื่น', 'bounce:เด้ง', 'shake:สั่น', 'float:ค่อยๆ ลอยขึ้นลง', 'pulse:ขยายเบาๆ', 'wiggle:ส่าย', 'none:นิ่ง'} and len(anims) == 22, str(anims))
    seen = {}
    for an in ['wave', 'bounce', 'float', 'pulse', 'wiggle']:
        c.click(f'[data-text-anim="{an}"]'); c.wait_for_timeout(500)
        seen[an] = c.evaluate("""(()=>{const el=document.querySelector('#widget-t1 .widget-type-text');const parts=[...el.querySelectorAll('.bp3-tx-anim,.bp3-tx-ch')];
          const a=parts[0]&&parts[0].getAnimations()[0];return {parts:parts.length,name:a?a.animationName:'',iter:a?a.effect.getTiming().iterations:null,text:el.innerText.trim()}})()""")
    ok = all(v['name'].startswith('bp3tx-' + k) and v['iter'] == 3 and v['text'] == 'สวัสดีครับ ทดสอบฟอนต์' for k, v in seen.items()) and seen['wave']['parts'] > 10 and seen['bounce']['parts'] == 1
    check('every motion plays in the Composer (3 rounds), wave letter by letter, text unchanged', ok, str({k: (v['parts'], v['name'], v['iter']) for k, v in seen.items()}))
    c.click('[data-text-anim="shake"]'); c.wait_for_timeout(500)
    c.select_option('#compTextMode', 'ticker'); c.wait_for_timeout(800)
    tk = c.evaluate("(()=>{const el=document.querySelector('#widget-t1 .widget-text-ticker');const sp=el&&el.querySelector(':scope > span');return {ticker:!!el,marquee:sp?sp.getAnimations().length:0,anim:el?el.querySelectorAll('.bp3-tx-anim,.bp3-tx-ch').length:-1}})()")
    check('marquee mode: the text scrolls with no letter animation on top', tk['ticker'] and tk['marquee'] >= 1 and tk['anim'] == 0, str(tk))
    rows = lambda: c.evaluate("['compTextAnimRow','compTextAnimEveryRow'].map(i=>getComputedStyle(document.getElementById(i)).display)")
    check('marquee mode: text animation and rhythm are hidden', rows() == ['none', 'none'], str(rows()))
    c.evaluate("ComposerStudio.openWidgetSettings('t1')"); c.wait_for_timeout(800)
    check('marquee mode, settings opened again: still hidden', rows() == ['none', 'none'], str(rows()))
    c.select_option('#compTextMode', 'static'); c.wait_for_timeout(1500)
    check('still text: text animation and rhythm show again', 'none' not in rows(), str(rows()))
    # background see-through amount
    bgc = lambda pg, sel: pg.evaluate("(s)=>{const el=document.querySelector(s);return el?getComputedStyle(el).backgroundColor:null}", sel)
    check('background opacity slider shows while the background is on, 100% by default', c.evaluate("getComputedStyle(document.getElementById('compTextBgOpacityRow')).display") != 'none' and c.input_value('#compTextBgOpacity') == '100')
    check('solid background by default', bgc(c, '#widget-t1 .widget-type-text') == 'rgb(30, 31, 34)', bgc(c, '#widget-t1 .widget-type-text'))
    c.evaluate("(()=>{const r=document.getElementById('compTextBgOpacity');r.value='40';r.dispatchEvent(new Event('input',{bubbles:true}))})()"); c.wait_for_timeout(1200)
    check('slider at 40%: the background is 40% solid, label says 40%', bgc(c, '#widget-t1 .widget-type-text') == 'rgba(30, 31, 34, 0.4)' and c.text_content('#compTextBgOpacityVal') == '40%', bgc(c, '#widget-t1 .widget-type-text'))
    c.evaluate("(()=>{const r=document.getElementById('compTextBgOpacity');r.value='0';r.dispatchEvent(new Event('input',{bubbles:true}))})()"); c.wait_for_timeout(600)
    check('slider at 0%: fully see-through', bgc(c, '#widget-t1 .widget-type-text') == 'rgba(30, 31, 34, 0)', bgc(c, '#widget-t1 .widget-type-text'))
    c.click('#btnTextToggleBg'); c.wait_for_timeout(500)
    check('background off: the slider hides', c.evaluate("getComputedStyle(document.getElementById('compTextBgOpacityRow')).display") == 'none')
    c.click('#btnTextToggleBg'); c.wait_for_timeout(500)
    c.evaluate("(()=>{const r=document.getElementById('compTextBgOpacity');r.value='40';r.dispatchEvent(new Event('input',{bubbles:true}))})()"); c.wait_for_timeout(1500)
    saved = json.loads((tmp / 'layout.json').read_text(encoding='utf-8'))
    t1 = next(w for pg in saved['pages'] for w in pg['widgets'] if w['id'] == 't1')
    check('settings are saved', t1.get('fontFamily') == 'Mitr' and t1.get('textAnim') == 'shake' and float(t1.get('textAnimEvery')) == 5 and abs(float(t1.get('textBgOpacity', 1)) - 0.4) < 1e-6, str({k: t1.get(k) for k in ('fontFamily', 'textAnim', 'textAnimEvery', 'textBgOpacity')}))
    # OBS page (own browser context, like OBS)
    octx = br.new_context(viewport={'width': 1920, 'height': 1080}); octx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    o = octx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_timeout(4000)
    i = o.evaluate(INFO, 't1')
    check('OBS page: same font, loaded from Google Fonts', i and 'Mitr' in i['font'] and o.evaluate("!!document.getElementById('bp3font-Mitr')"), str(i))
    check('OBS page: shake keeps repeating every 5 s', i and i['shake'] and i['iter'] == float('inf') and abs(i['dur'] - 5000) < 1, str(i))
    check('OBS page: background 40% solid like the Composer', bgc(o, '.widget[data-id="t1"] .widget-type-text') == 'rgba(30, 31, 34, 0.4)', bgc(o, '.widget[data-id="t1"] .widget-type-text'))
    old = o.evaluate("""(()=>{const el=document.querySelector('.widget[data-id="t2"] .text-content');const sh=el&&el.querySelector('.bp3-tx-anim');const a=sh&&sh.getAnimations()[0];
      return el?{font:getComputedStyle(el).fontFamily,shake:!!sh,iter:a?a.effect.getTiming().iterations:null,text:el.innerText.trim(),link:!!document.getElementById('bp3font-Itim')}:null})()""")
    check('old-format text widget on the OBS page: font and shake too', old and 'Itim' in old['font'] and old['shake'] and old['iter'] == float('inf') and old['text'] == 'ข้อความแบบเก่า' and old['link'], str(old))
    # turn the shake off again: plain text, no animation left
    c.evaluate("ComposerStudio.openWidgetSettings('t1')"); c.wait_for_timeout(800)
    c.click('[data-text-anim="none"]'); c.wait_for_timeout(1500)
    i = c.evaluate(INFO, 't1')
    check('turning shake off leaves plain text', i and not i['shake'] and i['text'] == 'สวัสดีครับ ทดสอบฟอนต์', str(i))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
