"""Popup Info widget: a notice bar that pops up on the OBS page by its own schedule.
Checks on the OBS page: start-up round, every-N-minutes timing, show time then the exit, one bar at a time with a gap,
the front label (text / date / time), the clock on the right, left / centre / right placement, long text first shown
from its start then moving round a finite number of times, nothing animates forever, the editor-only preview stays off OBS.
Checks in the Composer settings: the toolbar button, add / edit / delete messages, style tiles and pages, the selects,
everything saved to the layout, and the ▶ button putting that message on the OBS page at once.
usage: python tests/verify_popup_info.py"""
import time, datetime, json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-popupinfo-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
LONG = 'ข้อความยาวมากสำหรับทดสอบตัววิ่ง ' * 6
W = lambda **k: {'type': 'popup_info', 'height': 64, 'piDuration': 6, 'piAnimIn': 'fade', 'piAnimOut': 'fade', **k}
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': [
    W(id='a', x=300, y=700, width=1000, piStyle='news', piProgress=True, piProgressPx=4, piProgressLook='glow', piProgressColor='#ff0000', piCountdown='number', piMessages=[
        {'id': 'm1', 'label': 'ประกาศ', 'text': 'ข้อความแรก', 'every': 2, 'on': True},
        {'id': 'm2', 'label': 'ตาราง', 'text': 'ข้อความสอง', 'every': 5, 'on': True},
        {'id': 'm3', 'label': 'ปิด', 'text': 'ข้อความที่ปิดไว้', 'every': 1, 'on': False}]),
    W(id='c', x=0, y=120, width=1000, piStartAll=False, piMessages=[{'id': 'c1', 'label': 'นาที', 'text': 'ทุกหนึ่งนาที', 'every': 1, 'on': True}]),
    W(id='d', x=0, y=240, width=1000, piAlign='right', piLabelMode='datetime', piClock='none', piLang='en', piStyle='cyber',
      piMessages=[{'id': 'd1', 'label': 'x', 'text': 'ชิดขวา', 'every': 10, 'on': True}]),
    W(id='e', x=0, y=360, width=500, piAlign='center', piLabelMode='none', piDuration=60, piSpeed=200,
      piMessages=[{'id': 'e1', 'label': '', 'text': LONG, 'every': 10, 'on': True}]),
    W(id='f', x=0, y=480, width=1000, piAlign='center', piLabelMode='date', piClock='datetime', piStyle='washi', piCountdown='ring', piProgress=True, piProgressLook='gaming',
      piMessages=[{'id': 'f1', 'label': '', 'text': 'กึ่งกลาง', 'every': 10, 'on': True}])]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def layout_widget(wid):
    lay = json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())
    return [w for w in lay['pages'][0]['widgets'] if w['id'] == wid][0]
READ = """(id)=>{const h=document.querySelector('.composer-widget[data-id="'+id+'"] .pi-host');if(!h)return null;
  const b=h.querySelector('.pi-live');const hr=h.getBoundingClientRect();
  if(!b)return {bar:false,static:!!h.querySelector('.pi-static')};const r=b.getBoundingClientRect();
  const q=(s)=>{const n=b.querySelector(s);return n?n.textContent.trim():null};
  return {bar:true,mid:b.dataset.mid,label:q('.pi-label'),text:q('.pi-msg'),clock:q('.pi-clock'),cls:b.querySelector('.pi-bar').className,prog:b.querySelector('.pi-progress')?(()=>{const m=/inset\(\S+ ([\d.]+)%/.exec(getComputedStyle(b.querySelector('.pi-progress>i')).clipPath);return m?Math.round(100-parseFloat(m[1])):100})():null,
    look:b.querySelector('.pi-progress')?(()=>{const p=b.querySelector('.pi-progress'),i=p.firstElementChild;return {cls:p.className,filter:getComputedStyle(p).filter,bg:getComputedStyle(i).backgroundColor,img:getComputedStyle(i).backgroundImage.slice(0,15),anims:i.getAnimations().map(a=>a.effect.getTiming().iterations)}})():null,
    below:b.querySelector('.pi-progress')?Math.round(b.querySelector('.pi-bar').getBoundingClientRect().bottom-b.querySelector('.pi-progress').getBoundingClientRect().bottom):null,
    count:q('.pi-count'),lineH:b.querySelector('.pi-progress')?Math.round(b.querySelector('.pi-progress').getBoundingClientRect().height):null,
    lineIn:b.querySelector('.pi-progress')?(()=>{const p=b.querySelector('.pi-progress').getBoundingClientRect(),r=b.querySelector('.pi-bar').getBoundingClientRect();return p.top>=r.top&&p.bottom<=r.bottom+0.5})():null,ring:!!b.querySelector('.pi-count-ring'),countLast:(()=>{const c=b.querySelector('.pi-count');const k=[...b.querySelectorAll('.pi-bar > *:not(.pi-progress)')];return c?k[k.length-1]===c:null})(),
    dl:Math.round(r.left-hr.left),dr:Math.round(hr.right-r.right),inside:r.top>=hr.top-1&&r.bottom<=hr.bottom+1&&r.width<=hr.width+1,
    copies:b.querySelectorAll('.pi-copy').length,static:!!h.querySelector('.pi-static')}}"""
