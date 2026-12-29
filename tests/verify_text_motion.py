"""Text widget: 21 motions on sample tiles, motion strength, letter colours, BPM rhythm. The Composer and the OBS page
show the same; the text itself never changes; every motion comes to rest with the text fully visible.
usage: python tests/verify_text_motion.py [folder for pictures]"""
import json, os, sys, tempfile, threading, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
tmp = Path(tempfile.mkdtemp(prefix='bp3-textmotion-')); LAY = tmp / 'layout.json'
launch_dev.LAYOUT_FILE = str(LAY); launch_dev._LAYOUT_CACHE = None
TXT = 'สวัสดีครับ ผู้ชม (ใหม่) <b>GG</b> & ที่นี่!'
KEYS = ['wave', 'center', 'hop', 'bounce', 'jelly', 'stretch', 'zoom', 'heart', 'pulse', 'float', 'swing', 'wiggle', 'shake', 'flip', 'drop', 'stamp', 'type', 'neon', 'glitch', 'shine', 'colors']
WHOLE = {'bounce', 'zoom', 'heart', 'pulse', 'float', 'wiggle', 'shake', 'neon', 'glitch'}
ws = [{'id': 't1', 'type': 'text', 'x': 60, 'y': 20, 'width': 900, 'height': 120, 'textMode': 'static', 'text': 'สวัสดีครับ ทดสอบ', 'fontSize': 48, 'bgEnabled': False},
      {'id': 'tk', 'type': 'text', 'x': 1000, 'y': 20, 'width': 800, 'height': 60, 'textMode': 'ticker', 'text': 'ตัววิ่ง สองคำ', 'textAnim': 'hop', 'textColorMode': 'multi', 'fontSize': 30},
      {'id': 'old', 'type': 'text', 'x': 1000, 'y': 90, 'width': 800, 'height': 60, 'text_mode': 'static', 'text_content': 'แบบเก่า สองคำ', 'textAnim': 'hop', 'textColorMode': 'multi', 'textColors': ['#ff0000', '#00ff00']},
      {'id': 'long', 'type': 'text', 'x': 60, 'y': 900, 'width': 420, 'height': 170, 'textMode': 'static', 'text': 'Welcome everyone to the wonderful livestream tonight', 'textAnim': 'wave', 'fontSize': 36, 'bgEnabled': False}]
for i, k in enumerate(KEYS):
    ws.append({'id': 'm_' + k, 'type': 'text', 'x': 60 + (i % 3) * 620, 'y': 170 + (i // 3) * 100, 'width': 600, 'height': 90, 'textMode': 'static', 'text': TXT.replace('<b>', '').replace('</b>', '') if k in WHOLE else TXT,
               'textAnim': k, 'fontSize': 32, 'bgEnabled': False, 'textColorMode': 'multi' if i % 2 else 'single'})
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': ws}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''), flush=True)
INFO = """(id)=>{const el=document.querySelector('.widget[data-id="'+id+'"] .composer-widget-inner.widget-type-text')||document.querySelector('.widget[data-id="'+id+'"] .text-content');if(!el)return null;
 const box=el.querySelector('.bp3-tx-all')||el;const an=box.getAnimations({subtree:true});const L=[...box.querySelectorAll('.bp3-tx-ch,.bp3-tx-co')];
 return {text:box.textContent,n:an.length,iter:[...new Set(an.map(a=>a.effect.getTiming().iterations))],dur:an[0]?an[0].effect.getTiming().duration:0,letters:L.length,colors:[...new Set(L.map(x=>x.style.color))].length,name:an[0]?an[0].animationName:''}}"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1500, 'height': 1000})
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    o = br.new_context(viewport={'width': 1920, 'height': 1080}).new_page(); o.on('pageerror', lambda e: errors.append(str(e)[:200]))
    o.goto(B + '/overlay.html'); o.wait_for_timeout(3000)
    bad = []
    for k in KEYS:
        i = o.evaluate(INFO, 'm_' + k); want = next(w['text'] for w in ws if w['id'] == 'm_' + k)
        if not i or i['text'] != want or not i['n'] or i['iter'] not in ([float('inf')], [None]): bad.append((k, i))
    check('OBS page: all 21 motions run without end, text unchanged', not bad, str(bad)[:600])
    rest = o.evaluate("""()=>{const bad=[];for(const el of document.querySelectorAll('[data-id^="m_"] .bp3-tx-all')){const an=el.getAnimations({subtree:true});
      an.forEach(a=>{a.pause();const t=a.effect.getTiming();a.currentTime=t.delay+t.duration*0.995;});
      for(const x of el.querySelectorAll('.bp3-tx-ch,.bp3-tx-anim'))if(Number(getComputedStyle(x).opacity)<0.99)bad.push(el.closest('[data-id]').dataset.id);an.forEach(a=>a.play());}return [...new Set(bad)]}""")
    check('every motion rests with the text fully visible', not rest, str(rest))
    room = o.evaluate("""()=>['m_neon','m_hop','old','tk'].map(id=>{let e=document.querySelector('[data-id="'+id+'"] .bp3-tx-all'),out=[];while(e=e.parentElement){if(!e.closest('[data-id]'))break;const c=getComputedStyle(e);if(c.overflowX!=='visible')out.push(c.overflowX+' '+c.overflowClipMargin);}return out.join()})""")
    check('jumps and glows are not cut at the box edge, the marquee still is', room[:2] == ['clip 29px'] * 2 and room[2].startswith('clip ') and room[3].startswith('hidden'), str(room))
    i = o.evaluate(INFO, 'tk')
    check('marquee: letters in colours, no letter motion on top', i['letters'] == 11 - i['text'].count(' ') - 0 or i['colors'] == 4, str(i)); check('marquee: only the scroll moves', i['n'] == 0 and i['colors'] == 4, str(i))
    i = o.evaluate(INFO, 'old')
    check('old-format widget: motion and own colours, spaces kept', i and i['text'] == 'แบบเก่า สองคำ' and i['n'] >= 8 and i['colors'] == 2, str(i))
    sp = o.evaluate("""()=>{const q=[...document.querySelectorAll('[data-id="old"] .bp3-tx-all > i')].map(e=>e.getBoundingClientRect());return q.length>1?Math.max(...q.slice(1).map((r,i)=>r.left-q[i].right)):-1}""")
    check('old-format widget: the gap between words is still there', sp > 3, str(sp))
    broken = o.evaluate("""()=>[...document.querySelectorAll('[data-id="long"] .bp3-tx-all > i')].filter(w=>new Set([...w.children].map(c=>c.offsetTop)).size>1).map(w=>w.textContent)""")
    lines = o.evaluate("""()=>new Set([...document.querySelectorAll('[data-id="long"] .bp3-tx-all > i')].map(w=>w.offsetTop)).size""")
    check('long text: lines break between words, never inside one', not broken and lines > 1, f'{broken} {lines}')

    page = ctx.new_page(); page.goto(B + '/index.html'); page.wait_for_function("typeof openToolWindow==='function'"); page.wait_for_timeout(1000)
    with page.expect_popup() as info: page.evaluate("openToolWindow('composer')")
    c = info.value; c.wait_for_load_state('domcontentloaded'); c.wait_for_timeout(2500)
    c.evaluate("ComposerStudio.selectWidget('t1'); ComposerStudio.openWidgetSettings('t1')"); c.wait_for_timeout(900)
    vis = lambda s: c.evaluate("(s)=>{const e=document.querySelector(s);return !!e&&e.getClientRects().length>0}", s)
    tiles = c.evaluate("[...document.querySelectorAll('[data-text-anim]')].map(t=>t.dataset.textAnim)")
    check('22 tiles, still first and chosen', tiles == ['none'] + KEYS and c.evaluate("document.querySelector('.txm-tile.on').dataset.textAnim") == 'none', str(tiles))
    check('still text: strength, rhythm and BPM are put away', not vis('#compTextAnimPowerRow') and not vis('#compTextAnimEveryRow') and not vis('#compTextBpmBox'))
    run = "()=>document.getElementById('compTextAnimGrid').getAnimations({subtree:true}).length"
    c.mouse.move(5, 5); c.wait_for_timeout(200); idle = c.evaluate(run); c.hover('[data-text-anim="hop"]'); c.wait_for_timeout(200); hot = c.evaluate(run)
    check('tiles are still until the mouse is on one', idle == 0 and hot == 4, f'{idle} {hot}')
    if OUT:   # the OBS page shows itself only while the app is open
        OUT.mkdir(parents=True, exist_ok=True); c.screenshot(path=str(OUT / 'panel1.png'))
        o.reload(); o.wait_for_timeout(2500)   # the rest check above lined all letters up
        o.add_style_tag(content='html:not(.bp3-app-offline){background:#223!important}')
        for n in range(3): o.screenshot(path=str(OUT / f'obs{n}.png')); o.wait_for_timeout(330)
    c.click('[data-text-anim="hop"]'); c.wait_for_timeout(300)
    i = c.evaluate(INFO, 't1')
    check('choosing a tile moves the text, 3 rounds only in the editor', i['name'].startswith('bp3tx-hop') and i['iter'] == [3], str(i))
    lift = "()=>{const a=document.querySelector('[data-id=\"t1\"] .bp3-tx-ch').getAnimations()[0];return a.effect.getKeyframes()[2].transform}"
    a = c.evaluate(lift); c.evaluate("(()=>{const r=document.getElementById('compTextAnimPower');r.value='200';r.dispatchEvent(new Event('input',{bubbles:true}))})()"); c.wait_for_timeout(200); b = c.evaluate(lift)
    lifted = [float(v.split('translateY(')[1].split('px')[0]) for v in (a, b)]; check('strength 200%: twice the height', abs(lifted[1] - 2 * lifted[0]) < 0.1 and lifted[0] < -5, f'{a} / {b}')
    c.click('[data-text-anim="type"]'); check('no strength slider for a motion without strength', not vis('#compTextAnimPowerRow') and vis('#compTextAnimEveryRow'))
    c.click('[data-text-anim="zoom"]'); c.select_option('#compTextAnimEvery', '-1'); check('BPM settings show', vis('#compTextBpmBox'))
    c.fill('#compTextBpm', '150'); c.dispatch_event('#compTextBpm', 'change'); c.wait_for_timeout(200)
    check('150 BPM: one round is 0.4 s', abs(c.evaluate(INFO, 't1')['dur'] - 400) < 1, str(c.evaluate(INFO, 't1')))
    c.select_option('#compTextAnimBeats', '4'); c.wait_for_timeout(200); check('every 4 beats: 1.6 s', abs(c.evaluate(INFO, 't1')['dur'] - 1600) < 1)
    c.select_option('#compTextAnimBeats', '1')
    c.evaluate("async()=>{const b=document.getElementById('btnTextTap');const t0=performance.now();for(let i=0;i<7;i++){while(performance.now()<t0+i*500)await new Promise(r=>setTimeout(r,1));b.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));}}")
    bpm = float(c.input_value('#compTextBpm')); check('tapping every 0.5 s gives about 120 BPM', 118 <= bpm <= 122, str(bpm))
    c.click('[data-text-color-mode="multi"]'); c.click('[data-text-palette="3"]'); c.wait_for_timeout(200)
    check('many colours: letters take turns', c.evaluate(INFO, 't1')['colors'] == 4 and not vis('#compTextFontColor'))
    c.click('[data-text-color-step="1"]'); c.wait_for_timeout(1500)
    if OUT: c.locator('#compTextColorsBox').scroll_into_view_if_needed(); c.screenshot(path=str(OUT / 'panel2.png'))
    t1 = next(w for w in json.loads(LAY.read_text(encoding='utf-8'))['pages'][0]['widgets'] if w['id'] == 't1')
    check('all is saved', t1.get('textAnim') == 'zoom' and t1.get('textAnimEvery') == -1 and t1.get('textBpm') == bpm and t1.get('textAnimPower') == 200 and len(t1.get('textColors', [])) == 5 and t1.get('textBeatAt'), str({k: v for k, v in t1.items() if k.startswith('text')}))
    o.wait_for_timeout(1500); i = o.evaluate(INFO, 't1')
    # on the beat: the zoom starts its round at the tapped moment, on both pages
    ph = """()=>{const a=document.querySelector('[data-id="t1"] .bp3-tx-anim').getAnimations()[0];const d=a.effect.getTiming().duration;return [((a.currentTime-a.effect.getTiming().delay)%d)/d, ((Date.now()-%s)%d)/d]}""".replace('%s', str(t1.get('textBeatAt') or 0))
    x = o.evaluate(ph); diff = abs(x[0] - x[1]); diff = min(diff, 1 - diff)
    check('OBS page follows, on the tapped beat', i['colors'] == 5 and diff < 0.12, f'{x} {i}')
    c.click('[data-text-anim="none"]'); c.click('[data-text-color-mode="single"]'); c.wait_for_timeout(200); i = c.evaluate(INFO, 't1')
    check('back to still and one colour: plain text', i['n'] == 0 and i['letters'] == 0 and i['text'].strip() == 'สวัสดีครับ ทดสอบ', str(i))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED', f'{sum(res)}/{len(res)}'); os._exit(0 if all(res) else 1)