ANIMS = """(()=>{const a=[...document.querySelectorAll('.pi-host')].flatMap(h=>h.getAnimations({subtree:true}));
  return {n:a.length,inf:a.filter(x=>x.effect&&x.effect.getTiming().iterations===Infinity).length,
    css:[...document.querySelectorAll('.pi-host *')].filter(n=>{const s=getComputedStyle(n);return s.animationName!=='none'&&s.animationIterationCount==='infinite'}).length}})()"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    # ── OBS page on a controlled clock ──
    o = ctx.new_page(); o.clock.install(time=datetime.datetime(2026, 12, 5, 22, 49, 0)); o.goto(B + '/overlay.html'); o.wait_for_timeout(4500)
    a = o.evaluate(READ, 'a')
    check('start-up round: first message up, label and clock on the bar', a and a['bar'] and a['mid'] == 'm1' and a['label'] == 'ประกาศ' and a['text'] == 'ข้อความแรก' and a['clock'] == '22:49', str(a))
    check('style class on the bar', 'pi-s-news' in a['cls'], a['cls'])
    check('left placement: bar starts at the left edge and fits the box', abs(a['dl']) <= 1 and a['dr'] > 300 and a['inside'], str((a['dl'], a['dr'], a['inside'])))
    check('editor-only preview is not on the OBS page', not a['static'])
    check('countdown line on the bottom edge of the bar, already shrinking', a['prog'] is not None and 40 <= a['prog'] < 100 and 0 <= a['below'] <= 2, str((a['prog'], a['below'])))
    p0 = a['prog']
    check('glow line: chosen colour with a glow in that colour', a['look']['bg'] == 'rgb(255, 0, 0)' and a['look']['filter'].count('drop-shadow') == 2 and 'rgb(255, 0, 0)' in a['look']['filter'], str(a['look']))
    check('line thickness 4 px, inside the bar', a['lineH'] == 4 and a['lineIn'], str((a['lineH'], a['lineIn'])))
    check('countdown seconds at the far right, after the clock', a['count'] in ('4', '5', '6') and a['countLast'] and a['clock'] == '22:49', str((a['count'], a['countLast'])))
    c0 = int(a['count'])
    c = o.evaluate(READ, 'c')
    check('start-up round switched off: nothing shown yet', c and not c['bar'], str(c))
    d = o.evaluate(READ, 'd')
    check('countdown line and countdown switched off: none drawn', d['prog'] is None and d['count'] is None and not d['ring'])
    check('right placement: bar ends at the right edge', d['bar'] and abs(d['dr']) <= 1 and d['dl'] > 300, str((d['dl'], d['dr'])))
    check('front label shows date and time in English, no clock on the right', d['label'] == 'Sat 5 Dec 22:49' and d['clock'] is None, str((d['label'], d['clock'])))
    f = o.evaluate(READ, 'f')
    check('centre placement: equal space each side', f['bar'] and abs(f['dl'] - f['dr']) <= 2 and f['dl'] > 100, str((f['dl'], f['dr'])))
    check('gaming line: rainbow colours running a finite number of rounds', f['look'] and 'gradient' in f['look']['img'] and len(f['look']['anims']) == 2 and all(x not in (None, float('inf')) for x in f['look']['anims']) and max(f['look']['anims']) > 1, str(f['look']))
    check('countdown ring at the far right, after the clock', f['ring'] and f['countLast'], str((f['ring'], f['countLast'])))
    check('front label date only, clock with date and time', f['label'] and '22:49' not in f['label'] and '5' in f['label'] and f['clock'] and f['clock'].endswith('22:49') and len(f['clock']) > 6, str((f['label'], f['clock'])))
    e = o.evaluate(READ, 'e')
    check('long text: fills the width, no label', e['bar'] and e['label'] is None and abs(e['dl']) <= 1 and abs(e['dr']) <= 1, str(e))
    hold = o.evaluate("(()=>{const t=document.querySelector('.composer-widget[data-id=\"e\"] .pi-track');const a=t.getAnimations()[0];return a?a.effect.getTiming().delay:null})()")
    check('long text: shown from its beginning, held still 2 s before moving', hold == 2000 and e['copies'] == 1, str((hold, e['copies'])))
    o.wait_for_timeout(3000)
    tx1 = o.evaluate("(()=>{const t=document.querySelector('.composer-widget[data-id=\"e\"] .pi-track');const a=t.getAnimations()[0];return {x:new DOMMatrix(getComputedStyle(t).transform).m41,it:a?a.effect.getTiming().iterations:null}})()")
    check('long text: then moves left, a finite number of rounds', tx1['x'] < -20 and tx1['it'] not in (None, float('inf')) and tx1['it'] >= 1, str(tx1))
    a = o.evaluate(READ, 'a')
    check('countdown line and seconds keep going down with the time', a['bar'] and a['prog'] is not None and a['prog'] < p0 - 20 and int(a['count']) <= c0 - 2, str((p0, a.get('prog'), c0, a.get('count'))))
    an = o.evaluate(ANIMS)
    check('no never-ending animation', an['inf'] == 0 and an['css'] == 0, str(an))
    o.clock.fast_forward(4000); o.wait_for_timeout(1200)
    a = o.evaluate(READ, 'a')
    check('after the show time the bar goes away', not a['bar'], str(a))
    o.clock.fast_forward(2000); o.wait_for_timeout(1500)
    a = o.evaluate(READ, 'a')
    check('after a short gap the second message comes up (one bar at a time)', a['bar'] and a['mid'] == 'm2', str(a))
    o.clock.fast_forward(7000); o.wait_for_timeout(1200); o.clock.fast_forward(2000); o.wait_for_timeout(800)
    a = o.evaluate(READ, 'a')
    check('round done, switched-off message never shows', not a['bar'], str(a))
    o.clock.fast_forward(60000); o.wait_for_timeout(1200)
    c = o.evaluate(READ, 'c')
    check('every 1 minute: message comes up after a minute', c['bar'] and c['mid'] == 'c1' and c['clock'] == '22:50', str(c))
    a = o.evaluate(READ, 'a')
    check('every 2 minutes: not yet after one minute', not a['bar'], str(a))
    seen = []
    for _ in range(24):
        o.clock.fast_forward(2500); o.wait_for_timeout(450)
        a = o.evaluate(READ, 'a')
        if a['bar']: seen.append(a['mid'])
    check('every 2 minutes: first message comes again', 'm1' in seen, str(sorted(set(seen))))
    an = o.evaluate(ANIMS)
    check('still no never-ending animation', an['inf'] == 0 and an['css'] == 0, str(an))
    o.close()
    # ── Composer settings ──
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.wait_for_timeout(2500)
    lbl = cp.evaluate("(()=>{const b=document.querySelector('.btn-add-widget[data-widget-type=\"popup_info\"]');return b?[b.querySelector('.comp-widget-icon').textContent,(b.querySelector('.comp-widget-label')||{}).textContent]:null})()")
    check('toolbar button 📢 Popup Info', lbl == ['📢', 'Popup Info'], str(lbl))
    check('editor canvas shows a preview bar', cp.evaluate("!!document.querySelector('#widget-a .pi-static .pi-bar')"))
    # an OBS page is open while the owner edits: the bar stands still on it, every change shows at once
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_timeout(3000)
    HOLD = "(()=>{const h=document.querySelector('.composer-widget[data-id=\"a\"] .pi-hold .pi-bar');return h?h.className:''})()"
    check('before the settings open, nothing is held on OBS', o.evaluate(HOLD) == '')
    cp.evaluate("ComposerStudio.selectWidget('a'); ComposerStudio.openWidgetSettings('a')")
    o.wait_for_timeout(2500)
    # stuck = a still bar, or a bar whose show time ended more than 3 s ago (the normal schedule may still show real rounds)
    ANY = "(()=>{const h=document.querySelector('.composer-widget[data-id=\"a\"] .pi-host');if(!h)return -1;return h.querySelectorAll('.pi-hold,.pi-static').length+[...h.querySelectorAll('.pi-live')].filter(b=>Number(b.dataset.until)<Date.now()-3000).length})()"
    check('settings open: OBS stays empty, no still bar (v3.145)', o.evaluate(HOLD) == '' and o.evaluate(ANY) == 0, str(o.evaluate(ANY)))
    cp.wait_for_timeout(600)
    cards = lambda: cp.evaluate("document.querySelectorAll('#piMsgList .pi-msg-card').length")
    check('three message cards, the switched-off one marked', cards() == 3 and cp.evaluate("document.querySelectorAll('#piMsgList .pi-msg-card.off').length") == 1)
    tiles = cp.evaluate("(()=>{const t=[...document.querySelectorAll('#piStyleGrid .pi-style-tile')];return {n:t.length,shown:t.filter(x=>x.style.display!=='none').length,bars:document.querySelectorAll('#piStyleGrid .pi-bar').length}})()")
    check('50 style tiles with live bars, 10 on a page, 5 pages', tiles == {'n': 50, 'shown': 10, 'bars': 50} and cp.evaluate("document.querySelectorAll('#piPager .pi-page-btn').length") == 5, str(tiles))
    cp.click('#piAddMsg'); cp.wait_for_timeout(600)
    check('➕ adds a card', cards() == 4)
    cp.fill('#piMsgList [data-pi-row="3"] .pi-in-text', 'ข้อความใหม่จากการทดสอบ')
    cp.fill('#piMsgList [data-pi-row="3"] .pi-in-label', 'ใหม่')
    cp.fill('#piMsgList [data-pi-row="3"] .pi-in-every', '30')
    ew = cp.evaluate("(()=>{const i=document.querySelector('#piMsgList [data-pi-row=\"3\"] .pi-in-every');return i.getBoundingClientRect().width})()")
    check('the minutes box is wide enough for two digits', ew >= 60, str(ew))
    cp.click('#piMsgList [data-pi-row="2"] [data-pi-act="del"]'); cp.wait_for_timeout(600)
    check('🗑 removes a card', cards() == 3)
    cp.click('#piPager [data-pi-goto="2"]'); cp.wait_for_timeout(300)
    pg = cp.evaluate("[...document.querySelectorAll('#piStyleGrid .pi-style-tile')].filter(x=>x.style.display!=='none').map(x=>x.dataset.piStyle)")
    check('page 3 shows styles 21–30', len(pg) == 10 and pg[0] == 'forest' and pg[-1] == 'royal', str(pg))
    cp.click('#piPager [data-pi-goto="4"]'); cp.wait_for_timeout(300)
    pg5 = cp.evaluate("[...document.querySelectorAll('#piStyleGrid .pi-style-tile')].filter(x=>x.style.display!=='none').map(x=>x.dataset.piStyle)")
    check('page 5 shows the new styles 41–50', len(pg5) == 10 and pg5[0] == 'matcha' and pg5[-1] == 'galaxy', str(pg5))
    cp.click('#piPager [data-pi-goto="2"]'); cp.wait_for_timeout(300)
    cp.click('[data-pi-style="ledsign"]'); o.wait_for_timeout(1500)
    check('picking a style puts nothing on OBS', o.evaluate(ANY) == 0, str(o.evaluate(ANY)))
    check('picking a style changes the still bar on the Composer canvas at once', 'pi-s-ledsign' in (cp.evaluate("(document.querySelector('#widget-a .pi-static .pi-bar')||{}).className") or ''))
    cp.wait_for_timeout(300)
    check('chosen tile is marked', cp.evaluate("document.querySelector('[data-pi-style=\"ledsign\"]').classList.contains('active') && document.querySelectorAll('.pi-style-tile.active').length===1"))
    for sid, val in (('#piLabelMode', 'time'), ('#piClock', 'datetime'), ('#piAnimIn', 'zoom'), ('#piAnimOut', 'blur'), ('#piAlign', 'center'), ('#piLang', 'en')):
        cp.select_option(sid, val); cp.wait_for_timeout(200)
    check('thickness choice shown while the line is on: 1–4 px', cp.evaluate("getComputedStyle(document.getElementById('piProgressBox')).display!=='none' && getComputedStyle(document.getElementById('piProgressColorRow')).display!=='none' && document.getElementById('piProgressColor').value==='#ff0000' && [...document.querySelectorAll('#piProgressPx option')].map(o=>o.value).join()==='1,2,3,4' && document.getElementById('piProgressPx').value==='4'"))
    cp.select_option('#piProgressPx', '2'); cp.wait_for_timeout(300)
    cp.select_option('#piProgressLook', 'rainbow'); cp.wait_for_timeout(300)
    check('colour choice hidden for the rainbow line', cp.evaluate("getComputedStyle(document.getElementById('piProgressColorRow')).display==='none'"))
    cp.select_option('#piProgressLook', 'color'); cp.wait_for_timeout(200)
    cp.fill('#piProgressColor', '#00ff88'); cp.dispatch_event('#piProgressColor', 'input'); cp.wait_for_timeout(200)
    cp.select_option('#piProgressLook', 'gaming'); cp.wait_for_timeout(300)
    cp.locator('label:has(#piProgress)').click(); cp.wait_for_timeout(300)
    check('thickness choice hidden when the line is off', cp.evaluate("getComputedStyle(document.getElementById('piProgressBox')).display==='none'"))
    cp.select_option('#piCountdown', 'ring'); cp.wait_for_timeout(300)
    cp.fill('#piDuration', '20'); cp.dispatch_event('#piDuration', 'input'); cp.wait_for_timeout(2800)
    w = layout_widget('a')
    ms = [(m['id'], m.get('label'), m.get('text'), m.get('every'), m.get('on')) for m in w.get('piMessages', [])]
    check('messages saved: added one kept, removed one gone',
          ms == [('m1', 'ประกาศ', 'ข้อความแรก', 2, True), ('m2', 'ตาราง', 'ข้อความสอง', 5, True), ('m4', 'ใหม่', 'ข้อความใหม่จากการทดสอบ', 30, True)], str(ms))
    sv = {k: w.get(k) for k in ('piStyle', 'piLabelMode', 'piClock', 'piAnimIn', 'piAnimOut', 'piAlign', 'piLang', 'piDuration', 'piProgress', 'piProgressPx', 'piProgressLook', 'piProgressColor', 'piCountdown')}
    check('style and settings saved', sv == {'piStyle': 'ledsign', 'piLabelMode': 'time', 'piClock': 'datetime', 'piAnimIn': 'zoom', 'piAnimOut': 'blur', 'piAlign': 'center', 'piLang': 'en', 'piDuration': 20, 'piProgress': False, 'piProgressPx': 2, 'piProgressLook': 'gaming', 'piProgressColor': '#00ff88', 'piCountdown': 'ring'}, str(sv))
    # ── ▶ and Demo put a message on the OBS page at once, for 10 s, then the still bar comes back ──
    LIVE = "(()=>{const b=document.querySelector('.composer-widget[data-id=\"a\"] .pi-live:not(.pi-hold)');return b&&!b.dataset.leaving?b.dataset.mid:null})()"
    cp.click('#piMsgList [data-pi-row="2"] [data-pi-act="test"]'); t0 = time.time()
    try: o.wait_for_function(LIVE + "==='m4'", timeout=4000); dt = time.time() - t0
    except Exception: dt = None
    check('▶ puts that message on OBS within 1 s (no layout save in between)', dt is not None and dt < 1.0, str(dt))
    PREV = "(()=>{const b=document.querySelector('#widget-a .pi-live');return b?b.dataset.mid:null})()"; t1 = time.time()
    try: cp.wait_for_function(PREV + "==='m4'", timeout=1000)   # it starts 60 ms after the click, OBS can be quicker than that
    except Exception: pass
    print('   editor preview after', round(time.time() - t1, 3), 's')
    check('▶ plays the message in the editor preview', cp.evaluate(PREV) == 'm4')
    check('▶ no longer saves a test request into the layout', not (layout_widget('a').get('piTest') or {}).get('at'))
    a = o.evaluate(READ, 'a')
    check('the ▶ message has the new settings', 'pi-s-ledsign' in a['cls'] and a['label'] and ':' in a['label'] and abs(a['dl'] - a['dr']) <= 2 and a['ring'] and a['prog'] is None, str(a))
    o.wait_for_function(LIVE + "===null", timeout=15000)
    o.wait_for_timeout(3500)
    check('after ▶ the bar leaves OBS and nothing stays while the settings stay open', o.evaluate(ANY) == 0, str(o.evaluate(ANY)))
    cp.select_option('#piCountdown', 'number'); cp.wait_for_timeout(1500)
    cp.click('#piDemo'); t0 = time.time()
    try: o.wait_for_function(LIVE + "==='m1'", timeout=4000); dt = time.time() - t0
    except Exception: dt = None
    check('Demo pops the bar up on OBS within 1 s', dt is not None and dt < 1.0, str(dt))
    check('Demo button bounces and says it was sent', cp.evaluate("document.getElementById('piDemo').classList.contains('comp-btn-pop')") and 'ส่งขึ้นจอแล้ว' in cp.inner_text('#piDemo'))
    # a style change while the Demo is up: the bar changes at once, the countdown carries on (same end time)
    o.wait_for_timeout(3000)
    CNT = "(()=>{const b=document.querySelector('.composer-widget[data-id=\"a\"] .pi-live:not(.pi-hold)');return b?{cls:b.querySelector('.pi-bar').className,until:b.dataset.until,n:(b.querySelector('[data-pi-count]')||{}).textContent,leaving:!!b.dataset.leaving}:null})()"
    CCNT = "(()=>{const b=document.querySelector('#widget-a .pi-live');return b?{cls:b.querySelector('.pi-bar').className,until:b.dataset.until,n:(b.querySelector('[data-pi-count]')||{}).textContent}:null})()"
    before_o, before_c = o.evaluate(CNT), cp.evaluate(CCNT)
    cp.click('[data-pi-style="forest"]'); t1 = time.time()
    after_c = cp.evaluate(CCNT)
    try: o.wait_for_function(CNT.replace("leaving:!!b.dataset.leaving}:null", "leaving:!!b.dataset.leaving}:null").replace("return b?{", "return b&&b.querySelector('.pi-bar').className.includes('pi-s-forest')?{"), timeout=3000); dt = time.time() - t1
    except Exception: dt = None
    after_o = o.evaluate(CNT)
    check('Demo up + new style: OBS bar changes within 1 s, same end time, countdown carries on',
          dt is not None and dt < 1.0 and after_o and after_o['until'] == before_o['until'] and not after_o['leaving'] and 4 <= int(after_o['n']) <= 7, f'{dt} {before_o} -> {after_o}')
    check('Demo up + new style: the Composer canvas bar changes at once, same end time, countdown carries on',
          after_c and 'pi-s-forest' in after_c['cls'] and after_c['until'] == before_c['until'] and 4 <= int(after_c['n']) <= 7, f'{before_c} -> {after_c}')
    o.wait_for_timeout(max(0, int((t0 + 9 - time.time()) * 1000)))
    up9 = o.evaluate(LIVE)
    try: o.wait_for_function(LIVE + "===null", timeout=4000); gone = time.time() - t0
    except Exception: gone = None
    check('Demo stays about 10 s, then leaves', up9 == 'm1' and gone is not None and 9.5 < gone < 11.8, f'{up9} {gone}')
    o.wait_for_timeout(3500)
    check('after Demo nothing stays on OBS', o.evaluate(ANY) == 0, str(o.evaluate(ANY)))
    # a test bar is playing in the Composer and a setting changes (the widget redraws): only one bar may show, never the still bar beside it
    SHOWN = "(()=>{const h=document.querySelector('#widget-a .pi-host');if(!h)return -1;return [...h.children].filter(n=>(n.classList.contains('pi-static')||n.classList.contains('pi-live'))&&getComputedStyle(n).display!=='none').length})()"
    cp.select_option('#piAnimIn', 'slide-left'); cp.wait_for_timeout(200)
    seen = []
    for v in ('slide-right', 'slide-down', 'slide-up'):
        cp.select_option('#piAnimOut', v)
        for _ in range(4): cp.wait_for_timeout(120); seen.append(cp.evaluate(SHOWN))
    playing = cp.evaluate("!!document.querySelector('#widget-a .pi-host .pi-live')")
    check('changing animation in / out while a test bar plays: never two bars side by side', playing and max(seen) == 1 and min(seen) == 1, f'{playing} {seen}')
    # whole-size slider: width and height scale together, the bottom line and left edge stay, text grows, OBS follows
    cp.wait_for_timeout(2500)
    w0 = layout_widget('a'); fs0 = cp.evaluate("parseFloat(getComputedStyle(document.querySelector('#widget-a .pi-static .pi-bar')).fontSize)")
    check('size slider shows 100% for a 64 px high bar', cp.input_value('#piScale') == str(round(w0['height'] / 64 * 100 / 5) * 5) and cp.inner_text('#piScaleVal').strip().endswith('%'), f"{cp.input_value('#piScale')} {w0['height']}")
    cp.evaluate("(()=>{const r=document.getElementById('piScale');r.value='150';r.dispatchEvent(new Event('input',{bubbles:true}))})()"); cp.wait_for_timeout(900)
    w1 = layout_widget('a'); fs1 = cp.evaluate("parseFloat(getComputedStyle(document.querySelector('#widget-a .pi-static .pi-bar')).fontSize)")
    al = w0.get('piAlign', 'left'); mid = lambda w: w['x'] + (w['width'] / 2 if al == 'center' else w['width'] if al == 'right' else 0)
    check('size 150%: height 96, width grows by the same ratio, bottom line and aligned side kept',
          w1['height'] == 96 and abs(w1['width'] - round(w0['width'] * 96 / w0['height'])) <= 1 and abs(mid(w1) - mid(w0)) <= 1 and w1['y'] + w1['height'] == w0['y'] + w0['height'] and w1.get('w') == w1['width'] and w1.get('h') == 96,
          str({k: (w0.get(k), w1.get(k)) for k in ('x', 'y', 'width', 'height', 'w', 'h', 'piAlign')}))
    check('size 150%: the bar text on the Composer canvas grows', fs1 > fs0 * 1.3, f'{fs0} -> {fs1}')
    check('size 150%: the canvas frame takes the new size', abs(cp.evaluate("document.getElementById('widget-a').getBoundingClientRect().height / document.getElementById('widget-a').getBoundingClientRect().width") - 96 / w1['width']) < 0.01)
    o.wait_for_timeout(1200)
    check('size 150%: still nothing on OBS', o.evaluate(ANY) == 0, str(o.evaluate(ANY)))
    cp.evaluate("(()=>{const r=document.getElementById('piScale');r.value='100';r.dispatchEvent(new Event('input',{bubbles:true}))})()"); cp.wait_for_timeout(900)
    w2 = layout_widget('a')
    check('size back to 100%: the bar is back where it was', w2['height'] == 64 and abs(w2['width'] - w0['width']) <= 2 and abs(w2['x'] - w0['x']) <= 1 and w2['y'] == w0['y'], str({k: (w0.get(k), w2.get(k)) for k in ('x', 'y', 'width', 'height')}))
    cp.evaluate("(()=>{const r=document.getElementById('piScale');r.value='250';r.dispatchEvent(new Event('input',{bubbles:true}))})()"); cp.wait_for_timeout(900)
    w3 = layout_widget('a')
    check('size 250%: the bar stays inside the 1920 x 1080 screen', w3['height'] == 160 and w3['x'] >= 0 and w3['y'] >= 0 and w3['x'] + w3['width'] <= 1920 and w3['y'] + w3['height'] <= 1080, str({k: w3.get(k) for k in ('x', 'y', 'width', 'height')}))
    cp.evaluate("(()=>{const r=document.getElementById('piScale');r.value='100';r.dispatchEvent(new Event('input',{bubbles:true}))})()"); cp.wait_for_timeout(900)
    # settings closed: the still bar goes (the Composer stops sending; it would also expire by itself)
    cp.evaluate("document.getElementById('piMsgList').remove()"); t0 = time.time()
    try: o.wait_for_function(HOLD + "===''", timeout=6000); dt = time.time() - t0
    except Exception: dt = None
    check('settings closed: OBS still empty', dt is not None and dt < 4.0 and o.evaluate(ANY) == 0, str(dt))
    # delete the widget, add a new Popup Info: the messages typed last are still there (kept in the layout)
    before = [(m['id'], m.get('label'), m.get('text'), m.get('every'), m.get('on')) for m in layout_widget('a').get('piMessages', [])]
    cp.evaluate("ComposerStudio.deleteWidget('a')"); cp.wait_for_timeout(1500)
    lay = json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())
    kept = [(m['id'], m.get('label'), m.get('text'), m.get('every'), m.get('on')) for m in ((lay.get('widgetMemory') or {}).get('popup_info') or {}).get('piMessages', [])]
    check('deleting a Popup Info keeps its messages in the layout', kept == before and len(before) == 3 and not any(x['id'] == 'a' for x in lay['pages'][0]['widgets']), str(kept))
    cp.click('.btn-add-widget[data-widget-type="popup_info"]'); cp.wait_for_timeout(500); cp.click('#btnComposerConfirmOk'); cp.wait_for_timeout(1500)
    lay = json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())
    nw = [x for x in lay['pages'][0]['widgets'] if x.get('type') == 'popup_info' and x['id'] not in ('a', 'b', 'c', 'd', 'e', 'f')]
    got = [(m['id'], m.get('label'), m.get('text'), m.get('every'), m.get('on')) for m in (nw[-1].get('piMessages', []) if nw else [])]
    check('a new Popup Info comes with the messages typed last', got == before, str(got) + ' ' + str([(x['id'], x.get('type')) for x in lay['pages'][0]['widgets']]))
    cp.reload(); cp.wait_for_timeout(2500)
    cp.click('.btn-add-widget[data-widget-type="popup_info"]'); cp.wait_for_timeout(500); cp.click('#btnComposerConfirmOk'); cp.wait_for_timeout(1500)
    lay = json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())
    nw = [x for x in lay['pages'][0]['widgets'] if x.get('type') == 'popup_info' and x['id'] not in ('a', 'b', 'c', 'd', 'e', 'f')]
    got = [(m['id'], m.get('label'), m.get('text'), m.get('every'), m.get('on')) for m in (nw[-1].get('piMessages', []) if nw else [])]
    check('after the Composer reopens, a new Popup Info still gets them', got == before and len(nw) == 2, str(got))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
